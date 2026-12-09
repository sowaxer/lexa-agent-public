"""Base de los menús de la tanda 3. Un menú se arma con un `Layout` (bloques apilados + zonas clicables, todo en
coordenadas locales al panel: (0,0) = esquina sup. izq. bajo la barra) y queda como un `Menu` inmutable que sabe
dibujarse, listar sus zonas en pantalla y entender el teclado (flechas, Enter, Esc lo maneja la ventana).
Cairo puro, sin GTK: la ventana solo llama a dibujar() / zonas() / tecla() / accion_clic().

Acciones (dict): {"id", "tipo": "fila|sw|tile|btn|dia|nav|seg|desl|texto", "valor"?}. Cada menú tiene su
`reducir(datos, accion, io)` que las ejecuta y devuelve los datos nuevos."""
import math

from .. import colores as C, medidas as M, widgets as W
from ..avisos import vista as V

Si = M.Si
PASO_DESL = 5


def zona_en(zonas, x, y):
    for z in zonas:
        zx, zy, zw, zh = z["rect"]
        if zx <= x < zx + zw and zy <= y < zy + zh:
            return z
    return None


class Menu:
    def __init__(self, nombre, pw, total, bloques, zonas, extra=None):
        self.nombre, self.pw = nombre, pw
        self.total = int(math.ceil(total))
        self.ph = min(M.PH_MAX, self.total)
        self.bloques, self.zonas_local, self.c = bloques, zonas, extra or {}

    @property
    def scroll_max(self):
        return max(0, self.total - self.ph)

    @property
    def focables(self):
        return [z for z in self.zonas_local if z.get("foco")]

    def zona(self, id_):
        return next((z for z in self.zonas_local if z["id"] == id_), None)

    # ---- zonas en pantalla
    def zonas(self, cx=M.CX, scroll=0):
        ox, oy = cx - self.pw / 2, M.YB - min(max(0, scroll), self.scroll_max)
        out = []
        for z in self.zonas_local:
            x, y, w, h = z["rect"]
            y0, y1 = max(oy + y, M.YB), min(oy + y + h, M.YB + self.ph)
            if y1 <= y0:
                continue
            out.append(dict(z, rect=(ox + x, y0, w, y1 - y0)))
        return out

    # ---- dibujo
    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        ui = ui or {}
        pw = self.pw if pw is None else pw
        ph = self.ph if ph is None else ph
        s = min(max(0, ui.get("scroll", 0)), self.scroll_max)
        cr.save()
        cr.rectangle(cx - pw / 2, M.YB, pw, ph)
        cr.clip()
        cr.translate(cx - self.pw / 2, M.YB - s)
        for i, (y, h, fn) in enumerate(self.bloques):
            if y + h < s or y > s + ph:
                continue
            V._con_entrada(cr, prog, min(i, 8), lambda fn=fn, y=y: fn(cr, self, ui, y))
        cr.restore()

    # ---- teclado
    def tecla(self, ui, k):
        """Entiende una tecla ('arriba','abajo','izq','der','enter','espacio','retroceso' o un carácter). Cambia ui['foco']
        (y ui['texto'] en menús con campo) y devuelve la acción a aplicar, o None."""
        foc = self.focables
        if not foc and not self.c.get("campo"):
            return None
        if self.c.get("campo") and (len(k) == 1 or k in ("retroceso", "espacio")):
            t = ui.get("texto", "")
            ui["texto"] = t[:-1] if k == "retroceso" else (t + (" " if k == "espacio" else k))[:80]
            ui["foco"] = None            # al escribir, la selección vuelve al primer resultado
            return {"id": self.c["campo"], "tipo": "texto", "valor": ui["texto"]}
        z = self.zona(ui.get("foco")) if ui.get("foco") else None
        if z is None and self.c.get("campo") and self.c.get("enter_id") and k in ("arriba", "abajo"):
            z = self.zona(self.c["enter_id"])            # menús con campo: el primer resultado es la selección de partida
            if z is not None and k == "abajo":
                ui["foco"] = z["id"]
        if k in ("arriba", "abajo", "izq", "der"):
            if z is not None and k in ("izq", "der"):
                if z["tipo"] == "desl":
                    v = max(0, min(100, int(round(z["valor"])) + (PASO_DESL if k == "der" else -PASO_DESL)))
                    return {"id": z["id"], "tipo": "desl", "valor": v}
                if z["tipo"] == "seg":
                    v = max(0, min(z["n"] - 1, z["sel"] + (1 if k == "der" else -1)))
                    return {"id": z["id"], "tipo": "seg", "valor": v}
            n = vecino(foc, z, k)
            if n is not None:
                ui["foco"] = n["id"]
                self._mostrar(ui, n)
                if self.c.get("foco_elige") and n["tipo"] == self.c["foco_elige"]:
                    return {"id": n["id"], "tipo": n["tipo"]}      # calendario: mover el foco elige el día
            return None
        if k in ("enter", "espacio", " "):
            if z is None:
                if k == "enter" and self.c.get("enter_id"):      # menús con campo: Enter en el campo ejecuta lo principal
                    return {"id": self.c["enter_id"], "tipo": "fila", "texto": ui.get("texto", "")}
                return None
            if z["tipo"] == "seg":
                return {"id": z["id"], "tipo": "seg", "valor": (z["sel"] + 1) % z["n"]}
            if z["tipo"] == "desl":
                return None
            return {"id": z["id"], "tipo": z["tipo"]}
        return None

    def _mostrar(self, ui, z):
        """Si la zona enfocada queda fuera de la ventana, corre el scroll para verla."""
        x, y, w, h = z["rect"]
        s = ui.get("scroll", 0)
        if y < s:
            ui["scroll"] = max(0, y - Si(8))
        elif y + h > s + self.ph:
            ui["scroll"] = min(self.scroll_max, y + h - self.ph + Si(8))

    def accion_clic(self, z, x):
        """Acción de un clic en la zona z (coordenada x en pantalla): los deslizadores y segmentados leen la posición."""
        if z["tipo"] == "desl":
            return {"id": z["id"], "tipo": "desl", "valor": valor_desl(z, x)}
        if z["tipo"] == "seg":
            zx, _, zw, _ = z["rect"]
            return {"id": z["id"], "tipo": "seg", "valor": max(0, min(z["n"] - 1, int((x - zx) / (zw / z["n"]))))}
        return {"id": z["id"], "tipo": z["tipo"]}


def valor_desl(z, x):
    """0..100 según la posición x (pantalla) dentro del carril del deslizador."""
    zx, _, zw, _ = z["rect"]
    return int(round(100 * max(0.0, min(1.0, (x - zx) / zw))))


def vecino(foc, actual, k):
    """Zona enfocable vecina en la dirección k (geometría: la más cercana en esa dirección, con castigo al desvío)."""
    if actual is None:
        return foc[-1] if k in ("arriba", "izq") else foc[0]
    ax, ay = actual["rect"][0] + actual["rect"][2] / 2, actual["rect"][1] + actual["rect"][3] / 2
    mejor, mejor_s = None, None
    for z in foc:
        if z is actual:
            continue
        zx, zy = z["rect"][0] + z["rect"][2] / 2, z["rect"][1] + z["rect"][3] / 2
        dx, dy = zx - ax, zy - ay
        if k == "abajo" and dy > 2:
            prim, cruz = dy, abs(dx)
        elif k == "arriba" and dy < -2:
            prim, cruz = -dy, abs(dx)
        elif k == "der" and dx > 2:
            prim, cruz = dx, abs(dy)
        elif k == "izq" and dx < -2:
            prim, cruz = -dx, abs(dy)
        else:
            continue
        s = prim + 3 * cruz
        if mejor_s is None or s < mejor_s:
            mejor, mejor_s = z, s
    return mejor


# ================================================================== armado
class Layout:
    """Apila bloques de arriba hacia abajo. Cada helper agrega un bloque (altura, función de dibujo) y sus zonas."""

    def __init__(self, nombre, ancho, cr=None):
        self.nombre, self.w = nombre, ancho
        self.cr = cr or V._scratch()
        self.y = W.PAD_ARRIBA
        self.bloques, self.zonas, self._gap = [], [], 0
        self.xi, self.wi = W.PAD_X, ancho - 2 * W.PAD_X       # columna interior
        self.extra = {}
        self._pie = False

    def bloque(self, h, fn, gap=W.GAP):
        y = self.y
        self.bloques.append((y, h, fn))
        self.y += h + gap
        self._gap = gap
        return y

    def zona(self, id_, tipo, rect, foco=True, **kw):
        self.zonas.append(dict(id=id_, tipo=tipo, rect=tuple(rect), foco=foco, **kw))

    def fin(self):
        total = self.y if self._pie else self.y - self._gap + W.PAD_ABAJO
        return Menu(self.nombre, self.w, total, self.bloques, self.zonas, self.extra)

    # ---- columnas (v4 .dos / .cal2): sub-layouts que comparten y de arranque; unir() los suma al menú
    def columnas(self, anchos, gap):
        cols, x = [], self.xi
        for w in anchos:
            c = Layout.__new__(Layout)
            c.nombre, c.w, c.cr, c.y = self.nombre, self.w, self.cr, self.y
            c.bloques, c.zonas, c._gap, c.extra, c._pie = [], [], 0, self.extra, False
            c.xi, c.wi = x, w
            cols.append(c)
            x += w + gap
        return cols

    def unir(self, cols, gap=W.GAP):
        y0 = self.y
        for c in cols:
            self.bloques += c.bloques
            self.zonas += c.zonas
        self.y = max([y0] + [c.y - c._gap for c in cols]) + gap
        self._gap = gap

    def pie_fuente(self, lineas):
        """Se pidió quitar el pie 'Fuente de datos' (comandos y nombres de scripts) de todos los menús."""
        return

    def sec_et(self, izq, der=None, id_der=None, col_der=None, gap=Si(6)):
        """Encabezado de sección (v4 .sec-et). Con id_der el texto de la derecha es un enlace (blanco, subrayado al pasar)."""
        h = max(W.alto_sec_et(self.cr), Si(18))
        y = self.y
        x0, w0 = self.xi, self.wi
        if id_der and der:
            wd = W.medir(self.cr, der, Si(13), 500)[0] + Si(12)
            self.zona(id_der, "link", (x0 + w0 - wd - Si(4), y - Si(6), wd, h + Si(12)))

        def fn(cr, m, ui, y):
            x, w = x0 + Si(8), w0 - Si(16)          # v4 .sec-et: padding 0 8px
            if id_der and der:
                W.texto(cr, izq, x, y, W.T_SEC_ET, C.C3, 500, w)
                th = W.medir(cr, der, Si(13), 500)[1]
                xr = x0 + w0 - Si(8)
                act = ui.get("foco") == id_der or ui.get("hover") == id_der
                W.texto_der(cr, der, xr, y + (W.alto_sec_et(cr) - th) / 2, Si(13), C.TEXTO_C if act else C.C2, 500)
                if act:
                    wd = W.medir(cr, der, Si(13), 500)[0]
                    cr.rectangle(xr - wd, y + th + 1, wd, 1)
                    cr.set_source_rgba(*C.C2)
                    cr.fill()
            else:
                W.sec_et(cr, x, y, w, izq, der, col_der)
        return self.bloque(h, fn, gap=gap)

    # ---- tarjetas de vidrio (estilo macOS): lo que se agregue entre abrir y cerrar queda dentro de una tarjeta
    def tarjeta_abrir(self, pad=Si(5)):
        """Empieza una tarjeta: la columna interior se angosta `pad` y los bloques siguientes quedan dentro."""
        self._tj = (len(self.bloques), self.y, self.xi, self.wi, pad)
        self.y += pad
        self.xi, self.wi = self.xi + pad, self.wi - 2 * pad
        self._gap = 0

    def tarjeta_cerrar(self, gap=W.GAP, r=W.CARD_R):
        i, y0, xi, wi, pad = self._tj
        self.xi, self.wi = xi, wi
        y1 = self.y - self._gap + pad
        h = y1 - y0
        self.bloques.insert(i, (y0, h, lambda cr, m, ui, y: W.tarjeta(cr, xi, y, wi, h, r)))
        self.y = y1 + gap
        self._gap = gap
        return y0

    # ---- helpers
    def cabecera(self, titulo, sub=None, der=None):
        cr = self.cr
        th = W.medir(cr, titulo, W.T_HDR, 600)[1]
        h = max(th, W.BTN_CHICO)
        x0, w0 = self.xi, self.wi

        def fn(cr, m, ui, y):                                   # v4 .mn-h: padding 0 4px
            W.texto(cr, titulo, x0 + Si(4), y + (h - th) / 2, W.T_HDR, C.TEXTO_C, 600, w0 - Si(8))
            xr = x0 + w0 - Si(4)
            if der:
                xr -= W.texto_der(cr, der, xr, y + (h - W.medir(cr, der, W.T_SEC, 400)[1]) / 2, W.T_SEC, C.C3, 400) + Si(8)
            if sub:
                tw = W.medir(cr, titulo, W.T_HDR, 600)[0]
                W.texto(cr, sub, x0 + Si(4) + tw + Si(8), y + (h - W.medir(cr, sub, W.T_SEC, 400)[1]) / 2 + Si(1),
                        W.T_SEC, C.C3, 400, max(10, xr - x0 - tw - Si(16)))
        return self.bloque(h, fn)

    def grupo(self, nombre):
        x0, w0 = self.xi, self.wi

        def fn(cr, m, ui, y):
            W.texto(cr, nombre, x0 + Si(8), y, W.T_GRUPO, C.C3, 500, w0)
        return self.bloque(Si(14) + Si(2), fn, gap=Si(4))

    def fila(self, id_, icono, titulo, sub=None, der=None, tipo="fila", foco=True, activo=False, interruptor=None,
             chev=False, peligro=False, check=False, sel=False, extra_zona=None, **kw):
        """Fila clicable de FILA_H (con interruptor a la derecha si `interruptor` es True/False)."""
        h = W.FILA_H
        y = self.y
        x0, w0 = self.xi, self.wi
        if id_ is not None:
            self.zona(id_, tipo, (x0, y, w0, h), foco=foco, **kw)

        def fn(cr, m, ui, y):
            hov = id_ is not None and ui.get("hover") == id_
            W.fila(cr, x0, y, w0, h, icono, titulo, sub, der if interruptor is None else None, hov,
                   foco and ui.get("foco") == id_, sel, activo, chev, peligro, check)
            if interruptor is not None:
                W.sw(cr, x0 + w0 - Si(10) - W.SW_W, y + (h - W.SW_H) / 2, interruptor)
        return self.bloque(h, fn, gap=Si(2))

    def deslizador(self, id_, icono, pct, texto_valor=None, foco=True):
        h = W.DESL_H
        y = self.y
        x0, w = self.xi, self.wi                 # estilo macOS: el deslizador ocupa todo el ancho, sin columna de %
        self.zona(id_, "desl", (x0, y, w, h), foco=foco, valor=pct)

        def fn(cr, m, ui, y):
            W.desl(cr, x0, y, w, pct / 100.0, icono, h, foco and ui.get("foco") == id_, ui.get("hover") == id_)
        return self.bloque(h, fn)

    def tiles(self, lista, cols=2, h=None, gap=Si(10)):
        """Tiles en cuadrícula. Cada uno: dict(id, icono, titulo, sub, on, deshab)."""
        x0 = self.xi
        tw = (self.wi - gap * (cols - 1)) / cols
        h = h or W.TILE_H
        filas = [lista[i:i + cols] for i in range(0, len(lista), cols)]
        for fi, fila in enumerate(filas):
            y = self.y
            for ci, t in enumerate(fila):
                x = x0 + ci * (tw + gap)
                if not t.get("deshab"):
                    self.zona(t["id"], "tile", (x, y, tw, h))

            def fn(cr, m, ui, y, fila=fila):
                for ci, t in enumerate(fila):
                    x = x0 + ci * (tw + gap)
                    W.tile(cr, x, y, tw, h, t["icono"], t["titulo"], t.get("sub"), t.get("on"),
                           ui.get("hover") == t["id"], ui.get("foco") == t["id"], t.get("deshab"))
            self.bloque(h, fn, gap=gap if fi < len(filas) - 1 else W.GAP)

    def segmentado(self, id_, etiquetas, sel, iconos_=None):
        h = W.BTN_H
        y = self.y
        x0, w0 = self.xi, self.wi
        self.zona(id_, "seg", (x0, y, w0, h), n=len(etiquetas), sel=sel)

        def fn(cr, m, ui, y):
            W.segmentado(cr, x0, y, w0, h, etiquetas, sel, ui.get("foco") == id_, None, iconos_)
        return self.bloque(h, fn)

    def botones(self, lista):
        """Fila de botones (dict id, texto, prim, peligro) repartidos a todo el ancho."""
        h = W.BTN_H
        y = self.y
        gap = Si(8)
        x0 = self.xi
        bw = (self.wi - gap * (len(lista) - 1)) / len(lista)
        for i, b in enumerate(lista):
            self.zona(b["id"], "btn", (x0 + i * (bw + gap), y, bw, h))

        def fn(cr, m, ui, y):
            for i, b in enumerate(lista):
                W.btn(cr, x0 + i * (bw + gap), y, bw, h, b["texto"], b.get("prim"), ui.get("hover") == b["id"],
                      ui.get("foco") == b["id"], b.get("peligro"))
        return self.bloque(h, fn)

    def texto_libre(self, s, px=W.T_SEC, col=C.C2, lineas=6, peso=400):
        lh = int(px * 1.4)
        x0, w0 = self.xi, self.wi
        h = int(W.medir(self.cr, s, px, peso, w0, lineas, lh)[1])

        def fn(cr, m, ui, y):
            W.texto(cr, s, x0 + Si(4), y, px, col, peso, w0 - Si(8), False, lineas, lh)
        return self.bloque(h, fn)

    def vacio(self, s):
        x0, w0 = self.xi, self.wi

        def fn(cr, m, ui, y):
            cr.save()
            cr.translate(x0, 0)
            W.vacio(cr, w0, y, s)
            cr.restore()
        return self.bloque(Si(70), fn)

    def separador(self, inset=0):
        x0, w0 = self.xi + inset, self.wi - inset

        def fn(cr, m, ui, y):
            cr.rectangle(x0, y, w0, 1)
            cr.set_source_rgba(*C.FILETE)
            cr.fill()
        return self.bloque(1, fn)

    def campo(self, id_, placeholder, icono="buscar"):
        """Campo de texto (el texto vive en ui['texto'])."""
        h = W.BTN_H + Si(4)
        self.extra["campo"] = id_
        x0, w0 = self.xi, self.wi

        def fn(cr, m, ui, y):
            from .. import iconos
            W.rect_redondo(cr, x0, y, w0, h, h / 2, C.TILE)
            s = Si(14)
            iconos.dibujar(cr, icono, x0 + Si(14), y + (h - s) / 2, s, C.C2)
            t = ui.get("texto", "")
            xt = x0 + Si(14) + s + Si(10)
            th = W.medir(cr, t or placeholder, W.T_TIT, 400)[1]
            if t:
                tw = W.medir(cr, t, W.T_TIT, 400, w0)[0]
                W.texto(cr, t, xt, y + (h - th) / 2, W.T_TIT, C.TEXTO_C, 400, w0 - xt - Si(10))
                cx = xt + min(tw, w0 - xt - Si(10)) + 2
            else:
                W.texto(cr, placeholder, xt, y + (h - th) / 2, W.T_TIT, C.C3, 400, w0 - xt - Si(10))
                cx = xt
            cr.rectangle(cx, y + Si(10), 2, h - 2 * Si(10))      # cursor
            cr.set_source_rgba(*C.TEXTO_C)
            cr.fill()
        return self.bloque(h, fn)
