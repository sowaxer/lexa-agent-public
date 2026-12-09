#!/usr/bin/env python3
"""Un turno de la charla: oye el micrófono por cuadros y transcribe directo con Groq (sin el daemon de hyprwhspr, así
nunca choca con Copilot). Imprime SILENCIO, COPILOT o VOZ y, en la línea siguiente, lo transcripto.
Uso: voz_oir.py GRACIA_SEG CORTE_SEG WAV_ORIGINAL [DEBUG_LOG]
Pruebas: VOZ_OIR_MIC=comando reemplaza al micrófono; VOZ_OIR_TRANSCRIBIR=comando (recibe el wav) reemplaza a Groq."""
import json
import math
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from array import array

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import voz_path  # noqa: F401,E402  (suma ~/.local/bin después de este bin/)
import voz_audio

RATE = 16000
CUADRO = 960            # 30 ms
PRE = 17                # medio segundo antes de la voz
MIN_VOZ = 8             # 240 ms de voz: menos es un golpe o una tos
MAX_SEG = 45
ESTADO = os.environ.get("VOZ_RECORDING_STATUS") or os.path.expanduser("~/.config/hyprwhspr/recording_status")
CONFIG = os.path.expanduser("~/.config/hyprwhspr/config.json")
CRED = os.path.expanduser("~/.local/share/hyprwhspr/credentials")


def nivel(c):
    a = array("h", c[: len(c) // 2 * 2])
    return math.sqrt(sum(x * x for x in a) / len(a)) if a else 0.0


def dictando():
    try:
        with open(ESTADO, encoding="utf-8") as f:
            return f.read().strip() == "true"
    except OSError:
        return False


EN_VIVO = os.environ.get("VOZ_OIR_VIVO", "1") != "0" and not os.environ.get("VOZ_OIR_MIC")
PARCIAL_CADA = 2.0


def _publicar(**campos):
    """Estado en vivo para la barra (pildora.json). Nunca rompe la escucha."""
    if not EN_VIVO:
        return
    try:
        import voz_estado
        voz_estado.publicar(modo="charla", **campos)
    except Exception:
        pass


def _parcial_vivo(frase, t0):
    """Transcribe lo dicho hasta ahora (Groq directo, sin fallback) y lo publica como parcial."""
    try:
        a = array("h", b"".join(frase)[: len(b"".join(frase)) // 2 * 2])
        _fd, wav = tempfile.mkstemp(prefix="voz-parcial-", suffix=".wav", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
        os.close(_fd)
        voz_audio.escribir(wav, voz_audio.normalizar_pico(a))
        try:
            texto = " ".join(groq(wav).split())
        finally:
            try:
                os.unlink(wav)
            except OSError:
                pass
        if texto:
            _publicar(estado="escuchando", parcial=texto, palabras=len(texto.split()),
                      segundos=int(time.monotonic() - t0))
    except Exception:
        pass


def oir(gracia, corte):
    """(estado, audio): SILENCIO, COPILOT o VOZ con los bytes de la frase."""
    cmd = shlex.split(os.environ.get("VOZ_OIR_MIC") or
                      f"parec --format=s16le --rate={RATE} --channels=1 --latency-msec=30")
    mic = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    signal.signal(signal.SIGTERM, lambda *_: (mic.kill(), os._exit(0)))
    piso, pre, frase, recientes = None, [], [], []
    en_voz, quietos, voz_total, n = False, 0, 0, 0
    max_quietos = int(corte / 0.03)
    t_nivel, t_parcial, t_voz, hilo = 0.0, 0.0, 0.0, None
    _publicar(estado="escuchando", parcial=None, palabras=None, nivel_mic=0.0)
    try:
        while True:
            c = mic.stdout.read(CUADRO)
            if not c:
                return ("VOZ", b"".join(frase)) if voz_total >= MIN_VOZ else ("SILENCIO", b"")
            n += 1
            if n % 4 == 0 and dictando():
                return "COPILOT", b""
            v = nivel(c)
            ahora = time.monotonic()
            if ahora - t_nivel >= 0.1:
                t_nivel = ahora
                _publicar(estado="escuchando", nivel_mic=round(min(1.0, v / 3000.0), 3))
            piso = min(v, 150.0) if piso is None else piso
            voz = v > max(piso * 3, 150.0)
            if not en_voz:
                piso = piso * 0.98 + v * 0.02 if v > piso else v
                pre = (pre + [c])[-PRE:]
                recientes = (recientes + [voz])[-6:]
                if sum(recientes) >= 4:
                    en_voz, frase, voz_total, quietos = True, list(pre), sum(recientes), 0
                elif n * 0.03 >= gracia:
                    return "SILENCIO", b""
                continue
            frase.append(c)
            if not t_voz:
                t_voz = ahora
            if ahora - t_parcial >= PARCIAL_CADA and EN_VIVO and (hilo is None or not hilo.is_alive()):
                t_parcial = ahora
                import threading
                hilo = threading.Thread(target=_parcial_vivo, args=(list(frase), t_voz), daemon=True)
                hilo.start()
            quieto = v < max(piso * 2, 100.0)
            quietos = quietos + 1 if quieto else 0
            voz_total += voz
            if quietos >= max_quietos or len(frase) * 0.03 >= MAX_SEG:
                if voz_total >= MIN_VOZ:
                    return "VOZ", b"".join(frase[:-max(0, quietos - 10)] if quietos > 10 else frase)
                en_voz, pre, recientes = False, [], []   # fue un golpe: sigue esperando
    finally:
        mic.kill()


def groq(wav, modelo=None):
    with open(CRED, encoding="utf-8") as f:
        key = json.load(f)["groq"]
    with open(CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    campos = {"model": modelo or (cfg.get("rest_body") or {}).get("model") or "whisper-large-v3-turbo", "response_format": "text",
              "language": cfg.get("language") or "es", "prompt": cfg.get("whisper_prompt_es") or ""}
    limite = uuid.uuid4().hex
    cuerpo = b"".join(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in campos.items())
    with open(wav, "rb") as f:
        cuerpo += (f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
                   "Content-Type: audio/wav\r\n\r\n").encode() + f.read() + f"\r\n--{limite}--\r\n".encode()
    req = urllib.request.Request(cfg["rest_endpoint_url"], data=cuerpo, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={limite}",
        "User-Agent": "lexa-agent"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return r.read().decode("utf-8").strip()


def transcribir(wav_boost):
    fijo = os.environ.get("VOZ_OIR_TRANSCRIBIR")
    if fijo:
        return subprocess.run([*shlex.split(fijo), wav_boost], capture_output=True, text=True).stdout.strip()
    try:
        texto = groq(wav_boost)
    except Exception as e:
        print(f"[oir] groq directo falló: {e}", file=sys.stderr)
        r = subprocess.run(["hyprwhspr", "transcribe", wav_boost], capture_output=True, text=True)
        texto = "\n".join(l for l in (r.stdout + r.stderr).splitlines() if "Configuration loaded" not in l).strip()
    try:
        import voz_dictado
        return voz_dictado.sin_alucinaciones(texto)
    except Exception:
        return texto


def main():
    gracia, corte, wav = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
    log = sys.argv[4] if len(sys.argv) > 4 else os.devnull
    estado, audio = oir(gracia, corte)
    if estado != "VOZ":
        print(estado)
        return 0
    t0 = time.monotonic()
    a = array("h", audio[: len(audio) // 2 * 2])
    voz_audio.escribir(wav, a)
    boost = wav + ".boost.wav"
    b = voz_audio.normalizar_pico(a)
    voz_audio.escribir(boost, b[RATE - 3200:])   # 0,2 s de silencio adelante alcanzan
    texto = transcribir(boost)
    try:
        os.unlink(boost)
    except OSError:
        pass
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"[tiempos] audio={len(a) / RATE:.1f}s groq={time.monotonic() - t0:.2f}s\n")
    print("VOZ")
    print(" ".join(texto.split()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
