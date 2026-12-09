"""Apps instaladas (.desktop) y navegador del sistema, sin dependencias (ni GTK ni cairo).

Lo usa voz-app ("abrí Firefox", "abrime el navegador") y voz_clave.pedido_abrir_app. Las carpetas salen de
XDG_DATA_HOME y XDG_DATA_DIRS (más flatpak), así que las pruebas apuntan a una carpeta temporal con .desktop falsos.
"""
import difflib
import glob
import os
import re
import shutil
import subprocess
import unicodedata

# Lo que se dice pero no es parte del nombre: "abrime la app de Spotify", "el programa Obsidian".
_RELLENO = {"el", "la", "los", "las", "un", "una", "mi", "mis", "app", "aplicacion", "programa", "de", "del",
            "the", "my", "application", "program", "please", "por", "favor"}
_NAVEGADOR = {"navegador", "navegador web", "navegador de internet", "browser", "web browser", "internet",
              "el navegador", "el browser", "explorador", "explorador web"}


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def carpetas():
    home = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    dirs = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    extra = ["/var/lib/flatpak/exports/share", os.path.join(home, "flatpak", "exports", "share")]
    out = []
    for d in [home] + dirs + extra:
        d = os.path.join(d, "applications")
        if d not in out and os.path.isdir(d):
            out.append(d)
    return out


def _leer(path):
    d, en = {}, False
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for ln in f:
                ln = ln.strip()
                if ln.startswith("["):
                    if en:
                        break
                    en = ln == "[Desktop Entry]"
                elif en and "=" in ln and not ln.startswith("#"):
                    k, v = ln.split("=", 1)
                    d.setdefault(k.strip(), v.strip())
    except OSError:
        return None
    return d


def indice():
    """[dict(id, nombre, nombres, gen, kw, exe, path)] sin repetir id (la carpeta del usuario manda)."""
    vistos, out = set(), []
    for c in carpetas():
        for path in sorted(glob.glob(os.path.join(c, "**", "*.desktop"), recursive=True)):
            id_ = os.path.relpath(path, c)[:-8].replace(os.sep, "-")
            if id_ in vistos:
                continue
            d = _leer(path)
            if not d or d.get("Type", "Application") != "Application":
                continue
            if d.get("NoDisplay", "").lower() == "true" or d.get("Hidden", "").lower() == "true":
                continue
            vistos.add(id_)
            nombres = [n for n in (d.get("Name[es]"), d.get("Name")) if n]
            exe = ""
            for tok in (d.get("Exec") or "").split():
                if "=" in tok and "/" not in tok.split("=")[0]:
                    continue  # env FOO=bar
                if tok != "env":
                    exe = os.path.basename(tok.strip('"'))
                    break
            kws = ((d.get("Keywords[es]") or "") + ";" + (d.get("Keywords") or "")).split(";")
            out.append(dict(id=id_, nombre=nombres[0] if nombres else id_, nombres=[norm(n) for n in nombres] or [norm(id_)],
                            gen=[norm(g) for g in ((d.get("GenericName[es]") or ""), (d.get("GenericName") or "")) if g],
                            kw=[norm(k) for k in kws if k.strip()], exe=norm(exe), idn=norm(id_.split(".")[-1]),
                            idc=norm(id_), path=path))
    return out


def _consulta(q):
    palabras = [p for p in norm(q).split() if p not in _RELLENO]
    return " ".join(palabras)


def _puntaje(app, q):
    """0 si no sirve; más alto = mejor. q ya normalizada y sin relleno."""
    nombres = app["nombres"]
    exactos = set(nombres) | {app["exe"], app["idn"], app["idc"]}
    if q in exactos:
        return 100
    pq = set(q.split())
    mejor = 0
    for n in nombres + [app["idn"], app["exe"]]:
        if not n:
            continue
        if n.startswith(q + " ") or n.endswith(" " + q):
            mejor = max(mejor, 85)
        elif pq and pq <= set(n.split()):
            mejor = max(mejor, 75)
        elif q.replace(" ", "") == n.replace(" ", ""):
            mejor = max(mejor, 95)  # "visual studio code" vs "visualstudiocode", "libre office"
        elif len(q) >= 4 and n.startswith(q):
            mejor = max(mejor, 70)
        if len(q) >= 4:
            r = difflib.SequenceMatcher(None, q, n).ratio()
            if r >= 0.8:
                mejor = max(mejor, int(r * 60))
            # nombre largo con una palabra casi igual a q: "Mozilla Firefox" ~ "firefx"
            for w in n.split():
                rw = difflib.SequenceMatcher(None, q, w).ratio()
                if rw >= 0.82:
                    mejor = max(mejor, int(rw * 62))
    if mejor:
        return mejor
    if any(pq <= set(g.split()) for g in app["gen"]):
        return 55
    if q in app["kw"]:
        return 50
    return 0


def buscar(q, apps=None):
    """La app instalada que mejor responde a q (dict) o None."""
    q = _consulta(q)
    if not q:
        return None
    mejores = []
    for a in (apps if apps is not None else indice()):
        p = _puntaje(a, q)
        if p >= 50:
            mejores.append((p, -len(a["nombres"][0]), a))
    if not mejores:
        return None
    mejores.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return mejores[0][2]


def es_navegador(q):
    return norm(q) in {norm(x) for x in _NAVEGADOR} or _consulta(q) in {norm(x) for x in _NAVEGADOR}


def navegador_id():
    """Id del .desktop del navegador por defecto ('firefox.desktop' -> 'firefox') o ''."""
    for cmd in (["xdg-settings", "get", "default-web-browser"],
                ["xdg-mime", "query", "default", "x-scheme-handler/https"]):
        if not shutil.which(cmd[0]):
            continue
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            continue
        v = (r.stdout or "").strip().splitlines()
        if r.returncode == 0 and v and v[0].endswith(".desktop"):
            return v[0][:-8]
    return ""


def navegador_exe():
    """Nombre del proceso del navegador por defecto ('firefox'), para saber si está abierto; '' si no se sabe."""
    id_ = navegador_id()
    for a in indice():
        if a["id"] == id_ and a["exe"]:
            return a["exe"]
    return id_.split(".")[-1].lower() if id_ else ""


def lanzar(id_):
    """Lanza el .desktop con gtk-launch (o gio launch). True si pudo arrancar el lanzador."""
    if shutil.which("gtk-launch"):
        cmd = ["gtk-launch", id_]
    elif shutil.which("gio"):
        app = next((a for a in indice() if a["id"] == id_), None)
        if not app:
            return False
        cmd = ["gio", "launch", app["path"]]
    else:
        return False
    try:
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        return False
    return True
