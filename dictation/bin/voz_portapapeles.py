"""Portapapeles y teclado según la sesión: Wayland -> wl-copy/wl-paste; X11 (XDG_SESSION_TYPE=x11) -> xclip (o xsel).
Tipear: wtype si está y no es GNOME; si no ydotool; en X11 xdotool. Sin herramienta: avisa (stderr + notify-send)
en vez de fallar callado. Este archivo es idéntico en voice/bin y dictation/bin (lo comprueba un test)."""
import os
import shutil
import subprocess
import sys

_T = 2
_avisados = set()

# Códigos evdev (ydotool key): solo lo que Lexa necesita.
_MODS = {"ctrl": 29, "shift": 42, "alt": 56, "super": 125}
_TECLAS = {"Return": 28, "Tab": 15, "Escape": 1, "Home": 102, "End": 107, "Page_Up": 104, "Page_Down": 109, "space": 57}
for _fila, _cods in (("qwertyuiop", range(16, 26)), ("asdfghjkl", range(30, 39)), ("zxcvbnm", range(44, 51))):
    _TECLAS.update(zip(_fila, _cods))
_XDO = {"ctrl": "ctrl", "shift": "shift", "alt": "alt", "super": "super"}


def es_x11():
    return os.environ.get("XDG_SESSION_TYPE", "").lower() == "x11"


def es_gnome():
    return "gnome" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower()


def avisar(msg):
    """Una sola vez por mensaje y proceso: stderr y, si hay, notify-send."""
    if msg in _avisados:
        return
    _avisados.add(msg)
    print(msg, file=sys.stderr)
    if shutil.which("notify-send"):
        try:
            subprocess.Popen(["notify-send", "-a", "Lexa", "Lexa", msg], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass


def _clip_tool():
    """('wl'|'xclip'|'xsel'|None)."""
    if es_x11():
        return "xclip" if shutil.which("xclip") else "xsel" if shutil.which("xsel") else None
    return "wl" if shutil.which("wl-copy") and shutil.which("wl-paste") else None


def _falta_clip():
    avisar("Falta xclip (o xsel) para el portapapeles" if es_x11() else "Falta wl-clipboard (wl-copy y wl-paste) para el portapapeles")


def _correr(cmd, datos=None, salida=True):
    try:
        r = subprocess.run(cmd, input=datos, capture_output=salida, timeout=_T, check=False,
                           **({} if salida else {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}))
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r


def leer(primaria=False, tipo="text"):
    """Bytes del portapapeles (o de la selección primaria), o None si falla / no hay herramienta."""
    h = _clip_tool()
    if h is None:
        _falta_clip()
        return None
    if h == "wl":
        cmd = ["wl-paste", "--no-newline", "--type", tipo] + (["--primary"] if primaria else [])
    elif h == "xclip":
        cmd = ["xclip", "-o", "-selection", "primary" if primaria else "clipboard"] + ([] if tipo == "text" else ["-t", tipo])
    else:
        cmd = ["xsel", "-o", "-p" if primaria else "-b"]
    r = _correr(cmd)
    return r.stdout if r is not None and r.returncode == 0 else None


def tipos():
    """Tipos MIME del portapapeles ([] si vacío o sin herramienta)."""
    h = _clip_tool()
    if h is None:
        _falta_clip()
        return []
    if h == "wl":
        r = _correr(["wl-paste", "--list-types"])
    elif h == "xclip":
        r = _correr(["xclip", "-o", "-selection", "clipboard", "-t", "TARGETS"])
    else:
        r = _correr(["xsel", "-o", "-b"])
        return ["text/plain"] if r is not None and r.returncode == 0 and r.stdout else []
    if r is None or r.returncode != 0:
        return []
    return [t.strip() for t in r.stdout.decode("utf-8", "replace").split("\n") if t.strip()]


def escribir(datos, tipo=None):
    """Deja `datos` (bytes) en el portapapeles. True si lo hizo."""
    h = _clip_tool()
    if h is None:
        _falta_clip()
        return False
    if h == "wl":
        cmd = ["wl-copy"] + (["--type", tipo] if tipo else [])
    elif h == "xclip":
        cmd = ["xclip", "-selection", "clipboard", "-in"] + (["-t", tipo] if tipo else [])
    else:
        cmd = ["xsel", "-b", "-i"]
    r = _correr(cmd, datos, salida=False)
    return r is not None and r.returncode == 0


def vaciar():
    h = _clip_tool()
    if h is None:
        _falta_clip()
        return False
    if h == "wl":
        r = _correr(["wl-copy", "--clear"], None, salida=False)
    elif h == "xclip":
        r = _correr(["xclip", "-selection", "clipboard", "-in"], b"", salida=False)
    else:
        r = _correr(["xsel", "-bc"], None, salida=False)
    return r is not None and r.returncode == 0


def _tipeo():
    """('wtype'|'ydotool'|'xdotool'|None)."""
    if es_x11():
        return "xdotool" if shutil.which("xdotool") else None
    if shutil.which("wtype") and not es_gnome():
        return "wtype"
    return "ydotool" if shutil.which("ydotool") else None


def _falta_tipeo():
    avisar("Falta xdotool para escribir en X11" if es_x11() else
           "Falta ydotool para escribir en GNOME" if es_gnome() else "Falta wtype (o ydotool) para escribir")


def _pasos(args):
    """Argumentos al estilo wtype (-M mod, -m mod, -k tecla, texto suelto) -> [('mods', [..], tecla)] y textos."""
    mods, pasos, i = [], [], 0
    while i < len(args):
        a = args[i]
        if a == "-M" and i + 1 < len(args):
            mods.append(args[i + 1])
            i += 2
        elif a == "-m" and i + 1 < len(args):
            if args[i + 1] in mods:
                mods.remove(args[i + 1])
            i += 2
        elif a == "-k" and i + 1 < len(args):
            pasos.append((list(mods), args[i + 1]))
            i += 2
        elif a in ("--", "-"):
            i += 1
        else:
            pasos.append((list(mods), a))   # texto suelto con modificadores (wtype -M ctrl c)
            i += 1
    return pasos


def _mayus_no_ascii(c):
    return not c.isascii() and c != c.lower() and len(c.lower()) == 1


def _xdo_trozos(texto):
    """Parte `texto` en [('type', 'abc'), ('key', 'shift+U00f1'), ...]. xdotool type escribe en MINÚSCULA las mayúsculas
    no ASCII (Ñ, Á, Ü... salen ñ, á, ü); con `key shift+<minúscula>` salen bien."""
    trozos, buf = [], ""
    for c in texto:
        if _mayus_no_ascii(c):
            if buf:
                trozos.append(("type", buf))
                buf = ""
            trozos.append(("key", "shift+U%04x" % ord(c.lower())))
        else:
            buf += c
    if buf:
        trozos.append(("type", buf))
    return trozos


def _xdo_texto(texto):
    ok = True
    for modo, dato in _xdo_trozos(texto):
        cmd = ["xdotool", "type", "--clearmodifiers", "--", dato] if modo == "type" else ["xdotool", "key", "--clearmodifiers", dato]
        r = _correr(cmd, None, salida=False)
        ok = ok and r is not None and r.returncode == 0
    return ok


def teclear(args, texto=None):
    """Ejecuta una combinación escrita como args de wtype. Con args == ["-"] tipea `texto`. True si lo hizo."""
    h = _tipeo()
    if h is None:
        _falta_tipeo()
        return False
    if h == "wtype":
        r = _correr(["wtype", *args], None if texto is None else texto.encode("utf-8"), salida=False)
        return r is not None and r.returncode == 0
    if texto is not None and h == "xdotool":
        return _xdo_texto(texto)
    if texto is not None:
        r = _correr(["ydotool", "type", "--", texto], None, salida=False)
        return r is not None and r.returncode == 0
    ok = True
    for mods, tecla in _pasos(args):
        if h == "xdotool":
            cmd = ["xdotool", "key", "--clearmodifiers", "+".join([_XDO.get(m, m) for m in mods] + [tecla])]
        else:
            if tecla not in _TECLAS or any(m not in _MODS for m in mods):
                avisar(f"No sé teclear «{tecla}» con ydotool")
                ok = False
                continue
            sec = [f"{_MODS[m]}:1" for m in mods] + [f"{_TECLAS[tecla]}:1", f"{_TECLAS[tecla]}:0"] + [f"{_MODS[m]}:0" for m in reversed(mods)]
            cmd = ["ydotool", "key", *sec]
        r = _correr(cmd, None, salida=False)
        ok = ok and r is not None and r.returncode == 0
    return ok


def tipear(texto):
    """Escribe `texto` donde está el foco."""
    return teclear(["-"], texto)
