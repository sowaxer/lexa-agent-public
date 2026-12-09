"""Voz de xAI (Eve) para Lexa. Se prende con VOZ_TTS=xai en ~/.config/voz/config.txt.
La clave sale de ~/.config/xai.env (XAI_API_KEY). El texto que se lee viaja a xAI."""
import json
import os
import urllib.request

CONFIG = os.path.expanduser("~/.config/voz/config.txt")
CLAVE = os.path.expanduser("~/.config/xai.env")
URL = "https://api.x.ai/v1/tts"


def _valor(ruta, nombre):
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                k, _, v = linea.strip().removeprefix("export ").partition("=")
                if k.strip() == nombre:
                    return v.strip().strip("\"'")
    except OSError:
        pass
    return ""


def _clave_llavero():
    """XAI_API_KEY cifrada en el llavero (Lexa la pasa ahí al abrirse); '' si no hay llavero."""
    try:
        import voz_secreto
        return voz_secreto.leer("XAI_API_KEY") or ""
    except Exception:
        return ""


def activa():
    return (os.environ.get("VOZ_TTS") or _valor(CONFIG, "VOZ_TTS")) == "xai"


def audio(texto, rate, abrir=urllib.request.urlopen):
    """PCM s16 mono a `rate`. None si no se pudo (sin clave, sin crédito, sin red)."""
    clave = _clave_llavero() or _valor(CLAVE, "XAI_API_KEY") or os.environ.get("XAI_API_KEY", "")
    if not clave or not texto.strip():
        return None
    cuerpo = {"text": texto, "voice_id": _valor(CONFIG, "VOZ_XAI_VOZ") or "eve", "language": "auto",
              "output_format": {"codec": "pcm", "sample_rate": rate}}
    req = urllib.request.Request(URL, json.dumps(cuerpo).encode("utf-8"),
                                 {"Authorization": f"Bearer {clave}", "Content-Type": "application/json"})
    try:
        with abrir(req, timeout=20) as r:
            return r.read() or None
    except (OSError, ValueError):
        return None
