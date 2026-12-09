"""Ajustes de flow-lexa en SQLite (ics, plantilla, calendario)."""
import os

from flow_lexa.store import conectar

DEFAULTS = {
    "ics_path": "",
    "plantilla_default": "reunion",
    "papelera_dias": "7",
    "reducir_movimiento": "0",
    "llamada_max_horas": "4",
    "llamada_aviso_horas": "2",
    "ics_hosts": "",
    "recordatorio_sonido": "1",
    "modo_silencio": "0",
    "tema": "sistema",
    "idioma": "",
    "atajos_json": "{}",
    "groq_usd_hora": "0.04",
    "groq_tope_usd": "2",
    "tecla_lexa": "F12",
    "tecla_dictado": "",
    "tecla_dictar": "",
    "confirmar_cerebro": "1",
    "cerebro_carpeta": "",
    "plantillas_propias": "[]",
    "gcal_calendarios": "[]",
    "gcal_escritura": "primary",
    "gcal_parser_ia": "0",
    "gcal_resumen_activo": "1",
    "gcal_resumen_hora": "08:00",
    "gcal_resumen_voz": "0",
    "tareas_calendario_auto": "1",
    "avisar_actualizacion": "1",
    "resumir_llamadas_auto": "0",
}


def leer(clave, default=None, path=None):
    clave = str(clave or "")
    if default is None:
        default = DEFAULTS.get(clave, "")
    with conectar(path) as conn:
        row = conn.execute(
            "SELECT valor FROM ajustes WHERE clave = ?", (clave,)
        ).fetchone()
    if row is None or row["valor"] is None:
        return default
    return row["valor"]


def guardar(clave, valor, path=None):
    clave = str(clave or "").strip()
    if not clave:
        raise ValueError("clave vacía")
    valor = "" if valor is None else str(valor)
    with conectar(path) as conn:
        conn.execute(
            "INSERT INTO ajustes (clave, valor) VALUES (?, ?) "
            "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
            (clave, valor),
        )
        conn.commit()
    return valor


def proveedor(path=None):
    """Proveedor de IA elegido ("" si no hay ninguno). Se deja la función por llamadas viejas."""
    try:
        from flow_lexa import claves
        return claves.leer_ia()["proveedor"]
    except Exception:
        return ""


def plantilla_default(path=None):
    v = (os.environ.get("FLOW_LEXA_PLANTILLA") or leer("plantilla_default", path=path) or "reunion")
    from flow_lexa.resumen import clave_plantilla
    k = clave_plantilla(v)
    if k == "personalizada":
        return "reunion"
    return k


def confirmar_cerebro(path=None):
    env = os.environ.get("FLOW_LEXA_CONFIRMAR_CEREBRO")
    if env is not None and str(env).strip() != "":
        v = env
    else:
        v = leer("confirmar_cerebro", path=path)
        if v is None or str(v).strip() == "":
            v = "1"
    return str(v).strip().lower() not in ("0", "false", "no", "off")


def reducir_movimiento(path=None):
    env = os.environ.get("FLOW_LEXA_REDUCIR_MOVIMIENTO")
    if env is not None and str(env).strip() != "":
        v = env
    else:
        v = leer("reducir_movimiento", path=path) or "0"
    return str(v).strip().lower() in ("1", "true", "si", "sí", "yes", "on")


def _horas(clave, default, env_clave, path=None):
    env = os.environ.get(env_clave)
    bruto = env if env is not None and str(env).strip() != "" else leer(clave, path=path)
    try:
        n = float(str(bruto or default).replace(",", ".").strip())
    except (TypeError, ValueError):
        n = float(default)
    if n < 0:
        n = float(default)
    return n


def llamada_max_horas(path=None):
    """0 = sin tope. Defecto 4 h."""
    return _horas("llamada_max_horas", 4, "FLOW_LEXA_MAX_HORAS", path=path)


def llamada_aviso_horas(path=None):
    """Aviso en la píldora. Defecto 2 h."""
    return _horas("llamada_aviso_horas", 2, "FLOW_LEXA_AVISO_HORAS", path=path)


def sonido_recordatorio(path=None):
    env = os.environ.get("FLOW_LEXA_SONIDO")
    if env is not None and str(env).strip() != "":
        v = env
    else:
        v = leer("recordatorio_sonido", path=path) or "1"
    return str(v).strip().lower() not in ("0", "false", "no", "off")


def modo_silencio(path=None):
    """No molestar: sin sonido ni avisos hablados."""
    return _flag("modo_silencio", "FLOW_LEXA_SILENCIO", "0", path=path)


def avisos_automaticos(path=None):
    """Recordatorios, avisos de eventos y resumen del día salen solos. Apagado por defecto: Lexa avisa solo si se lo pedís."""
    return _flag("avisos_automaticos", "FLOW_LEXA_AVISOS_AUTO", "0", path=path)


def tema(path=None):
    """sistema | claro | oscuro."""
    env = os.environ.get("FLOW_LEXA_TEMA")
    bruto = env if env is not None and str(env).strip() != "" else leer("tema", path=path)
    v = str(bruto or "sistema").strip().lower()
    if v in ("claro", "light"):
        return "claro"
    if v in ("oscuro", "dark"):
        return "oscuro"
    return "sistema"


def _flag(clave, env_clave, default="0", path=None):
    env = os.environ.get(env_clave)
    if env is not None and str(env).strip() != "":
        v = env
    else:
        v = leer(clave, path=path)
        if v is None or str(v).strip() == "":
            v = default
    return str(v).strip().lower() not in ("0", "false", "no", "off")


def gcal_parser_ia(path=None):
    return _flag("gcal_parser_ia", "FLOW_LEXA_GCAL_PARSER_IA", "0", path=path)


def gcal_resumen_activo(path=None):
    return _flag("gcal_resumen_activo", "FLOW_LEXA_GCAL_RESUMEN", "1", path=path)


def gcal_resumen_voz(path=None):
    return _flag("gcal_resumen_voz", "FLOW_LEXA_GCAL_RESUMEN_VOZ", "0", path=path)


def gcal_resumen_hora(path=None):
    env = os.environ.get("FLOW_LEXA_GCAL_RESUMEN_HORA")
    bruto = env if env is not None and str(env).strip() != "" else leer(
        "gcal_resumen_hora", path=path
    )
    s = str(bruto or "08:00").strip().replace(".", ":")
    partes = s.split(":")
    try:
        h = int(partes[0])
        m = int(partes[1]) if len(partes) > 1 else 0
    except (TypeError, ValueError):
        return 8, 0
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return 8, 0
    return h, m


def tareas_calendario_auto(path=None):
    """Si es 1, toda tarea con hora va sola al calendario (alerta en el celular)."""
    return str(leer("tareas_calendario_auto", path=path)) != "0"


def resumir_llamadas_auto(path=None):
    """Mandar la transcripción a la IA apenas termina la llamada. Apagado por defecto:
    la llamada queda transcripta y el resumen se pide con «Resumir con Lexa»."""
    return _flag("resumir_llamadas_auto", "FLOW_LEXA_RESUMIR_AUTO", "0", path=path)


def avisar_actualizacion(path=None):
    """Avisar cuando haya una versión nueva de Lexa. Prendido por defecto."""
    return _flag("avisar_actualizacion", "FLOW_LEXA_AVISAR_ACTUALIZACION", "1", path=path)
