"""Historial persistente de avisos (JSON por línea, modo 600, tope 300 líneas con rotación a .1) y estado de
No molestar. Sin GTK ni D-Bus.
Ubicación: $XDG_STATE_HOME/lexa/avisos.jsonl (o ~/.local/state/lexa/). DND: $XDG_CONFIG_HOME/voz/barra.json."""
import json
import os
import threading
import time

TOPE = 300
MAX_TITULO, MAX_CUERPO, MAX_APP = 200, 2000, 80


def dir_estado(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "lexa")


def ruta_historial(env=None):
    return os.path.join(dir_estado(env), "avisos.jsonl")


def ruta_config(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "voz", "barra.json")


def limpio(e):
    """Entrada saneada: solo campos de texto/números simples (nunca imágenes ni hints binarios)."""
    acc = []
    for a in (e.get("acciones") or []):
        if isinstance(a, (list, tuple)) and len(a) == 2:
            acc.append([str(a[0])[:80], str(a[1])[:80]])
    return {
        "id": int(e.get("id", 0)), "app": str(e.get("app") or "")[:MAX_APP], "icono": str(e.get("icono") or "")[:200],
        "titulo": str(e.get("titulo") or "")[:MAX_TITULO], "cuerpo": str(e.get("cuerpo") or "")[:MAX_CUERPO],
        "ts": float(e.get("ts") or time.time()), "leido": bool(e.get("leido", False)), "acciones": acc,
    }


class Historial:
    """Lista en memoria (≤ 300, la más nueva al final) respaldada por avisos.jsonl (+ .1 tras rotar)."""

    def __init__(self, ruta=None):
        self.ruta = ruta or ruta_historial()
        self._l = threading.RLock()
        self.items = []
        self.cargar()

    # ---- disco
    @staticmethod
    def _leer(ruta):
        out = []
        try:
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    try:
                        d = json.loads(linea)
                        if isinstance(d, dict) and "id" in d:
                            out.append(limpio(d))
                    except (ValueError, TypeError):
                        continue            # línea rota: se ignora, no se pierde el resto
        except OSError:
            pass
        return out

    def cargar(self):
        with self._l:
            self.items = (self._leer(self.ruta + ".1") + self._leer(self.ruta))[-TOPE:]

    def _abrir(self, ruta, modo):
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        fd = os.open(ruta, os.O_WRONLY | modo, 0o600)
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        return os.fdopen(fd, "w", encoding="utf-8")

    def _reescribir(self):
        """Tras editar (leído, borrar, reemplazo): todo en un solo archivo, escritura atómica."""
        tmp = self.ruta + ".tmp"
        with self._abrir(tmp, os.O_CREAT | os.O_TRUNC) as f:
            for e in self.items:
                f.write(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n")
        os.replace(tmp, self.ruta)
        try:
            os.unlink(self.ruta + ".1")
        except OSError:
            pass

    def _lineas(self):
        try:
            with open(self.ruta, encoding="utf-8") as f:
                return sum(1 for _ in f)
        except OSError:
            return 0

    # ---- operaciones
    def agregar(self, e):
        """Agrega un aviso (o reemplaza el de igual id). Devuelve la entrada guardada."""
        e = limpio(e)
        with self._l:
            for i, x in enumerate(self.items):
                if x["id"] == e["id"]:
                    self.items[i] = e
                    self._reescribir()
                    return e
            if self._lineas() >= TOPE:
                os.replace(self.ruta, self.ruta + ".1")
            with self._abrir(self.ruta, os.O_CREAT | os.O_APPEND) as f:
                f.write(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n")
            self.items.append(e)
            self.items = self.items[-TOPE:]
            return e

    def ultimo_id(self):
        with self._l:
            return max((e["id"] for e in self.items), default=0)

    def no_leidos(self):
        with self._l:
            return sum(1 for e in self.items if not e["leido"])

    def marcar_leidos(self, id_=None):
        """Marca leído uno o todos. Devuelve cuántos cambió."""
        with self._l:
            n = 0
            for e in self.items:
                if (id_ is None or e["id"] == id_) and not e["leido"]:
                    e["leido"] = True
                    n += 1
            if n:
                self._reescribir()
            return n

    def borrar(self, id_=None):
        """Borra uno (id) o todo (None). Devuelve cuántos borró."""
        with self._l:
            antes = len(self.items)
            self.items = [] if id_ is None else [e for e in self.items if e["id"] != id_]
            if len(self.items) != antes:
                self._reescribir()
            return antes - len(self.items)

    def recientes(self, n=20):
        """Los n más nuevos, el más nuevo primero."""
        with self._l:
            return [dict(e) for e in reversed(self.items[-n:])] if n > 0 else []

    def copia(self):
        with self._l:
            return [dict(e) for e in self.items]


def agrupar(items, ahora=None):
    """Agrupa (más nuevo primero) en [('Hoy', [...]), ('Ayer', [...]), ('Antes', [...])] sin grupos vacíos.
    El día cambia a medianoche local."""
    ahora = time.time() if ahora is None else ahora
    t = time.localtime(ahora)
    hoy0 = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
    ayer0 = time.mktime((t.tm_year, t.tm_mon, t.tm_mday - 1, 0, 0, 0, 0, 0, -1))
    g = {"Hoy": [], "Ayer": [], "Antes": []}
    for e in sorted(items, key=lambda e: (e["ts"], e["id"]), reverse=True):
        g["Hoy" if e["ts"] >= hoy0 else "Ayer" if e["ts"] >= ayer0 else "Antes"].append(e)
    return [(k, v) for k, v in g.items() if v]


# ---------------------------------------------------------------- no molestar
def leer_config(ruta=None):
    try:
        with open(ruta or ruta_config(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def escribir_config(cambios, ruta=None):
    """Mezcla `cambios` en barra.json conservando las demás claves."""
    ruta = ruta or ruta_config()
    d = leer_config(ruta)
    d.update(cambios)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)
    return d
