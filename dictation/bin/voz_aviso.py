# Avisos de Lexa/dictado: tarjeta de vidrio (voz-tarjeta) o notify-send si no está.
#   aviso(titulo, texto='', segundos=4, id='aviso')  → Popen, no espera
#   pregunta(texto, detalle='', si='Sí', no='No', segundos=15, id='pregunta') → bool (exit 0)
#   cerrar(id)
# Ruta de voz-tarjeta: env VOZ_TARJETA, shutil.which, ~/.local/bin/voz-tarjeta.
# VOZ_AVISO_LOG=archivo: no ejecuta nada; una línea por llamada.
import base64
import os
import stat
import re
import shutil
import subprocess
import sys


def _run_base():
    """$XDG_RUNTIME_DIR; sin él, ~/.cache/voz/run (0700, nuestro y no symlink). Nunca /tmp suelto."""
    d = os.environ.get("XDG_RUNTIME_DIR")
    if d:
        return d
    d = os.path.join(os.path.expanduser("~"), ".cache", "voz", "run")
    try:
        os.makedirs(d, mode=0o700, exist_ok=True)
        st = os.lstat(d)
        if stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid():
            if st.st_mode & 0o077:
                os.chmod(d, 0o700)
            return d
    except OSError:
        pass
    return d  # mismo camino que los demás scripts (si no se pudo crear, fallará al escribir, no en otro dir)


def _b64(s):
    return "b64:" + base64.urlsafe_b64encode((s or "").encode("utf-8")).decode("ascii").rstrip("=")


def _tarjeta():
    envp = (os.environ.get("VOZ_TARJETA") or "").strip()
    if envp and os.path.isfile(envp):
        return envp
    w = shutil.which("voz-tarjeta")
    if w:
        return w
    local = os.path.expanduser("~/.local/bin/voz-tarjeta")
    if os.path.isfile(local):
        return local
    return None


def _argv(t, *args):
    """Script Python: mismo intérprete (el shebang no depende de un PATH recortado)."""
    try:
        with open(t, "rb") as f:
            cabeza = f.readline()
    except OSError:
        cabeza = b""
    if cabeza.startswith(b"#!") and b"python" in cabeza:
        return [sys.executable, t, *args]
    return [t, *args]


def _anotar(accion, **campos):
    """Si VOZ_AVISO_LOG está puesto, escribe una línea y devuelve True (no ejecutar)."""
    dest = os.environ.get("VOZ_AVISO_LOG")
    if not dest:
        return False
    partes = [accion]
    for k, v in campos.items():
        partes.append(f"{k}={'' if v is None else v}")
    try:
        parent = os.path.dirname(dest)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(dest, "a", encoding="utf-8") as f:
            f.write(" ".join(partes) + "\n")
    except OSError:
        pass
    return True


def _confirmar_si():
    v = (os.environ.get("VOZ_TARJETA_RESPUESTA") or "").strip().lower()
    return v in ("si", "sí", "yes", "tocar", "aprender", "1")


def _popen(cmd):
    try:
        return subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL, start_new_session=True,
        )
    except OSError:
        return None


_RE_TECNICO = re.compile(
    r"^\s*(?:uso|usage)\s*:|Traceback \(most|\bflow-lexa\b|^\s*voz[-_][\w.-]+:|\[Errno \d+\]|command not found"
    r"|No such file or directory|^\s*Error:|opción desconocida|devolvió un error \(\d+\)", re.I | re.M)
NO_PUDE = "No pude hacerlo."


def sin_tecnico(texto, reemplazo=NO_PUDE):
    """Un error de programa nunca se muestra ni se dice: queda en voz-debug.log y al usuario le llega una frase."""
    if not texto or not _RE_TECNICO.search(texto):
        return texto
    try:
        with open(_ruta_debug(), "a", encoding="utf-8") as f:
            f.write(f"[error-tapado] {texto!r}\n")
    except OSError:
        pass
    return reemplazo


def _ruta_debug():
    return os.path.join(_run_base(), "voz", "voz-debug.log")


def aviso(titulo, texto="", segundos=4, id="aviso"):
    """Tarjeta de aviso (no espera). Si no hay voz-tarjeta, notify-send. Devuelve Popen o None."""
    ident = id or "aviso"
    texto = sin_tecnico(texto)
    if _anotar("aviso", id=ident, segundos=segundos, titulo=titulo, texto=texto):
        return None
    t = _tarjeta()
    if t:
        cmd = _argv(t, "aviso", _b64(titulo))
        if texto:
            cmd.append(_b64(texto))
        cmd.extend(["--segundos", str(segundos), "--id", str(ident)])
        p = _popen(cmd)
        if p is not None:
            return p
    try:
        return subprocess.Popen(
            ["notify-send", "-u", "normal", "-a", titulo or "Lexa", titulo or "Lexa", texto or ""],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
        )
    except OSError:
        return None


def pregunta(texto, detalle="", si="Sí", no="No", segundos=15, id="pregunta"):
    """Tarjeta confirmar; True si Tocar/Sí (exit 0). Fallback: notify-send -A -w."""
    ident = id or "pregunta"
    if _anotar("pregunta", id=ident, segundos=segundos, si=si, no=no, texto=texto, detalle=detalle):
        return _confirmar_si()
    t = _tarjeta()
    if t:
        cmd = _argv(t, "confirmar", _b64(texto))
        if detalle:
            cmd.append(_b64(detalle))
        cmd.extend(["--si", _b64(si), "--no", _b64(no),
                    "--segundos", str(segundos), "--id", str(ident)])
        try:
            r = subprocess.run(cmd, timeout=float(segundos) + 5, check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return r.returncode == 0
        except (OSError, subprocess.TimeoutExpired, ValueError):
            return False
    cuerpo = texto if not detalle else f"{texto}\n{detalle}"
    try:
        r = subprocess.run(
            ["notify-send", "-a", "Dictado", "-t", str(int(float(segundos) * 1000)),
             "-A", f"si={si}", "-w", "Dictado", cuerpo],
            capture_output=True, text=True, timeout=float(segundos) + 5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return False
    out = (r.stdout or "").strip()
    return out in ("si", "aprender") or (out == si)


def cerrar(id):
    """Cierra la tarjeta con ese id. No espera ventana: voz-tarjeta cerrar es rápido."""
    ident = id or "aviso"
    if _anotar("cerrar", id=ident):
        return
    t = _tarjeta()
    if t:
        try:
            subprocess.run(_argv(t, "cerrar", str(ident)), timeout=2, check=False,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            pass
        return
    try:
        subprocess.Popen(
            ["notify-send", "-t", "1", "-a", "Lexa", "Lexa", " "],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError:
        pass
