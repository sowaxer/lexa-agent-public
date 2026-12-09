"""Arreglos de un clic para Ajustes > Sistema. Nunca sudo, nunca pide contraseñas.

Cada arreglo devuelve (ok, mensaje). Todo es inyectable (run, which, ...) para probar sin
tocar servicios reales. En modo prueba (FLOW_LEXA_TEST=1) sin inyectar nada no ejecuta nada.
"""
import grp
import os
import shutil
import subprocess
from pathlib import Path

from flow_lexa.paths import es_test, home_login, hyprwhspr_config
from flow_lexa import textos as tx

TIMEOUT_S = 25


def _run_real(cmd, timeout=TIMEOUT_S):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    return r.returncode, (r.stdout or "")


def _correr(run, cmd):
    """(rc, stdout). Cualquier excepción cuenta como fallo (rc 127)."""
    try:
        res = (run or _run_real)(cmd)
        if isinstance(res, tuple):
            return int(res[0]), str(res[1] if len(res) > 1 else "")
        rc = getattr(res, "returncode", res)
        return int(rc), str(getattr(res, "stdout", "") or "")
    except Exception:
        return 127, ""


def _bloqueado(run):
    return run is None and es_test()


def _sin_sudo(cmd):
    assert "sudo" not in cmd, "los arreglos nunca usan sudo"


def _unidad_existe(nombre, run):
    rc, _ = _correr(run, ["systemctl", "--user", "cat", nombre])
    return rc == 0


def _unidad_activa(nombre, run):
    rc, out = _correr(run, ["systemctl", "--user", "is-active", nombre])
    return rc == 0 and out.strip() in ("", "active")


def _usuario(run, cmd):
    _sin_sudo(cmd)
    return _correr(run, cmd)


def _grupos_real():
    try:
        return {grp.getgrgid(g).gr_name for g in os.getgroups()}
    except (KeyError, OSError):
        return set()


def arreglar_hyprwhspr(run=None, which=None, config_fn=None, script_fn=None):
    if _bloqueado(run):
        return False, tx.ARR_NO_EN_TEST
    which = which or shutil.which
    cfg = Path((config_fn or hyprwhspr_config)())
    hay_unidad = _unidad_existe("hyprwhspr", run)
    if not which("hyprwhspr") and not hay_unidad:
        return False, tx.ARR_HW_NO_INSTALADO.format(cmd=__import__("flow_lexa.distro", fromlist=["x"]).comando_hyprwhspr())
    msgs = []
    if not cfg.is_file():
        script = (script_fn or _script_config)()
        if not script:
            return False, tx.ARR_HW_CONFIG_FALLO
        rc, _ = _usuario(run, [str(script)])
        if rc != 0:
            return False, tx.ARR_HW_CONFIG_FALLO
        msgs.append(tx.ARR_HW_CONFIG_OK)
    if not hay_unidad:
        return False, " ".join(msgs + [tx.ARR_HW_SIN_SERVICIO])
    if _unidad_activa("hyprwhspr", run) and not msgs:
        return True, tx.ARR_HW_YA_OK
    rc, _ = _usuario(run, ["systemctl", "--user", "restart", "hyprwhspr"])
    if rc != 0:
        return False, " ".join(msgs + [tx.ARR_HW_REINICIO_FALLO])
    return True, " ".join(msgs + [tx.ARR_HW_REINICIADO])


def _script_config():
    for p in (home_login() / ".local" / "bin" / "voz-hyprwhspr-config",
              Path(__file__).resolve().parents[2] / "dictation" / "bin" / "voz-hyprwhspr-config"):
        if p.is_file():
            return p
    return None


def arreglar_atajos(instalar_fn=None, archivos_fn=None):
    if instalar_fn is None and es_test():
        return False, tx.ARR_NO_EN_TEST
    from flow_lexa import atajos_hypr
    try:
        antes = atajos_hypr.tiene_include((archivos_fn or atajos_hypr.archivos_config)())
        salidas = []
        rc = (instalar_fn or atajos_hypr.instalar)(out=salidas.append)
        despues = atajos_hypr.tiene_include((archivos_fn or atajos_hypr.archivos_config)())
    except Exception:
        return False, tx.ARR_ATAJOS_FALLO
    if rc not in (0, None):
        return False, tx.ARR_ATAJOS_FALLO
    if despues and antes:
        return True, tx.ARR_ATAJOS_YA
    if despues:
        return True, tx.ARR_ATAJOS_OK
    try:
        from flow_lexa import atajos_escritorio
        if atajos_escritorio.tiene_actual():
            return True, tx.ARR_ATAJOS_OK
    except Exception:
        pass
    # sin include: o ya eran del usuario o no hay config de Hyprland
    return False, (salidas[-1] if salidas else tx.ARR_ATAJOS_FALLO)


def arreglar_microfono(run=None):
    if _bloqueado(run):
        return False, tx.ARR_NO_EN_TEST
    rc, _ = _usuario(run, ["systemctl", "--user", "restart", "pipewire", "pipewire-pulse", "wireplumber"])
    return (True, tx.ARR_MIC_OK) if rc == 0 else (False, tx.ARR_MIC_FALLO)


def arreglar_ydotool(run=None, which=None, grupos_fn=None):
    if _bloqueado(run):
        return False, tx.ARR_NO_EN_TEST
    which = which or shutil.which
    if not which("ydotool"):
        return False, tx.ARR_YD_NO_INSTALADO
    en_grupo = "input" in (grupos_fn or _grupos_real)()
    hay_unidad = _unidad_existe("ydotool", run)
    msg, ok = [], True
    if not hay_unidad:
        ok = False
        msg.append(tx.ARR_YD_SIN_SERVICIO)
    elif _unidad_activa("ydotool", run):
        msg.append(tx.ARR_YD_YA_OK)
    else:
        rc, _ = _usuario(run, ["systemctl", "--user", "enable", "--now", "ydotool"])
        ok = rc == 0
        msg.append(tx.ARR_YD_OK if ok else tx.ARR_YD_FALLO)
    if not en_grupo:
        ok = False
        msg.append(tx.ARR_YD_GRUPO)
    return ok, " ".join(msg)


def arreglar_piper(which=None):
    which = which or shutil.which
    if which("piper") or which("voz-hablar"):
        return True, tx.ARR_PIPER_YA
    return False, tx.ARR_PIPER


def arreglar_modelo_local(run=None):
    """Baja el modelo de transcripción local (~670 MB). Solo cuando el usuario lo pide."""
    from flow_lexa import transcribir
    if transcribir.modelo_local_listo():
        return True, tx.ARR_MODELO_YA
    if run is None and es_test():
        return False, tx.ARR_NO_EN_TEST
    return transcribir.bajar_modelo_local(run=run)


# id de arreglo -> (función, ¿se arregla solo?)
ARREGLOS = {
    "hyprwhspr": (arreglar_hyprwhspr, True),
    "atajos": (arreglar_atajos, True),
    "microfono": (arreglar_microfono, True),
    "ydotool": (arreglar_ydotool, True),
    "piper": (arreglar_piper, False),
    "modelo_local": (arreglar_modelo_local, True),
}


def es_automatico(arreglo_id):
    return bool(ARREGLOS.get(arreglo_id, (None, False))[1])


def ejecutar(arreglo_id, **kw):
    f = ARREGLOS.get(arreglo_id)
    if not f:
        return False, tx.ARR_SIN_ARREGLO
    try:
        return f[0](**kw)
    except Exception as e:
        return False, tx.ARR_ERROR.format(err=type(e).__name__)


def ejecutar_todo(filas, **kw):
    """Corre los arreglos automáticos de las filas no verdes. Devuelve (ok, mal, mensaje)."""
    ok = mal = 0
    vistos = set()
    for f in filas:
        a = f.get("arreglo")
        if f.get("estado") == "verde" or not a or a in vistos or not es_automatico(a):
            continue
        vistos.add(a)
        if ejecutar(a, **kw)[0]:
            ok += 1
        else:
            mal += 1
    if not vistos:
        return 0, 0, tx.ARREGLAR_NADA
    return ok, mal, tx.ARR_TODO_RESUMEN.format(ok=ok, mal=mal)
