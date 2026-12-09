"""Primer arranque guiado. Marca en el directorio de datos.

Solo la primera vez. Se puede saltear y reabrir desde Ajustes.
"""
import os
from pathlib import Path

from flow_lexa.paths import data_dir

MARCA = "primer_arranque_hecho"
# "dictado" va después de "microfono": primero se confirma que hay micrófono y
# después se prueba el dictado de punta a punta (mic → hyprwhspr → texto).
PASOS = ("idioma", "sistema", "claves", "gcal", "obsidian", "teclas", "microfono", "dictado")
COMANDO_HYPRWHSPR = __import__("flow_lexa.distro", fromlist=["x"]).comando_hyprwhspr()  # según la distro
RESUMEN = "resumen"   # pantalla final, después del último paso
URL_CLAVE_ANTHROPIC = "https://console.anthropic.com/settings/keys"
URL_CLAVE_GROQ = "https://console.groq.com/keys"
URL_CLAVE_XAI = "https://console.x.ai"


def marca_path(path=None):
    return Path(path or data_dir()) / MARCA


def ya_completo(path=None):
    """True si el usuario ya pasó o salteó el guiado."""
    try:
        return marca_path(path).is_file()
    except OSError:
        return False


def marcar_completo(path=None):
    p = marca_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("1\n", encoding="utf-8")
    try:
        import os
        os.chmod(p, 0o600)
    except OSError:
        pass
    return p


def debe_mostrar(path=None, forzar=False):
    if forzar:
        return True
    if os_env_forzar():
        return True
    return not ya_completo(path)


def os_env_forzar():
    import os
    return os.environ.get("FLOW_LEXA_ARRANQUE") == "1"


def resetear(path=None):
    """Quita la marca (para reabrir desde Ajustes)."""
    p = marca_path(path)
    try:
        if p.is_file():
            p.unlink()
            return True
    except OSError:
        return False
    return False


def _escritorio(env):
    """(id, nombre) del escritorio según el entorno. id '' si no se sabe."""
    if env.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "hyprland", "Hyprland"
    crudo = (env.get("XDG_CURRENT_DESKTOP") or env.get("XDG_SESSION_DESKTOP") or "").strip()
    if not crudo:
        return "", ""
    # "ubuntu:GNOME" -> el último componente conocido; si no, el primero
    partes = [x for x in crudo.replace(";", ":").split(":") if x]
    conocidos = {
        "hyprland": "Hyprland", "gnome": "GNOME", "kde": "KDE Plasma",
        "plasma": "KDE Plasma", "xfce": "XFCE", "sway": "Sway", "cinnamon": "Cinnamon",
        "mate": "MATE", "lxqt": "LXQt", "budgie": "Budgie", "pantheon": "Pantheon",
        "cosmic": "COSMIC", "x-cinnamon": "Cinnamon",
    }
    for x in reversed(partes):
        if x.lower() in conocidos:
            nombre = conocidos[x.lower()]
            return nombre.lower().split()[0], nombre
    return partes[0].lower(), partes[0]


def detectar_sistema(env=None, hyprwhspr_fn=None, microfono_fn=None):
    """Qué anda en esta compu. Nunca falla: sin datos devuelve lo que pudo.

    Devuelve dict: escritorio, nombre, hyprwhspr, microfono, f12, dictado, mensaje, mic_mensaje.
    """
    from flow_lexa import textos as tx
    from flow_lexa import estado_sistema
    env = os.environ if env is None else env
    esc, nombre = _escritorio(env)
    try:
        if hyprwhspr_fn is not None:
            hw = bool(hyprwhspr_fn())
        else:
            hw = estado_sistema.chequear_hyprwhspr().get("estado") == estado_sistema.OK
    except Exception:
        hw = False
    try:
        if microfono_fn is not None:
            mic = bool(microfono_fn())
        else:
            mic = estado_sistema.chequear_microfono().get("estado") == estado_sistema.OK
    except Exception:
        mic = False
    es_hypr = esc == "hyprland"
    f12 = es_hypr
    dictado = es_hypr and hw
    if es_hypr and hw:
        msg = tx.SISTEMA_HYPR_OK.format(escritorio=nombre)
    elif es_hypr:
        msg = tx.SISTEMA_HYPR_SIN_HW.format(escritorio=nombre)
    elif nombre:
        msg = tx.SISTEMA_OTRO.format(escritorio=nombre)
    else:
        msg = tx.SISTEMA_DESCONOCIDO
    return {
        "escritorio": esc, "nombre": nombre, "hyprwhspr": hw, "microfono": mic,
        "f12": f12, "dictado": dictado, "mensaje": msg,
        "mic_mensaje": tx.SISTEMA_MIC_SI if mic else tx.SISTEMA_MIC_NO,
    }


def hyprwhspr_instalado(which=None, unidad_fn=None):
    """True si hyprwhspr está instalado (binario en PATH o unidad de usuario).

    Distinto de `detectar_sistema()["hyprwhspr"]`, que dice si el servicio está ACTIVO.
    """
    import shutil
    which = which or shutil.which
    try:
        if which("hyprwhspr"):
            return True
    except Exception:
        pass
    try:
        if unidad_fn is not None:
            return bool(unidad_fn())
        from flow_lexa import arreglar
        return bool(arreglar._unidad_existe("hyprwhspr", None))
    except Exception:
        return False


def teclas_dictado(dictado=None, lexa=None):
    """(tecla de dictar, tecla para hablar con Lexa) como texto para la UI."""
    from flow_lexa import tecla_lexa
    if dictado is None:
        try:
            propia = tecla_lexa.etiqueta_dictar() if tecla_lexa.leer_dictar() else ""
            if propia:
                dictado = propia
            elif os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
                from flow_lexa import atajos_hypr
                eleccion = atajos_hypr.elegir_dictado()
                # La tecla Copilot llega a Hyprland como SUPER+SHIFT+code:201: en la UI va su nombre.
                dictado = "Copilot" if eleccion == "copilot" else atajos_hypr.etiqueta_dictado(eleccion)
            else:
                dictado = tecla_lexa.etiqueta_dictar()   # fuera de Hyprland: Super+Alt+D salvo que la cambies
        except Exception:
            dictado = "Super+Alt+D"
    try:
        if lexa is None:
            lexa = tecla_lexa.etiqueta()
    except Exception:
        lexa = "F12"
    return dictado, lexa


def estado_dictado(instalado=None, activo=None):
    """'falta' (no instalado) | 'apagado' (instalado, servicio inactivo) | 'ok'."""
    if instalado is None:
        instalado = hyprwhspr_instalado()
    if not instalado:
        return "falta"
    if activo is None:
        try:
            activo = detectar_sistema().get("hyprwhspr")
        except Exception:
            activo = False
    return "ok" if activo else "apagado"


def probar_clave(tipo, valor):
    """Valida una clave con la red. BLOQUEA: llamar siempre desde un hilo.

    Devuelve claves.OK / INVALIDA / SIN_RED.
    """
    from flow_lexa import claves
    try:
        if tipo == "groq":
            return claves.probar_groq(valor)
        if tipo == "xai":
            return claves.probar_xai(valor)
        return claves.probar_ia(tipo, valor) if tipo != "anthropic" else claves.probar_anthropic(valor)
    except Exception:
        return claves.SIN_RED


def resumen_lineas(estado):
    """Lista de (etiqueta, valor) de lo configurado. `estado` es un dict simple."""
    from flow_lexa import textos as tx
    si, no = tx.ARRANQUE_RES_SI, tx.ARRANQUE_RES_NO
    idioma = tx.IDIOMA_APP_EN if estado.get("idioma") == "en" else tx.IDIOMA_APP_ES
    return [
        (tx.ARRANQUE_P_IDIOMA, idioma),
        (tx.IA_TIT, si if (estado.get("ia") or estado.get("anthropic")) else no),
        (tx.CLAVES_GROQ, si if estado.get("groq") else no),
        (tx.CLAVES_GCAL, si if estado.get("gcal") else no),
        (tx.OBSIDIAN_CARPETA, estado.get("obsidian") or no),
        (tx.ARRANQUE_P_MIC, si if estado.get("microfono") else no),
        (tx.ARRANQUE_P_DICTADO, si if estado.get("dictado") else no),
    ]
