"""Actualizaciones de Lexa con un botón.

- La versión instalada se anota en ~/.local/share/lexa/version (la escribe install.sh).
- Si el paquete del sistema (/usr/share/lexa, LEXA_PAQUETE_DIR) trae una versión mayor, se usa ese tar local
  antes que GitHub (gana la más nueva).
- La versión nueva se mira en una dirección configurable (LEXA_FUENTE_VERSION / LEXA_FUENTE_TAR,
  por entorno o en config.txt). Pueden ser file:// para probar sin internet.
- Si algo falla (sin red, 404, repo privado) NO se le muestra nada a la persona: solo se registra.
- Una copia de desarrollo (repo git que no está en ~/.local/share/lexa/fuente) nunca busca ni ofrece nada.
"""
import json
import logging
import os
import shutil
import signal
import subprocess
import tarfile
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

from flow_lexa import __version__ as VERSION_CODIGO
from flow_lexa import paths

log = logging.getLogger("lexa.actualizar")

FUENTE_VERSION = "https://raw.githubusercontent.com/vurix-research/lexa-agent-public/main/VERSION"
FUENTE_TAR = "https://github.com/vurix-research/lexa-agent-public/archive/refs/heads/main.tar.gz"
CADA_SEGUNDOS = 24 * 3600
MAX_TAR_BYTES = 300 * 1024 * 1024
MAX_VERSION_BYTES = 256
TIMEOUT_INSTALAR = 1800

# Errores en palabras simples (lo que ve la persona).
ERR_SIN_RED = "No pude bajar la versión nueva. Revisá tu conexión a internet y probá de nuevo."
ERR_ARCHIVO = "La versión nueva no vino completa. Probá de nuevo en un rato."
ERR_INSTALAR = "La actualización no terminó y Lexa pudo quedar a medias. Probá actualizar de nuevo; si algo no anda, volvé a instalar Lexa."
ERR_DESARROLLO = "Esta copia de Lexa se actualiza a mano, no desde acá."


# ------------------------------------------------------------------ rutas y configuración
def _env_dir(var, defecto):
    base = os.environ.get(var)
    return Path(base) if base else Path.home() / defecto


def dir_datos():
    """~/.local/share/lexa (respeta XDG_DATA_HOME)."""
    return _env_dir("XDG_DATA_HOME", ".local/share") / "lexa"


def dir_cache():
    """~/.cache/lexa (respeta XDG_CACHE_HOME)."""
    return _env_dir("XDG_CACHE_HOME", ".cache") / "lexa"


def dir_fuente():
    return dir_datos() / "fuente"


def archivo_version():
    return dir_datos() / "version"


def _config_txt(clave):
    try:
        for linea in paths.voz_config().read_text(encoding="utf-8", errors="replace").splitlines():
            k, sep, v = linea.strip().partition("=")
            if sep and k.strip() == clave:
                return v.strip().strip("\"'")
    except OSError:
        pass
    return ""


def _fuente(clave, defecto):
    """Entorno > config.txt > valor por defecto."""
    return (os.environ.get(clave) or "").strip() or _config_txt(clave) or defecto


def fuente_version():
    return _fuente("LEXA_FUENTE_VERSION", FUENTE_VERSION)


def fuente_tar():
    return _fuente("LEXA_FUENTE_TAR", FUENTE_TAR)


# ------------------------------------------------------------------ versiones
def parsear(v):
    """'1.3.0' -> (1, 3, 0). None si no es x.y.z numérico."""
    try:
        partes = str(v).strip().lstrip("vV").split(".")
        if not 1 <= len(partes) <= 4 or not all(p.isdigit() for p in partes):
            return None
        t = tuple(int(p) for p in partes)
        return t + (0,) * (3 - len(t)) if len(t) < 3 else t
    except (TypeError, ValueError):
        return None


def es_mayor(a, b):
    """True si la versión a es más nueva que b (comparación numérica, no de texto)."""
    ta, tb = parsear(a), parsear(b)
    return ta is not None and tb is not None and ta > tb


def version_instalada():
    try:
        v = archivo_version().read_text(encoding="utf-8").strip().splitlines()[0].strip()
        if parsear(v):
            return v
    except (OSError, IndexError):
        pass
    return VERSION_CODIGO


def _abrir(url, timeout):
    if urllib.parse.urlparse(str(url)).scheme.lower() not in ("https", "file"):
        raise ValueError("esquema no permitido")
    req = urllib.request.Request(url, headers={"User-Agent": "lexa-actualizar"})
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 (http/https/file a propósito)


def version_remota(timeout=5):
    """La versión publicada, o None si no se pudo mirar (sin red, 404...). Nunca lanza."""
    try:
        with _abrir(fuente_version(), timeout) as r:
            texto = r.read(MAX_VERSION_BYTES).decode("utf-8", "replace")
        v = (texto.strip().splitlines() or [""])[0].strip()
        if parsear(v):
            return v
        log.info("la versión publicada no se entiende: %r", v[:40])
    except Exception as e:  # noqa: BLE001 - jamás debe colgar ni romper la app
        log.info("no pude mirar la versión nueva: %s", e)
    return None


# ------------------------------------------------------------------ paquete del sistema (.deb/.rpm)
def dir_paquete():
    """Carpeta que deja el paquete del sistema (LEXA_PAQUETE_DIR la cambia, para tests)."""
    return Path(os.environ.get("LEXA_PAQUETE_DIR") or "/usr/share/lexa")


def version_paquete():
    """Versión que trae el paquete del sistema (si el tar local también está), o None."""
    try:
        d = dir_paquete()
        if not (d / "lexa.tar.gz").is_file():
            return None
        v = (d / "VERSION").read_text(encoding="utf-8").strip().splitlines()[0].strip()
        return v if parsear(v) else None
    except (OSError, IndexError):
        return None


def mejor_fuente(timeout=5):
    """(versión, url del tar) de la fuente más nueva entre el paquete local y GitHub, o None si
    ninguna es más nueva que la instalada. Con empate gana el paquete local (sin internet)."""
    inst = version_instalada()
    local = version_paquete()
    if local is not None and not es_mayor(local, inst):
        local = None
    remota = version_remota(timeout)
    if remota is not None and not es_mayor(remota, inst):
        remota = None
    if local is not None and (remota is None or not es_mayor(remota, local)):
        return local, (dir_paquete() / "lexa.tar.gz").as_uri()
    if remota is not None:
        return remota, fuente_tar()
    return None


def version_disponible(timeout=5):
    """La versión más nueva que se puede instalar (paquete local o GitHub), sea o no mayor que la instalada,
    o None si no se pudo mirar nada."""
    cand = [v for v in (version_paquete(), version_remota(timeout)) if v]
    return max(cand, key=parsear) if cand else None


# ------------------------------------------------------------------ copia de desarrollo
def _raiz_repo(inicio=None):
    """Carpeta con .git por encima del código que corre (None si no hay: instalación normal)."""
    p = Path(inicio or __file__).resolve()
    for _ in range(5):
        p = p.parent
        if (p / ".git").exists():
            return p
    return None


def _repo_instalado():
    """Carpeta desde la que se instaló Lexa (la escribe install.sh en ~/.config/voz/repo), o None."""
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        texto = (base / "voz" / "repo").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return Path(texto) if texto else None


def es_copia_desarrollo(inicio=None):
    """True si Lexa corre desde un repo git que no es la fuente instalada, o si se instaló desde uno
    (la app copiada a ~/.local/share/flow-lexa-app no tiene .git: se mira ~/.config/voz/repo)."""
    raiz = _raiz_repo(inicio)
    if raiz is None:
        repo = _repo_instalado()
        if repo is not None and (repo / ".git").exists():
            raiz = repo
    if raiz is None:
        return False
    try:
        f = dir_fuente().resolve()
        return not (raiz == f or f in raiz.parents)
    except OSError:
        return True


# ------------------------------------------------------------------ búsqueda (1 vez cada 24 h)
def _estado_path():
    return dir_cache() / "ultima-busqueda.json"


def _leer_estado():
    try:
        d = json.loads(_estado_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _guardar(path, texto):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(texto, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        log.info("no pude guardar %s: %s", path.name, e)


def nueva_version(timeout=5, inicio=None):
    """Versión nueva publicada (str) o None si no hay / no se pudo mirar / es copia de desarrollo."""
    if es_copia_desarrollo(inicio):
        return None
    f = mejor_fuente(timeout)
    return f[0] if f else None


def hay_nueva(timeout=5, inicio=None):
    return nueva_version(timeout, inicio) is not None


def atajos_instalados():
    """¿Lexa ya tenía puestos sus atajos? (Hyprland: include de flow-lexa-binds; otros escritorios: los suyos.)"""
    try:
        from flow_lexa import atajos_hypr
        archivos = atajos_hypr.archivos_config()
        if archivos:
            return bool(atajos_hypr.tiene_include(archivos))
        from flow_lexa import atajos_escritorio
        return bool(atajos_escritorio.tiene_actual())
    except Exception:
        return False


def atajos_instalados_flag():
    """--si-atajos solo si ya estaban instalados; si no, --sin-atajos (una actualización no los agrega sola)."""
    return "--si-atajos" if atajos_instalados() else "--sin-atajos"

def buscar_si_toca(forzar=False, ahora=None, timeout=5, inicio=None):
    """Mira si hay versión nueva, como mucho una vez cada 24 h (forzar=True se lo salta).
    Devuelve la versión nueva (str) o None. Dentro de las 24 h repite lo que ya encontró."""
    if es_copia_desarrollo(inicio):
        return None
    ahora = time.time() if ahora is None else ahora
    est = _leer_estado()
    ultima = est.get("fecha")
    if not forzar and isinstance(ultima, (int, float)) and 0 <= ahora - ultima < CADA_SEGUNDOS:
        v = est.get("nueva")
        return v if v and es_mayor(v, version_instalada()) else None
    v = nueva_version(timeout, inicio)
    _guardar(_estado_path(), json.dumps({"fecha": ahora, "nueva": v or ""}))
    return v


def _aviso_path():
    return dir_cache() / "version-avisada"


def _notificar(titulo, cuerpo):
    exe = shutil.which("notify-send")
    if not exe:
        return False
    try:
        subprocess.run([exe, "-a", "Lexa", titulo, cuerpo], timeout=5, check=False,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def avisar_una_vez(version, titulo, cuerpo, enviar=None):
    """Una sola notificación de escritorio por versión. True si se mandó ahora."""
    try:
        if _aviso_path().read_text(encoding="utf-8").strip() == str(version):
            return False
    except OSError:
        pass
    if not (enviar or _notificar)(titulo, cuerpo):
        return False
    _guardar(_aviso_path(), str(version) + "\n")
    return True


# ------------------------------------------------------------------ actualizar
def _extraer(tar_path, destino):
    """Extrae sin dejar salir nada de `destino` (rutas con .., enlaces raros, archivos especiales)."""
    base = Path(destino).resolve()
    with tarfile.open(tar_path, "r:*") as tf:
        for m in tf.getmembers():
            objetivo = (base / m.name).resolve()
            if base != objetivo and base not in objetivo.parents:
                raise ValueError("ruta fuera de la carpeta")
            if m.isdev() or m.isfifo():
                raise ValueError("archivo especial")
            if m.issym() or m.islnk():
                enlace = (objetivo.parent / m.linkname).resolve() if m.issym() else (base / m.linkname).resolve()
                if base != enlace and base not in enlace.parents:
                    raise ValueError("enlace fuera de la carpeta")
        try:
            tf.extractall(base, filter="data")
        except TypeError:  # Python sin filtros (<3.12)
            tf.extractall(base)


def _raiz_instalador(carpeta):
    c = Path(carpeta)
    if (c / "install.sh").is_file():
        return c
    for sub in sorted(p for p in c.iterdir() if p.is_dir()):
        if (sub / "install.sh").is_file():
            return sub
    return None


def _bajar(url, destino, timeout=30):
    total = 0
    with _abrir(url, timeout) as r, open(destino, "wb") as f:
        while True:
            trozo = r.read(1 << 16)
            if not trozo:
                break
            total += len(trozo)
            if total > MAX_TAR_BYTES:
                raise ValueError("archivo demasiado grande")
            f.write(trozo)
    if total == 0:
        raise ValueError("archivo vacío")


def _repuntar(nueva, viejas):
    """Lo que install.sh dejó apuntando a la carpeta temporal pasa a apuntar a la fuente definitiva."""
    viejas = [Path(v).resolve() for v in viejas]

    def apunta_a_vieja(p):
        try:
            r = Path(p).resolve()
        except OSError:
            return False
        return any(r == v or v in r.parents for v in viejas)

    repo = paths.voz_config().parent / "repo"
    try:
        if repo.is_file() and apunta_a_vieja(repo.read_text(encoding="utf-8").strip()):
            _guardar(repo, f"{nueva}\n")
    except OSError:
        pass
    enlace = Path.home() / ".local" / "bin" / "lexa"
    try:
        if enlace.is_symlink() and apunta_a_vieja(os.readlink(enlace)) or (
                enlace.is_symlink() and not enlace.exists()):
            tmp = enlace.with_name(".lexa.nuevo")
            if tmp.is_symlink() or tmp.exists():
                tmp.unlink()
            os.symlink(Path(nueva) / "bin" / "lexa", tmp)
            os.replace(tmp, enlace)
    except OSError as e:
        log.info("no pude actualizar el comando lexa: %s", e)


def _poner_fuente(origen):
    """Deja `origen` como ~/.local/share/lexa/fuente: primero la nueva, después se borra la vieja."""
    datos = dir_datos()
    fuente = dir_fuente()
    nueva = datos / f"fuente.nueva-{os.getpid()}"
    vieja = datos / f"fuente.vieja-{os.getpid()}"
    shutil.rmtree(nueva, ignore_errors=True)
    shutil.rmtree(vieja, ignore_errors=True)
    shutil.move(str(origen), str(nueva))          # mismo disco: es un renombre
    try:
        if fuente.exists() or fuente.is_symlink():
            os.replace(fuente, vieja)
        try:
            os.replace(nueva, fuente)
        except OSError:
            if vieja.exists():
                os.replace(vieja, fuente)          # vuelve todo como estaba
            raise
    except OSError:
        shutil.rmtree(nueva, ignore_errors=True)
        raise
    shutil.rmtree(vieja, ignore_errors=True)
    return fuente


def actualizar(progreso=None, timeout_instalar=TIMEOUT_INSTALAR, inicio=None):
    """Baja la versión nueva, la instala sin preguntas y deja la fuente en ~/.local/share/lexa/fuente.
    progreso(fraccion 0..1, clave) con clave en 'bajando' | 'instalando' | 'listo'.
    Devuelve (ok, mensaje): si falla, el mensaje está en palabras simples y todo queda como estaba."""
    def avanzar(f, clave):
        if progreso:
            try:
                progreso(f, clave)
            except Exception:  # noqa: BLE001
                pass

    if es_copia_desarrollo(inicio):
        return False, ERR_DESARROLLO
    datos = dir_datos()
    trabajo = None
    try:
        datos.mkdir(parents=True, exist_ok=True)
        trabajo = Path(tempfile.mkdtemp(prefix="actualizar-", dir=datos))
        avanzar(0.05, "bajando")
        tar = trabajo / "lexa.tar.gz"
        try:
            elegida = mejor_fuente(5)
            _bajar(elegida[1] if elegida else fuente_tar(), tar)
        except Exception as e:  # noqa: BLE001
            log.warning("no pude bajar la versión nueva: %s", e)
            return False, ERR_SIN_RED
        avanzar(0.35, "bajando")
        sacado = trabajo / "src"
        sacado.mkdir()
        try:
            _extraer(tar, sacado)
        except Exception as e:  # noqa: BLE001
            log.warning("la versión nueva no se pudo abrir: %s", e)
            return False, ERR_ARCHIVO
        raiz = _raiz_instalador(sacado)
        if raiz is None:
            log.warning("la versión nueva no trae instalador")
            return False, ERR_ARCHIVO
        tar.unlink(missing_ok=True)
        avanzar(0.45, "instalando")
        env = dict(os.environ, LEXA_NO_INTERACTIVO="1", LEXA_SKIP_SYSTEM="1")
        try:
            dir_cache().mkdir(parents=True, exist_ok=True)
            salida = open(dir_cache() / "actualizar.log", "wb")
        except OSError:
            salida = subprocess.DEVNULL
        try:
            proc = subprocess.Popen(["bash", "./install.sh", atajos_instalados_flag()], cwd=raiz, env=env,
                                    stdin=subprocess.DEVNULL, stdout=salida, stderr=subprocess.STDOUT,
                                    start_new_session=True)
            try:
                proc.wait(timeout=timeout_instalar)
            except subprocess.TimeoutExpired:
                # matar todo el grupo: bash y lo que haya lanzado install.sh
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    proc.kill()
                proc.wait()
                log.warning("el instalador tardó demasiado y se cortó")
                return False, ERR_INSTALAR
            r = proc
        except (OSError, subprocess.SubprocessError) as e:
            log.warning("el instalador no corrió: %s", e)
            return False, ERR_INSTALAR
        finally:
            if salida is not subprocess.DEVNULL:
                salida.close()
        if r.returncode != 0:
            log.warning("el instalador terminó con código %s", r.returncode)
            return False, ERR_INSTALAR
        avanzar(0.85, "instalando")
        nueva_v = ""
        try:
            nueva_v = (raiz / "VERSION").read_text(encoding="utf-8").strip().splitlines()[0].strip()
        except (OSError, IndexError):
            pass
        viejas = [raiz, dir_fuente()]
        try:
            fuente = _poner_fuente(raiz)
        except OSError as e:
            log.warning("no pude guardar la fuente nueva: %s", e)
            return False, ERR_INSTALAR
        _repuntar(fuente, viejas)
        if parsear(nueva_v):
            _guardar(archivo_version(), nueva_v + "\n")
        _guardar(_estado_path(), json.dumps({"fecha": time.time(), "nueva": ""}))
        avanzar(1.0, "listo")
        return True, ""
    except Exception as e:  # noqa: BLE001 - nunca romper la app
        log.exception("falló la actualización: %s", e)
        return False, ERR_INSTALAR
    finally:
        if trabajo is not None:
            shutil.rmtree(trabajo, ignore_errors=True)


# ------------------------------------------------------------------ para el doctor y el comando
def estado_para_doctor(consultar=True, timeout=3):
    """('al_dia'|'nueva'|'desarrollo'|'sin_comprobar', instalada, nueva|None)."""
    inst = version_instalada()
    if es_copia_desarrollo():
        return "desarrollo", inst, None
    if not consultar:
        return "sin_comprobar", inst, None
    v = version_disponible(timeout)
    if v is None:
        return "sin_comprobar", inst, None
    return ("nueva", inst, v) if es_mayor(v, inst) else ("al_dia", inst, None)


def cmd_actualizar(argv=None, out=None, err=None):
    """lexa actualizar [--comprobar]. --comprobar: 0 = hay nueva, 1 = no hay, 2 = no se pudo mirar."""
    import sys
    argv = list(argv or [])
    out, err = out or sys.stdout, err or sys.stderr
    if es_copia_desarrollo():
        if "--comprobar" in argv:
            out.write("Copia de desarrollo: se actualiza con git.\n")
            return 1
        err.write(ERR_DESARROLLO + "\n")
        return 1
    if "--comprobar" in argv:
        v = version_disponible(timeout=8)
        if v is None:
            err.write("No pude comprobar si hay una versión nueva.\n")
            return 2
        if es_mayor(v, version_instalada()):
            out.write(f"Hay una versión nueva de Lexa: {v} (tenés la {version_instalada()}).\n")
            return 0
        out.write(f"Lexa está al día (versión {version_instalada()}).\n")
        return 1
    textos = {"bajando": "Bajando…", "instalando": "Instalando…", "listo": "Listo."}
    ok, msg = actualizar(lambda f, clave: out.write(textos.get(clave, clave) + "\n"))
    if ok:
        out.write(f"Lexa se actualizó a la versión {version_instalada()}.\n")
        return 0
    err.write(msg + "\n")
    return 1
