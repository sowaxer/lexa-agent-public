"""Borrar mis datos: todo lo que Lexa guarda de la persona.

Siempre: carpeta de datos de la app, historial y estadísticas de dictado, gasto
(uso.jsonl y rotados), memoria y charlas de Lexa (solo esos dos archivos, nunca el
resto de la carpeta de Obsidian), frases.txt, aprendidas.txt y cachés de voz.
Opcional y aparte (claves=True): claves (.env, xai.env, credenciales de Groq, las cifradas en el
llavero del sistema) y config.
"""
import os
import shutil
from pathlib import Path

from flow_lexa import paths

_CACHE_CONSERVAR = ("run",)   # sockets y banderas de procesos en marcha: no son datos


def _seguro(d):
    """No borra la home, la raíz ni una ruta demasiado corta."""
    try:
        d = Path(d).resolve()
    except OSError:
        return False
    if d in (Path("/"), Path.home().resolve(), paths.home_login().resolve()):
        return False
    return len(d.parts) >= 3


def _frases_path():
    return Path(os.environ.get("VOZ_FRASES") or (paths.voz_config_dir() / "frases.txt"))


def _objetivos(claves=False):
    """[(ruta, 'dir'|'archivo')] que existen. 'dir' = se vacía su contenido, la carpeta queda."""
    cand = [(paths.data_dir(), "dir")]
    hist = paths.historial_path()
    cand += [(hist, "archivo"), (paths.estadisticas_path(), "archivo")]
    uso = paths.lexa_bot_uso_path()
    for n in (uso.name, uso.name + ".1", "gasto_estado.json", "avisos_estado.json"):
        cand.append((uso.with_name(n), "archivo"))
    notas = paths.lexa_notas_dir()
    cand += [(notas / "Memoria.md", "archivo"), (notas / "Charlas.md", "archivo")]
    cand += [(_frases_path(), "archivo"), (paths.aprendidas_path(), "archivo")]
    cand.append((paths.voz_cache_dir(), "dir"))
    if claves:
        from flow_lexa import claves as _claves
        cand += [(paths.voz_env_path(), "archivo"), (paths.hyprwhspr_credentials(), "archivo"),
                 (paths.voz_config(), "archivo"), (_claves.xai_env_path(), "archivo")]
    out, vistos = [], set()
    for ruta, tipo in cand:
        ruta = Path(ruta)
        if not _seguro(ruta) or ruta.is_symlink():
            continue
        if (tipo == "dir" and not ruta.is_dir()) or (tipo == "archivo" and not ruta.is_file()):
            continue
        k = str(ruta.resolve())
        if k in vistos:
            continue
        vistos.add(k)
        out.append((ruta, tipo))
    return out


def _hijos(ruta):
    try:
        hijos = list(ruta.iterdir())
    except OSError:
        return []
    if ruta == paths.voz_cache_dir():
        hijos = [h for h in hijos if h.name not in _CACHE_CONSERVAR]
    return hijos


def _archivos(claves=False):
    """Todos los archivos que se borrarían (sin repetir)."""
    vistos, out = set(), []
    for ruta, tipo in _objetivos(claves):
        if tipo == "archivo":
            fs = [ruta]
        else:
            fs = []
            for h in _hijos(ruta):
                if h.is_dir() and not h.is_symlink():
                    fs += [f for f in h.rglob("*") if f.is_file() and not f.is_symlink()]
                elif h.is_file() and not h.is_symlink():
                    fs.append(h)
        for f in fs:
            k = str(f.resolve())
            if k not in vistos:
                vistos.add(k)
                out.append(f)
    return out


def _en_llavero():
    """Nombres de claves de Lexa guardadas cifradas en el llavero (nunca los valores)."""
    from flow_lexa import secreto
    try:
        return [n for n in secreto.SECRETOS if secreto.leer(n)]
    except Exception:
        return []


def rutas(claves=False):
    """Lo que el diálogo le muestra a la persona antes de borrar (una línea por ruta)."""
    res = []
    for ruta, tipo in _objetivos(claves):
        res.append(f"{ruta}/…" if tipo == "dir" else str(ruta))
    if claves and _en_llavero():
        from flow_lexa import textos as tx
        res.append(tx.BORRAR_DATOS_LLAVERO)
    return res


def resumen(claves=False):
    """(cantidad de archivos, bytes) que se borrarían."""
    n = tam = 0
    for f in _archivos(claves):
        n += 1
        try:
            tam += f.stat().st_size
        except OSError:
            pass
    return n, tam


def borrar_todo(claves=False):
    """Borra lo listado por rutas(). Devuelve archivos borrados."""
    n, _ = resumen(claves)
    if claves:
        from flow_lexa import secreto
        try:
            secreto.borrar_todo()
        except Exception:
            pass
    for ruta, tipo in _objetivos(claves):
        if tipo == "archivo":
            try:
                ruta.unlink()
            except OSError:
                pass
            continue
        for hijo in _hijos(ruta):
            try:
                if hijo.is_dir() and not hijo.is_symlink():
                    shutil.rmtree(hijo)
                else:
                    hijo.unlink()
            except OSError:
                pass
    return n
