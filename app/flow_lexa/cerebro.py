"""Captura rápida y búsqueda de solo lectura en la carpeta de Obsidian configurada.

No corre git. Nunca escribe en el cerebro real durante tests
(FLOW_LEXA_CEREBRO + exigir_escritura_ok).
"""
import datetime
import os
import re
import subprocess
from pathlib import Path

from flow_lexa.io_atomico import escribir_atomico
from flow_lexa.paths import (
    cerebro_diario,
    cerebro_inbox,
    cerebro_raiz,
    es_test,
    exigir_escritura_ok,
)
from flow_lexa.util import normalizar, truncar
from flow_lexa import textos as tx

CARPETAS_LINK = ("Proyectos", "Ideas", "Automatizaciones")
CARPETAS_DESTINO = ("Inbox",) + CARPETAS_LINK
MAX_ARCHIVOS = 400
MAX_BYTES = 80 * 1024
MAX_HITS = 8
ORIGEN_DEFAULT = "flow-lexa"

FAKE_IA = {
    "titulo": "Nota de prueba",
    "etiquetas": ["inbox"],
    "carpeta": "Inbox",
}

# Claves / contraseñas: no guardar. "clave" suelta en español no cuenta.
_RE_SECRETO = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    # Equivalente a voice/bin/voz_tachar.py (mantener alineados): sk- incluye guiones/_ (sk-ant-api03-, sk-proj-)
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    re.compile(r"\bxai-[A-Za-z0-9]{20,}"),
    re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bBearer\s+[A-Za-z0-9_\-.]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(
        r"(?i)\b(api[_-]?key|secret[_-]?key|contraseña|password|passwd)\s*[:=]\s*\S{8,}"
    ),
    re.compile(r"(?i)\b(LEXA_ANTHROPIC_KEY|anthropic[_-]?api[_-]?key|GROQ_API_KEY)\s*[:=]\s*\S+"),
)

_RE_FECHA_NOM = re.compile(r"^\d{4}-\d{2}-\d{2}(?:-\d{4})?-")
_abrir = None


def set_abrir(fn):
    global _abrir
    _abrir = fn


def ahora(ahora_dt=None):
    if ahora_dt is not None:
        dt = ahora_dt
    else:
        env = os.environ.get("FLOW_LEXA_AHORA")
        if env:
            try:
                dt = datetime.datetime.fromisoformat(env)
            except ValueError:
                dt = datetime.datetime.now().astimezone()
        else:
            dt = datetime.datetime.now().astimezone()
    if isinstance(dt, datetime.datetime) and dt.tzinfo is None:
        dt = dt.astimezone()
    return dt


def parece_secreto(texto):
    """True si el texto parece una clave, token o contraseña."""
    s = texto or ""
    for rx in _RE_SECRETO:
        if rx.search(s):
            return True
    return False


def slug(titulo, n=40):
    s = re.sub(r"[^\w\s-]", "", (titulo or "").lower(), flags=re.UNICODE)
    s = re.sub(r"[-\s]+", "-", s).strip("-")
    return (s[: int(n)] or "nota").strip("-") or "nota"


def titulo_de(texto):
    s = " ".join((texto or "").strip().split())
    if not s:
        return "nota"
    return truncar(s, 48).rstrip("….,;:") or "nota"


def _claves_archivo(path):
    stem = Path(path).stem
    corto = _RE_FECHA_NOM.sub("", stem) or stem
    crudas = (stem, corto, stem.replace("-", " "), corto.replace("-", " "))
    out = []
    vistos = set()
    for c in crudas:
        c = " ".join(c.split()).strip()
        if len(c) < 3:
            continue
        k = c.lower()
        if k in vistos:
            continue
        vistos.add(k)
        out.append((c, stem))
    return out


def indice_enlaces(raiz=None):
    """Notas en Proyectos / Ideas / Automatizaciones. Solo lectura."""
    raiz = Path(raiz) if raiz else cerebro_raiz()
    if raiz is None:
        return []
    out = []
    for carpeta in CARPETAS_LINK:
        d = raiz / carpeta
        try:
            if not d.is_dir():
                continue
            hijos = list(d.iterdir())
        except OSError:
            continue
        for p in hijos:
            if not p.is_file() or p.suffix.lower() != ".md":
                continue
            if p.name.startswith("."):
                continue
            out.append({
                "path": p,
                "stem": p.stem,
                "carpeta": carpeta,
                "claves": _claves_archivo(p),
            })
    return out


def enlazar(texto, indice=None, raiz=None):
    """Inserta [[stem]] si el texto menciona una nota existente (por nombre)."""
    texto = texto or ""
    indice = indice if indice is not None else indice_enlaces(raiz=raiz)
    if not texto or not indice:
        return texto
    cands = []
    for n in indice:
        for clave, stem in n.get("claves") or []:
            cands.append((len(clave), clave, stem))
    cands.sort(key=lambda x: -x[0])
    usados = set()
    out = texto
    for _ln, clave, stem in cands:
        if stem in usados:
            continue
        if f"[[{stem}]]" in out:
            usados.add(stem)
            continue
        rx = re.compile(r"(?<!\[\[)\b" + re.escape(clave) + r"\b", re.IGNORECASE)
        if not rx.search(out):
            continue
        out = rx.sub(lambda _m, s=stem: f"[[{s}]]", out, count=1)
        usados.add(stem)
    return out


def _front_matter(fecha, origen, etiquetas=None, carpeta=None):
    lineas = ["---", f"fecha: {fecha}", f"origen: {origen or ORIGEN_DEFAULT}"]
    tags = [str(t).strip() for t in (etiquetas or []) if str(t).strip()]
    if tags:
        lineas.append("etiquetas: [" + ", ".join(tags[:3]) + "]")
    if carpeta and carpeta != "Inbox":
        lineas.append(f"carpeta: {carpeta}")
    lineas.append("---")
    return "\n".join(lineas)


def _carpeta_ok(nombre):
    s = str(nombre or "").strip()
    for c in CARPETAS_DESTINO:
        if s.lower() == c.lower():
            return c
    return "Inbox"


def destino_carpeta(carpeta="Inbox", raiz=None):
    raiz = Path(raiz) if raiz else cerebro_raiz()
    if raiz is None:
        return None
    c = _carpeta_ok(carpeta)
    if c == "Inbox":
        return raiz / "Inbox"
    return raiz / c


def _nombre_archivo(dt, titulo):
    fecha = dt.strftime("%Y-%m-%d")
    hm = dt.strftime("%H%M")
    return f"{fecha}-{hm}-{slug(titulo)}.md"


def armar_markdown(texto, ahora_dt=None, origen=ORIGEN_DEFAULT, etiquetas=None,
                   carpeta="Inbox", raiz=None, enlaces=True):
    dt = ahora(ahora_dt)
    titulo = titulo_de(texto)
    cuerpo = (texto or "").strip()
    if enlaces:
        cuerpo = enlazar(cuerpo, raiz=raiz)
    fm = _front_matter(
        dt.strftime("%Y-%m-%d %H:%M"),
        origen or ORIGEN_DEFAULT,
        etiquetas=etiquetas,
        carpeta=carpeta,
    )
    md = fm + "\n\n# " + titulo + "\n\n" + cuerpo + "\n"
    return {
        "titulo": titulo,
        "nombre": _nombre_archivo(dt, titulo),
        "markdown": md,
        "carpeta": _carpeta_ok(carpeta),
        "fecha": dt,
    }


def guardar_nota(texto, ahora_dt=None, origen=ORIGEN_DEFAULT, etiquetas=None,
                 carpeta="Inbox", raiz=None, enlaces=True, propuesta=None):
    """Escribe un .md corto. No guarda si parece una clave. No hace git."""
    if propuesta:
        etiquetas = propuesta.get("etiquetas") if etiquetas is None else etiquetas
        carpeta = propuesta.get("carpeta") or carpeta
        if propuesta.get("titulo"):
            texto_titulo = str(propuesta.get("titulo") or "").strip()
        else:
            texto_titulo = ""
    else:
        texto_titulo = ""
    raw = (texto or "").strip()
    if not raw:
        return {"ok": False, "aviso": tx.ESCRIBI_NOTA, "sensible": False}
    if parece_secreto(raw):
        return {
            "ok": False,
            "aviso": tx.PARECE_CLAVE_GUARDE,
            "sensible": True,
        }
    raiz = Path(raiz) if raiz else cerebro_raiz()
    if raiz is None:
        return {"ok": False, "aviso": tx.OBSIDIAN_SIN_CARPETA}
    exigir_escritura_ok(raiz)
    cuerpo = raw
    tags = etiquetas
    dest_c = carpeta
    arm = armar_markdown(
        cuerpo, ahora_dt=ahora_dt, origen=origen, etiquetas=tags,
        carpeta=dest_c, raiz=raiz, enlaces=enlaces,
    )
    if texto_titulo:
        arm["titulo"] = truncar(texto_titulo, 48).rstrip("…") or arm["titulo"]
        dt = arm["fecha"]
        arm["nombre"] = _nombre_archivo(dt, arm["titulo"])
        fm = _front_matter(
            dt.strftime("%Y-%m-%d %H:%M"),
            origen or ORIGEN_DEFAULT,
            etiquetas=tags,
            carpeta=arm["carpeta"],
        )
        arm["markdown"] = fm + "\n\n# " + arm["titulo"] + "\n\n" + (
            enlazar(cuerpo, raiz=raiz) if enlaces else cuerpo
        ).strip() + "\n"
    carp = destino_carpeta(arm["carpeta"], raiz=raiz)
    exigir_escritura_ok(carp)
    carp.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(carp, 0o700)
    except OSError:
        pass
    dest = carp / arm["nombre"]
    n = 2
    stem = dest.stem
    while True:  # reservar el nombre (O_EXCL): dos notas iguales en el mismo minuto no se pisan
        try:
            os.close(os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            break
        except FileExistsError:
            dest = carp / f"{stem}-{n}.md"
            n += 1
    escribir_atomico(dest, arm["markdown"], backup=False, modo=0o600)
    return {
        "ok": True,
        "path": dest,
        "titulo": arm["titulo"],
        "carpeta": arm["carpeta"],
        "aviso": tx.NOTA_EN.format(ruta=f"{arm['carpeta']}/{dest.name}"),
        "sensible": False,
        "markdown": arm["markdown"],
    }


def _parse_ia(bruto):
    import json
    s = (bruto or "").strip()
    if s.startswith("```"):
        s = s.strip("`")
        if s.lower().startswith("json"):
            s = s[4:]
        s = s.strip()
    try:
        d = json.loads(s)
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict):
        return None
    titulo = str(d.get("titulo") or d.get("title") or "").strip()
    tags = d.get("etiquetas") or d.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    if not isinstance(tags, list):
        tags = []
    tags = [str(t).strip().lstrip("#") for t in tags if str(t).strip()][:3]
    carpeta = _carpeta_ok(d.get("carpeta") or d.get("folder") or "Inbox")
    if not titulo:
        return None
    return {"titulo": truncar(titulo, 60), "etiquetas": tags, "carpeta": carpeta}


def ordenar_ia(texto, fake=None):
    """Un llamado a Claude. Muestra propuesta; no guarda. Respeta el presupuesto."""
    from flow_lexa import resumen
    raw = (texto or "").strip()
    if not raw:
        return {"ok": False, "aviso": tx.ESCRIBI_NOTA, "propuesta": None}
    if parece_secreto(raw):
        return {
            "ok": False,
            "aviso": tx.PARECE_CLAVE_CLAUDE,
            "propuesta": None,
            "sensible": True,
        }
    sistema = (
        "Clasificá esta nota corta (español argentino). Devolvé SOLO un JSON "
        "con: titulo (string corto, sin fecha), etiquetas (array de 1 a 3 "
        "palabras), carpeta (Inbox, Proyectos, Ideas o Automatizaciones). "
        "Sin markdown."
    )
    fake_txt = fake
    if fake_txt is None:
        import json
        fake_txt = json.dumps(FAKE_IA, ensure_ascii=False)
    bruto, err = resumen.generar_texto(
        sistema, raw, fake=fake_txt, json_mode=True, max_tokens=400,
    )
    if err == "tope":
        return {
            "ok": False,
            "aviso": tx.TOPE_API,
            "propuesta": None,
        }
    if err:
        return {
            "ok": False,
            "aviso": tx.NO_PUDE_ORDENAR_NOTA,
            "propuesta": None,
        }
    prop = _parse_ia(bruto) or dict(FAKE_IA)
    prop["carpeta"] = _carpeta_ok(prop.get("carpeta"))
    return {"ok": True, "aviso": "", "propuesta": prop}


def _saltar_dir(nombre):
    n = (nombre or "").lower()
    return n in (".git", ".obsidian", ".trash", "__pycache__", "node_modules")


def buscar(q, raiz=None, n=MAX_HITS):
    """Títulos y contenido. Solo lectura. Ignora .git. Límite de archivos/tamaño."""
    qn = normalizar(q)
    if not qn:
        return []
    try:
        n = max(1, min(int(n), 20))
    except (TypeError, ValueError):
        n = MAX_HITS
    raiz = Path(raiz) if raiz else cerebro_raiz()
    if raiz is None:
        return []
    out = []
    vistos = 0
    try:
        if not raiz.is_dir():
            return []
    except OSError:
        return []
    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames[:] = [d for d in dirnames if not _saltar_dir(d) and not d.startswith(".")]
        base = Path(dirpath)
        if (base / ".git").is_dir() and base != raiz:
            dirnames[:] = []
            continue
        for nom in filenames:
            if vistos >= MAX_ARCHIVOS:
                return out[:n]
            if not nom.lower().endswith((".md", ".txt")):
                continue
            if nom.startswith("."):
                continue
            p = base / nom
            try:
                if p.is_symlink():
                    continue
                st = p.stat()
            except OSError:
                continue
            if st.st_size > MAX_BYTES:
                continue
            vistos += 1
            try:
                cuerpo = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if len(cuerpo) > MAX_BYTES:
                cuerpo = cuerpo[:MAX_BYTES]
            blob = normalizar(nom + " " + cuerpo)
            if qn not in blob:
                continue
            try:
                rel = str(p.resolve().relative_to(Path(raiz).resolve()))
            except (ValueError, OSError):
                try:
                    rel = str(p.relative_to(raiz))
                except ValueError:
                    rel = nom
            titulo = nom
            for line in cuerpo.splitlines()[:16]:
                s = line.strip()
                if s.startswith("#"):
                    t = s.lstrip("#").strip()
                    if t:
                        titulo = t
                        break
            out.append({
                "tipo": "nota",
                "pagina": "cerebro",
                "id": str(p),
                "path": str(p),
                "titulo": truncar(titulo, 80),
                "sub": truncar(rel, 80),
            })
            if len(out) >= n:
                return out
    return out[:n]


def abrir(path):
    """Abre la nota con xdg-open (o FLOW_LEXA_XDG_OPEN). No sigue a red."""
    p = Path(path)
    if _abrir is not None:
        return bool(_abrir(p))
    if es_test() and not os.environ.get("FLOW_LEXA_XDG_OPEN"):
        return False
    cmd = os.environ.get("FLOW_LEXA_XDG_OPEN") or "xdg-open"
    try:
        r = subprocess.run(
            [cmd, str(p)],
            capture_output=True, timeout=8, check=False,
        )
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def cmd_nota(argv=None):
    """flow-lexa nota \"texto\" [--ia] [--guardar]."""
    argv = list(argv or [])
    flags = {a for a in argv if a.startswith("-")}
    palabras = [a for a in argv if not a.startswith("-")]
    texto = " ".join(palabras).strip()
    if not texto:
        print('uso: flow-lexa nota "texto" [--ia] [--guardar]')
        return 2
    if "--ia" in flags:
        r = ordenar_ia(texto)
        if not r.get("ok"):
            print(r.get("aviso") or tx.NO_PUDE_ORDENAR_NOTA)
            return 1
        prop = r["propuesta"] or {}
        print("Propuesta (Claude, un llamado):")
        print("  Título: " + str(prop.get("titulo") or ""))
        tags = prop.get("etiquetas") or []
        if tags:
            print("  Etiquetas: " + ", ".join(tags))
        print("  Carpeta: " + str(prop.get("carpeta") or "Inbox"))
        if "--guardar" not in flags and "--si" not in flags:
            print("Pasá --guardar para aplicar esta propuesta.")
            return 0
        g = guardar_nota(texto, origen="cli", propuesta=prop)
        if not g.get("ok"):
            print(g.get("aviso") or "No pude guardar.")
            return 1
        print(str(g["path"]))
        return 0
    g = guardar_nota(texto, origen="cli")
    if not g.get("ok"):
        print(g.get("aviso") or "No pude guardar.")
        return 1
    print(str(g["path"]))
    return 0
