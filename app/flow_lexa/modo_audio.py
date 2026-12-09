"""Estado compartido entre dictado, grabación de llamada y Lexa (F12).

Archivo JSON en XDG_RUNTIME_DIR (o FLOW_LEXA_MODO_AUDIO). Locks por PID:
si el proceso murió, se limpia solo. Reglas (ver docs/convivencia.md):

- llamada + dictado: ambos OK (PipeWire); la píldora muestra las dos.
- dictado + F12: Lexa espera (hasta ESPERA_DICTADO_S) o avisa y no arranca.
- llamada + F12: Lexa OK; su audio se marca (no cuenta como la otra persona).
- dos dictados o dos grabaciones: imposible, aviso amable.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from flow_lexa import textos as tx

ESPERA_DICTADO_S = 3.0

MODO_DICTADO = "dictado"
MODO_LLAMADA = "llamada"
MODO_LEXA = "lexa"

FASE_ESCUCHANDO = "escuchando"
FASE_PENSANDO = "pensando"
FASE_HABLANDO = "hablando"

AVISO_DOS_DICTADOS = tx.AVISO_YA_DICTANDO
AVISO_DOS_LLAMADAS = tx.AVISO_LOCK
AVISO_DOS_LEXA = tx.AVISO_LEXA_ESCUCHA
AVISO_DICTADO_ACTIVO = (
    tx.AVISO_DICTANDO
)

# Decisión documentada: F12 no corta el dictado; espera y si sigue, avisa.
POLITICA_F12_CON_DICTADO = "esperar"


def estado_path():
    env = (os.environ.get("FLOW_LEXA_MODO_AUDIO") or "").strip()
    if env:
        return Path(env)
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    return Path(run) / "lexa-modo-audio.json"


def _vivo(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _leer_bruto():
    path = estado_path()
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return {"modos": {}, "lexa_marcas": []}
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return {"modos": {}, "lexa_marcas": []}
    if not isinstance(data, dict):
        return {"modos": {}, "lexa_marcas": []}
    data.setdefault("modos", {})
    data.setdefault("lexa_marcas", [])
    if not isinstance(data["modos"], dict):
        data["modos"] = {}
    if not isinstance(data["lexa_marcas"], list):
        data["lexa_marcas"] = []
    return data


def _escribir(data):
    path = estado_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    tmp.write_text(payload + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)
    return path


def limpiar_muertos(data=None):
    """Quita modos cuyo PID ya no vive. Devuelve el dict limpio."""
    data = dict(data or _leer_bruto())
    modos = dict(data.get("modos") or {})
    cambiado = False
    for k, info in list(modos.items()):
        if not isinstance(info, dict):
            modos.pop(k, None)
            cambiado = True
            continue
        pid = info.get("pid")
        if not _vivo(pid):
            modos.pop(k, None)
            cambiado = True
    data["modos"] = modos
    if cambiado:
        _escribir(data)
    return data


def leer():
    """Estado vivo (limpia locks viejos)."""
    return limpiar_muertos()


def activo(modo):
    data = leer()
    info = (data.get("modos") or {}).get(modo)
    return info if isinstance(info, dict) else None


def dictando():
    return activo(MODO_DICTADO) is not None


def puede_tomar(modo, pid=None):
    """(ok, aviso). Dos del mismo modo = no. Dictado+llamada = sí. Lexa+dictado = no."""
    data = leer()
    modos = data.get("modos") or {}
    pid = int(pid or os.getpid())
    actual = modos.get(modo)
    if isinstance(actual, dict) and _vivo(actual.get("pid")):
        if int(actual.get("pid") or 0) == pid:
            return True, ""
        if modo == MODO_DICTADO:
            return False, AVISO_DOS_DICTADOS
        if modo == MODO_LLAMADA:
            return False, AVISO_DOS_LLAMADAS
        if modo == MODO_LEXA:
            return False, AVISO_DOS_LEXA
        return False, tx.AVISO_OTRA_SESION
    if modo == MODO_LEXA and MODO_DICTADO in modos:
        return False, AVISO_DICTADO_ACTIVO
    return True, ""


def tomar(modo, pid=None, fase=None, extra=None):
    """Registra el modo. Lanza ValueError con aviso amable si no se puede."""
    modo = str(modo or "").strip()
    if modo not in (MODO_DICTADO, MODO_LLAMADA, MODO_LEXA):
        raise ValueError(f"modo desconocido: {modo}")
    pid = int(pid or os.getpid())
    ok, aviso = puede_tomar(modo, pid=pid)
    if not ok:
        raise ValueError(aviso)
    data = leer()
    info = {
        "pid": pid,
        "desde": time.time(),
    }
    if fase:
        info["fase"] = str(fase)
    if isinstance(extra, dict):
        for k, v in extra.items():
            if k in ("pid", "desde"):
                continue
            info[k] = v
    data.setdefault("modos", {})[modo] = info
    _escribir(data)
    return info


def actualizar_fase(fase, pid=None):
    """Actualiza la fase de Lexa (escuchando/pensando/hablando)."""
    data = leer()
    info = (data.get("modos") or {}).get(MODO_LEXA)
    if not isinstance(info, dict):
        return None
    pid = int(pid or os.getpid())
    if int(info.get("pid") or 0) not in (0, pid) and _vivo(info.get("pid")):
        return None
    info["fase"] = str(fase or FASE_ESCUCHANDO)
    info["pid"] = pid
    data["modos"][MODO_LEXA] = info
    _escribir(data)
    return info


def soltar(modo, pid=None):
    """Libera el modo si el PID coincide (o si el PID murió)."""
    data = leer()
    modos = data.get("modos") or {}
    info = modos.get(modo)
    if not isinstance(info, dict):
        return False
    pid_mio = int(pid or os.getpid())
    pid_reg = int(info.get("pid") or 0)
    if pid_reg and pid_reg != pid_mio and _vivo(pid_reg):
        return False
    modos.pop(modo, None)
    data["modos"] = modos
    _escribir(data)
    return True


def marcar_lexa_en_llamada(inicio=None, fin=None):
    """Marca un tramo donde Lexa habló/escuchó durante una llamada (para la transcripción)."""
    data = leer()
    marcas = list(data.get("lexa_marcas") or [])
    t0 = float(inicio if inicio is not None else time.time())
    t1 = float(fin if fin is not None else t0)
    marcas.append({"inicio": t0, "fin": t1})
    # conservar últimas 200
    data["lexa_marcas"] = marcas[-200:]
    _escribir(data)
    return data["lexa_marcas"][-1]


def marcas_lexa(desde=None):
    data = leer()
    marcas = list(data.get("lexa_marcas") or [])
    if desde is None:
        return marcas
    try:
        desde = float(desde)
    except (TypeError, ValueError):
        return marcas
    return [m for m in marcas if float(m.get("fin") or 0) >= desde]


def resumen_ui():
    """Texto único para píldora y app: lista de modos activos."""
    data = leer()
    modos = data.get("modos") or {}
    partes = []
    if MODO_LLAMADA in modos:
        partes.append(tx.ESTADO_GRABANDO)
    if MODO_DICTADO in modos:
        partes.append(tx.ESTADO_DICTANDO)
    lex = modos.get(MODO_LEXA)
    if isinstance(lex, dict):
        fase = (lex.get("fase") or FASE_ESCUCHANDO).lower()
        if fase == FASE_PENSANDO:
            partes.append(tx.ESTADO_PENSANDO)
        elif fase == FASE_HABLANDO:
            partes.append(tx.ESTADO_HABLANDO)
        else:
            partes.append(tx.ESTADO_ESCUCHANDO)
    if not partes:
        return {"clave": "inactivo", "texto": "Listo", "partes": []}
    texto = " · ".join(partes)
    if MODO_LEXA in modos and (modos[MODO_LEXA].get("fase") or "") == FASE_PENSANDO:
        clave = "pensando"
    elif partes:
        clave = "activo"
    else:
        clave = "inactivo"
    return {"clave": clave, "texto": texto, "partes": partes}


def _marca_tiempo(seg):
    t = max(0, int(seg))
    h, m = divmod(t, 3600)
    if h:
        return f"{h}:{m // 60:02d}:{t % 60:02d}"
    return f"{t // 60}:{t % 60:02d}"


def texto_pildora_combo(elapsed=0, aviso_seg=0):
    """Título de la píldora unificado (llamada + otros modos). Sin importar pildora."""
    try:
        elapsed = float(elapsed or 0)
        aviso_seg = float(aviso_seg or 0)
    except (TypeError, ValueError):
        elapsed, aviso_seg = 0.0, 0.0
    marca = _marca_tiempo(elapsed)
    if aviso_seg > 0 and elapsed >= aviso_seg:
        h = max(1, int(round(aviso_seg / 3600.0)))
        base = tx.LLEVAS_H_MARCA.format(h=h, marca=marca)
    else:
        base = tx.GRABANDO_MARCA.format(marca=marca)
    r = resumen_ui()
    extras = [p for p in r["partes"] if p != "Grabando"]
    if not extras:
        return base
    if " · " in base:
        cabeza, cola = base.rsplit(" · ", 1)
        return f"{cabeza} · {' · '.join(extras)} · {cola}"
    return f"{base} · {' · '.join(extras)}"


def esperar_dictado(timeout_s=None):
    """Espera a que termine el dictado. True si quedó libre."""
    timeout_s = float(timeout_s if timeout_s is not None else ESPERA_DICTADO_S)
    fin = time.monotonic() + max(0.0, timeout_s)
    while time.monotonic() < fin:
        if not dictando():
            # también respetar recording_status de hyprwhspr
            if not _hypr_grabando():
                return True
        time.sleep(0.25)
    return not dictando() and not _hypr_grabando()


def _hypr_grabando():
    try:
        from flow_lexa.paths import recording_status_path
        t = recording_status_path().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return t.strip().lower() in ("true", "1", "yes", "grabando")


def sync_desde_externos():
    """Sincroniza con recording_status / grabador.pid / voz.pid sin pisar locks vivos."""
    data = leer()
    modos = dict(data.get("modos") or {})
    # dictado
    if _hypr_grabando():
        if MODO_DICTADO not in modos:
            modos[MODO_DICTADO] = {
                "pid": os.getpid(),
                "desde": time.time(),
                "externo": True,
            }
    else:
        info = modos.get(MODO_DICTADO)
        if isinstance(info, dict) and info.get("externo") and not _vivo(info.get("pid")):
            modos.pop(MODO_DICTADO, None)
        elif isinstance(info, dict) and info.get("externo") and not _hypr_grabando():
            modos.pop(MODO_DICTADO, None)
    # llamada
    try:
        from flow_lexa import grabador
        if grabador.esta_grabando():
            if MODO_LLAMADA not in modos:
                pid = grabador.leer_pid() or os.getpid()
                modos[MODO_LLAMADA] = {"pid": pid, "desde": time.time(), "externo": True}
        else:
            info = modos.get(MODO_LLAMADA)
            if isinstance(info, dict) and info.get("externo"):
                modos.pop(MODO_LLAMADA, None)
    except Exception:
        pass
    # lexa
    try:
        from flow_lexa.paths import voz_pid_path
        bruto = voz_pid_path().read_text(encoding="utf-8", errors="replace").strip()
        pid = int(bruto.split()[0])
        if _vivo(pid):
            if MODO_LEXA not in modos:
                modos[MODO_LEXA] = {
                    "pid": pid, "desde": time.time(),
                    "fase": FASE_ESCUCHANDO, "externo": True,
                }
        else:
            info = modos.get(MODO_LEXA)
            if isinstance(info, dict) and info.get("externo"):
                modos.pop(MODO_LEXA, None)
    except (OSError, ValueError, IndexError):
        info = modos.get(MODO_LEXA)
        if isinstance(info, dict) and info.get("externo") and not _vivo(info.get("pid")):
            modos.pop(MODO_LEXA, None)
    data["modos"] = modos
    _escribir(data)
    return data
