"""Transcribe cada pista en local (Parakeet / onnx-asr). Nunca manda audio a internet."""
import array
import json
import math
import os
import struct
import sys
import wave
from pathlib import Path

from flow_lexa.paths import es_test, hyprwhspr_venv_python, progreso_path
from flow_lexa.util import marca_tiempo
from flow_lexa import textos as tx

RATE = 16000
TROZO_S = 30
YO = "Yo"
OTRA = "Otra persona"
VENV_SITE = "lib/python3.14/site-packages"
_RIFF_ABIERTA = 0xFFFFFFFF


def _falso():
    return os.environ.get("FLOW_LEXA_FAKE_ASR") == "1" or es_test()


def _chunk_data(raw):
    """Offset del chunk 'data' o None."""
    if not raw or len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        return None
    pos = 12
    n = len(raw)
    while pos + 8 <= n:
        cid = raw[pos:pos + 4]
        clen = struct.unpack_from("<I", raw, pos + 4)[0]
        if cid == b"data":
            return pos
        nxt = pos + 8 + clen
        if clen % 2:
            nxt += 1
        if nxt <= pos:
            break
        pos = nxt
    return None


def wav_incompleto(path):
    """True si RIFF/data no cierran (pw-record murió sin cabecera final)."""
    path = Path(path)
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            raw = f.read(min(size, 4096))
    except OSError:
        return False
    if size < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        return size > 0
    riff = struct.unpack_from("<I", raw, 4)[0]
    if riff in (0, _RIFF_ABIERTA) or riff != size - 8:
        if abs(int(riff) - (size - 8)) > 8:
            return True
    off = _chunk_data(raw)
    if off is None:
        return True
    dlen = struct.unpack_from("<I", raw, off + 4)[0]
    esperado = size - (off + 8)
    if dlen in (0, _RIFF_ABIERTA) or abs(int(dlen) - esperado) > 8:
        return True
    return False


def reparar_cabecera_wav(path):
    """Reescribe tamaños RIFF/data según el archivo real. True si cambió algo."""
    path = Path(path)
    try:
        size = path.stat().st_size
        with open(path, "r+b") as f:
            raw = f.read(min(size, 8192))
            if size < 12 or raw[:4] != b"RIFF":
                return False
            if raw[8:12] != b"WAVE":
                return False
            off = _chunk_data(raw)
            if off is None:
                return False
            riff = size - 8
            data = max(0, size - (off + 8))
            f.seek(4)
            f.write(struct.pack("<I", riff))
            f.seek(off + 4)
            f.write(struct.pack("<I", data))
        return True
    except (OSError, struct.error):
        return False


def wav_solo_cabecera(path, segundos, rate=RATE):
    """WAV de `segundos` solo con cabecera (sin PCM). Para tests de 90 min sin GB."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    nframes = max(1, int(float(segundos) * rate))
    data_bytes = nframes * 2
    with open(path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + data_bytes))
        f.write(b"WAVE")
        f.write(b"fmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16))
        f.write(b"data")
        f.write(struct.pack("<I", data_bytes))
    return path


def duracion_wav(path):
    path = Path(path)
    try:
        with wave.open(str(path), "rb") as w:
            n, r = w.getnframes(), w.getframerate()
            if r:
                return n / r
    except (OSError, wave.Error):
        pass
    try:
        size = path.stat().st_size
    except OSError:
        return 0.0
    if size <= 44:
        return 0.0
    return (size - 44) / float(RATE * 2)


def escribir_progreso(fase, hecho_min, total_min, lid=None):
    """Archivo de progreso para la UI. No carga audio."""
    d = {
        "fase": fase or "",
        "hecho_min": int(hecho_min or 0),
        "total_min": int(total_min or 0),
        "lid": lid,
    }
    p = progreso_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d), encoding="utf-8")
    except OSError:
        pass
    return d


def leer_progreso():
    p = progreso_path()
    try:
        d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(d, dict):
        return None
    return d


def borrar_progreso():
    try:
        progreso_path().unlink()
    except OSError:
        pass


def texto_progreso(d=None):
    d = d if d is not None else leer_progreso()
    if not d:
        return ""
    fase = d.get("fase") or ""
    hecho = int(d.get("hecho_min") or 0)
    total = int(d.get("total_min") or 0)
    if fase == "transcribiendo" and total:
        return tx.TRANSCRIBIENDO_N.format(hecho=hecho, total=total)
    if fase == "resumiendo":
        return tx.LEXA_RESUMIENDO
    if fase == "transcribiendo":
        return tx.TRANSCRIBIENDO
    return ""


def _iter_offsets(duracion, trozo=TROZO_S):
    try:
        duracion = float(duracion or 0)
        trozo = float(trozo or TROZO_S)
    except (TypeError, ValueError):
        return
    if duracion <= 0 or trozo <= 0:
        return
    t = 0.0
    while t < duracion - 1e-9:
        yield t
        t += trozo


def _escribir_wav(path, muestras, rate=RATE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(muestras, array.array):
        muestras = array.array("h", muestras)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(muestras.tobytes())
    return path


def _wav_silencio(path, segundos=1, rate=RATE):
    n = max(1, int(float(segundos) * rate))
    return _escribir_wav(path, array.array("h", [0]) * n, rate)


def _wav_tono(path, segundos=1, rate=RATE, hz=440, amp=8000):
    n = max(1, int(float(segundos) * rate))
    muestras = array.array("h")
    for i in range(n):
        muestras.append(int(amp * math.sin(2 * math.pi * hz * i / rate)))
    return _escribir_wav(path, muestras, rate)


def partir_wav(path, segundos=TROZO_S):
    """Genera (offset_s, path_trozo) sin cargar el WAV entero. Caller borra el trozo."""
    path = Path(path)
    with wave.open(str(path), "rb") as w:
        rate = w.getframerate() or RATE
        nch = w.getnchannels()
        sw = w.getsampwidth()
        por = max(1, int(float(segundos) * rate))
        i = 0
        while True:
            data = w.readframes(por)
            if not data:
                break
            trozo = path.with_name(f".{path.stem}-trozo{i}.wav")
            with wave.open(str(trozo), "wb") as o:
                o.setnchannels(nch)
                o.setsampwidth(sw)
                o.setframerate(rate)
                o.writeframes(data)
            yield i * float(segundos), trozo
            i += 1


def _etiqueta_quien(v):
    s = " ".join(str(v or "").split())
    if not s:
        return OTRA
    low = s.lower()
    if low in ("yo", "vos", "mic", "micrófono", "microfono"):
        return YO
    if low in ("otra", "otra persona", "monitor", "sistema"):
        return OTRA
    return s


def intercalar(segmentos):
    """Ordena por tiempo. Empate: Yo antes que Otra persona."""
    def clave(s):
        try:
            t = float(s.get("t") or 0)
        except (TypeError, ValueError):
            t = 0.0
        quien = 0 if s.get("quien") == YO else 1
        return (t, quien)
    out = []
    for s in sorted(segmentos or [], key=clave):
        texto = " ".join(str(s.get("texto") or "").split())
        if not texto:
            continue
        try:
            t = float(s.get("t") or 0)
        except (TypeError, ValueError):
            t = 0.0
        quien = _etiqueta_quien(s.get("quien"))
        out.append({"t": t, "marca": marca_tiempo(t), "quien": quien, "texto": texto})
    return out


def como_texto(segmentos):
    lineas = []
    for s in intercalar(segmentos):
        lineas.append(f"{s['marca']} {s['quien']}: {s['texto']}")
    return "\n".join(lineas)


MODELO_REPO = "istupakov/parakeet-tdt-0.6b-v3-onnx"
MODELO_ID = "nemo-parakeet-tdt-0.6b-v3"
MODELO_MB = 670
_MODELO_ARCHIVOS = ("encoder-model.int8.onnx", "decoder_joint-model.int8.onnx", "vocab.txt")


class ModeloLocalFaltante(RuntimeError):
    """No hay venv con onnx_asr o falta el modelo en caché (la grabación no se pierde)."""


def _hub_cache():
    """Carpeta hub de Hugging Face, respetando HF_HUB_CACHE / HF_HOME / XDG_CACHE_HOME / $HOME."""
    e = os.environ
    if e.get("HF_HUB_CACHE"):
        return Path(e["HF_HUB_CACHE"])
    if e.get("HF_HOME"):
        return Path(e["HF_HOME"]) / "hub"
    base = Path(e["XDG_CACHE_HOME"]) if e.get("XDG_CACHE_HOME") else Path.home() / ".cache"
    return base / "huggingface" / "hub"


def _venv_site():
    """site-packages del venv de hyprwhspr; el que tenga onnx_asr, sea cual sea su Python 3.x."""
    venv = hyprwhspr_venv_python().parent.parent
    fijo = venv / VENV_SITE
    if (fijo / "onnx_asr").is_dir():
        return fijo
    for site in sorted(venv.glob("lib/python3*/site-packages")):
        if (site / "onnx_asr").is_dir():
            return site
    return fijo


def modelo_local_estado():
    """'ok' | 'sin_venv' | 'sin_modelo'. Solo mira archivos: sin red, sin importar nada."""
    site = _venv_site()
    if not (site / "onnx_asr").is_dir():
        return "sin_venv"
    snaps = _hub_cache() / ("models--" + MODELO_REPO.replace("/", "--")) / "snapshots"
    try:
        for snap in snaps.iterdir():
            if all((snap / a).is_file() and (snap / a).stat().st_size > 0
                   for a in _MODELO_ARCHIVOS):
                return "ok"
    except OSError:
        pass
    return "sin_modelo"


def modelo_local_listo():
    return modelo_local_estado() == "ok"


def bajar_modelo_local(run=None):
    """Descarga explícita (con red) del modelo usando el venv de hyprwhspr. (ok, mensaje)."""
    import subprocess
    if modelo_local_estado() == "sin_venv":
        return False, tx.ARR_MODELO_SIN_VENV
    env = {k: v for k, v in os.environ.items() if k != "HF_HUB_OFFLINE"}
    cmd = [str(hyprwhspr_venv_python()), "-c",
           "import onnx_asr; onnx_asr.load_model(%r, quantization='int8')" % MODELO_ID]
    try:
        if run is not None:
            rc = run(cmd)
            rc = rc[0] if isinstance(rc, tuple) else rc
        else:
            rc = subprocess.run(cmd, env=env, capture_output=True, timeout=3600,
                                check=False).returncode
    except (OSError, subprocess.SubprocessError):
        rc = 1
    if rc == 0 and modelo_local_listo():
        return True, tx.ARR_MODELO_OK
    return False, tx.ARR_MODELO_FALLO


def _activar_venv():
    """Usa el site-packages del venv de hyprwhspr (onnx_asr). No instala nada."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    site = _venv_site()
    if site.is_dir() and str(site) not in sys.path:
        sys.path.insert(0, str(site))
    return site.is_dir()


def _cargar_modelo():
    if not modelo_local_listo():
        raise ModeloLocalFaltante(tx.ERR_MODELO_LOCAL.format(mb=MODELO_MB))
    if not _activar_venv():
        raise ModeloLocalFaltante(tx.ERR_MODELO_LOCAL.format(mb=MODELO_MB))
    import onnx_asr
    import onnxruntime as rt
    o = rt.SessionOptions()
    o.intra_op_num_threads, o.inter_op_num_threads = 4, 1
    return onnx_asr.load_model(
        MODELO_ID, quantization="int8", sess_options=o
    )


def _texto_de(res):
    if res is None:
        return ""
    if isinstance(res, str):
        return res
    return str(getattr(res, "text", res) or "")


_modelo = None


def _modelo_cached():
    global _modelo
    if _modelo is None:
        _modelo = _cargar_modelo()
    return _modelo


def transcribir_pista(path, quien, modelo=None, progreso=None, lid=None):
    """Una pista → segmentos {t, quien, texto}. Falso: no carga el motor.

    `progreso(hecho_min, total_min)` para la UI. Nunca carga el WAV entero.
    """
    path = Path(path) if path else None
    if path is None or not path.is_file():
        return []
    dur = duracion_wav(path)
    total_min = max(1, int(math.ceil(dur / 60.0))) if dur else 0

    def _prog(hecho):
        if total_min:
            escribir_progreso("transcribiendo", hecho, total_min, lid=lid)
        if progreso:
            try:
                progreso(hecho, total_min)
            except Exception:
                pass

    if _falso():
        ultimo = -1
        for offset in _iter_offsets(dur, TROZO_S):
            hecho = int(offset // 60)
            if hecho != ultimo:
                _prog(hecho)
                ultimo = hecho
        if total_min:
            _prog(total_min)
        etiqueta = "micrófono" if quien == YO else "monitor"
        return [{"t": 0.0, "quien": quien,
                 "texto": f"pista de prueba ({etiqueta}, {dur:.1f}s)"}]
    segs = []
    motor = modelo or _modelo_cached()
    ultimo = -1
    for offset, trozo in partir_wav(path, TROZO_S):
        hecho = int(float(offset) // 60)
        if hecho != ultimo:
            _prog(hecho)
            ultimo = hecho
        try:
            bruto = motor.recognize(str(trozo), sample_rate=RATE)
            texto = " ".join(_texto_de(bruto).split())
        except Exception:
            texto = ""
        finally:
            try:
                trozo.unlink()
            except OSError:
                pass
        if texto:
            segs.append({"t": float(offset), "quien": quien, "texto": texto})
    if total_min:
        _prog(total_min)
    return segs


def transcribir_llamada(yo, otra, modelo=None, progreso=None, lid=None):
    """Micrófono = Yo, monitor = Otra persona. Intercalado por tiempo."""
    segs = []
    segs.extend(transcribir_pista(yo, YO, modelo=modelo, progreso=progreso, lid=lid))
    segs.extend(transcribir_pista(otra, OTRA, modelo=modelo, progreso=progreso, lid=lid))
    return intercalar(segs)
