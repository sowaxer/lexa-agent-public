# Snippets, historial, indicador y edición por voz del último pegado. Solo stdlib.
# Rutas se pueden cambiar con VOZ_CONFIG, VOZ_SNIPPETS, VOZ_HISTORIAL, VOZ_EDICION,
# VOZ_ULTIMO_PEGADO, VOZ_EXPORT_DIR, XDG_STATE_HOME, XDG_RUNTIME_DIR, HOME.
# Snippets/estilos de flow-lexa: ~/.local/share/flow-lexa/export/{snippets,estilos}.json
# (VOZ_EXPORT_DIR en pruebas). JSON ausente o roto: se ignora en silencio.
import json
import os
import pathlib
import re
import shlex
import shutil
import stat
import sys
import subprocess
import time
import unicodedata
from datetime import datetime

import voz_aviso
import voz_lock

MAX_HISTORIAL = 500
MAX_LISTA = 50
MAX_BACKSPACE_TERMINAL = 500
EDICION_SEGUNDOS = 120
NO_PEGAR = 77
TERMINALES = ("kitty", "alacritty", "foot", "konsole", "ghostty", "wezterm", "terminal", "term")
TIPOS_EDICION = (
    "borrar_todo", "borrar_oracion", "borrar_palabra",
    "nueva_linea", "nuevo_parrafo", "reemplazar", "formal", "corto",
)
# Frases por defecto si no hay edicion.txt. {x} y {y} capturan el reemplazo.
EDICION_DEFAULT = """
borrar_todo=borrá eso|borrar eso|borra eso|scratch that|delete that
borrar_oracion=borrá la última oración|borrar la última oración|borra la última oración|delete last sentence|delete the last sentence
borrar_palabra=borrá la última palabra|borrar la última palabra|borra la última palabra|delete last word|delete the last word
nueva_linea=nueva línea|nueva linea|new line|newline
nuevo_parrafo=nuevo párrafo|nuevo parrafo|new paragraph
reemplazar=cambiá {x} por {y}|cambia {x} por {y}|reemplazá {x} por {y}|reemplaza {x} por {y}|replace {x} with {y}|replace {x} by {y}
formal=hacelo más formal|hacelo mas formal|make it more formal|make it formal
corto=hacelo más corto|hacelo mas corto|make it shorter|make it more concise|hacelo más breve
"""
_VOCAL_FLEX = {
    "a": "[aáàä]", "e": "[eéèë]", "i": "[iíìï]",
    "o": "[oóòö]", "u": "[uúùü]", "n": "[nñ]",
}
ESTILOS_VALIDOS = ("mail", "chat", "terminal", "codigo", "normal")
# Si no hay estilos.txt, estas reglas (el título de nvim gana a la clase kitty).
ESTILOS_DEFAULT = """
title:nvim|neovim|(^| )vim( |$)=codigo
class:code|cursor|codium|code-oss|vscodium=codigo
class:thunderbird|evolution|geary=mail
title:proton\\.me|mail\\.google|gmail|outlook\\.live|mail\\.proton=mail
class:discord|telegram|slack|signal|element=chat
title:whatsapp|web\\.whatsapp=chat
class:kitty|alacritty|foot|konsole|ghostty|wezterm|terminal|xterm=terminal
*=normal
"""
MAX_SNIPPETS = 50
MAX_SNIPPET_CHARS = 4000
MAX_ESTILOS_JSON = 100
REGEX_MAX_LEN = 256
REGEX_TIMEOUT = 0.05
# (a+)+ / (foo*)* y cuantificadores anidados: ReDoS. re de CPython no se puede interrumpir.
_RE_PELIGROSA = re.compile(r"\([^)]*[+*][^)]*\)[+*]|([+.*])\1|[+*]\{")
# Tras normalizar (sin tildes): "pegá mi firma" y "insertá mi link de agenda".
PREFIJOS_SNIPPET = ("pega", "inserta")
_FALSO_ACTIVO = (False, 0, "0", "false", "False", "no", "off")


def normalizar(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^\w\s]", "", s)
    return " ".join(s.split())


def leer_config(path=None):
    cfg = {}
    ruta = path or os.environ.get("VOZ_CONFIG") or os.path.expanduser("~/.config/voz/config.txt")
    try:
        with open(ruta, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
    except OSError:
        pass
    return cfg


def _cfg_entero(cfg, clave, default):
    try:
        n = int(str((cfg or {}).get(clave, default)).strip())
    except (TypeError, ValueError):
        return default
    return n if n >= 0 else default


def dictado_max_segundos(cfg=None):
    """Tope de una grabación en segundos. 300; 0 = sin tope. Independiente de silence_timeout."""
    cfg = cfg if cfg is not None else leer_config()
    return _cfg_entero(cfg, "DICTADO_MAX_SEGUNDOS", 300)


def dictado_esc(cfg=None):
    """DICTADO_ESC=0 apaga el Esc transitorio; si falta la clave, queda prendido."""
    cfg = cfg if cfg is not None else leer_config()
    return cfg.get("DICTADO_ESC", "1") != "0"


def dictado_manos_libres(cfg=None):
    """DICTADO_MANOS_LIBRES=0 apaga el doble toque; si falta, queda prendido."""
    cfg = cfg if cfg is not None else leer_config()
    return cfg.get("DICTADO_MANOS_LIBRES", "1") != "0"


def dictado_doble_ms(cfg=None):
    """Ventana del doble toque en ms. 400; 0 = apagado."""
    cfg = cfg if cfg is not None else leer_config()
    return _cfg_entero(cfg, "DICTADO_DOBLE_MS", 400)


def snippets_path():
    return os.environ.get("VOZ_SNIPPETS") or os.path.expanduser("~/.config/voz/snippets.txt")


def diccionario_path():
    return os.environ.get("VOZ_DICCIONARIO") or os.path.expanduser("~/.config/voz/diccionario.txt")


def correcciones_viejas_path():
    return os.environ.get("VOZ_CORRECCIONES") or os.path.expanduser("~/.config/voz/correcciones.txt")


def estilos_path():
    return os.environ.get("VOZ_ESTILOS") or os.path.expanduser("~/.config/voz/estilos.txt")


def export_dir():
    """Carpeta donde flow-lexa escribe snippets.json y estilos.json. VOZ_EXPORT_DIR en pruebas."""
    if os.environ.get("VOZ_EXPORT_DIR"):
        return pathlib.Path(os.environ["VOZ_EXPORT_DIR"])
    data = os.environ.get("XDG_DATA_HOME")
    if data:
        return pathlib.Path(data) / "flow-lexa" / "export"
    return pathlib.Path.home() / ".local" / "share" / "flow-lexa" / "export"


def _leer_json_export(nombre):
    """Lista JSON o None si no existe, no es lista o está roto. Nunca lanza ni imprime."""
    try:
        bruto = (export_dir() / nombre).read_text(encoding="utf-8")
        data = json.loads(bruto)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError, TypeError, ValueError):
        return None
    return data if isinstance(data, list) else None


def pares_archivo(path):
    """Líneas mal|otro=correcto de un archivo. Salta vacías y comentarios #. No lanza."""
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.lstrip().startswith("#") or "=" not in line:
                    continue
                malas, bien = line.split("=", 1)
                bien = bien.strip()
                if not bien:
                    continue
                for mal in malas.split("|"):
                    mal = mal.strip()
                    if mal:
                        out.append((mal, bien))
    except OSError:
        pass
    return out


def rutas_correccion(correcciones_path=None):
    """Archivos a leer: correcciones viejas y diccionario. El diccionario, si se lee, va último (pisa).
    Con VOZ_CORRECCIONES (tests) no se abre el diccionario vivo, salvo que también haya VOZ_DICCIONARIO."""
    viejo = correcciones_path or correcciones_viejas_path()
    dicc = diccionario_path()
    leer_dicc = bool(os.environ.get("VOZ_DICCIONARIO"))
    if not os.environ.get("VOZ_CORRECCIONES"):
        leer_dicc = leer_dicc or os.path.exists(dicc)
    out = []
    if viejo:
        out.append(viejo)
    if leer_dicc and dicc:
        out.append(dicc)
    vistos, uniq = set(), []
    for p in out:
        if p not in vistos:
            vistos.add(p)
            uniq.append(p)
    return uniq


def vocabulario_nombres(paths=None):
    """Destinos del diccionario (y correcciones viejas), únicos, para el prompt de voz-ia."""
    nombres, seen = [], set()
    for path in (paths if paths is not None else rutas_correccion()):
        for _mal, bien in pares_archivo(path):
            key = bien.strip()
            if key and not key.startswith("__") and key.lower() not in seen:
                seen.add(key.lower())
                nombres.append(key)
    return sorted(nombres, key=str.lower)


def dictado_idioma(cfg=None):
    cfg = cfg if cfg is not None else leer_config()
    v = (cfg.get("DICTADO_IDIOMA") or "auto").strip().lower()
    return v if v in ("auto", "es", "en") else "auto"


def regla_idioma(modo=None):
    modo = modo if modo is not None else dictado_idioma()
    if modo == "en":
        return ("IDIOMA: the person spoke English. Return English only. "
                "Do not translate into Spanish.")
    if modo == "es":
        return ("IDIOMA: devolvé siempre en español argentino (voseo). "
                "Si dictó en inglés, traducí al español.")
    return ("IDIOMA: respetá el idioma en que se habló. Si la transcripción está en inglés, "
            "devolvé inglés. Si está en español, español argentino. Si mezcla, dejá la mezcla. "
            "No traduzcas.")


def _compilar_regex(patron):
    """Regex segura (inválida, larga o con cuantificadores anidados → None)."""
    if not isinstance(patron, str) or not patron or len(patron) > REGEX_MAX_LEN:
        return None
    if _RE_PELIGROSA.search(patron):
        return None
    try:
        return re.compile(patron, re.I)
    except re.error:
        return None


def _search_timeout(rx, texto, timeout=REGEX_TIMEOUT):
    """True si matchea. Texto recortado; si tarda más que timeout, se descarta. Nunca lanza."""
    if rx is None or not texto:
        return False
    if len(texto) > 1024:
        texto = texto[:1024]
    t0 = time.monotonic()
    try:
        ok = rx.search(texto) is not None
    except Exception:
        return False
    if time.monotonic() - t0 > timeout:
        return False
    return ok


def _regla_de_patron(izq, estilo):
    """Una regla (campo, regex_o_None, estilo) o None si no sirve."""
    estilo = (estilo or "").strip().lower()
    if estilo not in ESTILOS_VALIDOS:
        return None
    izq = (izq or "").strip() if isinstance(izq, str) else ""
    if not izq:
        return None
    campo = "ambos"
    low = izq.lower()
    if low.startswith("class:"):
        campo, izq = "class", izq.split(":", 1)[1].strip()
    elif low.startswith("title:"):
        campo, izq = "title", izq.split(":", 1)[1].strip()
    if izq == "*":
        return (campo, None, estilo)
    rx = _compilar_regex(izq)
    if rx is None:
        return None
    return (campo, rx, estilo)


def _parsear_estilos_texto(texto):
    reglas = []
    for line in (texto or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        izq, der = line.split("=", 1)
        regla = _regla_de_patron(izq, der)
        if regla:
            reglas.append(regla)
    return reglas


def _estilos_desde_json():
    data = _leer_json_export("estilos.json")
    if not data:
        return []
    reglas = []
    for item in data:
        if len(reglas) >= MAX_ESTILOS_JSON:
            break
        if not isinstance(item, dict):
            continue
        regla = _regla_de_patron(item.get("patron"), item.get("estilo"))
        if regla:
            reglas.append(regla)
    return reglas


def cargar_estilos(path=None):
    """[(campo, regex_o_None, estilo)] en orden. regex None = comodín *. JSON de flow-lexa primero."""
    json_reglas = _estilos_desde_json()
    ruta = path or estilos_path()
    try:
        texto = pathlib.Path(ruta).read_text(encoding="utf-8")
        txt_reglas = _parsear_estilos_texto(texto)
    except OSError:
        txt_reglas = _parsear_estilos_texto(ESTILOS_DEFAULT)
    return json_reglas + txt_reglas


def elegir_estilo(clase="", titulo="", path=None):
    """mail | chat | terminal | codigo | normal. Primera regla que matchea."""
    clase, titulo = clase or "", titulo or ""
    for campo, rx, estilo in cargar_estilos(path):
        if rx is None:
            return estilo
        if campo == "class" and _search_timeout(rx, clase):
            return estilo
        if campo == "title" and _search_timeout(rx, titulo):
            return estilo
        if campo == "ambos" and (_search_timeout(rx, clase) or _search_timeout(rx, titulo)):
            return estilo
    return "normal"


def regla_estilo(estilo):
    return {
        "mail": ("11. Estilo MAIL: tono claro y cortés. Párrafos con saludo y cierre "
                 "si corresponde (Hola / Saludos). No inventes datos ni una firma con nombre."),
        "chat": ("11. Estilo CHAT: casual y corto. Sin mayúscula inicial forzada ni punto final."),
        "terminal": "11. Estilo TERMINAL: una sola línea, sin puntuación extra ni saltos de línea.",
        "codigo": ("11. Estilo CODIGO: literal, sin reformular. Respetá nombres técnicos, "
                   "funciones, flags, rutas y mayúsculas de código."),
        "normal": "",
    }.get(estilo, "")


def historial_path():
    if os.environ.get("VOZ_HISTORIAL"):
        return pathlib.Path(os.environ["VOZ_HISTORIAL"])
    estado = os.environ.get("XDG_STATE_HOME") or str(pathlib.Path.home() / ".local" / "state")
    return pathlib.Path(estado) / "voz" / "historial.jsonl"


def _pares_desde_txt(path=None):
    """Snippets de snippets.txt: (normalizado, expansión, original)."""
    ruta = path or snippets_path()
    pares = []
    try:
        with open(ruta, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
                    continue
                izq, der = line.split("=", 1)
                expansion = der.replace("\\n", "\n")
                for trig in izq.split("|"):
                    trig = trig.strip()
                    n = normalizar(trig)
                    if n:
                        pares.append((n, expansion, trig))
    except OSError:
        return []
    return pares


def _pares_desde_json():
    """Snippets de flow-lexa (snippets.json). Máx 50, 4000 caracteres. Ignora rotos."""
    data = _leer_json_export("snippets.json")
    if not data:
        return []
    pares = []
    for item in data:
        if len(pares) >= MAX_SNIPPETS:
            break
        if not isinstance(item, dict):
            continue
        if item.get("activo", True) in _FALSO_ACTIVO:
            continue
        trig = item.get("disparador")
        texto = item.get("texto")
        if not isinstance(trig, str) or not isinstance(texto, str):
            continue
        trig = trig.strip()
        if not trig or len(texto) > MAX_SNIPPET_CHARS:
            continue
        n = normalizar(trig)
        if n:
            pares.append((n, texto, trig))
    return pares


def _con_prefijos(pares):
    """Suma 'pegá …' e 'insertá …' (normalizados: pega/inserta) al mismo texto."""
    extra = []
    vistos = {p[0] for p in pares}
    for n, expansion, trig in pares:
        for pref in PREFIJOS_SNIPPET:
            if n.split()[:1] == [pref]:
                continue
            nn = f"{pref} {n}"
            if nn in vistos:
                continue
            vistos.add(nn)
            extra.append((nn, expansion, f"{pref} {trig}"))
    return list(pares) + extra


def cargar_snippets(path=None):
    """Lista de (trigger_normalizado, expansion, trigger_original), más largos primero.
    JSON de flow-lexa primero (pisa el .txt si el disparador coincide). Prefijos pegá/insertá."""
    pares, vistos = [], set()
    for n, expansion, trig in _pares_desde_json() + _pares_desde_txt(path):
        if n in vistos:
            continue
        vistos.add(n)
        pares.append((n, expansion, trig))
    pares = _con_prefijos(pares)
    pares.sort(key=lambda p: (len(p[0].split()), len(p[0])), reverse=True)
    return pares


def snippet_exacto(frase, pares=None):
    """Si el dictado completo coincide con un disparador, devuelve la expansión; si no, None."""
    pares = pares if pares is not None else cargar_snippets()
    n = normalizar(frase)
    if not n:
        return None
    for trig, expansion, _ in pares:
        if n == trig:
            return expansion
    return None


def _spans(texto):
    out = []
    for m in re.finditer(r"\S+", texto):
        out.append((normalizar(m.group()), m.start(), m.end()))
    return out


def snippet_en_texto(frase, pares=None):
    """Disparadores que aparecen como palabras seguidas (no el dictado entero). Más largos primero, sin solaparse."""
    pares = pares if pares is not None else cargar_snippets()
    n = normalizar(frase)
    exactos = {p[0] for p in pares}
    if n in exactos:
        return []
    spans = _spans(frase)
    usados = [False] * len(spans)
    hallados = []
    for trig, expansion, original in pares:
        tpal = trig.split()
        if not tpal:
            continue
        i = 0
        while i + len(tpal) <= len(spans):
            if any(usados[i:i + len(tpal)]):
                i += 1
                continue
            if [spans[j][0] for j in range(i, i + len(tpal))] == tpal:
                hallados.append((original, expansion, trig))
                for j in range(i, i + len(tpal)):
                    usados[j] = True
                i += len(tpal)
            else:
                i += 1
    return hallados


def aplicar_snippets(texto, pares=None):
    """Reemplaza disparadores dentro del texto (palabras seguidas). No toca un match exacto del dictado entero."""
    pares = pares if pares is not None else cargar_snippets()
    if snippet_exacto(texto, pares) is not None:
        return texto
    spans = _spans(texto)
    if not spans:
        return texto
    usados = [False] * len(spans)
    cambios = []  # (start, end, expansion)
    for trig, expansion, _ in pares:
        tpal = trig.split()
        if not tpal:
            continue
        i = 0
        while i + len(tpal) <= len(spans):
            if any(usados[i:i + len(tpal)]):
                i += 1
                continue
            if [spans[j][0] for j in range(i, i + len(tpal))] == tpal:
                cambios.append((spans[i][1], spans[i + len(tpal) - 1][2], expansion))
                for j in range(i, i + len(tpal)):
                    usados[j] = True
                i += len(tpal)
            else:
                i += 1
    if not cambios:
        return texto
    cambios.sort(key=lambda c: c[0])
    out, pos = [], 0
    for a, b, exp in cambios:
        out.append(texto[pos:a])
        out.append(exp)
        pos = b
    out.append(texto[pos:])
    return "".join(out)


def regla_snippets(hallados):
    """Texto para el prompt de la IA: reemplazar estas frases. Vacío si no hay."""
    if not hallados:
        return ""
    lineas = []
    for original, expansion, _ in hallados:
        vis = expansion.replace("\n", "\\n")
        lineas.append(f'  - "{original}" → "{vis}"')
    return (
        "10. En el dictado aparecen frases cortas que hay que pegar tal cual (snippets). "
        "Reemplazá cada una por el texto indicado, respetando saltos de línea:\n"
        + "\n".join(lineas)
    )


# Limpieza sin internet: lo que se pega cuando la IA no contesta (sin red, sin key o presupuesto).
MULETILLAS_DICTADO = ("eh", "ehh", "ehm", "em", "emm", "mm", "mmm", "hmm", "um", "uh", "uhm")
_RE_MULETILLA = re.compile(r"(?i)(?<!\w)(?:" + "|".join(MULETILLAS_DICTADO) + r")(?!\w)[,.]?\s*")
_RE_REPETIDA = re.compile(r"(?i)(?<!\w)(\w+)(?:\s+\1)+(?!\w)")
_REPETIBLES = {"no", "si", "sí", "ja", "je", "muy", "chau", "bye"}


def limpiar_local(texto, estilo="normal", paths=None):
    """Sin IA: diccionario, sin eh/um ni palabra repetida, mayúscula, ¿ ¡ y punto final. No inventa palabras."""
    t = " ".join(texto.split())
    pares = [p for path in (paths if paths is not None else rutas_correccion()) for p in pares_archivo(path)]
    for mal, bien in sorted(pares, key=lambda p: -len(p[0])):
        if not bien.startswith("__"):
            t = re.sub(r"(?i)(?<!\w)" + re.escape(mal) + r"(?!\w)", lambda m: bien, t)
    t = _RE_MULETILLA.sub("", t)
    t = _RE_REPETIDA.sub(lambda m: m.group(0) if m.group(1).lower() in _REPETIBLES else m.group(1), t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t).strip(" ,;")
    if not t or estilo in ("terminal", "codigo"):
        return t
    oraciones = []
    for o in re.split(r"(?<=[.!?])\s+", t):
        primera = o.split()[0]
        if primera.islower():
            o = primera[0].upper() + o[1:]
        if o.endswith("?") and "¿" not in o:
            o = "¿" + o
        elif o.endswith("!") and "¡" not in o:
            o = "¡" + o
        oraciones.append(o)
    t = " ".join(oraciones)
    if estilo != "chat" and t[-1].isalnum():
        t += "."
    return t


# Frases que Whisper inventa en los silencios (de subtítulos de YouTube). Solo se sacan si están al final.
_RE_ALUCINACION = re.compile(
    r"(?i)[\s,;:¡¿]*(?:gracias por (?:ver|mirar)(?: el (?:video|vídeo))?|no olvides suscribirte[^.!?]*"
    r"|suscr[ií]bete[^.!?]*|subt[ií]tulos (?:realizados )?por [^.!?]*|amara\.org[^.!?]*"
    r"|thanks? for watching(?: the video)?)[\s.!¡?]*$")
# Autocorrecciones dichas en voz alta: las resuelve la IA aunque el dictado sea corto.
_RE_AUTOCORRECCION = re.compile(
    r"(?i)(?<!\w)(?:perd[oó]n|mejor dicho|quiero decir|o sea|digo|borr[aá]|corrijo|scratch that|i mean)(?!\w)")


def _norm_eco(t):
    return re.sub(r"[^\w ]", "", re.sub(r"\s+", " ", t.lower())).strip()


def _prompts_whisper():
    """Textos de whisper_prompt* de hyprwhspr (HYPRWHISPR_CONFIG para pruebas), normalizados."""
    ruta = os.environ.get("HYPRWHISPR_CONFIG") or os.path.expanduser("~/.config/hyprwhspr/config.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        return []
    return [_norm_eco(v) for k, v in cfg.items() if k.startswith("whisper_prompt") and isinstance(v, str) and v.strip()]


def es_eco_del_prompt(texto):
    """True si el dictado es un pedazo del prompt de Whisper (con audio corto o ruido, Whisper devuelve el prompt)."""
    t = _norm_eco(texto)
    if len(t.split()) < 3:
        return False
    ini = " ".join(t.split()[:4])
    return any(t in p or p.startswith(ini) for p in _prompts_whisper())


def sin_alucinaciones(texto):
    """Saca del final "Gracias por ver el video", "Suscríbete", "Subtítulos por…" y parecidos.
    Si todo el dictado es un pedazo del prompt de Whisper, devuelve vacío."""
    t = texto.strip()
    while True:
        nuevo = _RE_ALUCINACION.sub("", t).strip()
        if nuevo == t:
            break
        t = nuevo
    return "" if es_eco_del_prompt(t) else t


def avisar_no_entendi():
    """Cartel cuando el dictado no trajo nada (VOZ_INDICADOR_PRUEBA=1: no muestra nada)."""
    if os.environ.get("VOZ_INDICADOR_PRUEBA") == "1":
        return
    voz_aviso.aviso("Dictado", "No se entendió el dictado. ¿Estaba sonando algo o el micrófono lejos?")


def necesita_ia(frase, hallados=(), cfg=None):
    """Dictados cortos y sin autocorrecciones se limpian en local (más rápido, 0 USD).
    DICTADO_IA_DESDE: palabras a partir de las que va a la IA (10; 0 = siempre IA)."""
    cfg = cfg if cfg is not None else leer_config()
    try:
        desde = int(cfg.get("DICTADO_IA_DESDE", "10"))
    except ValueError:
        desde = 10
    if desde <= 0 or hallados:
        return True
    return len(frase.split()) > desde or bool(_RE_AUTOCORRECCION.search(frase))


def _indicador_dir():
    return os.environ.get("VOZ_INDICADOR_DIR") or os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz")


def cancelar_path():
    """Marca de Esc / voz-indicador cancelar: voz-ia no pega."""
    return os.path.join(_indicador_dir(), "dictado.cancelar")


def hay_cancelar(path=None):
    """True si hay marca de cancelar (no la borra)."""
    return os.path.exists(path or cancelar_path())


def tomar_cancelar(path=None):
    """True si Esc pidió no pegar. Borra la marca. No lanza."""
    ruta = path or cancelar_path()
    try:
        os.remove(ruta)
        return True
    except OSError:
        return False


def tomar_orden():
    """Si esta grabación la empezó F12 (marca de "voz-indicador orden", de menos de 3 min): "orden", o "descartar"
    si se cortó con "voz-indicador descartar" (no se pega ni se manda). None si no hay marca. La marca se borra."""
    marca = os.path.join(_indicador_dir(), "dictado.orden")
    try:
        edad = time.time() - os.path.getmtime(marca)
        with open(marca, encoding="utf-8") as f:
            contenido = f.read().strip()
        os.remove(marca)
    except OSError:
        return None
    if edad >= 180:
        return None
    return "descartar" if contenido == "descartar" else "orden"


def mandar_orden(frase, cfg=None):
    """Pasa lo dictado a Lexa (DICTADO_ORDEN_CMD, "voz --texto") sin esperarla. False si Lexa no está instalada."""
    cfg = cfg if cfg is not None else leer_config()
    cmd = shlex.split(cfg.get("DICTADO_ORDEN_CMD") or "voz --texto")
    if not cmd:
        return False
    exe = shutil.which(cmd[0]) or os.path.expanduser(f"~/.local/bin/{cmd[0]}")
    if not os.access(exe, os.X_OK):
        return False
    try:
        subprocess.Popen([exe, *cmd[1:], frase], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    return True


def ventana_info():
    """Clase y título de la ventana activa. VOZ_HYPR_WINDOW=JSON los fija (tests)."""
    fake = os.environ.get("VOZ_HYPR_WINDOW")
    if fake is not None:
        try:
            d = json.loads(fake) if fake.strip().startswith("{") else {}
            return {"class": str(d.get("class") or ""), "title": str(d.get("title") or "")}
        except json.JSONDecodeError:
            return {"class": "", "title": ""}
    try:
        out = subprocess.run(
            ["hyprctl", "activewindow", "-j"],
            capture_output=True, text=True, timeout=0.5,
        ).stdout
        d = json.loads(out) if out.strip() else {}
        return {"class": str(d.get("class") or ""), "title": str(d.get("title") or "")}
    except Exception:
        return {"class": "", "title": ""}


def ventana_activa():
    """Clase de la ventana activa (hyprctl), o el título, o ''."""
    info = ventana_info()
    return (info["class"] or info["title"]).strip()


def en_terminal(clase=None):
    clase = (clase if clase is not None else ventana_activa()).lower()
    return any(t in clase for t in TERMINALES)


def guardar_historial(texto, app=None, path=None):
    """Append una línea JSONL. Carpeta 700, archivo 600. Recorta a MAX_HISTORIAL. No lanza."""
    texto = (texto or "").rstrip("\n")
    if not texto:
        return
    ruta = path or historial_path()
    try:
        ruta = pathlib.Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(ruta.parent, 0o700)
        entrada = {
            "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
            "app": app if app is not None else ventana_activa(),
            "texto": texto,
        }
        with voz_lock.bloqueo(ruta):  # la app también reescribe (borrar): mismo lock
            lineas = []
            if ruta.exists():
                try:
                    lineas = ruta.read_text(encoding="utf-8").splitlines()
                except OSError:
                    lineas = []
            lineas.append(json.dumps(entrada, ensure_ascii=False))
            if len(lineas) > MAX_HISTORIAL:
                lineas = lineas[-MAX_HISTORIAL:]
            voz_lock.escribir_unico(ruta, "\n".join(lineas) + "\n", 0o600)
    except OSError:
        pass


def estadisticas_path():
    if os.environ.get("VOZ_ESTADISTICAS"):
        return pathlib.Path(os.environ["VOZ_ESTADISTICAS"])
    return historial_path().with_name("estadisticas.jsonl")


def sumar_estadistica(texto, app="", fuente="ia", path=None, historial=None):
    """Una línea por dictado pegado, solo números (sin el texto) y sin recorte, para voz-estadisticas.
    La primera vez arranca con lo que ya hay en el historial (fuente "historial"). Archivo 600. No lanza."""
    palabras = len((texto or "").split())
    if not palabras:
        return
    ruta = pathlib.Path(path or estadisticas_path())
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        lineas = []
        if not ruta.exists():
            for e in reversed(leer_historial(historial, n=MAX_HISTORIAL)):
                lineas.append({"fecha": e.get("fecha", ""), "app": e.get("app", ""),
                               "palabras": len(str(e.get("texto", "")).split()), "fuente": "historial"})
        lineas.append({"fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "app": app or "",
                       "palabras": palabras, "fuente": fuente})
        fd = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write("".join(json.dumps(l, ensure_ascii=False) + "\n" for l in lineas))
        os.chmod(ruta, 0o600)
    except OSError:
        pass


def leer_historial(path=None, n=MAX_LISTA):
    """Últimas n entradas, más reciente primero. Ignora líneas rotas."""
    ruta = pathlib.Path(path or historial_path())
    out = []
    try:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in reversed(lineas):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and d.get("texto"):
            out.append(d)
        if len(out) >= n:
            break
    return out


def indicador(fase):
    """grabando / procesando / listo. No-op si está apagado. Nunca escribe en stdout."""
    script = pathlib.Path(__file__).resolve().parent / "voz-indicador"
    if not os.access(script, os.X_OK):
        script = "voz-indicador"
    try:
        subprocess.run(
            [str(script), fase],
            timeout=1,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        pass


def n_caracteres(texto):
    """Caracteres Unicode (no bytes). Un salto de línea cuenta 1."""
    return len(texto or "")


def edicion_path():
    return os.environ.get("VOZ_EDICION") or os.path.expanduser("~/.config/voz/edicion.txt")


def edicion_activa(cfg=None):
    """DICTADO_EDICION=off/0/no/false la apaga; si falta la clave, queda prendida."""
    cfg = cfg if cfg is not None else leer_config()
    v = (cfg.get("DICTADO_EDICION") or "on").strip().lower()
    return v not in ("off", "0", "no", "false")


def ultimo_pegado_path():
    if os.environ.get("VOZ_ULTIMO_PEGADO"):
        return pathlib.Path(os.environ["VOZ_ULTIMO_PEGADO"])
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    return pathlib.Path(run) / "voz" / "ultimo-pegado.json"


def palabras_pegadas_path():
    """Entero con cuántas palabras se pegaron; lo lee la píldora en SUCCESS."""
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    return pathlib.Path(run) / "voz" / "ultimo-dictado-palabras"


def escribir_palabras_pegadas(texto, path=None):
    """Escribe la cantidad de palabras pegadas. No lanza."""
    n = len((texto or "").split())
    ruta = pathlib.Path(path or palabras_pegadas_path())
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_suffix(ruta.suffix + ".tmp")
        tmp.write_text(f"{n}\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, ruta)
        os.chmod(ruta, 0o600)
    except OSError:
        pass


def avisar_dictado(msg, titulo="Dictado"):
    voz_aviso.aviso(titulo, msg)


def guardar_ultimo_pegado(texto, clase="", path=None, timestamp=None):
    """JSON 600, carpeta 700. texto puede ser vacío (después de borrar todo). No lanza."""
    ruta = pathlib.Path(path or ultimo_pegado_path())
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(ruta.parent, 0o700)
        entrada = {
            "texto": texto if texto is not None else "",
            "largo": n_caracteres(texto),
            "clase": clase or "",
            "timestamp": float(timestamp if timestamp is not None else time.time()),
        }
        tmp = ruta.with_suffix(ruta.suffix + ".tmp")
        tmp.write_text(json.dumps(entrada, ensure_ascii=False) + "\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, ruta)
        os.chmod(ruta, 0o600)
    except OSError:
        pass
    escribir_palabras_pegadas(texto)


def leer_ultimo_pegado(path=None):
    """Dict con texto/largo/clase/timestamp, o None."""
    ruta = pathlib.Path(path or ultimo_pegado_path())
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(d, dict):
        return None
    return {
        "texto": d.get("texto") if isinstance(d.get("texto"), str) else "",
        "largo": int(d["largo"]) if isinstance(d.get("largo"), (int, float)) else n_caracteres(d.get("texto") or ""),
        "clase": d.get("clase") if isinstance(d.get("clase"), str) else "",
        "timestamp": float(d["timestamp"]) if isinstance(d.get("timestamp"), (int, float, str)) else 0.0,
    }


def cargar_edicion(path=None):
    """[(tipo, patron)] en orden de archivo."""
    ruta = path or edicion_path()
    try:
        texto = pathlib.Path(ruta).read_text(encoding="utf-8")
    except OSError:
        texto = EDICION_DEFAULT
    reglas = []
    for line in texto.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        tipo, frases = line.split("=", 1)
        tipo = tipo.strip()
        if tipo not in TIPOS_EDICION:
            continue
        for f in frases.split("|"):
            f = f.strip()
            if f:
                reglas.append((tipo, f))
    return reglas


def _lit_rx(s):
    """Literal del patrón de edición: vocales con o sin tilde, espacios flexibles."""
    s = s.strip()
    if not s:
        return r"\s*"
    partes = []
    for w in s.split():
        chars = []
        for c in w:
            cl = c.lower()
            if cl in _VOCAL_FLEX:
                chars.append(_VOCAL_FLEX[cl])
            else:
                chars.append(re.escape(c))
        partes.append("".join(chars))
    return r"\s+".join(partes)


def _match_reemplazar(frase, patron):
    """Captura (x, y) si frase encaja con un patrón tipo 'cambiá {x} por {y}'."""
    limpio = (frase or "").strip()
    limpio = re.sub(r"^[¿¡]+", "", limpio)
    limpio = re.sub(r"[.!?…,;:]+$", "", limpio).strip()
    if not limpio:
        return None
    bits = re.split(r"(\{x\}|\{y\})", patron, flags=re.I)
    rx = r"^\s*"
    grupos = []
    for bit in bits:
        if not bit:
            continue
        low = bit.lower()
        if low == "{x}":
            rx += r"(.+?)"
            grupos.append("x")
        elif low == "{y}":
            rx += r"(.+)"
            grupos.append("y")
        else:
            lit = _lit_rx(bit)
            rx += lit + r"\s*"
    rx += r"$"
    try:
        m = re.match(rx, limpio, re.I | re.S)
    except re.error:
        return None
    if not m:
        return None
    x = y = ""
    for g, name in zip(m.groups(), grupos):
        if name == "x":
            x = (g or "").strip()
        else:
            y = (g or "").strip()
    if x and y:
        return (x, y)
    return None


def reconocer_edicion(frase, reglas=None):
    """Si el dictado entero es un comando de edición: {tipo} y opcional x/y. Si no, None."""
    reglas = reglas if reglas is not None else cargar_edicion()
    n = normalizar(frase)
    if not n:
        return None
    exactos = [(t, p) for t, p in reglas if "{x}" not in p.lower()]
    exactos.sort(key=lambda item: len(normalizar(item[1]).split()), reverse=True)
    for tipo, p in exactos:
        if n == normalizar(p):
            return {"tipo": tipo}
    for tipo, p in reglas:
        if "{x}" not in p.lower():
            continue
        xy = _match_reemplazar(frase, p)
        if xy:
            return {"tipo": "reemplazar", "x": xy[0], "y": xy[1]}
    return None


def span_ultima_oracion(texto):
    """(inicio, fin) de la última oración, incluyendo el espacio que la separa. None si no hay texto."""
    if not (texto or "").strip():
        return None
    prev = 0
    for m in re.finditer(r"[.!?…][\"']*", texto):
        if texto[m.end():].strip():
            prev = m.end()
    return (prev, len(texto))


def span_ultima_palabra(texto):
    """(inicio, fin) de la última palabra, incluyendo espacios previos. None si no hay."""
    if not (texto or "").strip():
        return None
    last = None
    for last in re.finditer(r"\S+", texto):
        pass
    if last is None:
        return None
    i = last.start()
    while i > 0 and texto[i - 1].isspace():
        i -= 1
    return (i, len(texto))


def reemplazar_local(texto, x, y):
    """Reemplaza X por Y en texto (exacto, después sin mayúsculas). None si X no está."""
    if not texto or not x:
        return None
    if x in texto:
        return texto.replace(x, y)
    rx = re.compile(re.escape(x), re.I)
    if rx.search(texto):
        return rx.sub(lambda _m, dest=y: dest, texto)
    return None


def texto_tras_edicion(accion, texto, terminal=False):
    """Nuevo contenido del último pegado. None si hace falta la IA o no aplica."""
    if not accion:
        return None
    tipo = accion.get("tipo")
    texto = texto or ""
    if tipo == "borrar_todo":
        return ""
    if tipo == "borrar_oracion":
        sp = span_ultima_oracion(texto)
        if sp is None:
            return None
        return texto[:sp[0]]
    if tipo == "borrar_palabra":
        sp = span_ultima_palabra(texto)
        if sp is None:
            return None
        return texto[:sp[0]]
    if tipo == "nueva_linea":
        return texto + "\n"
    if tipo == "nuevo_parrafo":
        return texto + ("\n" if terminal else "\n\n")
    if tipo == "reemplazar":
        return reemplazar_local(texto, accion.get("x") or "", accion.get("y") or "")
    return None


def contexto_edicion(clase_actual, ahora=None, path=None):
    """('ok', ult) | ('vencio', ult) | ('bloquear', motivo)."""
    ult = leer_ultimo_pegado(path)
    if not ult:
        return ("bloquear", "No hay un dictado reciente para editar")
    clase_ult = (ult.get("clase") or "").strip()
    clase_act = (clase_actual or "").strip()
    if not clase_ult or not clase_act:
        return ("bloquear", "No pude confirmar la ventana")
    if clase_ult != clase_act:
        return ("bloquear", "Eso se pegó en otra ventana")
    try:
        ts = float(ult.get("timestamp") or 0)
    except (TypeError, ValueError):
        return ("bloquear", "No pude leer el último dictado")
    ahora = time.time() if ahora is None else ahora
    if ahora - ts >= EDICION_SEGUNDOS:
        return ("vencio", ult)
    return ("ok", ult)


def enviar_teclas(teclas):
    """Lista de nombres de tecla (BackSpace, Return). True si wtype corrió."""
    if not teclas:
        return True
    chunk = 40
    try:
        for i in range(0, len(teclas), chunk):
            cmd = ["wtype"]
            for k in teclas[i:i + chunk]:
                cmd.extend(["-k", k])
            subprocess.run(
                cmd, timeout=30, check=False,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def puede_borrar(n, clase):
    """False si en terminal pediría más de 500 BackSpace."""
    n = int(n or 0)
    if n <= 0:
        return True
    if en_terminal(clase) and n > MAX_BACKSPACE_TERMINAL:
        return False
    return True


def borrar_n_caracteres(n, clase):
    """Manda n BackSpace. False si el límite de terminal lo bloquea o wtype falla."""
    n = int(n or 0)
    if n <= 0:
        return True
    if not puede_borrar(n, clase):
        return False
    return enviar_teclas(["BackSpace"] * n)


# --- Aprender palabras: "cambiá X por Y" sobre lo dictado suele ser una palabra mal escuchada ---
def ya_en_diccionario(x, path=None):
    """True si X ya está a la izquierda de alguna línea del diccionario."""
    x = normalizar_palabra(x)
    for mal, _ in pares_archivo(path or diccionario_path()):
        if normalizar_palabra(mal) == x:
            return True
    return False


def normalizar_palabra(t):
    t = unicodedata.normalize("NFKD", t.lower())
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split())


def proponer_aprender(x, y):
    """Cartel con el botón Aprender (en segundo plano: no demora el pegado). Solo si tocás el botón se agrega
    "x=y" al diccionario, con backup. Nada si es largo, si son iguales o si ya está."""
    x, y = " ".join(x.split()), " ".join(y.split())
    if not x or not y or len(x) > 40 or len(y) > 40 or normalizar_palabra(x) == normalizar_palabra(y):
        return False
    if any(c in x + y for c in "=|#\n") or ya_en_diccionario(x):
        return False
    if os.environ.get("VOZ_INDICADOR_PRUEBA") == "1":
        return True
    try:
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "aprender", x, y], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    return True


def agregar_diccionario(x, y, path=None):
    """Agrega "x=y" al final del diccionario. Antes deja diccionario.txt.bak (copia de cómo estaba)."""
    path = path or diccionario_path()
    if ya_en_diccionario(x, path):
        return False
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with voz_lock.bloqueo(path):  # la app reescribe el diccionario con el mismo lock
            if ya_en_diccionario(x, path):
                return False
            if os.path.exists(path):
                shutil.copy2(path, path + ".bak")
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{x.lower()}={y}\n")
    except OSError:
        return False
    return True


def _preguntar_y_aprender(x, y):
    ok = voz_aviso.pregunta(
        f"¿Aprendo que «{x}» es «{y}»? Así el dictado lo corrige solo.",
        si="Aprender", no="Ahora no", segundos=15)
    if ok and agregar_diccionario(x, y):
        voz_aviso.aviso("Dictado", f"Aprendido: «{x}» → «{y}»")


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "aprender":
    _preguntar_y_aprender(sys.argv[2], sys.argv[3])
