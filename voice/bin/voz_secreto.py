#!/usr/bin/env python3
"""Claves de Lexa cifradas en el llavero del sistema (Secret Service: GNOME Keyring, KWallet, KeePassXC...).

Un solo lugar para guardar/leer/borrar las claves secretas. Lo usan flow_lexa (app), voz_llm y voz_xai.
- Con llavero: las claves viven cifradas en el llavero (libsecret por PyGObject, sin dependencias de pip)
  y NO en ~/.config/voz/.env ni en ~/.config/xai.env (ahí queda solo lo que no es secreto: proveedor, modelo...).
- Sin llavero (Linux sin escritorio, sin gnome-keyring/kwallet): todo sigue como antes, en texto plano
  con permisos 600, y la app avisa «claves sin cifrar».
- Excluido (archivo ~/.config/voz/claves-sin-cifrar o LEXA_CLAVES_SIN_CIFRAR=1): igual que sin llavero, sin aviso.
  Sirve para una compu donde otra copia de Lexa (de desarrollo) lee el mismo .env y no debe cambiar.
- LEXA_SIN_LLAVERO=1 fuerza «sin llavero» (tests, diagnóstico).

Nunca imprime ni loguea valores.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

# Nombres que son secretos. Todo lo demás del .env (proveedor, modelo, presupuesto...) no lo es.
SECRETOS = ("LEXA_IA_KEY", "LEXA_ANTHROPIC_KEY", "GROQ_API_KEY", "XAI_API_KEY")
ESQUEMA = "ar.lexa.flow.Clave"
ETIQUETA = "Lexa: {}"
TIMEOUT_SONDEO_S = 4.0
TIMEOUT_LEER_S = 10.0      # llavero bloqueado: el sistema pide la contraseña; si nadie contesta, como sin llavero
TIMEOUT_GUARDAR_S = 90.0   # primera vez sin llavero creado: el sistema pide elegir una contraseña
CACHE_S = 15.0

_backend = None          # inyectable (tests): objeto con leer(n) / guardar(n, v) / borrar(n) / disponible()
_estado = None           # cache de disponible(): True / False / None (sin probar)
_cache = {}              # nombre -> (instante, valor)
_lock = threading.Lock()


def _config_dir():
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return (Path(xdg) if xdg else Path.home() / ".config")


def marca_excluido():
    """Archivo que deja las claves en texto plano a propósito (no se cifra ni se migra)."""
    return _config_dir() / "voz" / "claves-sin-cifrar"


def excluido():
    if os.environ.get("LEXA_CLAVES_SIN_CIFRAR") == "1":
        return True
    try:
        return marca_excluido().exists()
    except OSError:
        return False


# --- backend real: libsecret por PyGObject ------------------------------------

class _Libsecret:
    def __init__(self):
        import gi
        gi.require_version("Secret", "1")
        from gi.repository import Secret
        self.Secret = Secret
        self.esquema = Secret.Schema.new(
            ESQUEMA, Secret.SchemaFlags.NONE, {"nombre": Secret.SchemaAttributeType.STRING}
        )

    def leer(self, nombre):
        v = self.Secret.password_lookup_sync(self.esquema, {"nombre": nombre}, None)
        return v or None

    def guardar(self, nombre, valor):
        ok = self.Secret.password_store_sync(
            self.esquema, {"nombre": nombre}, self.Secret.COLLECTION_DEFAULT,
            ETIQUETA.format(nombre), valor, None,
        )
        if not ok:
            raise OSError("el llavero no guardó la clave")

    def borrar(self, nombre):
        self.Secret.password_clear_sync(self.esquema, {"nombre": nombre}, None)


def _con_limite(fn, segundos):
    """Corre fn() en un hilo con tiempo límite (un llavero que espera una ventana que nunca aparece no
    traba la app). TimeoutError si no terminó; la excepción de fn si falló."""
    res = {}

    def correr():
        try:
            res["v"] = fn()
        except Exception as e:   # noqa: BLE001
            res["e"] = e

    t = threading.Thread(target=correr, daemon=True)
    t.start()
    t.join(segundos)
    if t.is_alive():
        raise TimeoutError("el llavero no contestó")
    if "e" in res:
        raise res["e"]
    return res.get("v")


def _hay_bus():
    if os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        return True
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(run, "bus").exists()


def _sondear():
    """¿Hay un llavero usable? Lee un nombre de prueba con tiempo límite (un D-Bus roto no cuelga la app)."""
    if not _hay_bus():
        return None
    res = {}

    def probar():
        try:
            b = _Libsecret()
            b.leer("_sondeo")          # sin servicio de llavero: tira error enseguida
            res["b"] = b
        except Exception as e:     # noqa: BLE001 - cualquier falla = sin llavero
            res["e"] = e

    t = threading.Thread(target=probar, daemon=True)
    t.start()
    t.join(TIMEOUT_SONDEO_S)
    return res.get("b")


def set_backend(b):
    """Tests: inyectar un backend falso (None vuelve al real y olvida el sondeo)."""
    global _backend, _estado
    with _lock:
        _backend = b
        _estado = None
        _cache.clear()


def _obtener():
    global _backend, _estado
    if os.environ.get("LEXA_SIN_LLAVERO") == "1" or excluido():
        return None
    with _lock:
        if _backend is not None:
            ok = getattr(_backend, "disponible", lambda: True)()
            return _backend if ok else None
        if _estado is None:
            b = _sondear()
            _estado = b is not None
            if b is not None:
                _backend = b
        return _backend if _estado else None


def disponible():
    """True si las claves se guardan cifradas en el llavero."""
    return _obtener() is not None


def modo():
    """'cifrado' | 'excluido' | 'sin_llavero' (para la pantalla de Claves y el doctor)."""
    if excluido():
        return "excluido"
    return "cifrado" if disponible() else "sin_llavero"


# --- operaciones -------------------------------------------------------------

def leer(nombre):
    """Valor guardado en el llavero o None (sin llavero, sin clave o error)."""
    b = _obtener()
    if b is None:
        return None
    ahora = time.monotonic()
    hit = _cache.get(nombre)
    if hit and ahora - hit[0] < CACHE_S:
        return hit[1]
    try:
        v = _con_limite(lambda: b.leer(nombre), TIMEOUT_LEER_S)
    except Exception:   # noqa: BLE001 - llavero bloqueado/cerrado: como si no estuviera
        return None
    _cache[nombre] = (ahora, v)
    return v


def guardar(nombre, valor):
    """Guarda en el llavero y comprueba leyendo de vuelta. False si no hay llavero o falló."""
    b = _obtener()
    if b is None:
        return False
    valor = str(valor or "")
    try:
        if valor:
            _con_limite(lambda: b.guardar(nombre, valor), TIMEOUT_GUARDAR_S)
            ok = _con_limite(lambda: b.leer(nombre), TIMEOUT_LEER_S) == valor
        else:
            _con_limite(lambda: b.borrar(nombre), TIMEOUT_LEER_S)
            ok = True
    except Exception:   # noqa: BLE001
        ok = False
    _cache.pop(nombre, None)
    return ok


def borrar(nombre):
    b = _obtener()
    _cache.pop(nombre, None)
    if b is None:
        return False
    try:
        _con_limite(lambda: b.borrar(nombre), TIMEOUT_LEER_S)
        return True
    except Exception:   # noqa: BLE001
        return False


def borrar_todo():
    """Saca del llavero todas las claves de Lexa. Devuelve los nombres que había."""
    habia = [n for n in SECRETOS if leer(n)]
    for n in SECRETOS:
        borrar(n)
    return habia


def completar(env):
    """Devuelve una copia de `env` (dict del .env) con las claves del llavero encima. Sin llavero: igual."""
    out = dict(env)
    if _obtener() is None:
        return out
    for n in SECRETOS:
        v = leer(n)
        if v:
            out[n] = v
    return out


# --- migración desde texto plano ----------------------------------------------

def _lineas(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").splitlines(True)
    except OSError:
        return []


def _clave_de(linea):
    raw = linea.strip()
    if not raw or raw.startswith("#") or "=" not in raw:
        return "", ""
    k, _, v = raw.removeprefix("export ").partition("=")
    return k.strip(), v.strip().strip('"').strip("'")


def _queda_algo(lineas):
    return any(_clave_de(l)[0] for l in lineas)


def _reescribir(path, lineas):
    """Escribe el archivo sin las claves (600, atómico). Si no queda ninguna variable, lo borra."""
    path = Path(path)
    if not _queda_algo(lineas):
        path.unlink(missing_ok=True)
        return "borrado"
    tmp = path.with_name(path.name + ".lexa-tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("".join(l if l.endswith("\n") else l + "\n" for l in lineas))
    os.replace(tmp, path)
    return "reescrito"


def migrar_archivo(path):
    """Pasa al llavero las claves en texto plano de un archivo KEY=VAL y las saca del archivo.

    Solo saca una línea si el llavero devolvió el mismo valor (nunca se pierde una clave).
    Devuelve {"movidas": [nombres], "archivo": "sin_cambios"|"reescrito"|"borrado"|"no_existe"}.
    """
    path = Path(path)
    if not path.is_file():
        return {"movidas": [], "archivo": "no_existe"}
    if _obtener() is None:
        return {"movidas": [], "archivo": "sin_cambios"}
    lineas = _lineas(path)
    movidas, quedan = [], []
    for l in lineas:
        k, v = _clave_de(l)
        if k in SECRETOS:
            if not v:
                continue                    # línea vacía de clave: no aporta nada, se va
            if guardar(k, v):
                movidas.append(k)
                continue
        quedan.append(l)
    if len(quedan) == len(lineas):
        return {"movidas": [], "archivo": "sin_cambios"}
    return {"movidas": movidas, "archivo": _reescribir(path, quedan)}


def quitar_de_archivo(path):
    """Saca las líneas de claves secretas de un archivo KEY=VAL (lo borra si no queda nada). Desinstalar."""
    path = Path(path)
    if not path.is_file():
        return "no_existe"
    lineas = _lineas(path)
    quedan = [l for l in lineas if _clave_de(l)[0] not in SECRETOS]
    if len(quedan) == len(lineas):
        return "sin_cambios"
    return _reescribir(path, quedan)


def _main(argv):
    """voz_secreto.py estado | borrar [ARCHIVO...]   (nunca imprime valores)."""
    cmd = argv[1] if len(argv) > 1 else "estado"
    if cmd == "estado":
        print(modo())
        return 0
    if cmd == "borrar":
        habia = borrar_todo()
        print("llavero: " + (", ".join(habia) if habia else "-"))
        for a in argv[2:]:
            print(f"{a}: {quitar_de_archivo(a)}")
        return 0
    print(_main.__doc__)
    return 2


if __name__ == "__main__":
    import sys
    sys.exit(_main(sys.argv))
