"""Música (Spotify por MPRIS): UN proceso `playerctl -p spotify --follow metadata --format ...` que emite una línea por
cada cambio (pausa, tema nuevo, volumen). Sin consultas repetidas: la posición viene en la misma línea ({{position}}) y
entre eventos se interpola con el reloj monotónico. La carátula (mpris:artUrl) se baja UNA vez en un hilo a
~/.cache/lexa/caratulas/<sha1 de la url>.jpg; mientras no llega (o si falla) se dibuja un degradé.
Estado que emite: emitir("musica", dict). Sin GTK."""
import hashlib
import os
import threading
import time
import urllib.parse
import urllib.request

from . import ProcesoVivo, correr, existe

PLAYER = ""          # "" = cualquier reproductor MPRIS (Spotify, YouTube/Netflix en el navegador...); playerctl elige el activo
SEP = "\t"
FORMATO = SEP.join("{{%s}}" % c for c in ("status", "title", "artist", "mpris:artUrl", "mpris:length", "volume", "position",
                                                       "playerInstance", "xesam:url"))
_P = ["-p", PLAYER] if PLAYER else []
CMD_FOLLOW = ["playerctl"] + _P + ["--follow", "metadata", "--format", FORMATO]
CMD_UNA_VEZ = ["playerctl"] + _P + ["metadata", "--format", FORMATO]
MAX_TAPA = 3 * 1024 * 1024
TOPE_CACHE = 80                       # carátulas guardadas (las más viejas se borran)
SUBCOMANDOS = ("play", "pause", "next", "prev", "seek", "vol")

AUSENTE = {"presente": False}


def spotify_abierto():
    """Hay algún reproductor abierto aunque no haya nada cargado (entonces el --follow no emite nada)."""
    import subprocess
    try:
        return bool(subprocess.run(["playerctl", "-l"], capture_output=True, text=True, timeout=3).stdout.split())
    except (OSError, subprocess.SubprocessError):
        return False


def nombre_fuente(player, url=""):
    """Nombre legible de dónde suena: Spotify, YouTube, Netflix... (por reproductor MPRIS o por la URL del navegador)."""
    u = (url or "").lower()
    for clave, nombre in (("youtube.com", "YouTube"), ("youtu.be", "YouTube"), ("netflix.com", "Netflix"), ("spotify.com", "Spotify"),
                          ("soundcloud.com", "SoundCloud"), ("twitch.tv", "Twitch"), ("primevideo.com", "Prime Video")):
        if clave in u:
            return nombre
    base = (player or "").strip().split(".")[0].lower()
    return {"spotify": "Spotify", "chromium": "Navegador", "firefox": "Navegador", "librewolf": "Navegador"}.get(base, base.capitalize() or "Música")


def _num(s, defecto=0.0):
    try:
        return float(str(s).strip())
    except ValueError:
        return defecto


def parsear_linea(linea, ahora=None):
    """Una línea del --follow -> dict de estado, o None si Spotify no está (línea vacía, sin campos, Stopped).
    length y position vienen en microsegundos; volume en 0..1."""
    if not linea or not linea.strip():
        return None
    p = linea.split(SEP)
    if len(p) < 5:
        return None
    status = p[0].strip()
    titulo = p[1].strip()
    if status not in ("Playing", "Paused") or not titulo:
        return None
    return {
        "presente": True, "estado": status, "sonando": status == "Playing",
        "titulo": titulo, "artista": p[2].strip(), "art": p[3].strip(),
        "dur": max(0.0, _num(p[4]) / 1e6),
        "vol": int(round(max(0.0, min(1.0, _num(p[5], 1.0))) * 100)) if len(p) > 5 and p[5].strip() else None,
        "pos": max(0.0, _num(p[6]) / 1e6) if len(p) > 6 else 0.0,
        "t0": time.monotonic() if ahora is None else ahora,
        "player": p[7].strip() if len(p) > 7 else "", "fuente": nombre_fuente(p[7] if len(p) > 7 else "", p[8] if len(p) > 8 else ""),
    }


def posicion(m, ahora=None):
    """Posición actual en segundos: la del último evento + el tiempo transcurrido si está sonando (tope: duración)."""
    p = float(m.get("pos") or 0.0)
    if m.get("sonando") and m.get("t0") is not None:
        p += (time.monotonic() if ahora is None else ahora) - m["t0"]
    d = float(m.get("dur") or 0.0)
    return max(0.0, min(p, d) if d > 0 else p)


def fmt_tiempo(seg):
    s = max(0, int(seg))
    h, r = divmod(s, 3600)
    return f"{h}:{r // 60:02d}:{r % 60:02d}" if h else f"{r // 60}:{r % 60:02d}"


def comando(sub, n=None, player=None):
    """Orden de playerctl para un subcomando de `voz-barra-ctl musica`. ValueError si no es válido.
    `player` = instancia MPRIS del que se muestra (si no, el que playerctl considere activo)."""
    jugador = player or PLAYER
    base = ["playerctl"] + (["-p", jugador] if jugador else [])
    if sub in ("play", "pause", "next"):
        if n is not None:
            raise ValueError(f"{sub} no lleva valor")
        return base + [sub]
    if sub == "prev":
        if n is not None:
            raise ValueError("prev no lleva valor")
        return base + ["previous"]
    if sub == "seek":
        if n is None or n < 0 or n > 86400:
            raise ValueError("seek <segundos 0..86400>")
        return base + ["position", f"{float(n):.2f}".rstrip("0").rstrip(".")]
    if sub == "vol":
        if n is None or not 0 <= n <= 100:
            raise ValueError("vol <0..100>")
        return base + ["volume", f"{n / 100:.2f}"]
    raise ValueError("musica <" + "|".join(SUBCOMANDOS) + ">")


# ------------------------------------------------------------------ carátulas
def dir_caratulas(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "lexa", "caratulas")


def ruta_tapa(url, env=None):
    return os.path.join(dir_caratulas(env), hashlib.sha1(url.encode("utf-8")).hexdigest() + ".jpg")


def url_valida(url):
    return urllib.parse.urlparse(url or "").scheme in ("http", "https", "file")


def podar(carpeta, tope=TOPE_CACHE):
    try:
        fs = sorted((os.path.join(carpeta, f) for f in os.listdir(carpeta)), key=os.path.getmtime)
        for f in fs[:-tope] if len(fs) > tope else []:
            os.unlink(f)
    except OSError:
        pass


def bajar_tapa(url, env=None, timeout=6):
    """Devuelve la ruta local de la carátula (la baja si no está en caché) o '' si falla. Nunca lanza excepción.
    file:// se copia (así el menú siempre lee de la caché). Tope de 3 MiB; escritura atómica."""
    if not url_valida(url):
        return ""
    dest = ruta_tapa(url, env)
    if os.path.isfile(dest) and os.path.getsize(dest) > 0:
        return dest
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # sin proxies: la url es de CDN o local
        with op.open(urllib.request.Request(url, headers={"User-Agent": "lexa-barra"}), timeout=timeout) as r:
            datos = r.read(MAX_TAPA + 1)
        if not datos or len(datos) > MAX_TAPA:
            return ""
        tmp = dest + f".{os.getpid()}.tmp"
        with open(tmp, "wb") as f:
            f.write(datos)
        os.replace(tmp, dest)
        podar(os.path.dirname(dest))
        return dest
    except (OSError, ValueError):
        return ""


def tapa_en_cache(url, env=None):
    if not url_valida(url):
        return ""
    r = ruta_tapa(url, env)
    return r if os.path.isfile(r) and os.path.getsize(r) > 0 else ""


# ------------------------------------------------------------------ lectura única (al abrir el menú)
def jugador_activo(correr_=correr):
    """Instancia MPRIS que está sonando (Playing); si ninguna suena, "" (que playerctl elija)."""
    try:
        lista = [x for x in (correr_(["playerctl", "-l"]) or "").split() if x]
        for j in lista:
            if (correr_(["playerctl", "-p", j, "status"]) or "").strip() == "Playing":
                return j
        return ""
    except Exception:
        return ""


def leer_una_vez(correr_=correr):
    """Una consulta: estado completo ahora (se usa al abrir el menú: es la única que no viene del --follow).
    Toma el reproductor que suena (Spotify), no el primero de la lista (una pestaña pausada del navegador)."""
    j = jugador_activo(correr_) if correr_ is correr else ""
    cmd = ["playerctl", "-p", j, "metadata", "--format", FORMATO] if j else CMD_UNA_VEZ
    return parsear_linea((correr_(cmd) or "").strip("\n"))


class Musica:
    """Escucha el --follow y avisa por emitir('musica', estado). `bajar(url)` y `reloj` son inyectables (pruebas)."""

    def __init__(self, emitir, bajar=bajar_tapa, reloj=time.monotonic, hilo=True):
        self.emitir, self.bajar, self.reloj, self.hilo = emitir, bajar, reloj, hilo
        self.actual, self.proc, self._l, self._bajando = dict(AUSENTE), None, threading.Lock(), set()

    def iniciar(self):
        if not existe("playerctl"):
            self.emitir("musica", dict(AUSENTE))
            return
        self.proc = ProcesoVivo(CMD_FOLLOW, self.al_linea, "playerctl-musica")
        self.proc.start()
        if self.hilo:
            threading.Thread(target=self._vigilar, daemon=True, name="vigia-musica").start()

    def _vigilar(self, cada=20):
        """Si hay un reproductor MPRIS vivo pero la barra no lo ve (el --follow quedó pegado a una instancia que murió,
        por ejemplo tras un crash de Spotify), reinicia el --follow. Sin esto el chip de música no vuelve nunca."""
        while True:
            time.sleep(cada)
            try:
                hay = bool((subprocess.run(["playerctl", "-l"], capture_output=True, text=True, timeout=3).stdout or "").split())
                with self._l:
                    visto = bool(self.actual.get("presente"))
                if hay and not visto:
                    leida = leer_una_vez()
                    if leida:                           # playerctl SÍ ve metadatos y la barra no: reiniciar el seguidor
                        p = getattr(self.proc, "proc", None)
                        if p and p.poll() is None:
                            p.terminate()               # ProcesoVivo lo relanza solo
            except Exception:
                pass

    def parar(self):
        if self.proc:
            self.proc.parar()

    def _refrescar(self):
        """Relee la canción actual tras un cambio de tema (Spotify manda un instante metadatos vacíos) y la publica."""
        try:
            j = jugador_activo()
            cmd = ["playerctl", "-p", j, "metadata", "--format", FORMATO] if j else CMD_UNA_VEZ
            linea = (correr(cmd) or "").strip("\n")
            if parsear_linea(linea) is not None:
                self.al_linea(linea)
        except Exception:
            pass

    def al_linea(self, linea):
        m = parsear_linea(linea, self.reloj())
        if m is None and self.hilo and linea and linea.split(SEP)[0].strip() in ("Playing", "Paused"):
            # Transitorio de cambio de tema (estado válido, título vacío): el chip NO desaparece; se relee en 1,5 s.
            if self.actual.get("presente"):
                t = threading.Timer(1.5, self._refrescar)
                t.daemon = True
                t.start()
                return
        with self._l:
            if (m is not None and not m.get("sonando") and self.actual.get("sonando")
                    and m.get("player") != self.actual.get("player")):
                return                                  # otro reproductor pausado (pestaña del navegador): no tapa al que suena
            if m is None:
                if self.actual.get("presente"):         # diagnóstico: qué línea hizo desaparecer el chip
                    try: open(os.path.expanduser("~/.cache/lexa-musica.log"), "a").write(f"{time.strftime('%F %T')} AUSENTE por: {linea!r}\n")
                    except Exception: pass
                self.actual = dict(AUSENTE)
            else:
                m["tapa"] = ""
                if m["art"]:
                    m["tapa"] = tapa_en_cache(m["art"]) or (self.actual.get("tapa", "") if self.actual.get("art") == m["art"] else "")
                if m["vol"] is None:
                    m["vol"] = self.actual.get("vol", 100)
                self.actual = m
            pub = dict(self.actual)
        self.emitir("musica", pub)
        if m is not None and m["art"] and not m["tapa"]:
            self._pedir_tapa(m["art"])

    def _pedir_tapa(self, url):
        if url in self._bajando:
            return
        self._bajando.add(url)

        def tarea():
            ruta = self.bajar(url)
            if not ruta:
                return                              # queda en _bajando: no reintenta en cada evento (degradé)
            self._bajando.discard(url)
            with self._l:
                if self.actual.get("art") != url:
                    return                          # ya cambió de tema: no pisa
                self.actual = dict(self.actual, tapa=ruta)
                pub = dict(self.actual)
            self.emitir("musica", pub)
        if self.hilo:
            threading.Thread(target=tarea, daemon=True, name="tapa").start()
        else:
            tarea()
