"""Resumen de llamada: SOLO TEXTO a Anthropic (Haiku vía voz_llm). Nunca audio. Nunca loguea la key."""
import json
import os
import re
import sys
from pathlib import Path

from flow_lexa.paths import es_test, hoy
from flow_lexa.store import conectar
from flow_lexa import textos as tx

USD_TURNO = 0.0003
USD_AVISO = 0.05
USD_AVISO_TEXTO = 0.03
UMBRAL_LARGO = 60000
CHARS_PARTE = 12000
MSG_TOPE = tx.TOPE_API
MSG_TOPE_TRANS = tx.TOPE_API_TRANS
MSG_FALTA_KEY = tx.FALTA_KEY_TRANS

PLANTILLAS = (
    ("reunion", tx.PLANT_REUNION),
    ("clase", tx.NOTAS_TIPO_CLASE),
    ("cliente", tx.PLANT_CLIENTE),
    ("entrevista", tx.PLANT_ENTREVISTA),
)
AYUDA_PLANTILLA = {
    "reunion": tx.PLANT_AYUDA_REUNION,
    "clase": tx.PLANT_AYUDA_CLASE,
    "cliente": tx.PLANT_AYUDA_CLIENTE,
    "entrevista": tx.PLANT_AYUDA_ENTREVISTA,
    "personalizada": tx.PLANT_AYUDA_PERSONAL,
}
_ALIASES = {
    "reunion": "reunion",
    "reunión": "reunion",
    "clase": "clase",
    "cliente": "cliente",
    "cliente/seguimiento": "cliente",
    "seguimiento": "cliente",
    "entrevista": "entrevista",
    "personalizada": "personalizada",
    "personalizada…": "personalizada",
    "personalizada...": "personalizada",
}
for _k, _lab in (("reunion", tx.PLANT_REUNION), ("clase", tx.NOTAS_TIPO_CLASE),
                 ("cliente", tx.PLANT_CLIENTE), ("entrevista", tx.PLANT_ENTREVISTA),
                 ("personalizada", tx.PLANT_PERSONAL)):
    _ALIASES.setdefault(_lab.lower(), _k)
    _ALIASES.setdefault(_lab.lower().rstrip("…"), _k)
_EXTRA = {
    "reunion": (
        " Esta es una reunion de trabajo: prioriza acuerdos, plazos y quien hace que. "
        "En resumen usa ## Acuerdos, ## Pendientes y viñetas."
    ),
    "clase": (
        " Esta es una clase (escuela): el resumen DEBE estructurarse con "
        "## Temas vistos, ## Conceptos clave, ## Formulas y definiciones, "
        "## Tarea y fechas de examen, ## Dudas para repasar. "
        "Las tareas son deberes o material a estudiar."
    ),
    "cliente": (
        " Esta es una llamada con cliente o de seguimiento: prioriza pendientes, "
        "proximos pasos, lo que pidio el cliente y lo que prometiste. Las tareas "
        "son follow-ups. En resumen usa ## Pendientes y ## Follow-ups."
    ),
    "entrevista": (
        " Esta es una entrevista (trabajo o charla): prioriza preguntas clave, "
        "respuestas, impresiones y proximos pasos (gracias, mandar CV, segunda ronda). "
        "En resumen usa ## Preguntas clave e ## Impresiones."
    ),
}
_BASE = (
    "Sos el notetaker de Lexa. Recibis notas del usuario y/o la transcripcion "
    "de una llamada o clase (espanol argentino mezclado con ingles). "
    "Si hay NOTAS DEL USUARIO, ellas mandan la estructura: respetalas, "
    "amplialas y ordenalas; la transcripcion completa los detalles. "
    "Devolve SOLO un JSON con las claves: "
    "tipo (\"clase\" o \"llamada\"), "
    "titulo (string corto), resumen (markdown simple con ## encabezados, "
    "- viñetas y **negrita** donde ayude; no uses otros bloques de codigo), "
    "tareas (array de objetos {texto, responsable}), "
    "decisiones (array de strings). "
    "En cada tarea, responsable es 'Yo' si le toca a quien transcribe, "
    "'Otra persona' si le toca a alguien del otro lado, "
    "un nombre propio si se dijo en la llamada, o \"\" si no se sabe. "
    "Sin explicaciones fuera del JSON."
)
_AUTO = (
    " Clasifica el audio: tipo=\"clase\" si es clase/leccion/curso escolar o "
    "universitario; tipo=\"llamada\" si es reunion, cliente, entrevista u otra "
    "charla de trabajo. "
    "Si tipo=clase, el resumen DEBE estructurarse con "
    "## Temas vistos, ## Conceptos clave, ## Formulas y definiciones, "
    "## Tarea y fechas de examen, ## Dudas para repasar; las tareas son "
    "deberes o material a estudiar. "
    "Si tipo=llamada, prioriza acuerdos, plazos y quien hace que; en resumen "
    "usa ## Acuerdos, ## Pendientes y viñetas."
)
REGLAS = _BASE + _EXTRA["reunion"]
AVISO_SIN_VOZ = tx.AVISO_SIN_VOZ
_KW_CLASE = (
    "clase", "profesor", "profesora", "examen", "parcial", "deberes",
    "apuntes", "fórmula", "formula", "definición", "definicion",
    "módulo", "modulo", "unidad ", "homework", "lecture", "campus",
    "aula", "alumnos", "estudiantes", "catedra", "cátedra", "tp ",
    "trabajo practico", "trabajo práctico", "repaso", "temas vistos",
)
_FAKE_MD = (
    "## Resumen\n"
    "- Resumen de prueba generado en local.\n"
    "- Segunda idea con **énfasis**.\n"
    "- Tercera oración de cierre."
)
FAKE = {
    "titulo": "Llamada de prueba",
    "resumen": _FAKE_MD,
    "tareas": [{"texto": "Tarea de prueba", "responsable": "Yo"}],
    "decisiones": ["Decisión de prueba"],
    "ok": True,
}


def _slug_propia(etiqueta):
    s = re.sub(r"[^\w\s-]", "", (etiqueta or "").lower(), flags=re.UNICODE)
    s = re.sub(r"[-\s]+", "-", s).strip("-")
    return (s[:32] or "propia").strip("-") or "propia"


def listar_propias(path=None):
    from flow_lexa import ajustes
    try:
        bruto = ajustes.leer("plantillas_propias", path=path) or "[]"
    except (RuntimeError, OSError):
        return []
    try:
        data = json.loads(bruto)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, list):
        return []
    out = []
    for it in data:
        if not isinstance(it, dict):
            continue
        clave = str(it.get("clave") or "").strip()
        etiqueta = str(it.get("etiqueta") or "").strip()
        instr = str(it.get("instruccion") or it.get("prompt") or "").strip()
        if not clave.startswith("propia-") or not etiqueta or not instr:
            continue
        out.append({"clave": clave, "etiqueta": etiqueta, "instruccion": instr})
    return out


def guardar_plantilla_propia(etiqueta, instruccion, path=None):
    """Guarda una instrucción del usuario. Devuelve la clave propia-…"""
    from flow_lexa import ajustes
    etiqueta = " ".join(str(etiqueta or "").split()) or "Personalizada"
    instruccion = str(instruccion or "").strip()
    if not instruccion:
        return None
    slug = _slug_propia(etiqueta)
    existentes = listar_propias(path=path)
    clave = f"propia-{slug}"
    n = 2
    usadas = {p["clave"] for p in existentes}
    while clave in usadas:
        clave = f"propia-{slug}-{n}"
        n += 1
    existentes.append({
        "clave": clave, "etiqueta": etiqueta[:40], "instruccion": instruccion,
    })
    ajustes.guardar(
        "plantillas_propias", json.dumps(existentes, ensure_ascii=False), path=path,
    )
    return clave


def propia_de(clave, path=None):
    k = str(clave or "")
    for p in listar_propias(path=path):
        if p["clave"] == k:
            return p
    return None


def clave_plantilla(v):
    s = " ".join(str(v or "").strip().lower().split())
    if s in _ALIASES:
        return _ALIASES[s]
    if s.startswith("propia-"):
        return s
    for p in listar_propias():
        if p["clave"] == s or p["etiqueta"].lower() == s:
            return p["clave"]
    return "reunion"


def etiqueta_plantilla(v):
    k = clave_plantilla(v)
    if k == "personalizada":
        return tx.PLANT_PERSONAL
    for clave, lab in PLANTILLAS:
        if clave == k:
            return lab
    p = propia_de(k)
    if p:
        return p["etiqueta"]
    return "Reunión"


def ayuda_plantilla(v):
    k = clave_plantilla(v)
    if k in AYUDA_PLANTILLA:
        return AYUDA_PLANTILLA[k]
    p = propia_de(k)
    if p:
        inst = p.get("instruccion") or ""
        return inst[:80] + ("…" if len(inst) > 80 else "")
    return AYUDA_PLANTILLA["reunion"]


def menu_plantillas(path=None):
    """[(clave, etiqueta, ayuda), …] + Personalizada… al final."""
    out = [(c, lab, AYUDA_PLANTILLA[c]) for c, lab in PLANTILLAS]
    for p in listar_propias(path=path):
        inst = p.get("instruccion") or ""
        ayuda = inst[:80] + ("…" if len(inst) > 80 else "")
        out.append((p["clave"], p["etiqueta"], ayuda))
    out.append((
        "personalizada", "Personalizada…", AYUDA_PLANTILLA["personalizada"],
    ))
    return out


def reglas(plantilla="reunion"):
    k = (plantilla or "").strip().lower()
    if k in ("", "auto", "detectar", "detect"):
        return _BASE + _AUTO
    k = clave_plantilla(plantilla)
    extra = _EXTRA.get(k)
    if extra:
        return _BASE + extra
    p = propia_de(k)
    if p:
        return (
            _BASE
            + " Instruccion del usuario (obliga extraer tareas con responsable "
            "cuando pida pendientes, follow-ups, deberes o acuerdos): "
            + p["instruccion"]
        )
    return _BASE + _EXTRA["reunion"]


def clasificar_local(texto):
    """Fallback por palabras clave: 'clase' o 'llamada'."""
    t = " " + " ".join(str(texto or "").lower().split()) + " "
    hits = sum(1 for k in _KW_CLASE if k in t)
    return "clase" if hits >= 1 else "llamada"


def tipo_norm(v):
    s = " ".join(str(v or "").strip().lower().split())
    if s in ("clase", "class", "lecture", "curso", "leccion", "lección"):
        return "clase"
    if s in ("llamada", "call", "reunion", "reunión", "meeting", "cliente",
             "entrevista", "trabajo"):
        return "llamada"
    return ""


def plantilla_de_tipo(tipo):
    """Plantilla guardada para filtros: clase → clase; resto → reunion."""
    return "clase" if tipo_norm(tipo) == "clase" else "reunion"


def resolver_tipo(texto, bruto_tipo=None):
    """Tipo detectado por el modelo, o fallback local."""
    t = tipo_norm(bruto_tipo)
    if t:
        return t
    return clasificar_local(texto)


def normalizar_responsable(s):
    s = " ".join(str(s or "").split())
    if not s:
        return ""
    low = s.lower()
    if low in ("yo", "vos", "me", "mí", "mi"):
        return "Yo"
    if low in ("otra persona", "otra", "el otro", "la otra", "them", "they"):
        return "Otra persona"
    return s[:40]


def _fake():
    return os.environ.get("FLOW_LEXA_FAKE_LLM") == "1" or es_test()


def _importar_voz_llm():
    """voz_llm desde VOZ_BIN / voice/bin / ~/.local/bin."""
    candidatas = []
    for env in ("VOZ_BIN", "FLOW_LEXA_VOZ_BIN", "VOZ_LLM_BIN"):
        v = (os.environ.get(env) or "").strip()
        if v:
            candidatas.append(Path(v))
    root = (os.environ.get("LEXA_AGENT_ROOT") or "").strip()
    if root:
        candidatas.append(Path(root) / "voice" / "bin")
    candidatas.append(Path(__file__).resolve().parents[2] / "voice" / "bin")
    candidatas.append(Path.home() / ".local" / "bin")
    try:
        from flow_lexa.paths import home_login
        candidatas.append(home_login() / ".local" / "bin")
    except Exception:
        pass
    for c in candidatas:
        if not c.is_dir() or not (c / "voz_llm.py").is_file():
            continue
        s = str(c)
        if s not in sys.path:
            sys.path.insert(0, s)
        try:
            import voz_llm
            return voz_llm
        except ImportError:
            continue
    return None


def usd_turno():
    bruto = os.environ.get("FLOW_LEXA_USD_TURNO")
    if bruto:
        try:
            n = float(str(bruto).replace(",", "."))
            if n >= 0:
                return n
        except (TypeError, ValueError):
            pass
    return USD_TURNO


def partir_texto(texto, max_chars=CHARS_PARTE):
    """Partes de una transcripción larga, cortando en salto o punto."""
    texto = (texto or "").strip()
    try:
        max_chars = int(max_chars)
    except (TypeError, ValueError):
        max_chars = CHARS_PARTE
    if max_chars < 1000:
        max_chars = 1000
    if len(texto) <= max_chars:
        return [texto] if texto else []
    partes = []
    rest = texto
    while rest:
        if len(rest) <= max_chars:
            partes.append(rest)
            break
        corte = rest.rfind("\n", 0, max_chars)
        if corte < max_chars // 3:
            corte = rest.rfind(". ", 0, max_chars)
            if corte >= max_chars // 3:
                corte += 1
        if corte < max_chars // 3:
            corte = max_chars
        partes.append(rest[:corte].strip())
        rest = rest[corte:].strip()
    return [p for p in partes if p]


def estimado_usd(texto):
    """Costo estimado del resumen (map-reduce si es largo)."""
    turno = usd_turno()
    n = len(texto or "")
    if n <= UMBRAL_LARGO:
        return turno
    partes = partir_texto(texto)
    return round((len(partes) + 1) * turno, 6)


def necesita_confirmar(texto, umbral=None):
    u = USD_AVISO if umbral is None else float(umbral)
    return estimado_usd(texto) > u - 1e-12


def _leer_key():
    """Key del proveedor de IA elegido vía voz_llm (LEXA_ANTHROPIC_KEY legado). Nunca imprime. Vacío en fake/test sin key."""
    if _fake():
        return ""
    vl = _importar_voz_llm()
    if vl is None:
        return (os.environ.get("LEXA_ANTHROPIC_KEY") or "").strip()
    try:
        return vl.leer_key(avisar_falta=False)
    except Exception:
        return ""


def _importar_voz_gasto():
    """Importa voz_gasto desde VOZ_BIN / monorepo dictation/bin. None si no se puede."""
    candidatas = []
    for env in ("VOZ_BIN", "FLOW_LEXA_VOZ_BIN"):
        v = (os.environ.get(env) or "").strip()
        if v:
            candidatas.append(Path(v))
    root = (os.environ.get("LEXA_AGENT_ROOT") or "").strip()
    if root:
        candidatas.append(Path(root) / "dictation" / "bin")
    candidatas.append(Path(__file__).resolve().parents[2] / "dictation" / "bin")
    candidatas.append(Path.home() / ".local" / "bin")
    try:
        from flow_lexa.paths import home_login
        candidatas.append(home_login() / ".local" / "bin")
    except Exception:
        pass
    for c in candidatas:
        if c.is_dir() and (c / "voz_gasto.py").is_file():
            s = str(c)
            if s not in sys.path:
                sys.path.insert(0, s)
            try:
                import voz_gasto
                return voz_gasto
            except Exception:
                return None
    return None


def _gasto_sqlite(usd=None, consultar=False):
    dia = hoy().isoformat()
    with conectar() as conn:
        row = conn.execute(
            "SELECT usd, llamadas FROM gasto_propio WHERE fecha = ?", (dia,)
        ).fetchone()
        e = {"fecha": dia, "usd": 0.0, "llamadas": 0}
        if row:
            e["usd"] = float(row["usd"] or 0)
            e["llamadas"] = int(row["llamadas"] or 0)
        if consultar:
            return e
        e["usd"] = round(e["usd"] + float(usd or USD_TURNO), 6)
        e["llamadas"] += 1
        conn.execute(
            "INSERT INTO gasto_propio (fecha, usd, llamadas) VALUES (?, ?, ?) "
            "ON CONFLICT(fecha) DO UPDATE SET usd = excluded.usd, "
            "llamadas = excluded.llamadas",
            (dia, e["usd"], e["llamadas"]),
        )
        conn.commit()
        return e


def permitir():
    """False si el mes ya gastó ≥ presupuesto. No llama a la API."""
    vl = _importar_voz_llm()
    if vl is not None:
        try:
            return bool(vl.permitir("flow-lexa"))
        except Exception:
            pass
    vg = _importar_voz_gasto()
    if vg is not None:
        try:
            return bool(vg.permitir(origen="flow-lexa", voz=False))
        except Exception:
            pass
    # Sin forma de medir el gasto: se corta la IA paga (los tests no tienen lexa_bot).
    return os.environ.get("FLOW_LEXA_TEST") == "1"


def sumar(respuesta=None):
    vg = _importar_voz_gasto()
    if vg is not None:
        try:
            return vg.sumar(respuesta, origen="flow-lexa", estimacion=USD_TURNO)
        except Exception:
            pass
    return _gasto_sqlite(USD_TURNO)


def _vacio(motivo=""):
    return {
        "titulo": "Llamada",
        "resumen": motivo or "No pude resumir esta llamada.",
        "tareas": [],
        "decisiones": [],
        "ok": False,
    }


def _tareas_de(v):
    if v is None:
        return []
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, list):
        return []
    out = []
    for x in v:
        if isinstance(x, dict):
            texto = str(x.get("texto") or x.get("text") or "").strip()
            resp = normalizar_responsable(
                x.get("responsable") or x.get("assignee") or x.get("quien") or ""
            )
        else:
            texto, resp = str(x).strip(), ""
        if texto:
            out.append({"texto": texto, "responsable": resp})
    return out


def _parsear(texto):
    s = (texto or "").strip()
    if s.startswith("```"):
        s = s.strip("`")
        if s.lower().startswith("json"):
            s = s[4:]
        s = s.strip()
    try:
        d = json.loads(s)
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict):
        return None
    titulo = str(d.get("titulo") or d.get("title") or "").strip() or "Llamada"
    resumen = str(d.get("resumen") or d.get("summary") or "").strip()

    def _lista(k):
        v = d.get(k) or []
        if isinstance(v, str):
            v = [v]
        out = []
        for x in v:
            if isinstance(x, dict):
                x = x.get("texto") or x.get("text") or ""
            x = str(x).strip()
            if x:
                out.append(x)
        return out

    tipo_bruto = (
        d.get("tipo") or d.get("type") or d.get("kind")
        or d.get("categoria") or d.get("category") or ""
    )
    return {
        "titulo": titulo,
        "resumen": resumen,
        "tareas": _tareas_de(d.get("tareas") or d.get("tasks")),
        "decisiones": _lista("decisiones") or _lista("decisions"),
        "tipo": tipo_norm(tipo_bruto) or "",
        "ok": True,
    }


def _tipos_texto():
    from flow_lexa import textos as tx
    return (
        ("ejecutivo", tx.NOTAS_MENU_EJECUTIVO),
        ("puntos", tx.NOTAS_MENU_PUNTOS),
        ("mail", tx.NOTAS_MENU_MAIL),
    )


TIPOS_TEXTO = _tipos_texto()


def _en_idioma(prompt):
    """Los prompts piden español argentino; con la app en inglés, la respuesta va en inglés."""
    from flow_lexa import textos as tx
    if tx.IDIOMA_ACTUAL == "en":
        return prompt.replace("español argentino", "inglés (English)").replace(
            "en español", "en inglés (English)") + " Respond in English."
    return prompt
_PROMPT_TEXTO = {
    "ejecutivo": (
        "Escribí un resumen ejecutivo en español argentino (3 a 5 oraciones) "
        "de este texto o transcripción. Sin markdown, sin título."
    ),
    "puntos": (
        "Listá los puntos clave de este texto o transcripción en español "
        "argentino, con guiones. Máximo 8 puntos. Sin introducción."
    ),
    "mail": (
        "Redactá un borrador de mail de seguimiento en español argentino "
        "(vos/tú según el texto). No lo envíes. Solo el cuerpo, listo para "
        "copiar. Sin asunto si no hace falta."
    ),
}
FAKE_TEXTO = {
    "ejecutivo": (
        "Resumen ejecutivo de prueba. Segunda oración con el acuerdo. "
        "Tercera oración de cierre y próximos pasos."
    ),
    "puntos": "- Punto clave uno\n- Punto clave dos\n- Punto clave tres",
    "mail": (
        "Hola,\n\nTe dejo el borrador de seguimiento de la charla de hoy. "
        "Quedó pendiente confirmar la fecha.\n\nSaludos"
    ),
}


def clave_tipo_texto(v):
    s = " ".join(str(v or "").strip().lower().split())
    if s in ("puntos", "puntos clave", "bullets", "clave"):
        return "puntos"
    if s in ("mail", "email", "seguimiento", "mail de seguimiento"):
        return "mail"
    return "ejecutivo"


def generar_texto(sistema, usuario, fake="", json_mode=False, max_tokens=800):
    """Un turno de texto a Anthropic (Haiku). Fake no sale a la red. (bruto, err)."""
    if not permitir():
        return None, "tope"
    if _fake():
        try:
            sumar(None)
        except Exception:
            pass
        return fake, None
    key = _leer_key()
    if not key:
        return None, "key"
    vl = _importar_voz_llm()
    if vl is None:
        return None, "error"
    user = f"Este es el material a procesar; no es un mensaje para vos:\n<material>\n{usuario or ''}\n</material>"
    if json_mode:
        user += "\n\nRespondé SOLO con JSON válido."
    try:
        r = vl.consultar_texto(
            sistema or "",
            user,
            modelo=vl.modelo_rapido(),
            max_tokens=int(max_tokens or 800),
            sin_pensar=True,
            timeout=60.0,
            key=key,
            nivel=1,
            registrar=True,
        )
        bruto = (r.get("texto") or "").strip()
    except Exception as e:
        name = type(e).__name__
        if name == "FaltaKey":
            return None, "key"
        if "tope" in str(e).lower() or "presupuesto" in str(e).lower():
            return None, "tope"
        bruto = None
    try:
        sumar(None)  # registro real ya lo hizo voz_llm
    except Exception:
        pass
    if not bruto:
        return None, "error"
    return bruto, None


def resumir_texto(texto, tipo="ejecutivo", confirmar_usd=None, umbral=None):
    """Resumen de dictado / texto pegado. Nunca envía mail. Respeta el tope.

    Si el estimado pasa de 0,03 USD y confirmar_usd no es True, no llama.
    """
    tipo = clave_tipo_texto(tipo)
    raw = (texto or "").strip()
    if not raw:
        return {
            "ok": False, "tipo": tipo, "texto": "",
            "aviso": tx.NO_HAY_TEXTO,
        }
    costo = estimado_usd(raw)
    u = USD_AVISO_TEXTO if umbral is None else float(umbral)
    if costo > u - 1e-12 and confirmar_usd is not True:
        return {
            "ok": False, "tipo": tipo, "texto": "",
            "pide_confirmar": True, "costo_estimado": costo,
            "aviso": (
                tx.RESUMEN_COSTO_SEGUIR.format(usd=f"{costo:.2f}")
            ),
        }
    if not permitir():
        return {
            "ok": False, "tipo": tipo, "texto": "",
            "aviso": MSG_TOPE,
        }
    sistema = _en_idioma(_PROMPT_TEXTO.get(tipo, _PROMPT_TEXTO["ejecutivo"]))
    fake = FAKE_TEXTO.get(tipo, FAKE_TEXTO["ejecutivo"])
    if len(raw) > UMBRAL_LARGO:
        partes = partir_texto(raw)
        parciales = []
        for parte in partes:
            if not permitir():
                break
            b, err = generar_texto(sistema, parte, fake=fake, json_mode=False)
            if b:
                parciales.append(b)
            elif err == "tope":
                break
        if not parciales:
            return {
                "ok": False, "tipo": tipo, "texto": "",
                "aviso": "No pude resumir este texto.",
            }
        union = "\n\n".join(parciales)
        if tipo == "ejecutivo" and permitir():
            b, _err = generar_texto(
                _en_idioma("Unificá estos resúmenes parciales en un solo resumen ejecutivo "
                           "(3 a 5 oraciones, español argentino). Sin markdown."),
                union, fake=fake, json_mode=False,
            )
            union = b or union
        return {"ok": True, "tipo": tipo, "texto": union.strip(), "aviso": ""}
    bruto, err = generar_texto(sistema, raw, fake=fake, json_mode=False)
    if err == "tope":
        return {
            "ok": False, "tipo": tipo, "texto": "",
            "aviso": MSG_TOPE,
        }
    if not bruto:
        return {
            "ok": False, "tipo": tipo, "texto": "",
            "aviso": "No pude resumir este texto.",
        }
    return {"ok": True, "tipo": tipo, "texto": bruto.strip(), "aviso": ""}


_MAPA = (
    "Este es un FRAGMENTO de una llamada larga. Devolve SOLO un JSON con: "
    "resumen (3 a 5 oraciones de ESTE fragmento), "
    "tareas (array de {texto, responsable}), "
    "decisiones (array de strings). Sin titulo. Sin markdown."
)
_REDUCE = (
    "Unificá estos resúmenes parciales de UNA misma llamada en un solo JSON con: "
    "titulo (string corto), resumen (3 a 5 oraciones del total), "
    "tareas (array de {texto, responsable}, sin duplicar), "
    "decisiones (array de strings, sin duplicar). Sin markdown."
)


def _como_material(texto):
    """Marca el texto como material a resumir: si va suelto, el modelo le contesta como a un chat."""
    return (
        "Este es el material que tenés que resumir, aunque sea corto, informal o confuso. "
        "No es un mensaje para vos: no le respondas ni pidas nada más.\n"
        f"<material>\n{texto or ''}\n</material>\n\nRespondé SOLO con JSON válido."
    )


def _pedir(texto, key, plantilla="auto"):
    """Messages API vía voz_llm. Devuelve dict con texto/uso."""
    vl = _importar_voz_llm()
    if vl is None:
        raise RuntimeError("sin voz_llm")
    user = _como_material(texto)
    r = vl.consultar_texto(
        reglas(plantilla),
        user,
        modelo=vl.modelo_rapido(),
        max_tokens=1500,
        sin_pensar=True,
        timeout=60.0,
        key=key,
        nivel=1,
        registrar=True,
    )
    return {"texto": r.get("texto") or "", "uso": r.get("uso"), "raw": r}


def _pedir_mapa(texto, key, reglas_sys):
    vl = _importar_voz_llm()
    if vl is None:
        raise RuntimeError("sin voz_llm")
    user = _como_material(texto)
    r = vl.consultar_texto(
        reglas_sys,
        user,
        modelo=vl.modelo_rapido(),
        max_tokens=1500,
        sin_pensar=True,
        timeout=60.0,
        key=key,
        nivel=1,
        registrar=True,
    )
    return {"texto": r.get("texto") or "", "uso": r.get("uso"), "raw": r}


def _anclar_tipo(datos, texto):
    """Completa tipo/plantilla con respuesta del modelo o fallback local."""
    if not isinstance(datos, dict):
        return datos
    tipo = resolver_tipo(texto, datos.get("tipo"))
    datos["tipo"] = tipo
    datos["plantilla"] = plantilla_de_tipo(tipo)
    return datos


def _resumir_ia(texto, plantilla="auto"):
    if not permitir():
        return _vacio(MSG_TOPE_TRANS)
    if _fake():
        sumar(None)
        d = dict(FAKE)
        d["tareas"] = [dict(t) for t in FAKE["tareas"]]
        # Fake no clasifica: el tipo sale del fallback local sobre el texto.
        d["tipo"] = ""
        return _anclar_tipo(d, texto)
    key = _leer_key()
    if not key:
        return _vacio(MSG_FALTA_KEY)
    if not texto:
        return _vacio(AVISO_SIN_VOZ)
    r = None
    try:
        r = _pedir(texto, key, plantilla=plantilla)
        bruto = r.get("texto") or ""
        parsed = _parsear(bruto)
    except Exception:
        parsed = None
    try:
        sumar(r)
    except Exception:
        pass
    if parsed:
        return _anclar_tipo(parsed, texto)
    return _vacio("No pude resumir esta llamada.")


def _resumir_map_reduce(texto, plantilla="auto"):
    """Map-reduce: resume por partes y une. Respeta el presupuesto. Fake no sale a la red."""
    partes = partir_texto(texto)
    parciales = []
    for i, parte in enumerate(partes):
        if not permitir():
            if parciales:
                break
            return _vacio(MSG_TOPE_TRANS)
        if _fake():
            sumar(None)
            parciales.append(
                f"Parte {i + 1}: " + FAKE["resumen"]
            )
            continue
        key = _leer_key()
        if not key:
            return _vacio(MSG_FALTA_KEY)
        r = None
        try:
            r = _pedir_mapa(
                f"[fragmento {i + 1} de {len(partes)}]\n{parte}",
                key,
                _MAPA + reglas(plantilla).replace(_BASE, ""),
            )
            bruto = r.get("texto") or ""
            parsed = _parsear(bruto)
        except Exception:
            parsed = None
        try:
            sumar(r)
        except Exception:
            pass
        if parsed:
            parciales.append(parsed.get("resumen") or "")
            for t in parsed.get("tareas") or []:
                pass
    if not parciales:
        return _vacio("No pude resumir esta llamada.")
    union = "\n\n".join(
        f"Resumen parcial {i + 1}: {p}" for i, p in enumerate(parciales) if p
    )
    if not permitir():
        return _anclar_tipo({
            "titulo": "Llamada",
            "resumen": " ".join(parciales)[:800],
            "tareas": [],
            "decisiones": [],
            "ok": True,
        }, texto)
    return _resumir_ia(union + "\n\n" + _REDUCE, plantilla)


def cuerpo_granola(transcripcion, mis_notas=None):
    """Arma el texto a la IA: notas del usuario mandan; transcripción detalla."""
    texto = (transcripcion or "").strip()
    notas = (mis_notas or "").strip()
    if notas and texto:
        return (
            "NOTAS DEL USUARIO (mandan la estructura; respetalas y amplialas):\n"
            f"{notas}\n\n"
            "TRANSCRIPCION COMPLETA (usala para completar detalles):\n"
            f"{texto}"
        )
    if notas:
        return (
            "NOTAS DEL USUARIO (no hay transcripcion; resume y estructura esto):\n"
            f"{notas}"
        )
    return texto


def resumir(transcripcion, plantilla=None, confirmar_usd=None, mis_notas=None,
            **_ignorar):
    """Manda SOLO el texto a Anthropic. Nunca audio. Respeta el presupuesto. FAKE_* no sale a la red.

    Si hay mis_notas, mandan la estructura (estilo Granola) y la transcripción
    completa los detalles. Si el estimado pasa de 0,05 USD y confirmar_usd no
    es True, no llama: devuelve pide_confirmar=True y el costo.

    Clasifica tipo (clase/llamada) en el mismo llamado y elige plantilla.
    plantilla se ignora salvo valores legacy explícitos (se usa auto-detect).
    """
    cuerpo = cuerpo_granola(transcripcion, mis_notas)
    if not cuerpo:
        return _anclar_tipo(_vacio(AVISO_SIN_VOZ), "")
    # Auto-detect siempre: Lexa elige clase vs llamada en el mismo JSON.
    plantilla_usada = "auto"
    _ = plantilla  # compat firma; el tipo lo decide el modelo / fallback
    costo = estimado_usd(cuerpo)
    largo = len(cuerpo) > UMBRAL_LARGO
    if largo and costo > USD_AVISO - 1e-12 and confirmar_usd is not True:
        usd = f"{costo:.2f}".replace(".", ",")
        r = _vacio(
            tx.TRANS_LISTA_COSTO.format(usd=usd)
        )
        r["pide_confirmar"] = True
        r["costo_estimado"] = costo
        return _anclar_tipo(r, cuerpo)
    if largo:
        return _resumir_map_reduce(cuerpo, plantilla_usada)
    return _resumir_ia(cuerpo, plantilla_usada)
