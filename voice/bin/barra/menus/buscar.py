"""Menú Buscar, estilo Spotlight: campo grande arriba y resultados debajo (apps, archivos recientes, una cuenta, la web).
Todo el filtrado es en memoria (apps_indice): escribir no lanza procesos. Dos alturas fijas: solo el campo (vacío) o el
campo con 8 filas (con búsqueda), así el panel no se agranda y achica en cada tecla. Enter ejecuta la fila elegida
(por defecto la primera). El texto vive en ui['texto'] y en datos['q']."""
import math
from urllib.parse import quote_plus

from .. import apps_indice as AI, colores as C, iconos, medidas as M, widgets as W
from .base import Layout

NOMBRE, ANCHO = "buscar", M.MENUS["buscar"][0]
URL_WEB = "https://duckduckgo.com/?q="
Si = M.Si
FILAS = 7                                   # filas reservadas cuando hay búsqueda (6 resultados + la web)
FILA_ALTO = Si(34)
ICONO_PX = Si(24)
CAMPO_ALTO = Si(44)


def fixture():
    return {"q": ""}


def cargar(io=None):
    return fixture()


def _resultados(q):
    """Lista de dicts (id, titulo, sub, tipo, icono, extra) con tope 7, más la fila de la web al final."""
    items = []
    c = AI.calcular(q)
    if c is not None:
        items.append(dict(id="calc", titulo=c, sub=q.strip() + " =", tipo="Cálculo", icono=None, calc=True, valor=c))
    for a in AI.buscar_apps(q, 7):
        items.append(dict(id="app:" + a["id"], titulo=a["nombre"], sub=a["gen"], tipo="Aplicación", icono=a["icono"]))
    for r in AI.recientes(q, 2):
        items.append(dict(id="arch:" + r["ruta"], titulo=r["nombre"], sub=r["carpeta"], tipo="Archivo", icono="text-x-generic"))
    items = items[:FILAS - 1]
    items.append(dict(id="web", titulo="Buscar «" + q.strip() + "» en la web", sub="", tipo="Web", icono=None, web=True))
    return items


def _dibujar_icono(cr, it, x, y, s):
    sf = AI.icono(it["icono"]) if it.get("icono") else None
    if sf is not None:
        cr.save()
        cr.translate(x, y)
        cr.scale(s / AI.TAM, s / AI.TAM)
        cr.set_source_surface(sf, 0, 0)
        cr.paint()
        cr.restore()
        return
    # respaldo: cuadrado redondeado (squircle) gris con la inicial, o un icono propio
    W.rect_redondo(cr, x, y, s, s, s * .27, C.con_alfa((1, 1, 1), .14))
    if it.get("calc"):
        nombre = "chispa"
    elif it.get("web"):
        nombre = "nube"
    else:
        nombre = None
    if nombre:
        k = int(s * .56)
        iconos.dibujar(cr, nombre, x + (s - k) / 2, y + (s - k) / 2, k, C.TEXTO_C)
    else:
        ini = (it["titulo"][:1] or "?").upper()
        th = W.medir(cr, ini, int(s * .5), 600)[1]
        tw = W.medir(cr, ini, int(s * .5), 600)[0]
        W.texto(cr, ini, x + (s - tw) / 2, y + (s - th) / 2, int(s * .5), C.TEXTO_C, 600)


def construir(datos, ahora=None, cr=None):
    L = Layout(NOMBRE, ANCHO, cr)
    q = (datos or {}).get("q", "")
    L.extra["campo"] = "campo"

    def campo(cr_, m, ui, y):
        s = Si(18)
        iconos.dibujar(cr_, "buscar", L.xi + Si(6), y + (CAMPO_ALTO - s) / 2, s, C.C2)
        t = ui.get("texto", "") or q
        xt = L.xi + Si(6) + s + Si(14)
        px = Si(20)
        if t:
            tw = W.medir(cr_, t, px, 400, L.wi)[0]
            th = W.medir(cr_, t, px, 400)[1]
            W.texto(cr_, t, xt, y + (CAMPO_ALTO - th) / 2, px, C.TEXTO_C, 400, L.wi - xt - Si(10))
            cx = xt + min(tw, L.wi - xt - Si(10)) + 2
        else:
            th = W.medir(cr_, "Buscar", px, 400)[1]
            W.texto(cr_, "Buscar", xt, y + (CAMPO_ALTO - th) / 2, px, C.C3, 400, L.wi - xt - Si(10))
            cx = xt
        cr_.rectangle(cx, y + Si(9), 2, CAMPO_ALTO - 2 * Si(9))        # cursor
        cr_.set_source_rgba(*C.TEXTO_C)
        cr_.fill()
    L.bloque(CAMPO_ALTO, campo, gap=Si(8))

    if not q.strip():
        return L.fin()

    L.separador()
    L.y += Si(6)
    items = _resultados(q)
    L.extra["enter_id"] = items[0]["id"]
    hecho = 0
    for it in items:
        y = L.y
        L.zona(it["id"], "fila", (L.xi, y, L.wi, FILA_ALTO), valor=it.get("valor"))

        def fn(cr_, m, ui, y, it=it):
            foco = ui.get("foco") or L.extra["enter_id"]
            sel = foco == it["id"]
            hov = ui.get("hover") == it["id"]
            if sel:
                W.claro(cr_, L.xi, y, L.wi, FILA_ALTO, W.R_SEL, .13)
            elif hov:
                W.claro(cr_, L.xi, y, L.wi, FILA_ALTO, W.R_SEL, .06)
            xi = L.xi + Si(8)
            _dibujar_icono(cr_, it, xi, y + (FILA_ALTO - ICONO_PX) / 2, ICONO_PX)
            xt = xi + ICONO_PX + Si(12)
            xr = L.xi + L.wi - Si(10)
            wr = W.texto_der(cr_, it["tipo"], xr, y + (FILA_ALTO - W.medir(cr_, it["tipo"], W.T_FILA_SUB, 400)[1]) / 2,
                             W.T_FILA_SUB, C.C3, 400)
            anc = xr - wr - Si(16) - xt
            if it.get("calc"):
                px = Si(20)
                W.texto(cr_, it["titulo"], xt, y + (FILA_ALTO - W.medir(cr_, it["titulo"], px, 500)[1]) / 2, px, C.TEXTO_C, 500, anc)
                return
            th = W.medir(cr_, it["titulo"], W.T_TIT, 500)[1]
            tw = W.medir(cr_, it["titulo"], W.T_TIT, 500, anc)[0]
            W.texto(cr_, it["titulo"], xt, y + (FILA_ALTO - th) / 2, W.T_TIT, C.TEXTO_C, 500, anc)
            if it.get("sub") and not it.get("web"):
                sx = xt + tw + Si(10)
                if sx + Si(40) < xr - wr - Si(16):
                    sh = W.medir(cr_, it["sub"], W.T_FILA_SUB, 400)[1]
                    W.texto(cr_, it["sub"], sx, y + (FILA_ALTO - sh) / 2, W.T_FILA_SUB, C.C3, 400, xr - wr - Si(16) - sx)
        L.bloque(FILA_ALTO, fn, gap=Si(2))
        hecho += 1
    # altura fija: se reservan las filas que no se usaron
    L.y += (FILAS - hecho) * (FILA_ALTO + Si(2))
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos or {})
    i = accion.get("id", "")
    if accion.get("tipo") == "texto":
        d["q"] = accion.get("valor") or ""
    elif i.startswith("app:"):
        io.lanzar(["gtk-launch", i[4:]])
        d["cerrar"] = True
    elif i.startswith("arch:"):
        io.lanzar(["xdg-open", i[5:]])
        d["cerrar"] = True
    elif i == "calc":
        v = AI.calcular(d.get("q", "")) or ""
        if v:
            io.lanzar(["wl-copy", v])
        d["cerrar"] = True
    elif i == "web":
        t = (accion.get("texto") or d.get("q") or "").strip()
        if t:
            io.abrir(URL_WEB + quote_plus(t))
            d["cerrar"] = True
    return d
