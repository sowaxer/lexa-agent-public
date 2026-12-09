"""Panel de 'voz-ojos mirar' en la barra: lógica pura (sin GTK ni Cairo).
voz-ojos escribe $XDG_RUNTIME_DIR/voz/ojos-panel.json (600, reemplazo atómico) con la pregunta, la miniatura, el texto que
va llegando y las opciones de compra; la barra lo lee en cada sondeo y lo dibuja como la escena 'mirar'. Cerrar (Esc, ×,
vencimiento) borra el JSON y la miniatura: así voz-ojos se entera de que ya no hay panel. TODO lo que llega es DATO:
se limpia, se acorta, y de las opciones solo se usa el nombre (para buscarlo en Google); ninguna URL del modelo se abre."""
import json
import os
import re
import time
from urllib.parse import quote_plus

NOMBRE = "ojos-panel.json"
FRESCURA = 90.0            # s sin novedades antes de dar por muerto a voz-ojos (mientras piensa o escribe)
ESPERA_FIN = 60.0          # s que queda abierto después de la respuesta completa
MAX_TEXTO, MAX_PREGUNTA, MAX_OPCIONES = 1200, 200, 3
RE_URL = re.compile(r"https?:|www\.|\w\.(?:com|net|org|ar|io|co|app)\b|://", re.I)
RE_PRECIO = re.compile(r"^[^\d]{0,4}\d[\d.,\s]*[^\d]{0,6}$")


def carpeta(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(base, "voz")


def ruta_panel(env=None):
    return os.path.join(carpeta(env), NOMBRE)


def _txt(v, maximo, una_linea=True):
    s = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", str(v or ""))
    s = " ".join(s.split()) if una_linea else re.sub(r"[ \t]+", " ", s).strip()
    return s[:maximo].strip()


def mini_segura(ruta, env=None):
    """Solo vale una ojos-mini-* dentro de $XDG_RUNTIME_DIR/voz (así nunca se lee ni se borra otra cosa)."""
    if not ruta:
        return ""
    try:
        real = os.path.realpath(ruta)
        if os.path.dirname(real) == os.path.realpath(carpeta(env)) and os.path.basename(real).startswith("ojos-mini-"):
            return real
    except (OSError, ValueError):
        pass
    return ""


def opciones_limpias(lista):
    out = []
    for o in lista if isinstance(lista, list) else []:
        if not isinstance(o, dict) or len(out) >= MAX_OPCIONES:
            continue
        nombre = _txt(o.get("nombre"), 60)
        if not nombre or RE_URL.search(nombre):
            continue
        precio = _txt(o.get("precio"), 20)
        motivo = _txt(o.get("motivo"), 100)
        out.append({"nombre": nombre, "precio": precio if RE_PRECIO.match(precio) else "",
                    "motivo": "" if RE_URL.search(motivo) else motivo, "recomendada": o.get("recomendada") is True})
    for k in [k for k, o in enumerate(out) if o["recomendada"]][1:]:
        out[k]["recomendada"] = False
    return out


def limpiar(d, env=None):
    """El dict del JSON -> datos de la escena 'mirar' (o None si no sirve)."""
    if not isinstance(d, dict) or not d.get("id"):
        return None
    fase = d.get("fase") if d.get("fase") in ("pensando", "texto", "fin", "error") else "pensando"
    out = {"id": _txt(d.get("id"), 60), "pregunta": _txt(d.get("pregunta"), MAX_PREGUNTA) or "¿Qué hay en la pantalla?",
           "fase": fase, "texto": _txt(d.get("texto"), MAX_TEXTO, False), "error": _txt(d.get("error"), 300),
           "opciones": opciones_limpias(d.get("opciones")) if fase == "fin" else [],
           "mini": mini_segura(d.get("mini"), env)}
    return out


def url_busqueda(nombre):
    """Búsqueda en Google por NOMBRE (nunca una URL del modelo)."""
    n = _txt(nombre, 60)
    return "https://www.google.com/search?q=" + quote_plus(n) if n and not RE_URL.search(n) else None


def cmd_buscar(nombre):
    u = url_busqueda(nombre)
    return ["xdg-open", u] if u else None


def texto_copia(datos):
    """Lo que copia el botón Copiar: pregunta, respuesta y las opciones en texto plano."""
    partes = [datos.get("pregunta") or "", datos.get("texto") or datos.get("error") or ""]
    for o in datos.get("opciones") or []:
        partes.append(" · ".join(x for x in (o["nombre"], o["precio"], o["motivo"]) if x))
    return "\n".join(p for p in partes if p).strip()


class Panel:
    """Lo que la barra sabe del panel de ojos. datos(ahora) = escena viva o None."""

    def __init__(self, ruta=None, env=None, reloj=time.time):
        self.env = os.environ if env is None else env
        self.ruta, self.reloj = ruta or ruta_panel(self.env), reloj
        self.cerrados = set()        # ids que el usuario cerró (o vencieron): el mismo id no vuelve a abrirse
        self._vistos = (None, None)  # (mtime, datos)

    def _leer(self):
        try:
            st = os.stat(self.ruta)
        except OSError:
            return None, None
        if self._vistos[0] == (st.st_mtime_ns, st.st_size):
            return st.st_mtime, self._vistos[1]
        try:
            with open(self.ruta, encoding="utf-8") as f:
                crudo = json.load(f)
        except (OSError, ValueError):
            return st.st_mtime, self._vistos[1]       # a medio escribir: queda lo último bueno
        d = limpiar(crudo, self.env)
        if d is not None and isinstance(crudo, dict):
            d["_fin_ts"] = float(crudo["fin_ts"]) if isinstance(crudo.get("fin_ts"), (int, float)) else None
        self._vistos = ((st.st_mtime_ns, st.st_size), d)
        return st.st_mtime, d

    def datos(self, ahora=None):
        ahora = self.reloj() if ahora is None else ahora
        mtime, d = self._leer()
        if d is None or d["id"] in self.cerrados:
            return None
        fin = d.get("_fin_ts")
        vencio = (fin is not None and ahora - fin > ESPERA_FIN) or (fin is None and ahora - mtime > FRESCURA)
        if vencio:
            self.cerrar(d)
            return None
        return {k: v for k, v in d.items() if k != "_fin_ts"}

    def abierto(self, ahora=None):
        return self.datos(ahora) is not None

    def cerrar(self, d=None):
        """Cierra el panel: borra el JSON y la miniatura (y recuerda el id)."""
        if d is None:
            d = self._leer()[1]
        if d is None:
            return
        self.cerrados.add(d["id"])
        for r in (d.get("mini"), self.ruta):
            try:
                if r:
                    os.remove(r)
            except OSError:
                pass
        self._vistos = (None, None)
