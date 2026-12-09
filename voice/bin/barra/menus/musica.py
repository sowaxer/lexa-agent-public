"""Menú Música (ancho 565 = 400 del v4, centro de pantalla): carátula 124, título, artista, anterior / play-pausa /
siguiente, barra de progreso con tiempos, volumen de Spotify y, si existe, "A continuación".
Fuente: playerctl -p spotify (MPRIS). El estado en vivo llega de fuentes/musica.py (--follow); al abrir el menú se hace
UNA lectura (`cargar`). Acciones: playerctl play-pause / next / previous / position / volume.
PENDIENTE: la cola real de Spotify no sale de MPRIS (Spotify no implementa TrackList): necesita la Web API
(`GET /me/player/queue`, OAuth). Mientras, `datos["cola"]` se muestra si alguien la llena; si está vacía no se dibuja."""
import time

from .. import caratula, colores as C, estado as E, medidas as M, widgets as W
from ..fuentes import musica as F
from .base import Layout

NOMBRE, ANCHO = "musica", M.MENUS["musica"][0]
TAPA, TAPA_R = 124, 17
SEEK_H, SEEK_H_HOVER, SEEK_ZONA = 6, 8, 22
CTRL, CTRL_PP, CTRL_GAP = 56, 73, 34
T_TITULO, T_ARTISTA, T_FUENTE, T_TIEMPO = 24, 20, 17, 16
COLA_TAPA, COLA_FILA = 50, 62


def fixture():
    return E.cargar_fixture("musica")


def datos_de_estado(m, previo=None):
    """Datos del menú a partir de estado['musica'] (lo que emite la fuente). Conserva cola y aviso del menú abierto."""
    d = dict(m)
    previo = previo or {}
    d["cola"], d["_aviso"] = list(previo.get("cola") or []), previo.get("_aviso", "")
    if d.get("vol") is None:
        d["vol"] = previo.get("vol", 100)
    return d


def cargar(io=None):
    """Lectura única al abrir (bloquea: la ventana lo llama en un hilo). Baja la carátula si no está en caché."""
    m = F.leer_una_vez()
    if not m:
        return {"presente": False, "abierto": F.spotify_abierto(), "cola": [], "_aviso": ""}
    m["tapa"] = F.tapa_en_cache(m["art"]) or (F.bajar_tapa(m["art"]) if m["art"] else "")
    if m.get("vol") is None:
        m["vol"] = 100
    m["cola"], m["_aviso"] = [], ""
    return m


# ------------------------------------------------------------------ iconos rellenos (cairo)
def _tri(cr, x, y, s, der=True):
    cr.new_path()
    if der:
        cr.move_to(x - s * .38, y - s * .5)
        cr.line_to(x + s * .5, y)
        cr.line_to(x - s * .38, y + s * .5)
    else:
        cr.move_to(x + s * .38, y - s * .5)
        cr.line_to(x - s * .5, y)
        cr.line_to(x + s * .38, y + s * .5)
    cr.close_path()
    cr.fill()


def icono_relleno(cr, nombre, cx, cy, s, col):
    """play | pausa | next | prev rellenos, centrados en (cx, cy), caja de `s` px."""
    cr.save()
    cr.set_source_rgba(*col)
    if nombre == "play":
        _tri(cr, cx + s * .06, cy, s)
    elif nombre == "pausa":
        for dx in (-.24, .24):
            W.rect_redondo(cr, cx + dx * s - s * .15, cy - s * .45, s * .3, s * .9, s * .06, col)
    elif nombre in ("next", "prev"):
        der = nombre == "next"
        _tri(cr, cx + (-s * .1 if der else s * .1), cy, s * .9, der)
        W.rect_redondo(cr, cx + (s * .36 if der else -s * .36) - s * .07, cy - s * .45, s * .14, s * .9, s * .04, col)
    cr.restore()


# ------------------------------------------------------------------ geometría
def centros_controles(xi, wi):
    """x del centro de anterior / play / siguiente."""
    c = xi + wi / 2
    d = CTRL_PP / 2 + CTRL_GAP + CTRL / 2
    return c - d, c, c + d


def pct_progreso(datos, ahora=None):
    dur = float(datos.get("dur") or 0)
    return 0.0 if dur <= 0 else max(0.0, min(100.0, 100.0 * F.posicion(datos, ahora) / dur))


def construir(datos, ahora=None, cr=None):
    L = Layout(NOMBRE, ANCHO, cr)
    if not datos.get("presente"):
        L.cabecera("Música")
        L.vacio("Hay un reproductor abierto: poné algo" if datos.get("abierto") else "No suena nada ahora")
        L.botones([{"id": "abrir", "texto": "Abrir Spotify", "prim": True}])
        return L.fin()
    xi, wi = L.xi, L.wi
    sonando = bool(datos.get("sonando"))
    titulo, artista = datos.get("titulo") or "", datos.get("artista") or ""
    tapa = datos.get("tapa") or ""
    pos, dur = F.posicion(datos), float(datos.get("dur") or 0)
    pct = pct_progreso(datos)

    # --- carátula + textos
    def np_(cr, m, ui, y):
        caratula.pintar(cr, xi, y, TAPA, TAPA_R, tapa, titulo, True, 1.0 if sonando else .9)
        xt = xi + TAPA + W.GAP
        ancho = xi + wi - xt
        h1 = W.medir(cr, titulo, T_TITULO, 600, ancho)[1]
        h2 = W.medir(cr, artista or " ", T_ARTISTA, 400, ancho)[1]
        fuente = datos.get("fuente") or "Música"
        h3 = W.medir(cr, fuente, T_FUENTE, 400)[1]
        gap = M.Si(4)
        tot = h1 + gap + h2 + M.Si(10) + h3
        y0 = y + (TAPA - tot) / 2
        W.texto(cr, titulo, xt, y0, T_TITULO, C.TEXTO_C, 600, ancho)
        W.texto(cr, artista, xt, y0 + h1 + gap, T_ARTISTA, C.C2, 400, ancho)
        ys = y0 + h1 + gap + h2 + M.Si(10)
        d = M.Si(14)                                   # logo real de la app que suena (squircle, cacheado)
        try:
            from .. import apps_indice as AI
            from ..avisos import vista as V
            V.pintar_logo(cr, AI.icono_de_app(fuente), xt, ys + (h3 - d) / 2, d)
        except Exception:
            W.circulo(cr, xt + 6, ys + h3 / 2, 6, C.SPOTIFY if fuente == "Spotify" else C.C2)
        W.texto(cr, fuente, xt + d + M.Si(6), ys, T_FUENTE, C.C3, 400, ancho - d - M.Si(6))
    L.bloque(TAPA, np_)

    # --- barra de progreso + tiempos
    L.zona("seek", "desl", (xi, L.y, wi, SEEK_ZONA), valor=pct)

    def seek(cr, m, ui, y):
        hov = ui.get("hover") == "seek" or ui.get("foco") == "seek"
        h = SEEK_H_HOVER if hov else SEEK_H
        yb = y + (SEEK_ZONA - h) / 2
        W.rect_redondo(cr, xi, yb, wi, h, h / 2, C.RELLENO)
        if pct > 0:
            W.rect_redondo(cr, xi, yb, max(h, wi * pct / 100), h, h / 2, C.TEXTO_C)
        if hov and pct > 0:
            W.circulo(cr, xi + max(h / 2, wi * pct / 100), yb + h / 2, h * .9, C.TEXTO_C)
        if ui.get("foco") == "seek":
            W.anillo_foco(cr, xi - 2, y - 1, wi + 4, SEEK_ZONA + 2, SEEK_ZONA / 2)
    L.bloque(SEEK_ZONA, seek, gap=M.Si(2))

    def tiempos(cr, m, ui, y):
        W.texto(cr, F.fmt_tiempo(pos), xi + 2, y, T_TIEMPO, C.C3, 400, wi / 2, True)
        W.texto_der(cr, "-" + F.fmt_tiempo(max(0, dur - pos)), xi + wi - 2, y, T_TIEMPO, C.C3, 400, True)
    L.bloque(int(W.medir(L.cr, "0:00", T_TIEMPO, 400)[1]), tiempos)

    # --- controles
    y_c = L.y
    xs = centros_controles(xi, wi)
    for id_, cx_, d in (("prev", xs[0], CTRL), ("pp", xs[1], CTRL_PP), ("next", xs[2], CTRL)):
        L.zona(id_, "btn", (cx_ - d / 2, y_c + (CTRL_PP - d) / 2, d, d))

    def controles(cr, m, ui, y):
        cy = y + CTRL_PP / 2
        for id_, cx_, d in (("prev", xs[0], CTRL), ("pp", xs[1], CTRL_PP), ("next", xs[2], CTRL)):
            hov, foc = ui.get("hover") == id_, ui.get("foco") == id_
            if id_ == "pp":
                W.circulo(cr, cx_, cy, d / 2, (1, 1, 1, 1) if hov else C.TEXTO_C)
                icono_relleno(cr, "pausa" if sonando else "play", cx_, cy, M.Si(20) + 6, C.INV)
            else:
                if hov:
                    W.circulo(cr, cx_, cy, d / 2, C.HOVER)
                icono_relleno(cr, id_, cx_, cy, M.Si(20), C.TEXTO_C)
            if foc:
                W.anillo_foco(cr, cx_ - d / 2, cy - d / 2, d, d, d / 2)
    L.bloque(CTRL_PP, controles)

    # --- volumen
    L.deslizador("vol", "volBajo", datos.get("vol") if datos.get("vol") is not None else 100)

    # --- a continuación (solo si hay cola)
    cola = datos.get("cola") or []
    if cola:
        def titulo_cola(cr, m, ui, y):
            W.texto(cr, "A continuación", xi + 4, y, W.T_GRUPO, C.C3, 600, wi)
            W.texto_der(cr, "cola de la app", xi + wi - 4, y, W.T_GRUPO, C.C3, 400)
        L.bloque(M.Si(14) + 2, titulo_cola, gap=M.Si(4))
        for it in cola[:4]:
            def fila(cr, m, ui, y, it=it):
                caratula.pintar(cr, xi + 8, y + (COLA_FILA - COLA_TAPA) / 2, COLA_TAPA, 8, it.get("tapa") or "", it.get("titulo", ""))
                xt = xi + 8 + COLA_TAPA + 14
                xr = xi + wi - 8
                if it.get("dur"):
                    xr -= W.texto_der(cr, F.fmt_tiempo(it["dur"]), xr, y + (COLA_FILA - 16) / 2, 16, C.C3, 400, True) + 10
                h1 = W.medir(cr, it.get("titulo", ""), 18, 500)[1]
                h2 = W.medir(cr, it.get("artista", "") or " ", 17, 400)[1]
                y0 = y + (COLA_FILA - h1 - h2) / 2
                W.texto(cr, it.get("titulo", ""), xt, y0, 18, C.TEXTO_C, 500, xr - xt)
                W.texto(cr, it.get("artista", ""), xt, y0 + h1, 17, C.C3, 400, xr - xt)
            L.bloque(COLA_FILA, fila, gap=M.Si(2))
    if datos.get("_aviso"):
        L.texto_libre(datos["_aviso"], W.T_MONO, C.C3, 1)
    return L.fin()


# ------------------------------------------------------------------ acciones
def reducir(datos, accion, io):
    d = dict(datos)
    i = accion["id"]
    ahora = time.monotonic()
    if i == "pp" and d.get("presente"):
        d["pos"], d["t0"] = F.posicion(d, ahora), ahora
        d["sonando"] = not d.get("sonando")
        d["estado"] = "Playing" if d["sonando"] else "Paused"
        io.run(["playerctl"] + (["-p", d["player"]] if d.get("player") else []) + ["play-pause"])
    elif i == "next" and d.get("presente"):
        io.run(F.comando("next", player=d.get("player")))
    elif i == "prev" and d.get("presente"):
        io.run(F.comando("prev", player=d.get("player")))
    elif i == "seek" and "valor" in accion and d.get("dur"):
        v = max(0, min(100, int(accion["valor"])))
        d["pos"], d["t0"] = d["dur"] * v / 100.0, ahora
        io.run(F.comando("seek", round(d["pos"], 1), player=d.get("player")))
    elif i == "vol" and "valor" in accion:
        v = max(0, min(100, int(accion["valor"])))
        d["vol"] = v
        io.run(F.comando("vol", v, player=d.get("player")))
    elif i == "abrir":
        s = io.script("voz-spotify")
        io.lanzar([s] if s else ["voz-spotify"])
    return d
