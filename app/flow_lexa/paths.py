"""Rutas. FLOW_LEXA_* pisa; si no, VOZ_* / XDG (misma convención que Dicta/Lexa)."""
import datetime
import os
import pwd
from pathlib import Path


def home_login():
    """Home real del usuario (ignora HOME falso de los tests)."""
    try:
        return Path(pwd.getpwuid(os.getuid()).pw_dir)
    except (KeyError, OSError, TypeError):
        return Path.home()


def es_test():
    return os.environ.get("FLOW_LEXA_TEST") == "1"


def historial_path():
    if os.environ.get("FLOW_LEXA_HISTORIAL"):
        return Path(os.environ["FLOW_LEXA_HISTORIAL"])
    if os.environ.get("VOZ_HISTORIAL"):
        return Path(os.environ["VOZ_HISTORIAL"])
    estado = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(estado) / "voz" / "historial.jsonl"


def estadisticas_path():
    if os.environ.get("FLOW_LEXA_ESTADISTICAS"):
        return Path(os.environ["FLOW_LEXA_ESTADISTICAS"])
    if os.environ.get("VOZ_ESTADISTICAS"):
        return Path(os.environ["VOZ_ESTADISTICAS"])
    return historial_path().with_name("estadisticas.jsonl")


def hyprwhspr_config():
    if os.environ.get("FLOW_LEXA_HYPRWHSPR_CONFIG"):
        return Path(os.environ["FLOW_LEXA_HYPRWHSPR_CONFIG"])
    if os.environ.get("VOZ_HYPRWHSPR_CONFIG"):
        return Path(os.environ["VOZ_HYPRWHSPR_CONFIG"])
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "hyprwhspr" / "config.json"
    return Path.home() / ".config" / "hyprwhspr" / "config.json"


def hyprwhspr_credentials():
    """JSON de claves de hyprwhspr (~/.local/share/hyprwhspr/credentials)."""
    if os.environ.get("FLOW_LEXA_HYPRWHSPR_CREDENTIALS"):
        return Path(os.environ["FLOW_LEXA_HYPRWHSPR_CREDENTIALS"])
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data) / "hyprwhspr" / "credentials"


def voz_env_path():
    """~/.config/voz/.env (LEXA_ANTHROPIC_KEY / GROQ_API_KEY). Nunca leer en logs."""
    if os.environ.get("LEXA_ENV"):
        return Path(os.environ["LEXA_ENV"])
    if os.environ.get("VOZ_ENV"):
        return Path(os.environ["VOZ_ENV"])
    if os.environ.get("FLOW_LEXA_VOZ_ENV"):
        return Path(os.environ["FLOW_LEXA_VOZ_ENV"])
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "voz" / ".env"
    return Path.home() / ".config" / "voz" / ".env"


def data_dir():
    if os.environ.get("FLOW_LEXA_DATA_DIR"):
        return Path(os.environ["FLOW_LEXA_DATA_DIR"])
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data) / "flow-lexa"


def db_path():
    return data_dir() / "flow-lexa.db"


def ics_url_path():
    if os.environ.get("FLOW_LEXA_ICS_URL_FILE"):
        return Path(os.environ["FLOW_LEXA_ICS_URL_FILE"])
    return data_dir() / "ics.url"


def agenda_json_path():
    if os.environ.get("FLOW_LEXA_AGENDA_JSON"):
        return Path(os.environ["FLOW_LEXA_AGENDA_JSON"])
    return data_dir() / "agenda.json"


def gcal_dir():
    """Credenciales OAuth (client.json + tokens). 700. En tests, FLOW_LEXA_DATA_DIR."""
    if os.environ.get("FLOW_LEXA_GCAL_DIR"):
        return Path(os.environ["FLOW_LEXA_GCAL_DIR"])
    return data_dir() / "gcal"


def llamadas_dir():
    return data_dir() / "llamadas"


def papelera_dir():
    return data_dir() / "papelera"


def cerebro_raiz():
    """Carpeta de Obsidian configurada, o None si no hay.

    Orden: FLOW_LEXA_CEREBRO (tests) > ajuste "cerebro_carpeta" > migración
    silenciosa de ~/cerebro si tiene .obsidian (se guarda el ajuste una vez).
    """
    if os.environ.get("FLOW_LEXA_CEREBRO"):
        return Path(os.environ["FLOW_LEXA_CEREBRO"])
    try:
        from flow_lexa import ajustes
        guardado = (ajustes.leer("cerebro_carpeta") or "").strip()
        if guardado:
            return Path(guardado).expanduser()
        if es_test():
            return None
        viejo = Path.home() / "cerebro"
        if (viejo / ".obsidian").is_dir():
            ajustes.guardar("cerebro_carpeta", str(viejo))
            return viejo
    except Exception:
        return None
    return None


def lexa_notas_dir():
    """Carpeta Lexa/ con Memoria.md y Charlas.md: dentro de Obsidian si hay, si no en los datos de la app."""
    r = cerebro_raiz()
    return (r if r else data_dir()) / "Lexa"


def cerebro_activo():
    return cerebro_raiz() is not None


def cerebro_inbox():
    r = cerebro_raiz()
    return r / "Inbox" if r else None


def cerebro_diario():
    r = cerebro_raiz()
    return r / "Diario" if r else None


def cerebro_dir():
    """Inbox (alias histórico de enviar_cerebro / notas nuevas). None sin carpeta."""
    return cerebro_inbox()


def hypr_estadisticas_path():
    """estadisticas.jsonl del dictado (solo lectura). En tests, FLOW_LEXA_*."""
    if os.environ.get("FLOW_LEXA_HYPR_ESTADISTICAS"):
        return Path(os.environ["FLOW_LEXA_HYPR_ESTADISTICAS"])
    if os.environ.get("FLOW_LEXA_ESTADISTICAS"):
        return Path(os.environ["FLOW_LEXA_ESTADISTICAS"])
    if os.environ.get("VOZ_ESTADISTICAS"):
        return Path(os.environ["VOZ_ESTADISTICAS"])
    # Misma ubicación XDG que historial/estadísticas del dictado
    return estadisticas_path()


def lexa_bot_uso_path():
    """~/.local/share/lexa-bot/uso.jsonl (gasto Anthropic). LEXA_BOT_DATA pisa."""
    if os.environ.get("LEXA_BOT_USO"):
        return Path(os.environ["LEXA_BOT_USO"])
    if os.environ.get("LEXA_BOT_DATA"):
        return Path(os.environ["LEXA_BOT_DATA"]) / "uso.jsonl"
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data) / "lexa-bot" / "uso.jsonl"


def gasto_legacy_path():
    """Contador diario viejo (solo lectura / migración). FLOW_LEXA_GASTO / VOZ_GASTO pisan."""
    if os.environ.get("FLOW_LEXA_GASTO"):
        return Path(os.environ["FLOW_LEXA_GASTO"])
    if os.environ.get("VOZ_GASTO"):
        return Path(os.environ["VOZ_GASTO"])
    cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(cache) / "voz" / ("gasto-" + "gem" + "ini")


def recording_status_path():
    if os.environ.get("FLOW_LEXA_RECORDING_STATUS"):
        return Path(os.environ["FLOW_LEXA_RECORDING_STATUS"])
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "hyprwhspr" / "recording_status"
    return Path.home() / ".config" / "hyprwhspr" / "recording_status"


def runtime_dir():
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    return Path(run) / "flow-lexa"


def hyprwhspr_venv_python():
    """Python del venv de hyprwhspr (trae onnx_asr). AUR/clon viejo: ~/.local/share/hyprwhspr/venv;
    instalador oficial nuevo (>=1.58): environments/backend-*, según current.json."""
    if os.environ.get("FLOW_LEXA_HYPRWHSPR_PYTHON"):
        return Path(os.environ["FLOW_LEXA_HYPRWHSPR_PYTHON"])
    base = Path.home() / ".local" / "share" / "hyprwhspr"
    viejo = base / "venv" / "bin" / "python"
    if viejo.exists():
        return viejo
    try:
        import json
        with open(base / "current.json", encoding="utf-8") as f:
            ruta = (json.load(f).get("backend") or {}).get("path")
        if ruta and (Path(ruta) / "bin" / "python").exists():
            return Path(ruta) / "bin" / "python"
    except (OSError, ValueError, AttributeError):
        pass
    return viejo


def gasto_path():
    """Preferir uso.jsonl; en tests FLOW_LEXA_GASTO puede ser un JSON diario legacy."""
    if os.environ.get("FLOW_LEXA_GASTO"):
        return Path(os.environ["FLOW_LEXA_GASTO"])
    if os.environ.get("VOZ_GASTO"):
        return Path(os.environ["VOZ_GASTO"])
    return lexa_bot_uso_path()


def voz_config():
    if os.environ.get("FLOW_LEXA_CONFIG"):
        return Path(os.environ["FLOW_LEXA_CONFIG"])
    if os.environ.get("VOZ_CONFIG"):
        return Path(os.environ["VOZ_CONFIG"])
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "voz" / "config.txt"
    return Path.home() / ".config" / "voz" / "config.txt"


def voz_log():
    """log.txt de Lexa (solo lectura). FLOW_LEXA_LOG / VOZ_LOG pisan."""
    if os.environ.get("FLOW_LEXA_LOG"):
        return Path(os.environ["FLOW_LEXA_LOG"])
    if os.environ.get("VOZ_LOG"):
        return Path(os.environ["VOZ_LOG"])
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "voz" / "log.txt"
    return Path.home() / ".config" / "voz" / "log.txt"


def gasto_log():
    """Log diario JSONL legacy (si existe). Preferir uso.jsonl."""
    if os.environ.get("FLOW_LEXA_GASTO_LOG"):
        return Path(os.environ["FLOW_LEXA_GASTO_LOG"])
    # Historial viejo al lado del archivo legacy
    return gasto_legacy_path().with_name(gasto_legacy_path().name + ".log")


def voz_pid_path():
    if os.environ.get("FLOW_LEXA_VOZ_PID"):
        return Path(os.environ["FLOW_LEXA_VOZ_PID"])
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    return Path(run) / "voz" / "voz.pid"


def modo_charla_lock():
    if os.environ.get("FLOW_LEXA_CHARLA_LOCK"):
        return Path(os.environ["FLOW_LEXA_CHARLA_LOCK"])
    if os.environ.get("VOZ_CHARLA_LOCK"):
        return Path(os.environ["VOZ_CHARLA_LOCK"])
    cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(cache) / "voz" / "modo-charla.lock"


def modo_charla_pid_path():
    if os.environ.get("FLOW_LEXA_CHARLA_PID"):
        return Path(os.environ["FLOW_LEXA_CHARLA_PID"])
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    return Path(run) / "voz" / "modo-charla.pid"


def voz_cache_dir():
    if os.environ.get("FLOW_LEXA_CACHE"):
        return Path(os.environ["FLOW_LEXA_CACHE"])
    cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(cache) / "voz"


def voz_config_dir():
    cfg = voz_config()
    return cfg.parent


def aprendidas_path():
    if os.environ.get("FLOW_LEXA_APRENDIDAS"):
        return Path(os.environ["FLOW_LEXA_APRENDIDAS"])
    return voz_config_dir() / "aprendidas.txt"


def charla_historial_path():
    if os.environ.get("FLOW_LEXA_CHARLA_HIST"):
        return Path(os.environ["FLOW_LEXA_CHARLA_HIST"])
    return voz_cache_dir() / "charla-historial.json"


def busquedas_count_path(dia=None):
    if os.environ.get("FLOW_LEXA_BUSQUEDAS_COUNT"):
        return Path(os.environ["FLOW_LEXA_BUSQUEDAS_COUNT"])
    d = dia or hoy()
    mes = d.isoformat()[:7] if hasattr(d, "isoformat") else str(d)[:7]
    return voz_cache_dir() / f"busquedas-{mes}.count"


def busquedas_uso_path():
    if os.environ.get("FLOW_LEXA_BUSQUEDAS_USO"):
        return Path(os.environ["FLOW_LEXA_BUSQUEDAS_USO"])
    return voz_cache_dir() / "busquedas-uso.log"


def progreso_path():
    if os.environ.get("FLOW_LEXA_PROGRESO"):
        return Path(os.environ["FLOW_LEXA_PROGRESO"])
    return runtime_dir() / "progreso.json"


def hoy():
    bruto = os.environ.get("FLOW_LEXA_HOY") or os.environ.get("VOZ_HOY")
    if bruto:
        return datetime.date.fromisoformat(bruto)
    return datetime.date.today()


def wl_copy_cmd():
    return os.environ.get("FLOW_LEXA_WL_COPY") or "wl-copy"


def _bajo(path, raiz):
    try:
        Path(path).resolve().relative_to(Path(raiz).resolve())
        return True
    except (ValueError, OSError):
        return False


def rutas_reales_prohibidas():
    """En tests, no escribir en HOME real (config, datos, clones viejos si existen)."""
    h = home_login()
    return (
        h / "hypr-dicta",
        h / "voz-lexa",
        h / "flow-lexa",
        h / "lexa-agente",
        h / ".config" / "hyprwhspr",
        h / ".config" / "voz",
        h / ".local" / "state" / "voz",
        h / ".local" / "share" / "flow-lexa",
        h / ".cache" / "voz",
        h / ".local" / "share" / "lexa-bot",
        h / "cerebro",
        h / "Documents",
        h / ".config" / "voz" / ".env",
    )


def es_ruta_real_protegida(path):
    p = Path(path)
    for raiz in rutas_reales_prohibidas():
        try:
            if p.resolve() == raiz.resolve() or _bajo(p, raiz):
                return True
        except OSError:
            if p == raiz or _bajo(p, raiz):
                return True
    return False


def exigir_escritura_ok(path):
    """En tests, aborta antes de tocar historial/config/repos reales."""
    if es_test() and es_ruta_real_protegida(path):
        raise RuntimeError(f"FLOW_LEXA_TEST: no escribo en ruta real {path}")


def raiz_config():
    """Carpeta de config de Lexa (por defecto ~/.config/voz).

    Orden: LEXA_CONFIG_DIR > FLOW_LEXA_CONFIG_DIR > VOZ_CONFIG_DIR > lo que ya
    resuelven voz_config()/XDG (FLOW_LEXA_CONFIG, VOZ_CONFIG, XDG_CONFIG_HOME).
    """
    for var in ("LEXA_CONFIG_DIR", "FLOW_LEXA_CONFIG_DIR", "VOZ_CONFIG_DIR"):
        if os.environ.get(var):
            return Path(os.environ[var])
    return voz_config_dir()


def raiz_estado():
    """Carpeta de estado (historial y estadísticas), ~/.local/state/voz por defecto."""
    return historial_path().parent


def archivos_config():
    """Nombre -> ruta de cada archivo de config de Lexa (solo rutas; no lee nada)."""
    raiz = raiz_config()
    nombres = ("config.txt", "comandos.txt", "diccionario.txt", "correcciones.txt",
               "aprendidas.txt", "contactos.txt", "sitios.txt", "snippets.txt", "estilos.txt")
    d = {n: raiz / n for n in nombres}
    d[".env"] = voz_env_path()
    return d


def rutas_lexa():
    """Lista (clave, descripción, Path) de todo lo que Lexa usa. Solo rutas."""
    r = [("config_dir", "carpeta de config", raiz_config())]
    for n, p in archivos_config().items():
        r.append((n, ".env (solo la ruta, nunca el contenido)" if n == ".env" else n, p))
    r += [
        ("hyprwhspr_config", "config de hyprwhspr", hyprwhspr_config()),
        ("datos", "datos de flow-lexa", data_dir()),
        ("base_datos", "base de datos", db_path()),
        ("estado", "estado de voz", raiz_estado()),
        ("historial", "historial de dictados", historial_path()),
        ("estadisticas", "estadísticas", estadisticas_path()),
        ("gasto_uso", "gasto de IA (uso.jsonl)", lexa_bot_uso_path()),
        ("log", "log de Lexa", voz_log()),
        ("cache", "caché de voz", voz_cache_dir()),
    ]
    return r
