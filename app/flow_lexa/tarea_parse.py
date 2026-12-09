"""Parser de tareas y listas habladas en español rioplatense. Sin IA. Sin red.

Reusa el parser de fechas de cal_parse. Nunca adivina ambigüedades.
"""
import re
import unicodedata

from flow_lexa.cal_parse import (
    NUM_PAL,
    _capitalizar,
    _norm,
    _tz,
    parse_linea,
)

MULETILLAS_INI = (
    "che", "mira", "mirá", "bueno", "este", "eh", "ah", "a ver",
    "lexa", "por favor", "gracias", "dale", "listo",
)
VERBOS_TAREA = (
    "anotá", "anota", "anotame", "anotar", "agendá", "agenda", "agendame",
    "agregá", "agrega", "agregame", "sumá", "suma", "sumame",
    "poné", "pone", "poneme", "anotame una tarea", "nueva tarea",
)
VERBOS_AGREGAR = (
    "agregá", "agrega", "agregame", "sumá", "suma", "sumame",
    "poné", "pone", "poneme", "anotá", "anota", "anotame",
)
FECHAS_NO_NOMBRE = frozenset((
    "hoy", "manana", "mañana", "ayer", "tarde", "noche", "madrugada",
    "lunes", "martes", "miercoles", "miércoles", "jueves", "viernes",
    "sabado", "sábado", "domingo",
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
    "agosto", "septiembre", "setiembre", "octubre", "noviembre", "diciembre",
    "el", "la", "los", "las", "un", "una", "unos", "unas", "mi", "me",
    "pasado", "proximo", "próximo", "hora", "horas", "minuto", "minutos",
))
NUM_CUENTA = {
    "un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4,
    "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
}
NUM_CUENTA.update({str(i): i for i in range(1, 21)})
NUM_CUENTA.update(NUM_PAL)

_RE_ESP = re.compile(r"\s+")
_RE_VARIAS = re.compile(
    r"^(?:(?:che|mira|mirá|bueno)[, ]+)*"
    r"(?:anotá|anota|anotame|agregá|agrega|agregame|sumá|suma|anotar|"
    r"agreg[aá]\s+a|suma\s+a|anot[aá]\s+en)?\s*"
    r"(?:(?P<n>\d+|un[as]?|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\s+)?"
    r"(?:a\s+|en\s+)?"
    r"tareas?\s*[:,]?\s*(?P<resto>.+)$",
    re.I | re.S,
)
_RE_RESP_VOZ = re.compile(
    r"(?:,\s*)?(?:que\s+l[oa]s?\s+haga|que\s+se\s+encargue(?:\s+de)?"
    r"|a\s+cargo\s+de|asignad[oa]s?\s+a)\s+"
    r"(?:el\s+|la\s+)?"
    r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ][\wÁÉÍÓÚÜÑáéíóúüñ.'-]{0,40})",
    re.I,
)
VERBOS_NO_NOMBRE = frozenset((
    "pagar", "llamar", "comprar", "mandar", "sacar", "ir", "hacer",
    "llevar", "revisar", "imprimir", "copiar", "anotar", "agregar",
))
_RE_AGREGAR_LISTA = re.compile(
    r"^(?:che[, ]+)?(?:agregá|agrega|agregame|sumá|suma|sumame|"
    r"poné|pone|poneme|anotá|anota|anotame)\s+"
    r"(?:un[a]?\s+)?(?:ítem\s+|item\s+)?"
    r"(?P<item>.+?)\s+"
    r"(?:a|en)\s+(?:la\s+)?(?:lista\s+)?(?:de\s+)?(?P<nombre>.+)$",
    re.I | re.S,
)
_RE_CREAR_LISTA = re.compile(
    r"^(?:(?:nueva\s+)?lista\s+(?:de\s+)?|(?:la\s+)?lista\s+(?:de\s+)?|"
    r"anotá\s+(?:la\s+)?lista\s+(?:de\s+)?|"
    r"anotame\s+(?:la\s+)?lista\s+(?:de\s+)?)?"
    r"(?P<nombre>[^:]{1,80}?)\s*:\s*(?P<items>.+)$",
    re.I | re.S,
)
_RE_LEER_LISTA = re.compile(
    r"^(?:(?:leé|lee|leer|mostrá|mostra|mostrar)\s+)?"
    r"(?:la\s+)?(?:lista\s+)?(?:de\s+)?(?P<nombre>.+)$",
    re.I,
)
_RE_AVISO_ANTES = re.compile(
    r"(?:,\s*)?(?:avisame|avisá|avisa|recordame|recordá|recorda)\s+"
    r"(?:(?:unos?|unas?)\s+)?"
    r"(?P<n>media\s+hora|un\s+cuarto|\d+|"
    r"una|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|"
    r"quince|veinte|treinta)\s*"
    r"(?P<u>minutos?|mins?|horas?|hs?)?\s*"
    r"antes(?:\s+de)?\b",
    re.I,
)


def _fold(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def _vacio_tarea(texto, aviso=""):
    return {
        "ok": False,
        "tipo": "tarea",
        "texto": "",
        "inicio": None,
        "fin": None,
        "responsable": "",
        "prioridad": "p2",
        "recordar_min": None,
        "falta_hora": False,
        "aviso": aviso,
        "todo_el_dia": False,
        "ambiguo": False,
        "relativo": False,
        "proyecto": "",
        "rrule": "",
        "rrule_texto": "",
        "frase": texto,
    }


def _sacar_prefijo(texto):
    t = _norm(texto)
    cambio = True
    while cambio and t:
        cambio = False
        low = t.lower()
        for m in MULETILLAS_INI + VERBOS_TAREA:
            if low == m or low.startswith(m + " ") or low.startswith(m + ","):
                t = t[len(m):].lstrip(" .,;:")
                cambio = True
                break
        low = t.lower()
        if low.startswith("una tarea "):
            t = t[10:].lstrip(" .,;:")
            cambio = True
        elif low.startswith("la tarea "):
            t = t[9:].lstrip(" .,;:")
            cambio = True
        elif low.startswith("de "):
            t = t[3:]
            cambio = True
    return t


def _aviso_antes(texto):
    """'avisame 15 minutos antes' / 'avisá 2 horas antes' → (minutos, resto)."""
    m = _RE_AVISO_ANTES.search(texto or "")
    if not m:
        return None, texto or ""
    bruto = (m.group("n") or "").strip().lower()
    unidad = (m.group("u") or "minutos").lower()
    if "media" in bruto:
        mins = 30
    elif "cuarto" in bruto:
        mins = 15
    else:
        n = _cuenta(bruto.split()[0]) or 0
        mins = n * 60 if unidad.startswith("h") else n
    resto = ((texto or "")[:m.start()] + " " + (texto or "")[m.end():]).strip()
    resto = _RE_ESP.sub(" ", resto).strip(" ,;")
    return mins, resto


def _responsable_voz(texto):
    m = _RE_RESP_VOZ.search(texto or "")
    if not m:
        return "", texto or ""
    nom = m.group(1).strip(" .,;:")
    if _fold(nom) in FECHAS_NO_NOMBRE or _fold(nom) in VERBOS_NO_NOMBRE:
        return "", texto or ""
    resto = (texto[:m.start()] + " " + texto[m.end():]).strip()
    resto = _RE_ESP.sub(" ", resto).strip(" ,;")
    if nom:
        nom = nom[0].upper() + nom[1:]
    return nom, resto


def _partir_items(s):
    s = _norm(s)
    if not s:
        return []
    s = s.strip(" .;:")
    if "," in s:
        partes = [p.strip() for p in s.split(",") if p.strip()]
        out = []
        for i, p in enumerate(partes):
            if i == len(partes) - 1:
                out.extend(_split_y(p))
            else:
                out.append(p.strip(" .;"))
        return [x for x in out if x]
    return _split_y(s)


def _split_y(s):
    s = _norm(s)
    return [x.strip(" .;") for x in re.split(r"\s+y\s+", s, flags=re.I) if x.strip(" .;")]


def _cuenta(s):
    if s is None or str(s).strip() == "":
        return None
    k = _fold(str(s).strip())
    if k in NUM_CUENTA:
        return int(NUM_CUENTA[k])
    if k.isdigit():
        return int(k)
    return None


def _limpiar_resp_fecha(p):
    nom = (p.get("responsable") or "").strip()
    if nom and _fold(nom) in FECHAS_NO_NOMBRE:
        p = dict(p)
        p["responsable"] = ""
    return p


def _reloj(ahora):
    """Mismo reloj que el resto de las tareas (FLOW_LEXA_AHORA / FLOW_LEXA_HOY)."""
    if ahora is not None:
        return ahora
    from flow_lexa import tareas
    return tareas._ahora()


def parse_tarea(texto, ahora=None):
    """Una tarea hablada: texto, vencimiento, prioridad, responsable.

    Voice-first: si falta fecha/hora/quién/prioridad, usa defaults razonables
    (hoy todo el día, p2, sin responsable) en vez de dejar campos que obliguen
    a preguntar de vuelta.
    """
    ahora = _tz(_reloj(ahora))
    bruto = _norm(texto)
    if not bruto:
        return _vacio_tarea(texto, "No entendí la tarea.")
    resp, limpio = _responsable_voz(bruto)
    limpio = _sacar_prefijo(limpio)
    rec_min, limpio = _aviso_antes(limpio)
    limpio = _sacar_prefijo(limpio)
    limpio = _RE_ESP.sub(" ", limpio).strip(" ,;")
    if not limpio:
        return _vacio_tarea(texto, "No entendí la tarea.")
    p = parse_linea(limpio, ahora=ahora)
    p = dict(p)
    p["frase"] = texto
    p = _limpiar_resp_fecha(p)
    if resp:
        p["responsable"] = resp
    else:
        p["responsable"] = (p.get("responsable") or "").strip()
    if rec_min is not None:
        p["recordar_min"] = rec_min
    if not (p.get("prioridad") or "").strip():
        p["prioridad"] = "p2"
    # Defaults voice-first: si no hay cuándo y no hay aviso de error (p. ej.
    # "esa hora ya pasó"), usar hoy todo el día en vez de preguntar.
    aviso = (p.get("aviso") or "").strip()
    if p.get("inicio") is None and not p.get("ambiguo") and not aviso:
        p["inicio"] = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
        p["todo_el_dia"] = True
        p["falta_hora"] = True
    elif p.get("falta_hora") and p.get("inicio") is not None:
        # Hora faltante con día → todo el día, sin repreguntar.
        p["todo_el_dia"] = True
    tit = p.get("texto") or ""
    tit = tit.strip(" ,;")
    if tit:
        p["texto"] = _capitalizar(tit) if tit[:1].islower() else tit
    p["ok"] = bool((p.get("texto") or "").strip()) and (p.get("texto") or "") != "Evento"
    # No marcar ambiguo solo por falta de hora si ya hay default.
    if p.get("ok") and p.get("falta_hora") and p.get("inicio") is not None:
        p["ambiguo"] = False
    return p


def parse_tareas(texto, ahora=None):
    """Una o varias tareas. Si hay varias coincidencias de split, las devuelve todas."""
    ahora = _tz(_reloj(ahora))
    bruto = _norm(texto)
    if not bruto:
        return {
            "ok": False, "varias": False, "tareas": [],
            "aviso": "No entendí la tarea.", "texto": texto, "n": 0,
        }
    m = _RE_VARIAS.match(bruto)
    if m:
        n_esp = _cuenta(m.group("n"))
        resto = (m.group("resto") or "").strip()
        items = _partir_items(resto)
        tareas = [parse_tarea(it, ahora=ahora) for it in items if it]
        tareas = [t for t in tareas if (t.get("texto") or "").strip()]
        aviso = ""
        if n_esp is not None and n_esp != len(tareas) and tareas:
            aviso = f"Dijiste {n_esp} y anoté {len(tareas)}."
        ok = bool(tareas)
        return {
            "ok": ok,
            "varias": len(tareas) > 1,
            "tareas": tareas,
            "aviso": aviso if ok else "No entendí las tareas.",
            "texto": texto,
            "n": len(tareas),
        }
    una = parse_tarea(bruto, ahora=ahora)
    ok = bool(una.get("ok") and (una.get("texto") or "").strip())
    return {
        "ok": ok,
        "varias": False,
        "tareas": [una] if ok else [],
        "aviso": una.get("aviso") or ("" if ok else "No entendí la tarea."),
        "texto": texto,
        "n": 1 if ok else 0,
    }


_RE_SEP_LISTA = re.compile(r"\s+(?:con|que\s+tenga|que\s+lleve|que\s+diga)\s+", re.I)


def _con_dos_puntos(bruto):
    """Dicho en voz no hay «dos puntos»: 'compras, leche, pan y huevos' -> 'compras: leche, pan y huevos'."""
    if ":" in bruto:
        return bruto
    m = _RE_SEP_LISTA.search(bruto)
    coma = bruto.find(",")
    if m and (coma < 0 or m.start() < coma):
        nombre, resto = bruto[:m.start()], bruto[m.end():]
    elif coma >= 0:
        nombre, resto = bruto[:coma], bruto[coma + 1:]
    else:
        palabras = bruto.split()
        if len(palabras) < 3:
            return bruto
        nombre, resto = palabras[0], " ".join(palabras[1:])
    nombre, resto = nombre.strip(" ,."), resto.strip(" ,.")
    return f"{nombre}: {resto}" if nombre and resto else bruto


def parse_lista_frase(texto, crear=False):
    """Frase de lista: crear con ítems, agregar, o leer por nombre.

    crear=True: la intención es crear (la voz dijo «armame una lista de…»), aunque falten los dos puntos.
    """
    bruto = _norm(texto).strip(" '\"")
    if crear:
        bruto = _con_dos_puntos(bruto)
    if not bruto:
        return {
            "ok": False, "accion": "", "nombre": "", "items": [],
            "aviso": "¿Qué lista?",
        }
    mag = _RE_AGREGAR_LISTA.match(bruto)
    if mag:
        nombre = _norm(mag.group("nombre")).strip(" .,'\"")
        nombre = re.sub(r"^(la\s+)?lista\s+(de\s+)?", "", nombre, flags=re.I).strip()
        items = _partir_items(mag.group("item") or "")
        if not nombre:
            return {
                "ok": False, "accion": "agregar", "nombre": "", "items": items,
                "aviso": "¿A qué lista?",
            }
        if not items:
            return {
                "ok": False, "accion": "agregar", "nombre": nombre, "items": [],
                "aviso": "¿Qué agrego?",
            }
        return {
            "ok": True, "accion": "agregar", "nombre": nombre, "items": items,
            "aviso": "",
        }
    if crear and ":" not in bruto:
        nombre = re.sub(r"^(la\s+)?lista\s+(de\s+)?", "", bruto, flags=re.I).strip(" .,'\"")
        if not nombre:
            return {
                "ok": False, "accion": "crear", "nombre": "", "items": [],
                "aviso": "¿Cómo se llama la lista?",
            }
        return {"ok": True, "accion": "crear", "nombre": nombre, "items": [], "aviso": ""}
    mcr = _RE_CREAR_LISTA.match(bruto)
    if mcr and ":" in bruto:
        nombre = _norm(mcr.group("nombre")).strip(" .,'\"")
        nombre = re.sub(
            r"^(?:anotá|anota|anotame|nueva)\s+", "", nombre, flags=re.I
        ).strip()
        nombre = re.sub(r"^(la\s+)?lista\s+(de\s+)?", "", nombre, flags=re.I).strip()
        items = _partir_items(mcr.group("items") or "")
        if not nombre:
            return {
                "ok": False, "accion": "crear", "nombre": "", "items": items,
                "aviso": "¿Cómo se llama la lista?",
            }
        return {
            "ok": True, "accion": "crear", "nombre": nombre, "items": items,
            "aviso": "",
        }
    mlee = _RE_LEER_LISTA.match(bruto)
    nombre = _norm((mlee.group("nombre") if mlee else bruto)).strip(" .,'\"")
    nombre = re.sub(r"^(la\s+)?lista\s+(de\s+)?", "", nombre, flags=re.I).strip()
    if not nombre:
        return {
            "ok": False, "accion": "leer", "nombre": "", "items": [],
            "aviso": "¿Qué lista?",
        }
    return {
        "ok": True, "accion": "leer", "nombre": nombre, "items": [],
        "aviso": "",
    }


def clave_busqueda(texto):
    """'la de la leche' → 'leche'. Para coincidencia parcial."""
    s = _fold(_norm(texto))
    s = re.sub(r"^(esa|este|esta|eso)\s+", "", s)
    s = re.sub(
        r"^(l[oa]s?)\s+de(?:l)?\s+(?:l[oa]s?\s+)?",
        "",
        s,
    )
    s = re.sub(r"^(l[oa]s?\s+)?tareas?\s+(de\s+)?", "", s)
    s = re.sub(r"\b(el|la|los|las|de|del|un|una|unos|unas)\b", " ", s)
    s = _RE_ESP.sub(" ", s).strip()
    return s


def coincide_texto(query, texto):
    q = clave_busqueda(query)
    t = clave_busqueda(texto)
    if not q or not t:
        return False
    if q in t:
        return True
    toks = q.split()
    return len(toks) > 1 and all(tok in t for tok in toks)


def enumerar_voz(textos, tope=8):
    """'primero A, después B y al final C'."""
    limpios = []
    for t in textos or []:
        s = _norm(str(t or "")).rstrip(" .")
        if s:
            limpios.append(s)
    n = len(limpios)
    if n == 0:
        return ""
    recorte = limpios[: max(1, int(tope))]
    k = len(recorte)
    if k == 1:
        return recorte[0]
    if k == 2:
        return f"primero {recorte[0]}, y después {recorte[1]}"
    partes = [f"primero {recorte[0]}"]
    for t in recorte[1:-1]:
        partes.append(f"después {t}")
    partes.append(f"y al final {recorte[-1]}")
    return ", ".join(partes[:-1]) + " " + partes[-1]


def frase_tareas_hoy(textos, filtro="hoy"):
    n = len([t for t in (textos or []) if _norm(str(t or ""))])
    if n == 0:
        if filtro in ("hechas", "hecho"):
            return "No tenés tareas hechas."
        if filtro in ("pendientes", "pendiente"):
            return "No tenés tareas pendientes."
        if filtro in ("proximas", "próximas", "prox"):
            return "No tenés tareas próximas."
        return "No tenés tareas para hoy."
    cuerpo = enumerar_voz(textos)
    if filtro in ("hechas", "hecho"):
        etiqueta = "hecha" if n == 1 else "hechas"
        return f"Tenés {n} tarea{'s' if n != 1 else ''} {etiqueta}: {cuerpo}."
    if filtro in ("pendientes", "pendiente"):
        return f"Tenés {n} tarea{'s' if n != 1 else ''} pendiente{'s' if n != 1 else ''}: {cuerpo}."
    if filtro in ("proximas", "próximas", "prox"):
        return f"Tenés {n} tarea{'s' if n != 1 else ''} próxima{'s' if n != 1 else ''}: {cuerpo}."
    if n == 1:
        return f"Tenés 1 tarea hoy: {cuerpo}."
    return f"Tenés {n} tareas hoy: {cuerpo}."


def frase_lista(nombre, items):
    nom = _norm(nombre) or "la lista"
    textos = [_norm(x) for x in (items or []) if _norm(x)]
    n = len(textos)
    if n == 0:
        return f"La lista {nom} está vacía."
    if n == 1:
        return f"En {nom} tenés 1 cosa: {textos[0]}."
    if n == 2:
        return f"En {nom} tenés 2 cosas: {textos[0]} y {textos[1]}."
    cuerpo = ", ".join(textos[:-1]) + f" y {textos[-1]}"
    return f"En {nom} tenés {n} cosas: {cuerpo}."


def frase_listas(nombres):
    noms = [_norm(x) for x in (nombres or []) if _norm(x)]
    n = len(noms)
    if n == 0:
        return "No tenés listas."
    if n == 1:
        return f"Tenés 1 lista: {noms[0]}."
    if n == 2:
        return f"Tenés 2 listas: {noms[0]} y {noms[1]}."
    cuerpo = ", ".join(noms[:-1]) + f" y {noms[-1]}"
    return f"Tenés {n} listas: {cuerpo}."
