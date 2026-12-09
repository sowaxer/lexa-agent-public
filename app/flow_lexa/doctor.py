"""lexa doctor: diagnóstico de solo lectura. Junta lo que ya miran estado_sistema.py (filas de
Ajustes > Sistema), lexa-chequeo (servicios, audio) y arreglar.py (--arreglar = botón Arreglar).

Nunca sudo, nunca imprime claves. Todo es inyectable para probar sin tocar el sistema real.
Estados: ok / aviso / falta. Código de salida: 0 si no falta nada, 1 si falta algo.
"""
import json
import os
import shutil
import subprocess
import sys

from flow_lexa import arreglar, estado_sistema, paths
from flow_lexa import textos as tx

OK, AVISO, FALTA = "ok", "aviso", "falta"
_DE_FILA = {estado_sistema.OK: OK, estado_sistema.AVISO: AVISO, estado_sistema.MAL: FALTA}

# Si falta el programa, la acción concreta (pacman/paru) en vez del comando genérico.
from flow_lexa import distro  # noqa: E402

_INSTALAR = {  # (programa, comando según la distro; se calcula con el mismo which que el chequeo)
    "hyprwhspr": ("hyprwhspr", lambda w: distro.comando_hyprwhspr(w)),
    "ydotool": ("ydotool", lambda w: distro.comando_instalar("ydotool", w) + "   # (lo corrés vos; Lexa no usa sudo)"),
}


def _which(nombre, which_fn=None):
    try:
        return (which_fn or shutil.which)(nombre)
    except Exception:
        return None


def _item(id_, nombre, estado, detalle="", accion=None, arreglo=None):
    return {"id": id_, "nombre": nombre, "estado": estado, "detalle": detalle or "",
            "accion": accion, "arreglo": arreglo}


def _de_filas(filas, which_fn=None):
    out = []
    for f in filas:
        estado = _DE_FILA.get(f.get("estado"), AVISO)
        accion = None if estado == OK else f.get("comando")
        inst = _INSTALAR.get(f.get("id"))
        if estado != OK and inst and not _which(inst[0], which_fn):
            accion = inst[1](which_fn)
        out.append(_item(f.get("id", "?"), f.get("nombre", f.get("id", "?")), estado,
                         f.get("detalle", ""), accion, f.get("arreglo")))
    return out


def _audio_real():
    """(mic, salida) como lexa-chequeo / voz-chequeo-audio: 'ok' | 'mute' | 'cero' | None sin wpctl."""
    def estado(destino):
        try:
            t = subprocess.run(["wpctl", "get-volume", destino], capture_output=True,
                               text=True, timeout=4, check=False).stdout
        except (OSError, subprocess.SubprocessError):
            return None
        if "MUTED" in t:
            return "mute"
        return "cero" if t.strip().startswith("Volume: 0.00") else "ok"
    return estado("@DEFAULT_AUDIO_SOURCE@"), estado("@DEFAULT_AUDIO_SINK@")


def _chequeos_audio(audio_fn):
    mic, salida = (audio_fn or _audio_real)()
    out = []
    if mic is None and salida is None:
        return [_item("audio", tx.DOC_AUDIO, AVISO, tx.DOC_WPCTL, "systemctl --user restart pipewire wireplumber")]
    out.append(_item("mic_mute", tx.DOC_MIC,
                     FALTA if mic == "mute" else OK,
                     tx.DOC_MIC_MUTE if mic == "mute" else tx.DOC_ACTIVO,
                     "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ 0" if mic == "mute" else None))
    out.append(_item("salida_mute", tx.DOC_PARLANTE,
                     AVISO if salida in ("mute", "cero") else OK,
                     {"mute": tx.DOC_EN_MUTE, "cero": tx.DOC_VOL_CERO}.get(salida, tx.DOC_ACTIVO),
                     "wpctl set-mute @DEFAULT_AUDIO_SINK@ 0" if salida in ("mute", "cero") else None))
    return out


def _chequeos_servicios(run, es_prueba):
    if run is None and es_prueba:
        return []
    out = []
    if arreglar._unidad_existe("voz-hablar", run):
        act = arreglar._unidad_activa("voz-hablar", run)
        out.append(_item("voz_hablar", tx.DOC_VOZ_HABLAR, OK if act else AVISO,
                         tx.DOC_ACTIVO if act else tx.DOC_APAGADO,
                         None if act else "systemctl --user enable --now voz-hablar"))
    return out


def _chequeos_config():
    out = []
    cfg = paths.voz_config()
    out.append(_item("config_txt", tx.DOC_CONFIG, OK if cfg.is_file() else AVISO,
                     str(cfg), None if cfg.is_file() else "bash install.sh   # crea la config de ejemplo"))
    env = paths.voz_env_path()
    out.append(_item("env", tx.DOC_ENV, OK if env.is_file() else AVISO,
                     f"{env} ({tx.DOC_EXISTE if env.is_file() else tx.DOC_NO_EXISTE})",
                     None if env.is_file() else "lexa config   # y elegí tu proveedor de IA (LEXA_IA_PROVEEDOR / LEXA_IA_KEY) en ese archivo"))
    return out


def _chequeo_modelo_local():
    from flow_lexa import transcribir
    est = transcribir.modelo_local_estado()
    if est == "ok":
        return _item("modelo_local", tx.DOC_MODELO, OK, tx.DOC_MODELO_OK)
    det = tx.DOC_MODELO_SIN_VENV if est == "sin_venv" else tx.DOC_MODELO_FALTA.format(mb=transcribir.MODELO_MB)
    accion = distro.comando_hyprwhspr() + "   # y después: lexa doctor --arreglar" if est == "sin_venv" \
        else "lexa doctor --arreglar"
    return _item("modelo_local", tx.DOC_MODELO, AVISO, det, accion,
                 "modelo_local" if est == "sin_modelo" else None)


def _chequeo_limpieza(tiene_ia_fn=None, leer_ia_fn=None):
    """La limpieza del dictado usa la IA configurada; sin clave queda la básica local (voz_dictado.limpiar_local)."""
    from flow_lexa import claves
    try:
        con_ia = (tiene_ia_fn or (lambda: claves.tiene_ia() or claves.tiene_anthropic()))()
    except Exception:
        con_ia = False
    if con_ia:
        try:
            prov = (leer_ia_fn or claves.leer_ia)()["proveedor"] or "IA"
        except Exception:
            prov = "IA"
        return _item("limpieza", tx.DOC_LIMPIEZA, OK, tx.DOC_LIMPIEZA_IA.format(proveedor=prov))
    return _item("limpieza", tx.DOC_LIMPIEZA, AVISO, tx.DOC_LIMPIEZA_BASICA, "lexa config   # elegí un proveedor de IA (LEXA_IA_PROVEEDOR y LEXA_IA_KEY; sugerido: Gemini)")


def _chequeo_version():
    """Versión de Lexa. En modo test no sale a internet (solo mira una fuente falsa si la hay)."""
    from flow_lexa import actualizar
    consultar = not paths.es_test() or bool(os.environ.get("LEXA_FUENTE_VERSION"))
    try:
        estado, v, nueva = actualizar.estado_para_doctor(consultar)
    except Exception:
        estado, v, nueva = "sin_comprobar", "?", None
    det = {"al_dia": tx.DOC_VERSION_AL_DIA, "nueva": tx.DOC_VERSION_NUEVA,
           "desarrollo": tx.DOC_VERSION_DEV, "sin_comprobar": tx.DOC_VERSION_NO}[estado].format(v=v, nueva=nueva)
    return _item("version", tx.DOC_VERSION, AVISO if estado == "nueva" else OK, det,
                 "lexa actualizar" if estado == "nueva" else None)


def diagnosticar(filas=None, audio_fn=None, run=None, which_fn=None, config=True):
    """Lista de items {id, nombre, estado, detalle, accion, arreglo}. Solo lectura."""
    if filas is None:
        filas = estado_sistema.chequear_todo()
    items = _de_filas(filas, which_fn)
    items += _chequeos_audio(audio_fn) if (audio_fn or not paths.es_test()) else []
    items += _chequeos_servicios(run, paths.es_test())
    items.append(_chequeo_modelo_local())
    if config:
        items.append(_chequeo_limpieza())
    if config:
        items += _chequeos_config()
        items.append(_chequeo_version())
    return items


def resumen(items):
    faltan = sum(1 for i in items if i["estado"] == FALTA)
    avisos = sum(1 for i in items if i["estado"] == AVISO)
    return {"ok": faltan == 0, "faltan": faltan, "avisos": avisos, "n": len(items)}


_MARCA = {OK: "[ok]   ", AVISO: tx.DOC_MARCA_AVISO, FALTA: tx.DOC_MARCA_FALTA}


def _imprimir(items, res, out):
    for i in items:
        linea = f"{_MARCA[i['estado']]} {i['nombre']}"
        if i["detalle"]:
            linea += f": {i['detalle']}"
        out.write(linea + "\n")
        if i["accion"] and i["estado"] != OK:
            out.write(f"          -> {i['accion']}\n")
    out.write("\n" + tx.DOC_RESUMEN.format(faltan=res["faltan"], avisos=res["avisos"], n=res["n"]) + "\n")


def cmd_doctor(argv=None, filas=None, audio_fn=None, run=None, arreglar_fn=None,
               which_fn=None, config=True, out=None):
    """lexa doctor [--json] [--arreglar]. Devuelve 0 si todo ok, 1 si falta algo."""
    argv = list(argv or [])
    out = out or sys.stdout
    kw = dict(filas=filas, audio_fn=audio_fn, run=run, which_fn=which_fn, config=config)
    items = diagnosticar(**kw)
    arreglos = None
    if "--arreglar" in argv:
        # Lo mismo que el botón Arreglar de Ajustes > Sistema. Nunca sudo.
        filas_ar = [{"id": i["id"], "estado": "verde" if i["estado"] == OK else "rojo",
                     "arreglo": i["arreglo"]} for i in items]
        ok, mal, msg = (arreglar_fn or arreglar.ejecutar_todo)(filas_ar)
        arreglos = {"ok": ok, "mal": mal, "mensaje": msg}
        if filas is None:  # re-chequeo real después de arreglar
            items = diagnosticar(**kw)
    res = resumen(items)
    if "--json" in argv:
        d = {"items": items, "resumen": res}
        if arreglos is not None:
            d["arreglos"] = arreglos
        out.write(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    else:
        if arreglos is not None:
            out.write(tx.DOC_ARREGLAR.format(msg=arreglos["mensaje"]) + "\n\n")
        _imprimir(items, res, out)
    return 0 if res["ok"] else 1
