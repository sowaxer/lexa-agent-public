"""Diccionario con un solo dueño: ~/.config/voz/diccionario.txt es la fuente.

La app lee y escribe ahí y lo sincroniza a word_overrides de hyprwhspr (backup .bak
y replace atómico). Lo que haya en word_overrides y no esté en diccionario.txt se
IMPORTA al txt: la sincronización nunca borra entradas (solo `guardar`, que es una
acción explícita de quien edita, saca las que ya no están en la lista).

Formato del txt (el mismo de voz-aprender / voz-sincronizar-diccionario):
    mal1|mal2 = bien       # líneas con # o sin "=" se ignoran; "bien" que empieza con __ se ignora
voz-sincronizar-diccionario llama a `sincronizar()` de acá: una sola función de merge.
"""
import json
import os
from pathlib import Path

from flow_lexa.io_atomico import bloqueo, escribir_atomico
from flow_lexa.paths import hyprwhspr_config, voz_config_dir


def ruta_txt():
    """diccionario.txt (VOZ_DICCIONARIO / FLOW_LEXA_DICCIONARIO para pruebas)."""
    for var in ("FLOW_LEXA_DICCIONARIO", "VOZ_DICCIONARIO"):
        if os.environ.get(var):
            return Path(os.environ[var]).expanduser()
    return voz_config_dir() / "diccionario.txt"


def ruta_correcciones():
    for var in ("FLOW_LEXA_CORRECCIONES", "VOZ_CORRECCIONES"):
        if os.environ.get(var):
            return Path(os.environ[var]).expanduser()
    return voz_config_dir() / "correcciones.txt"


def _parsear_linea(linea):
    """(lista de 'mal', bien) o None si la línea no es una entrada válida."""
    s = linea.strip()
    if not s or s.startswith("#") or "=" not in s:
        return None
    malas, bien = s.split("=", 1)
    bien = bien.strip()
    if not bien or bien.startswith("__"):
        return None
    malas = [m.strip() for m in malas.split("|") if m.strip()]
    return (malas, bien) if malas else None


def leer_txt(path=None):
    """Lista de (mal, bien) del txt, en orden; si un 'mal' se repite gana la última. Ausente → []."""
    ruta = Path(path) if path else ruta_txt()
    try:
        texto = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out = {}
    for linea in texto.splitlines():
        p = _parsear_linea(linea)
        if not p:
            continue
        for mal in p[0]:
            out[mal] = p[1]
    return list(out.items())


def fusionar(*listas):
    """Merge único: une listas de pares; si un 'mal' se repite gana la lista de la derecha.
    Mantiene el orden de primera aparición. Nunca descarta un 'mal'."""
    out = {}
    for pares in listas:
        for mal, bien in pares:
            mal, bien = str(mal).strip(), str(bien).strip()
            if mal:
                out[mal] = bien
    return list(out.items())


def _leer_overrides(ruta):
    try:
        data = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    ov = data.get("word_overrides") or {}
    if not isinstance(ov, dict):
        return []
    return [(str(k), str(v)) for k, v in ov.items() if str(k)]


def _txt_activo(path, dicc_path):
    """Ruta del txt a usar, o None. Con un config de hyprwhspr explícito y sin dicc_path
    (tests viejos, scripts) se mantiene el comportamiento anterior: solo word_overrides."""
    if dicc_path:
        return Path(dicc_path)
    if path is not None and not (
        os.environ.get("FLOW_LEXA_DICCIONARIO") or os.environ.get("VOZ_DICCIONARIO")
    ):
        return None
    return ruta_txt()


def leer(path=None, dicc_path=None):
    """Lista de (mal, bien): diccionario.txt primero (la fuente), después lo que solo
    esté en word_overrides (importado). Archivos ausentes o rotos → []."""
    ruta = Path(path or hyprwhspr_config())
    txt = _txt_activo(path, dicc_path)
    en_txt = leer_txt(txt) if txt else []
    vistos = {m for m, _ in en_txt}
    extra = [(m, b) for m, b in _leer_overrides(ruta) if m not in vistos]
    return en_txt + extra


def _reescribir_txt(texto, pares, importar_solo=False):
    """Devuelve el texto nuevo del txt. Conserva comentarios, líneas en blanco y entradas
    __reservadas__. Con importar_solo=True solo agrega lo que falta (no quita ni cambia nada)."""
    nuevo = dict(pares)
    usados = set()
    lineas_out = []
    for linea in texto.splitlines():
        p = _parsear_linea(linea)
        if not p:
            lineas_out.append(linea)
            continue
        malas, bien = p
        if importar_solo:
            usados.update(malas)
            lineas_out.append(linea)
            continue
        quedan = [m for m in malas if m in nuevo]
        if not quedan:
            continue  # todas sus variantes se sacaron a propósito
        usados.update(quedan)
        if quedan == malas and all(nuevo[m] == bien for m in quedan):
            lineas_out.append(linea)
            continue
        # cambió el "bien" o se sacó una variante: se reparte por "bien"
        grupos = {}
        for m in quedan:
            grupos.setdefault(nuevo[m], []).append(m)
        for b, ms in grupos.items():
            lineas_out.append(f"{'|'.join(ms)}={b}")
    for mal, bien in pares:
        if mal not in usados and mal not in {m for m, _ in leer_txt_de(lineas_out)}:
            lineas_out.append(f"{mal}={bien}")
    return "\n".join(lineas_out) + "\n" if lineas_out else ""


def leer_txt_de(lineas):
    out = []
    for linea in lineas:
        p = _parsear_linea(linea)
        if p:
            out.extend((m, p[1]) for m in p[0])
    return out


def _escribir_txt(txt, pares, importar_solo=False):
    """Escribe el txt si cambia algo (backup .bak). True si escribió."""
    pares = [(m, b) for m, b in pares if m and "=" not in m and "|" not in m and "\n" not in m + b]
    txt.parent.mkdir(parents=True, exist_ok=True)
    with bloqueo(txt):  # mismo lock que el append de voz_dictado.agregar_diccionario
        try:
            previo = txt.read_text(encoding="utf-8", errors="replace")
        except OSError:
            previo = ""
        texto = _reescribir_txt(previo, pares, importar_solo=importar_solo)
        if texto == previo or (not texto and not previo):
            return False
        try:
            modo = txt.stat().st_mode & 0o777
        except OSError:
            modo = 0o600
        escribir_atomico(txt, texto, backup=True, modo=modo)
    return True


def guardar(pares, path=None, dicc_path=None):
    """Guarda la lista COMPLETA: diccionario.txt (conserva comentarios) y word_overrides.
    Backup .bak en ambos. El resto de la config de hyprwhspr no se toca.
    El config de hyprwhspr tiene que existir: no se crea uno nuevo."""
    from flow_lexa.paths import exigir_escritura_ok
    ruta = Path(path or hyprwhspr_config())
    exigir_escritura_ok(ruta)
    with bloqueo(ruta):  # mismo lock que claves.guardar_groq (lost update del config.json)
        data = json.loads(ruta.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("config.json no es un objeto")
        ov = {}
        for mal, bien in pares:
            mal, bien = str(mal).strip(), str(bien).strip()
            if mal:
                ov[mal] = bien
        txt = _txt_activo(path, dicc_path)
        if txt:
            exigir_escritura_ok(txt)
            _escribir_txt(txt, list(ov.items()))
        data["word_overrides"] = ov
        texto = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        escribir_atomico(ruta, texto, backup=True)
        return ov


def sincronizar(dicc_path=None, corr_path=None, hw_path=None):
    """Lo que hace voz-sincronizar-diccionario. Nunca borra:
    1) importa a diccionario.txt lo que solo esté en word_overrides;
    2) word_overrides = lo que ya tenía + txt + correcciones.txt (correcciones.txt, si existe, pisa al txt como antes).
    Devuelve {'importadas': n, 'overrides': dict}. hyprwhspr debe tener config.json."""
    from flow_lexa.paths import exigir_escritura_ok
    txt = Path(dicc_path) if dicc_path else ruta_txt()
    corr = Path(corr_path) if corr_path else ruta_correcciones()
    hw = Path(hw_path or hyprwhspr_config())
    exigir_escritura_ok(hw)
    with bloqueo(hw):  # mismo lock que claves.guardar_groq
        data = json.loads(hw.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("config.json no es un objeto")
        previos = _leer_overrides(hw)
        en_txt = leer_txt(txt)
        vistos = {m for m, _ in en_txt}
        solo_hw = [(m, b) for m, b in previos if m not in vistos]
        importadas = 0
        if solo_hw:
            exigir_escritura_ok(txt)
            if _escribir_txt(txt, solo_hw, importar_solo=True):
                importadas = len(solo_hw)
        final = fusionar(previos, en_txt, leer_txt(corr))
        data["word_overrides"] = dict(final)
        escribir_atomico(hw, json.dumps(data, ensure_ascii=False, indent=2) + "\n", backup=True)
        return {"importadas": importadas, "overrides": dict(final)}
