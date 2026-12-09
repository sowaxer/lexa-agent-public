"""Escenas de la VOZ de Lexa del v4 dibujadas con Cairo puro y el motor de la barra (medidas, colores, widgets).
Escuchando, pensando y aviso reutilizan las funciones de voz_isla.py (mismo dibujo que la burbuja vieja); hablando,
respuesta con tabla, orden F12 con Deshacer, agenda y reuniones se arman con menus.base.Layout.
Todas devuelven un objeto con pw, ph, zonas(cx) y dibujar(cr, cx, pw, ph, prog, ui): el panel central de la barra.
`ui` trae "t" (segundos de animación), "ahora" (epoch, para cuentas regresivas y Deshacer) y "hover" (id de zona)."""
import math
import os
import time

import cairo

import voz_isla as VI

from . import colores as C, iconos, juegos as JG, medidas as M, texto as TX, widgets as W
from .avisos import vista as V
from .menus import base

Si = M.Si
T12, T14, T16, T20, T28 = Si(12), Si(14), Si(16), Si(20), Si(28)      # 17, 20, 23, 28, 40
LAV, TXT = C.LAV, C.TEXTO_C
SEG_ORDEN_VIS = 8.0       # el Deshacer dura 8 s: la barrita fina de la orden se vacía en ese tiempo


# ------------------------------------------------------------------ texto con karaoke (Pango)
def _bytes_hasta_palabra(s, n):
    """Índice (en bytes UTF-8) donde terminan las primeras n palabras de s."""
    if n <= 0:
        return 0
    cuenta, en_pal = 0, False
    for i, ch in enumerate(s):
        if ch.isspace():
            if en_pal:
                en_pal = False
        elif not en_pal:
            en_pal = True
            cuenta += 1
            if cuenta > n:
                return len(s[:i].rstrip().encode("utf-8"))
    return len(s.encode("utf-8"))


def karaoke(cr, x, y, s, palabra, px, ancho, lineas=3, lh=None, peso=400):
    """Texto con las primeras `palabra` palabras en color pleno y el resto atenuado (como .leida del v4)."""
    lo = V._lay(cr, s, px, peso, ancho, lineas, lh)
    if lo is None or not TX.HAY_PANGO or palabra is None:
        V._poner_t(cr, s, x, y, px, TXT if palabra is None else C.C3, peso, ancho, lineas, lh)
        return
    P = TX.Pango

    def attr(a, c, i0, i1):
        a.start_index, a.end_index = i0, i1
        return a
    lista = P.AttrList()
    fin = len(s.encode("utf-8"))
    corte = _bytes_hasta_palabra(s, int(palabra))
    for i0, i1, col in ((0, fin, C.C3), (0, corte, TXT)):
        if i1 <= i0:
            continue
        lista.insert(attr(P.attr_foreground_new(int(col[0] * 65535), int(col[1] * 65535), int(col[2] * 65535)), col, i0, i1))
        lista.insert(attr(P.attr_foreground_alpha_new(int(col[3] * 65535)), col, i0, i1))
    lo.set_attributes(lista)
    cr.save()
    cr.new_path()
    cr.move_to(x, y)
    TX.PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()


PALABRAS_POR_SEG = 2.8      # ritmo de la voz de Lexa, para seguir el subtítulo cuando no llega la palabra exacta


def _paso(cr, px, peso):
    """Alto real de un renglón de subtítulo (Pango no aplica el interlineado pedido: se usa el que dibuja de verdad)."""
    lo = TX.layout(cr, "Ag\nAg", px, peso, False, False, 10 ** 4, elipsis=False) if TX.HAY_PANGO else None
    return lo.get_size()[1] / 2 / TX.Pango.SCALE if lo else px * 1.2


def subtitulos(cr, x, y, s, palabra, px, ancho, lineas, lh, peso=400):
    """Subtítulos que rodan: muestra `lineas` renglones y, a medida que Lexa habla, la frase de arriba sube y se va
    mientras entra la siguiente por abajo. Lo ya dicho en color pleno, lo que falta atenuado."""
    lo = TX.layout(cr, s, px, peso, False, False, ancho, elipsis=False) if TX.HAY_PANGO else None
    if lo is None:
        V._poner_t(cr, s, x, y, px, TXT, peso, ancho, lineas, lh)
        return
    P = TX.Pango
    n = lo.get_line_count()
    lh = _paso(cr, px, peso)
    palabra = None if palabra is None else max(0.0, float(palabra))
    # renglón (con fracción) que se está diciendo
    datos_b = s.encode("utf-8")
    pos = 0.0
    if palabra is not None and n > 0:
        for i in range(n):
            ln = lo.get_line_readonly(i)
            antes = len(datos_b[:ln.start_index].split())
            en = max(1, len(datos_b[ln.start_index:ln.start_index + ln.length].split()))
            if palabra < antes + en or i == n - 1:
                pos = i + max(0.0, min(1.0, (palabra - antes) / en))
                break
    desfase = max(0.0, min(n - lineas, pos - (lineas - 1))) if n > lineas else 0.0
    lista = P.AttrList()
    fin = len(datos_b)
    corte = fin if palabra is None else _bytes_hasta_palabra(s, int(palabra))
    for i0, i1, col in ((0, fin, C.C3), (0, corte, TXT)):
        if i1 <= i0:
            continue
        for a in (P.attr_foreground_new(int(col[0] * 65535), int(col[1] * 65535), int(col[2] * 65535)),
                  P.attr_foreground_alpha_new(int(col[3] * 65535))):
            a.start_index, a.end_index = i0, i1
            lista.insert(a)
    lo.set_attributes(lista)
    cr.save()
    cr.rectangle(x, y, ancho + 4, lineas * lh)
    cr.clip()
    cr.push_group()
    cr.move_to(x, y - desfase * lh)
    TX.PangoCairo.show_layout(cr, lo)
    cr.pop_group_to_source()
    if desfase > 0.01:                      # el renglón que se va se desvanece arriba
        m = cairo.LinearGradient(0, y, 0, y + lh)
        m.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        m.add_color_stop_rgba(1, 0, 0, 0, 1.0)
        cr.mask(m)
        cr.rectangle(x, y + lh, ancho + 4, lineas * lh)
        cr.clip()
        cr.paint()
    else:
        cr.paint()
    cr.restore()
    cr.new_path()


PISO_NIVEL = 0.18         # la onda siempre se mueve un poco, aunque el micrófono esté en silencio (como en el v4)


def nivel_vivo(ui, datos, defecto=0.0):
    """Nivel del micrófono 0..1 para las barras: el de `ui` (la barra lo pasa en vivo en cada cuadro) o el de los datos."""
    v = ui.get("nivel_mic") if ui.get("nivel_mic") is not None else (datos or {}).get("nivel_mic")
    try:
        v = float(v) if v is not None else defecto
    except (TypeError, ValueError):
        v = defecto
    return max(PISO_NIVEL, min(1.0, v))


def _citas(s):
    """[(i0, i1)] en bytes UTF-8 de cada racha de superíndices (¹²³…) del texto: las citas, en lavanda."""
    sup = "¹²³⁴⁵⁶⁷⁸⁹⁰"
    out, pos, ini = [], 0, None
    for ch in s:
        n = len(ch.encode("utf-8"))
        if ch in sup:
            ini = pos if ini is None else ini
        elif ini is not None:
            out.append((ini, pos))
            ini = None
        pos += n
    if ini is not None:
        out.append((ini, pos))
    return out


def texto_citas(cr, x, y, s, px, ancho, lineas=6, lh=None, peso=400):
    """Texto normal con las citas ¹²³ en lavanda (el <sup> del v4)."""
    marcas = _citas(s)
    lo = V._lay(cr, s, px, peso, ancho, lineas, lh)
    if lo is None or not TX.HAY_PANGO or not marcas:
        V._poner_t(cr, s, x, y, px, TXT, peso, ancho, lineas, lh)
        return
    P = TX.Pango
    lista = P.AttrList()
    fin = len(s.encode("utf-8"))
    for i0, i1, col in [(0, fin, TXT)] + [(a, b, LAV) for a, b in marcas]:
        for a in (P.attr_foreground_new(int(col[0] * 65535), int(col[1] * 65535), int(col[2] * 65535)),
                  P.attr_foreground_alpha_new(int(col[3] * 65535))):
            a.start_index, a.end_index = i0, i1
            lista.insert(a)
    lo.set_attributes(lista)
    cr.save()
    cr.new_path()
    cr.move_to(x, y)
    TX.PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()


def _alto(cr, s, px, peso, ancho, lineas, lh=None):
    return V._medir_t(cr, s, px, peso, ancho, lineas, lh)[1]


# ------------------------------------------------------------------ escenas con dibujo de voz_isla (alto fijo)
class EscenaFija:
    """Panel dibujado por una función de voz_isla: fn(cr, datos, ancho, alto, t, progreso). Origen = esquina del panel."""

    def __init__(self, nombre, ph, fn, datos, zonas=(), pw=None):
        self.nombre, self.pw, self.ph = nombre, pw or M.PW, int(min(M.PH_MAX, ph))
        self.fn, self.datos, self.zonas_local = fn, datos, list(zonas)

    def zonas(self, cx=M.CX, scroll=0):
        ox = cx - self.pw / 2
        return [dict(z, rect=(ox + z["rect"][0], M.YB + z["rect"][1], z["rect"][2], z["rect"][3])) for z in self.zonas_local]

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        ui = ui or {}
        pw = self.pw if pw is None else pw
        ph = self.ph if ph is None else ph
        cr.save()
        cr.rectangle(cx - pw / 2, M.YB, pw, ph)
        cr.clip()
        cr.translate(cx - self.pw / 2, M.YB)
        datos = dict(self.datos, nivel_mic=nivel_vivo(ui, self.datos)) if self.nombre == "escuchando" else self.datos
        self.fn(cr, datos, self.pw, self.ph, ui.get("t", 0.0), max(0.0, prog))
        cr.restore()


def escuchando(datos, cr=None):
    return EscenaFija("escuchando", VI.ESCENAS["escuchando"][0], VI.dibujar_escuchando, datos, pw=M.PW_C)


def _pensando_pasos(datos):
    pasos = [str(p).strip() for p in (datos.get("pasos") or []) if str(p).strip()][:5]
    n = max(1, len(pasos))
    try:
        i = max(0, min(int(datos.get("paso") or 0), n - 1))
    except (TypeError, ValueError):
        i = 0
    return (pasos[i] if pasos else "Pensando…"), i + 1, n


def aviso(datos, cr=None):
    """Aviso de Lexa (esfera.aviso / escena aviso): título, texto y hasta 2 botones; los botones son zonas 'aviso:<i>'."""
    g = VI.aviso_geometria(datos, cr)
    zonas = [{"id": f"aviso:{i}", "tipo": "boton", "rect": tuple(r)} for i, r in enumerate(g["botones"])]
    return EscenaFija("aviso", g["alto"], VI.dibujar_aviso, datos, zonas)


# ------------------------------------------------------------------ cinta (Opción A, oído abierto)
class Cinta:
    """UNA misma tira fija de 56 px y 460 de ancho para reposo, escuchando, pensando y hablando: Nudo | espacio central |
    h:mm:ss y botón de apagado (dibujo de voz_isla.dibujar_cinta). Si hay datos["tabla"], la tarjeta va aparte, 10 px
    debajo, fuera del contorno del panel (no es parte de la cinta). Medidas de la maqueta en px reales (sin K, sin Escala)."""

    def __init__(self, datos):
        self.nombre, self.datos = "cinta", dict(datos or {})
        self.pw, self.ph = VI.CINTA_W, VI.CINTA_H
        self.t0 = time.time()
        self.tabla = VI.tabla_de(self.datos)
        self.alto_tarjeta = VI.alto_tarjeta(self.datos)
        bx, by, bs = VI.cinta_geometria(self.pw)["boton"]
        # sin oído prendido (una orden por F12) no hay botón de apagado: no hay nada que apagar
        self.zonas_local = ([{"id": "apagar", "tipo": "boton", "rect": (bx - 4, by - 4, bs + 8, bs + 8)}]
                            if self.datos.get("oido_on", True) else [])

    def zonas(self, cx=M.CX, scroll=0):
        ox = cx - self.pw / 2
        return [dict(z, rect=(ox + z["rect"][0], M.YB + z["rect"][1], z["rect"][2], z["rect"][3])) for z in self.zonas_local]

    def _datos_ui(self, ui):
        d = dict(self.datos)
        ahora = ui.get("ahora", time.time())
        d["estado_visual"] = d.get("estado_visual") or "oido"
        d["nivel_mic"] = nivel_vivo(ui, d) if d["estado_visual"] == "escuchando" else float(ui.get("nivel_mic") or 0.0)
        d["oido_seg"] = max(0.0, ahora - float(d["oido_desde"])) if d.get("oido_desde") else float(d.get("oido_seg") or 0.0)
        d["sub_seg"] = max(0.0, ahora - float(d.get("ts") or self.t0))
        return d

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        ui = ui or {}
        ph = self.ph if ph is None else ph
        d = self._datos_ui(ui)
        cr.save()
        cr.rectangle(cx - self.pw / 2, M.YB, self.pw, max(0, min(ph, self.ph)))
        cr.clip()
        cr.translate(cx - self.pw / 2, M.YB)
        VI.dibujar_cinta(cr, d, self.pw, self.ph, ui.get("t", 0.0), max(0.0, prog))
        cr.restore()
        if self.tabla and ph >= self.ph - 1 and prog > 0:         # tarjeta aparte: aparece cuando la cinta ya está abierta
            cr.save()
            cr.translate(cx - self.pw / 2, M.YB + self.ph + VI.CINTA_GAP)
            VI.dibujar_tarjeta(cr, self.datos, self.pw)
            cr.restore()


def cinta(datos, cr=None):
    return Cinta(datos)


# ------------------------------------------------------------------ escenas con Layout
def _cab_mono(L, titulo, der=None):
    """Cabecera mono lavanda (ESCUCHANDO, HABLANDO…) con un dato a la derecha."""
    h = Si(20)

    def fn(cr, m, ui, y):
        W.texto(cr, titulo, L.xi, y, T12, LAV, 500, 400, True)
        if der:
            W.texto_der(cr, der, L.xi + L.wi, y, T12, C.C3, 400, True)
    L.bloque(h, fn, Si(8))


def pensando(datos, cr=None):
    """v4 'Pensando': el paso actual (16/500), una barrita fina que corre y 'N de M' + modelo en mono. Los pasos los publican
    voz-charla / voz-modo-charla (pildora.json: pasos, paso, modelo)."""
    L = base.Layout("pensando", M.PW_C, cr)
    paso, n_paso, n = _pensando_pasos(datos)
    modelo = str(datos.get("modelo") or ("Haiku" if datos.get("modo") == "f12" else "Sonnet"))
    hp = Si(24)

    def fn_paso(cr, m, ui, y):
        W.texto(cr, paso, L.xi, y + (hp - W.medir(cr, "Ag", T16, 500)[1]) / 2, T16, TXT, 500, L.wi)
    L.bloque(hp, fn_paso)
    hb = max(2, Si(2))

    def fn_barra(cr, m, ui, y):
        cr.set_source_rgba(*C.FILETE)
        cr.rectangle(L.xi, y, L.wi, hb)
        cr.fill()
        t = ui.get("t", 0.0)
        ancho = L.wi * 0.28
        x0 = L.xi - ancho + (L.wi + ancho) * ((t % 1.4) / 1.4)       # barre: entra por la izquierda y sale por la derecha
        a, b = max(x0, L.xi), min(x0 + ancho, L.xi + L.wi)
        if b > a:
            cr.save()
            cr.rectangle(a, y, b - a, hb)
            cr.clip()
            g = cairo.LinearGradient(x0, 0, x0 + ancho, 0)
            g.add_color_stop_rgba(0, LAV[0], LAV[1], LAV[2], 0)
            g.add_color_stop_rgba(0.4, LAV[0], LAV[1], LAV[2], 1)
            g.add_color_stop_rgba(1, LAV[0], LAV[1], LAV[2], 1)
            cr.set_source(g)
            cr.rectangle(x0, y, ancho, hb)
            cr.fill()
            cr.restore()
    L.bloque(hb, fn_barra)
    hm = int(W.medir(cr or L.cr, "Ag", T12, 400, mono=True)[1])

    def fn_meta(cr, m, ui, y):
        W.texto(cr, f"{n_paso} de {n}", L.xi, y, T12, C.C3, 400, L.wi, True)
        W.texto_der(cr, modelo, L.xi + L.wi, y, T12, C.C3, 400, True)
    L.bloque(hm, fn_meta)
    return L.fin()


def hablando(datos, cr=None):
    sub = datos.get("subtitulo") or {}
    s = str(sub.get("texto") or datos.get("texto") or "").strip()
    pal = sub.get("palabra")
    L = base.Layout("hablando", M.PW_C, cr)
    _cab_mono(L, "HABLANDO")
    lh = Si(26)
    n = 4
    hh = min(n * lh, max(lh, _alto(L.cr, s or "Ag", T20, 500, L.wi, n, lh)))
    L.bloque(hh, lambda cr, m, ui, y: karaoke(cr, L.xi, y, s, pal, T20, L.wi, n, lh, 500) if s else
             W.texto(cr, "…", L.xi, y, T20, C.C3, 400, L.wi), Si(16))
    bh = Si(28)

    def ondas(cr, m, ui, y):
        VI._barras_voz(cr, L.xi, y, L.wi, bh, 0.45, ui.get("t", 0.0))
    L.bloque(bh, ondas)
    return L.fin()


def _tabla(L, t):
    """Tabla del v4: borde filete, radio 12, encabezado de 32, filas de 40, primera columna en negrita, resto mono."""
    cols = [str(c) for c in (t.get("cols") or [])]
    filas = [[str(c) for c in f] for f in (t.get("filas") or [])][:8]
    n = max(len(cols), max((len(f) for f in filas), default=0))
    if not n:
        return None
    cr, pad = L.cr, Si(12)
    nat = []
    for j in range(n):
        celdas = ([cols[j]] if j < len(cols) else []) + [f[j] for f in filas if j < len(f)]
        nat.append(max(W.medir(cr, c, Si(13), 400, 10 ** 4)[0] for c in celdas) + 2 * pad if celdas else 2 * pad)
    tot = sum(nat)
    anchos = [w * L.wi / tot for w in nat]      # sobra lugar: se reparte proporcional; falta: se achica (con elipsis)
    h_enc, h_fila = Si(32), Si(40)
    h = (h_enc if cols else 0) + h_fila * len(filas)

    def fn(cr, m, ui, y):
        x0 = L.xi
        W.rect_redondo(cr, x0, y, L.wi, h, Si(12), C.FILETE)
        W.rect_redondo(cr, x0 + 1, y + 1, L.wi - 2, h - 2, Si(12) - 1, C.INV)
        yy = y
        if cols:
            x = x0
            for j, c in enumerate(cols):
                W.texto(cr, c, x + pad, yy + (h_enc - W.medir(cr, c, T12, 500)[1]) / 2, T12, C.C3, 500, anchos[j] - 2 * pad)
                x += anchos[j]
            yy += h_enc
            cr.set_source_rgba(*C.FILETE)
            cr.rectangle(x0 + 1, yy - 1, L.wi - 2, 1)
            cr.fill()
        for i, f in enumerate(filas):
            x = x0
            for j in range(n):
                c = f[j] if j < len(f) else ""
                px, peso, mono, col = (T14, 600, False, TXT) if j == 0 else (Si(13), 400, True, C.C2)
                W.texto(cr, c, x + pad, yy + (h_fila - W.medir(cr, c, px, peso)[1]) / 2, px, col, peso, anchos[j] - 2 * pad, mono)
                x += anchos[j]
            yy += h_fila
            if i < len(filas) - 1:
                cr.set_source_rgba(*C.FILETE)
                cr.rectangle(x0 + 1, yy - 1, L.wi - 2, 1)
                cr.fill()
    return h, fn


def respuesta(datos, cr=None):
    L = base.Layout("respuesta", M.PW_C, cr)
    cr = L.cr
    preg = str(datos.get("pregunta") or "").strip()
    if preg:
        L.bloque(_alto(cr, preg, T14, 400, L.wi, 2), lambda cr, m, ui, y: W.texto(cr, preg, L.xi, y, T14, C.C3, 400, L.wi, False, 2), Si(8))
    pal = datos.get("palabra")
    resto = int(pal) if pal is not None else None
    lh = int(T16 * 1.5)
    for p in [str(p) for p in (datos.get("parrafos") or []) if str(p).strip()][:3]:
        nw = len(p.split())
        este = None if resto is None else max(0, min(nw, resto))
        if resto is not None:
            resto -= nw
        L.bloque(_alto(cr, p, T16, 400, L.wi, 4, lh), lambda cr, m, ui, y, p=p, este=este: karaoke(cr, L.xi, y, p, este, T16, L.wi, 4, lh), Si(8))
    t = _tabla(L, datos.get("tabla") or {})
    if t:
        L.y += Si(8)        # el v4 separa la tabla con e4 (16): ya hay 8 del gap anterior
        L.bloque(t[0], t[1])
    texto_copia = "\n".join([preg] + [str(p) for p in datos.get("parrafos") or []] +
                            ["\t".join(map(str, f)) for f in (datos.get("tabla") or {}).get("filas", [])]).strip()
    nota = "Solo órdenes: no la lee" if datos.get("modo") == "f12" else "La voz lee el texto, la tabla queda"
    h = W.BTN_H

    def acciones(cr, m, ui, y):
        bw = W.medir(cr, "Copiar", T14, 600)[0] + 2 * Si(16)
        W.btn(cr, L.xi, y, bw, h, "Copiar", False, ui.get("hover") == "copiar")
        W.texto_der(cr, nota, L.xi + L.wi, y + (h - W.medir(cr, nota, T12, 400)[1]) / 2, T12, C.C3, 400, True)
    y = L.bloque(h, acciones)
    bw = W.medir(cr, "Copiar", T14, 600)[0] + 2 * Si(16)
    L.zona("copiar", "btn", (L.xi, y, bw, h), foco=False, texto=texto_copia)
    return L.fin()


def orden(datos, cr=None):
    L = base.Layout("orden", M.PW_C, cr)
    cr = L.cr
    txt = str(datos.get("texto") or "Listo").strip()
    d = datos.get("deshacer") if isinstance(datos.get("deshacer"), dict) else None
    L.bloque(_alto(cr, txt, T20, 500, L.wi, 3, int(T20 * 1.2)), lambda cr, m, ui, y: W.texto(cr, txt, L.xi, y, T20, TXT, 500, L.wi, False, 3, int(T20 * 1.2)), Si(16))
    if d:
        def vence(cr, m, ui, y):
            h = Si(2)
            W.rect_redondo(cr, L.xi, y, L.wi, h, h / 2, C.FILETE)
            ahora = ui.get("ahora", time.time())
            frac = max(0.0, min(1.0, (float(d.get("vence", 0)) - ahora) / SEG_ORDEN_VIS))
            if frac > 0:
                W.rect_redondo(cr, L.xi, y, max(h, L.wi * frac), h, h / 2, C.C2)
        L.bloque(Si(2), vence, Si(16))
    nota = "F12 · hace %d s · se cierra sola" % int(datos.get("hace_s") or 0)
    h = W.BTN_H
    bw = W.medir(cr, "Deshacer", T14, 600)[0] + 2 * Si(16)

    def acciones(cr, m, ui, y):
        if d:
            W.btn(cr, L.xi, y, bw, h, "Deshacer", True, ui.get("hover") == "deshacer")
        W.texto_der(cr, nota, L.xi + L.wi, y + (h - W.medir(cr, nota, T12, 400)[1]) / 2, T12, C.C3, 400, True)
    y = L.bloque(h, acciones)
    if d:
        L.zona("deshacer", "btn", (L.xi, y, bw, h), foco=False)
    return L.fin()



# ---- agenda
def _lista(L, filas):
    """Lista del v4: hora mono | título | donde. filas: [{hora, titulo, donde, estado: pas|prox|fut|ahora}]."""
    cr = L.cr
    alto = {"ahora": Si(16)}
    hf = Si(40)
    total = sum(alto.get(f.get("estado"), hf) for f in filas)
    if not filas:
        return 0, None

    def fn(cr, m, ui, y):
        yy = y
        for i, f in enumerate(filas):
            est = f.get("estado", "fut")
            h = alto.get(est, hf)
            if est == "ahora":
                W.texto(cr, f.get("hora", ""), L.xi, yy + (h - W.medir(cr, "00", T12, 500)[1]) / 2, T12, LAV, 500, Si(56), True)
                cr.set_source_rgba(*LAV)
                cr.rectangle(L.xi + Si(56) + Si(12), yy + h / 2, L.wi - Si(56) - Si(12), 1)
                cr.fill()
                yy += h
                continue
            if i > 0 and filas[i - 1].get("estado") != "ahora":
                cr.set_source_rgba(*C.FILETE)
                cr.rectangle(L.xi, yy, L.wi, 1)
                cr.fill()
            pas, prox = est == "pas", est == "prox"
            tc, qc, dc = (C.C3, C.C3, C.C3) if pas else (C.C2, TXT, LAV if prox else C.C2)
            hora = str(f.get("hora", ""))
            donde = str(f.get("donde", ""))
            dw = W.medir(cr, donde, T14, 400)[0] if donde else 0
            ty = yy + (h - W.medir(cr, "Ag", T14, 500)[1]) / 2
            W.texto(cr, hora, L.xi, yy + (h - W.medir(cr, hora, T12, 500)[1]) / 2, T12, tc, 500, Si(56), True)
            xq = L.xi + Si(56) + Si(12)
            W.texto(cr, str(f.get("titulo", "")), xq, ty, T14, qc, 600 if prox else 500, L.xi + L.wi - xq - dw - Si(12))
            if donde:
                W.texto_der(cr, donde, L.xi + L.wi, ty, T14, dc, 400)
            yy += h
    return total, fn


def _estados(eventos, ahora):
    """Completa el estado (pas|prox|fut) de cada evento a partir de la hora y marca dónde va la línea de ahora."""
    out, puesta, prox_hecho = [], False, any(e.get("estado") == "prox" for e in eventos)
    for e in eventos:
        e = dict(e)
        if "estado" not in e and ahora:
            e["estado"] = "pas" if str(e.get("hora", "")) < ahora else "fut"
        if ahora and not puesta and e.get("estado") in ("prox", "fut"):
            out.append({"estado": "ahora", "hora": ahora})
            puesta = True
        if not prox_hecho and e.get("estado") == "fut":
            e["estado"], prox_hecho = "prox", True
        out.append(e)
    return out


# pestañas del pie de la agenda: (id, etiqueta, menú que abre). 'lexa' es el menú genérico de Lexa.
PESTANAS = (("hoy", "Hoy", "hoy"), ("correo", "Correo", "correo"), ("musica", "Música", "musica"), ("charla", "Charla", "charla"), ("juegos", "Juegos", "juego"), ("mas", "Más", "capacidades"))
LINK_MAPS = "https://www.google.com/maps"      # esta pestaña no abre un panel: es un atajo directo a Google Maps


def _pestanas(L, datos):
    """Pie del v4 (.tabs): filete arriba, pestañas de texto con la activa (Hoy) en píldora clara y el cartelito Esc a la derecha.
    Cada pestaña es una zona 'tab:<id>' con `menu`; sin destino (datos['destinos'] = lista de menús disponibles) queda
    atenuada y sin zona."""
    cr, w = L.cr, L.w
    destinos = datos.get("destinos")
    activa = str(datos["pestana"]) if "pestana" in datos else "hoy"      # "" = ninguna resaltada
    px, ph_, gap, pad = T14, Si(30), Si(4), Si(14)
    ew_ = W.medir(cr, "Esc", T12, 400, mono=True)[0] + 2 * Si(8) + W.PAD_X + Si(8)
    SWW, SWH, SWG = Si(26), Si(14), Si(8)          # interruptor de "No molestar"
    nat = sum(W.medir(cr, et, px, 500)[0] for _, et, _ in PESTANAS) + W.medir(cr, "No molestar", px, 500)[0] + SWG + SWW
    while pad > Si(5) and nat + (len(PESTANAS) + 1) * (2 * pad + gap) + Si(8) + ew_ > w:       # panel angosto: pestañas más apretadas
        pad -= 1
    h = ph_ + 2 * Si(8)
    x = Si(8)
    xs = []
    for id_, et, menu in PESTANAS:
        tw = W.medir(cr, et, px, 500)[0]
        xs.append((id_, et, menu, x, tw + 2 * pad))
        x += tw + 2 * pad + gap
        if id_ == "juegos":                          # No molestar: interruptor al lado de Juegos
            tn = W.medir(cr, "No molestar", px, 500)[0]
            xs.append(("nm", "No molestar", "nm", x, tn + SWG + SWW + 2 * pad))
            x += tn + SWG + SWW + 2 * pad + gap
    y0 = L.y
    for id_, et, menu, x, bw in xs:
        if menu == "nm":
            L.zona("nomolestar", "btn", (x, y0 + Si(8), bw, ph_), foco=False)
        elif menu == "maps":
            L.zona("maps_tab", "btn", (x, y0 + Si(8), bw, ph_), foco=False, link=LINK_MAPS)
        elif menu is not None and (destinos is None or menu in destinos):
            L.zona("tab:" + id_, "btn", (x, y0 + Si(8), bw, ph_), foco=False, menu=menu)

    def fn(cr, m, ui, y):
        r = M.R2
        cr.new_path()
        cr.move_to(0, y)
        cr.line_to(w, y)
        cr.line_to(w, y + h - r)
        cr.arc(w - r, y + h - r, r, 0, math.pi / 2)
        cr.line_to(r, y + h)
        cr.arc(r, y + h - r, r, math.pi / 2, math.pi)
        cr.close_path()
        cr.set_source_rgba(0, 0, 0, .14)
        cr.fill()
        cr.set_source_rgba(*C.FILETE)
        cr.rectangle(0, y, w, 1)
        cr.fill()
        yy = y + Si(8)
        for id_, et, menu, x, bw in xs:
            if menu == "nm":
                import os
                on = os.path.exists(os.environ.get("VOZ_MODO_CLASE") or os.path.expanduser("~/.cache/voz/modo-clase"))
                if ui.get("hover") == "nomolestar":
                    W.rect_redondo(cr, x, yy, bw, ph_, W.R_SEL, C.HOVER)
                tn = W.medir(cr, et, px, 500)[0]
                W.texto(cr, et, x + pad, yy + (ph_ - W.medir(cr, et, px, 500)[1]) / 2, px, C.C2, 500, tn + 4)
                sx, sy = x + pad + tn + SWG, yy + (ph_ - SWH) / 2
                W.rect_redondo(cr, sx, sy, SWW, SWH, SWH / 2, ((205 / 255, 190 / 255, 250 / 255, .85) if on else (1, 1, 1, .16)))
                cr.new_path()
                cr.arc(sx + SWH / 2 + (SWW - SWH if on else 0), sy + SWH / 2, SWH / 2 - Si(2), 0, 2 * math.pi)
                cr.set_source_rgba(1, 1, 1, 1 if on else .8)
                cr.fill()
                continue
            ok = menu == "maps" or (menu is not None and (destinos is None or menu in destinos))
            act = id_ == activa
            hov = ok and ui.get("hover") == ("maps_tab" if menu == "maps" else "tab:" + id_)
            if act:
                W.claro(cr, x, yy, bw, ph_, W.R_SEL)
            elif hov:
                W.rect_redondo(cr, x, yy, bw, ph_, W.R_SEL, C.HOVER)
            col = C.SOBRE_CLARO if act else (C.C2 if ok else C.con_alfa(C.C3, .4))
            W.texto(cr, et, x + pad, yy + (ph_ - W.medir(cr, et, px, 500)[1]) / 2, px, col, 500, bw - pad)
        ew = W.medir(cr, "Esc", T12, 400, mono=True)[0] + 2 * Si(8)
        eh = Si(22)
        xe = w - W.PAD_X - ew
        W.rect_redondo(cr, xe, yy + (ph_ - eh) / 2, ew, eh, Si(6), C.FILETE)
        W.rect_redondo(cr, xe + 1, yy + (ph_ - eh) / 2 + 1, ew - 2, eh - 2, Si(6) - 1, C.INV)
        W.texto(cr, "Esc", xe + Si(8), yy + (ph_ - W.medir(cr, "Esc", T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, ew, True)
    L.bloque(h, fn, 0)
    L._pie = True


def agenda(datos, cr=None):
    L = base.Layout("agenda", M.PW, cr)
    cr = L.cr
    L.cabecera(str(datos.get("titulo") or "Tu día"), str(datos.get("resumen") or "") or None)
    sem = list(datos.get("semana") or [])[:7]
    if sem:
        gap, hs = Si(4), Si(58)
        cw = (L.wi - 6 * gap) / 7

        def fn(cr, m, ui, y):
            for i, d in enumerate(sem):
                x = L.xi + i * (cw + gap)
                hoy = bool(d.get("sel", d.get("hoy")))        # resaltado: el día elegido (por defecto, hoy)
                if hoy:
                    W.claro(cr, x, y, cw, hs, W.R_SEL)
                elif d.get("iso") and ui.get("hover") == "dia:" + d["iso"]:
                    W.rect_redondo(cr, x, y, cw, hs, W.R_SEL, C.HOVER)
                c1, c2 = (C.SOBRE_CLARO, C.SOBRE_CLARO) if hoy else (C.C3, TXT)
                dl, n = str(d.get("d", "")), str(d.get("n", ""))
                W.texto(cr, dl, x + (cw - W.medir(cr, dl, T12, 400)[0]) / 2, y + Si(8), T12, c1, 400, cw)
                W.texto(cr, n, x + (cw - W.medir(cr, n, T16, 600)[0]) / 2, y + Si(8) + Si(17), T16, c2, 600, cw)
                k = min(3, int(d.get("pts") or 0))
                px0 = x + cw / 2 - (k * Si(4) + (k - 1) * Si(3)) / 2
                for j in range(k):
                    W.circulo(cr, px0 + j * Si(7) + Si(2), y + hs - Si(8) - Si(2), Si(2), C.SOBRE_CLARO if hoy else C.LAV)
        for i, d in enumerate(sem):
            if d.get("iso"):
                L.zona("dia:" + d["iso"], "btn", (L.xi + i * (cw + gap), L.y, cw, hs), foco=False)
        L.bloque(hs, fn, Si(8))
    h, fn = _lista(L, _estados(list(datos.get("eventos") or [])[:7], datos.get("ahora")))
    if fn:
        L.bloque(h, fn)
    else:
        L.bloque(Si(60), lambda cr, m, ui, y: W.vacio(cr, M.PW, y, str(datos.get("vacio") or "Nada en la agenda de hoy"), Si(60)))
    _pestanas(L, datos)
    return L.fin()


# ---- reuniones
def falta_seg(prop, ahora):
    """Segundos que faltan para la reunión: inicio_ts (epoch) manda; si no, falta_seg fijo."""
    if isinstance(prop.get("inicio_ts"), (int, float)):
        return prop["inicio_ts"] - ahora
    return float(prop.get("falta_seg") or 0)


def cuenta(seg):
    """'35:59' o '1:05:09'; 'ya' si ya empezó."""
    if seg <= 0:
        return "ya"
    s = int(seg)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def reuniones(datos, cr=None):
    L = base.Layout("reuniones", M.PW, cr)
    cr = L.cr
    L.cabecera("Reuniones que faltan", str(datos.get("resumen") or "") or None)
    p = datos.get("proxima") or {}
    if p:
        titulo = str(p.get("titulo") or "")
        q2 = " · ".join(str(x) for x in (
            (f"{p['desde']} a {p['hasta']}" if p.get("desde") and p.get("hasta") else p.get("desde")), p.get("donde"),
            (f"{p['personas']} personas" if p.get("personas") else None)) if x)
        xr = L.xi + Si(104) + Si(24)
        wr = L.xi + L.wi - xr
        link = p.get("link")
        bw = W.medir(cr, "Entrar", T14, 600)[0] + 2 * Si(16)
        ht = _alto(cr, titulo, T16, 600, wr, 2)
        hq = _alto(cr, q2, T14, 400, wr, 2) if q2 else 0
        h_der = ht + (Si(4) + hq if q2 else 0) + (Si(16) + W.BTN_H if link else 0)
        h = max(h_der, T28 + Si(8) + Si(20))

        def fn(cr, m, ui, y):
            seg = falta_seg(p, ui.get("ahora", time.time()))
            W.texto(cr, cuenta(seg), L.xi, y, T28, LAV, 500, Si(104) + Si(20), True)
            W.texto(cr, "para empezar" if seg > 0 else "en curso", L.xi, y + T28 * 1.3 + Si(8), T12, C.C3, 400, Si(104))
            W.texto(cr, titulo, xr, y, T16, TXT, 600, wr, False, 2)
            yy = y + ht
            if q2:
                W.texto(cr, q2, xr, yy + Si(4), T14, C.C2, 400, wr, False, 2)
                yy += Si(4) + hq
            if link:
                W.btn(cr, xr, yy + Si(16), bw, W.BTN_H, "Entrar", True, ui.get("hover") == "entrar")
        y = L.bloque(h, fn, Si(16))
        if link:
            L.zona("entrar", "btn", (xr, y + ht + (Si(4) + hq if q2 else 0) + Si(16), bw, W.BTN_H), foco=False, link=link)
    desp = [dict(e, estado="fut") for e in (datos.get("despues") or [])[:4]]
    if desp:
        def filete(cr, m, ui, y):
            cr.set_source_rgba(*C.FILETE)
            cr.rectangle(L.xi, y, L.wi, 1)
            cr.fill()
        L.bloque(1, filete, Si(8))
        L.bloque(Si(18), lambda cr, m, ui, y: W.texto(cr, "Después", L.xi, y, T12, C.C3, 400, L.wi), Si(0))
        h, fn = _lista(L, desp)
        L.bloque(h, fn)
    return L.fin()


# ------------------------------------------------------------------ tanda 9: charla, clima, recordatorios, notas, música, capacidades
def _con_tira(L, datos, activa):
    """Pie de pestañas del v4 (cfg.tira): `activa` es la pestaña resaltada ('' = ninguna)."""
    _pestanas(L, dict(datos, pestana=activa))


def _filete(L, gap=None):
    def fn(cr, m, ui, y):
        cr.set_source_rgba(*C.FILETE)
        cr.rectangle(L.xi, y, L.wi, 1)
        cr.fill()
    if gap is None:
        L.bloque(1, fn)
    else:
        L.bloque(1, fn, gap)


def _acciones(L, botones, nota=None):
    """Fila .acciones: botones (id, texto, prim) a la izquierda y .nota mono a la derecha. Cada botón es zona <id>."""
    cr, h = L.cr, W.BTN_H
    anchos = [W.medir(cr, t, T14, 600)[0] + 2 * Si(16) for _, t, _ in botones]

    def fn(cr, m, ui, y):
        x = L.xi
        for (id_, t, prim), bw in zip(botones, anchos):
            W.btn(cr, x, y, bw, h, t, prim, ui.get("hover") == id_)
            x += bw + Si(8)
        if nota:
            W.texto_der(cr, nota, L.xi + L.wi, y + (h - W.medir(cr, nota, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
    y = L.bloque(h, fn)
    x = L.xi
    for (id_, t, prim), bw in zip(botones, anchos):
        L.zona(id_, "btn", (x, y, bw, h), foco=False)
        x += bw + Si(8)


def _foco(L, titulo, sub, mono_sub=False):
    """Bloque .foco: título 20/600 y una línea chica debajo."""
    cr = L.cr
    lh = int(T20 * 1.3)
    ht = _alto(cr, titulo, T20, 600, L.wi, 2, lh)
    hs = W.medir(cr, sub, T12 if mono_sub else T14, 400, L.wi, 2, mono=mono_sub)[1]

    def fn(cr, m, ui, y):
        W.texto(cr, titulo, L.xi, y, T20, TXT, 600, L.wi, False, 2, lh)
        if mono_sub:
            W.texto(cr, sub, L.xi, y + ht + Si(4), T12, C.C3, 400, L.wi, True)
        else:
            W.texto(cr, sub, L.xi, y + ht + Si(4), T14, C.C2, 400, L.wi)
    L.bloque(ht + Si(4) + hs, fn)


BURBUJA_PX, BURBUJA_R, BURBUJA_R_ESQ = 17, 19, 7      # maqueta .bub: letra 17, radio 19, esquina inferior derecha del usuario 7
CHAT_ALTO = 250                                     # alto del área de mensajes (v4); los turnos viejos se desvanecen hacia arriba


def turnos_de(datos):
    """[(quien, texto)] del modo charla: historial explícito o los turnos que acumula la barra, más lo que se está diciendo."""
    src = [x for x in (datos.get("historial") or datos.get("turnos") or []) if isinstance(x, dict) and str(x.get("texto", "")).strip()]
    out = [("vos" if str(x.get("quien")) == "vos" else "lexa", str(x["texto"]).strip()) for x in src][-6:]
    parcial = str(datos.get("parcial") or "").strip()
    if parcial and not (out and out[-1] == ("vos", parcial)):
        out.append(("vos", parcial))
    return out


def _medir_burbuja(cr, t, px, ancho, lh, lineas=6):
    """(ancho real, alto) del texto con renglones de `lh` px, medido con el mismo ancho con el que se dibuja."""
    lo = V._lay(cr, t, px, 400, ancho, lineas, lh)
    if lo is None:
        w, h = W.medir(cr, t, px, 400, ancho, lineas, lh)
        return w, h
    w, h = lo.get_pixel_size()
    return w, max(h, lh)


def _tres_puntos(cr, x, cy, t):
    r, gap = Si(3.5), Si(4)
    for i in range(3):
        a = 0.55 + 0.45 * max(0.0, math.sin((t * 6.28) - i * 0.9)) ** 2
        W.circulo(cr, x + r + i * (2 * r + gap), cy - Si(3) * max(0.0, math.sin(t * 6.28 - i * 0.9)), r, C.con_alfa(LAV, a))


def charla(datos, cr=None):
    """Modo charla con burbujas (maqueta chatHtml A): el usuario a la derecha en burbuja #141417 (esquina inferior derecha de 7),
    Lexa a la izquierda sin burbuja y del mismo tamaño de letra; pensando = tres puntitos lavanda; abajo el campo
    'Escribile o hablale' con micrófono y las pestañas Hoy / Correo / Cómo llegar / Música / Charla / Más y Esc."""
    L = base.Layout("charla", M.PW_C, cr)
    cr = L.cr
    px, ph_b, pw_b = Si(BURBUJA_PX), Si(10), Si(15)
    turnos = turnos_de(datos)
    pensando = bool(datos.get("pensando"))
    if pensando:
        turnos = turnos + [("lexa", None)]
    maxw = L.wi * 0.82
    lh = int(px * 1.35)

    ab_h = Si(24)
    ab_w = W.medir(cr, "Apagar", Si(12), 500)[0] + 2 * Si(12)
    ab_x = L.xi + L.wi - W.medir(cr, "0:00:00", T12, 400, mono=True)[0] - Si(14) - ab_w
    ab_y = L.y - Si(2)
    L.zona("apagar_charla", "btn", (ab_x, ab_y, ab_w, ab_h), foco=False)        # apaga el modo charla (igual que F12 o "chau Lexa")

    def cab(cr, m, ui, y):
        W.texto(cr, "MODO CHARLA", L.xi, y, T12, LAV, 500, 400, True)
        seg = max(0.0, ui.get("ahora", time.time()) - float(datos["oido_desde"])) if datos.get("oido_desde") else 0.0
        W.texto_der(cr, VI.tiempo_oido(seg), L.xi + L.wi, y, T12, C.C3, 400, True)
        W.btn_chico(cr, ab_x, y - Si(2), ab_h, "Apagar", hover=ui.get("hover") == "apagar_charla", px=Si(12))
    L.bloque(Si(20), cab, Si(10))

    # medidas de cada burbuja
    cajas = []
    for quien, t in turnos:
        if t is None:
            cajas.append((quien, t, 0, int(px * 1.5)))
        elif quien == "vos":
            w, h = _medir_burbuja(cr, t, px, maxw - 2 * pw_b, lh)
            cajas.append((quien, t, min(maxw, w + 2 * pw_b), int(h + 2 * ph_b)))
        else:
            w, h = _medir_burbuja(cr, t, px, maxw, lh)
            cajas.append((quien, t, min(maxw, w + 2), int(h)))
    hc = Si(CHAT_ALTO)
    gap = Si(10)

    def chat(cr, m, ui, y):
        cr.save()
        cr.rectangle(L.xi - Si(4), y, L.wi + Si(8), hc)
        cr.clip()
        cr.push_group()
        yy = y + hc
        for quien, t, w, h in reversed(cajas):
            yy -= h
            if quien == "vos":
                x = L.xi + L.wi - w
                r, re_ = Si(BURBUJA_R), Si(BURBUJA_R_ESQ)
                cr.new_path()
                cr.arc(x + w - r, yy + r, r, -math.pi / 2, 0)
                cr.arc(x + w - re_, yy + h - re_, re_, 0, math.pi / 2)
                cr.arc(x + r, yy + h - r, r, math.pi / 2, math.pi)
                cr.arc(x + r, yy + r, r, math.pi, 1.5 * math.pi)
                cr.close_path()
                cr.set_source_rgba(*C.CAPA2)
                cr.fill_preserve()
                cr.set_source_rgba(1, 1, 1, .06)
                cr.set_line_width(1)
                cr.stroke()
                W.texto(cr, t, x + pw_b, yy + ph_b, px, TXT, 400, maxw - 2 * pw_b, False, 6, lh)
            elif t is None:
                _tres_puntos(cr, L.xi + Si(2), yy + h / 2, ui.get("t", 0.0))
            else:
                W.texto(cr, t, L.xi + Si(2), yy, px, TXT, 400, maxw, False, 6, lh)
            yy -= gap
        cr.pop_group_to_source()
        g = cairo.LinearGradient(0, y, 0, y + hc)         # los turnos viejos se desvanecen hacia arriba
        g.add_color_stop_rgba(0, 0, 0, 0, 0)
        g.add_color_stop_rgba(0.5, 0, 0, 0, 1)
        g.add_color_stop_rgba(1, 0, 0, 0, 1)
        cr.mask(g)
        cr.restore()
    L.bloque(hc, chat, Si(10))

    hf, mb = Si(46), Si(34)

    def campo(cr, m, ui, y):
        W.rect_redondo(cr, L.xi, y, L.wi, hf, hf / 2, C.con_alfa((1, 1, 1), .07))
        W.rect_redondo(cr, L.xi + 1, y + 1, L.wi - 2, hf - 2, hf / 2 - 1, C.CAPA2)
        W.texto(cr, "Escribile o hablale", L.xi + Si(16), y + (hf - W.medir(cr, "Ag", Si(16), 400)[1]) / 2, Si(16), C.C3, 400, L.wi - Si(70))
        cx_, cy_ = L.xi + L.wi - Si(6) - mb / 2, y + hf / 2
        W.circulo(cr, cx_, cy_, mb / 2, C.RELLENO)
        s_ = Si(18)
        iconos.dibujar(cr, "mic", cx_ - s_ / 2, cy_ - s_ / 2, s_, C.C2)
    yc = L.bloque(hf, campo, Si(14))
    L.zona("chat_mic", "btn", (L.xi, yc, L.wi, hf), foco=False)     # el campo entero abre el modo charla (hablás o esperás)
    _con_tira(L, datos, "charla")
    return L.fin()


def tira(datos, cr=None):
    """Modo oído: la tira fina que sale de la barra. Escuchando = ondas de tu voz y lo que decís; respondiendo = los
    subtítulos de Lexa (2 renglones que suben). Sin orbe, sin botones, sin pestañas: se guarda sola."""
    L = base.Layout("tira", Si(440), cr)
    cr = L.cr
    dijo = str(datos.get("dijo") or "").strip()
    parcial = str(datos.get("parcial") or "").strip() or str(datos.get("vos") or "").strip()
    LIN = 2
    if dijo:
        hd = LIN * _paso(cr, T16, 500)

        def fn(cr, m, ui, y):
            p_ = datos.get("palabra")
            if p_ is None and datos.get("ts"):
                p_ = max(0.0, (ui.get("ahora", time.time()) - float(datos["ts"]) - 0.3) * PALABRAS_POR_SEG)
            subtitulos(cr, L.xi, y, dijo, p_, T16, L.wi, LIN, hd / LIN, 500)
        L.bloque(hd, fn, Si(4))
    else:
        def ondas(cr, m, ui, y):
            VI._barras_voz(cr, L.xi, y, L.wi, Si(30), nivel_vivo(ui, datos, 0.0), ui.get("t", 0.0), 44)
        L.bloque(Si(30), ondas, Si(8))
        if parcial:
            vh = _alto(cr, "Vos " + parcial, T14, 400, L.wi, 1)
            vw = W.medir(cr, "Vos ", T14, 500)[0]

            def vos(cr, m, ui, y):
                W.texto(cr, "Vos", L.xi, y, T14, C.C2, 500, L.wi)
                W.texto(cr, "\u201c" + parcial + "\u201d", L.xi + vw, y, T14, C.C3, 400, L.wi - vw, False, 1)
            L.bloque(vh, vos, Si(4))
    return L.fin()


def clima(datos, cr=None):
    L = base.Layout("clima", Si(520), cr)
    cr = L.cr
    L.cabecera("Clima", str(datos.get("zona") or "") or None)
    grados = str(datos.get("grados") or "")
    d1, d2 = str(datos.get("desc") or ""), str(datos.get("detalle") or "")
    lh = int(T14 * 1.4)
    gw = W.medir(cr, grados, T28, 500)[0] + Si(16)
    hg = max(T28, 2 * lh)

    def cab(cr, m, ui, y):
        W.texto(cr, grados, L.xi, y + hg - T28 * 1.3, T28, TXT, 500, gw)
        W.texto(cr, d1, L.xi + gw, y + hg - 2 * lh, T14, C.C2, 400, L.wi - gw)
        W.texto(cr, d2, L.xi + gw, y + hg - lh, T14, C.C2, 400, L.wi - gw)
    L.bloque(hg, cab)
    horas = list(datos.get("horas") or [])[:8]
    mx = max([int(x.get("p", 0)) for x in horas] + [1])
    gap, hb = Si(4), Si(40)
    h12, h14 = int(T12 * 1.15), int(T14 * 1.15)
    hh = h12 + gap + hb + gap + h14 + gap + h12
    cw = (L.wi - gap * 7) / 8

    def cols(cr, m, ui, y):
        for i, x in enumerate(horas):
            p = int(x.get("p", 0))
            pico = p == mx
            col = LAV if pico else C.C3
            cx0 = L.xi + i * (cw + gap)
            bh = round(p / mx * hb)
            ctr = cx0 + cw / 2
            yy = y + hh - h12
            hora = str(x.get("h", ""))
            W.texto(cr, hora, ctr - W.medir(cr, hora, T12, 400, mono=True)[0] / 2, yy, T12, col, 400, cw, True)
            yy -= gap + h14
            t = "%s\u00b0" % x.get("t", "")
            W.texto(cr, t, ctr - W.medir(cr, t, T14, 500)[0] / 2, yy, T14, TXT, 500, cw)
            yy -= gap + bh
            bw = min(cw, Si(24))
            if bh > 0:
                cr.new_path()
                rr = Si(3)
                bx = ctr - bw / 2
                cr.move_to(bx, yy + bh)
                cr.line_to(bx, yy + rr)
                cr.arc(bx + rr, yy + rr, rr, math.pi, 1.5 * math.pi)
                cr.line_to(bx + bw - rr, yy)
                cr.arc(bx + bw - rr, yy + rr, rr, 1.5 * math.pi, 2 * math.pi)
                cr.line_to(bx + bw, yy + bh)
                cr.close_path()
                cr.set_source_rgba(*(LAV if pico else C.FILETE2))
                cr.fill()
            yy -= gap + h12
            pt = "%d%%" % p
            W.texto(cr, pt, ctr - W.medir(cr, pt, T12, 400, mono=True)[0] / 2, yy, T12, col, 400, cw + gap, True)
    L.bloque(hh, cols)
    cons = str(datos.get("consejo") or "")
    if cons:
        lh16 = int(T16 * 1.4)
        L.bloque(_alto(cr, cons, T16, 400, L.wi, 3, lh16), lambda cr, m, ui, y: W.texto(cr, cons, L.xi, y, T16, TXT, 400, L.wi, False, 3, lh16))
    meta = [str(x) for x in (datos.get("meta") or [])][:2]
    if meta:
        def pie(cr, m, ui, y):
            W.texto(cr, meta[0], L.xi, y, T12, C.C3, 400, L.wi, True)
            if len(meta) > 1:
                W.texto_der(cr, meta[1], L.xi + L.wi, y, T12, C.C3, 400, True)
        L.bloque(int(T12 * 1.4), pie)
    _con_tira(L, datos, "")
    return L.fin()


def recordatorios(datos, cr=None):
    L = base.Layout("recordatorios", Si(520), cr)
    n = datos.get("nuevo") or {}
    _foco(L, str(n.get("cuando") or ""), str(n.get("texto") or ""))
    _acciones(L, [("cambiar_hora", "Cambiar hora", False), ("deshacer", "Deshacer", False)], str(datos.get("origen") or "") or None)
    _filete(L)
    pend = list(datos.get("pendientes") or [])
    L.cabecera("Pendientes", str(datos.get("total", len(pend))))
    h, fn = _lista(L, [dict(e, estado=e.get("estado", "fut")) for e in pend[:6]])
    if fn:
        L.bloque(h, fn)
    _con_tira(L, datos, "")
    return L.fin()


def notas(datos, cr=None):
    L = base.Layout("notas", Si(540), cr)
    n = datos.get("nuevo") or {}
    _foco(L, str(n.get("texto") or ""), str(n.get("ruta") or ""), True)
    _acciones(L, [("olvidar", "Olvidar esto", False), ("obsidian", "Ver en Obsidian", False)])
    _filete(L)
    datos_ = list(datos.get("datos") or [])
    L.cabecera("Lo que sé de vos", str(datos.get("resumen") or "%d datos" % len(datos_)))
    h, fn = _lista(L, [dict(e, estado="fut", hora=e.get("fecha", ""), titulo=e.get("texto", ""), donde="") for e in datos_[:6]])
    if fn:
        L.bloque(h, fn)
    _con_tira(L, datos, "")
    return L.fin()


def _icono_mando(cr, nombre, cx, cy, col):
    """Íconos del v4 (viewBox 14x14) con cairo."""
    s = Si(14) / 14.0
    cr.save()
    cr.translate(cx - Si(14) / 2, cy - Si(14) / 2)
    cr.scale(s, s)
    cr.set_source_rgba(*col)
    if nombre == "ant":
        cr.rectangle(3, 2, 1.6, 10)
        cr.move_to(12, 2); cr.line_to(12, 12); cr.line_to(5.2, 7); cr.close_path()
    elif nombre == "sig":
        cr.rectangle(9.4, 2, 1.6, 10)
        cr.move_to(2, 2); cr.line_to(2, 12); cr.line_to(8.8, 7); cr.close_path()
    else:
        cr.rectangle(3.5, 2, 2.4, 10)
        cr.rectangle(8.1, 2, 2.4, 10)
    cr.fill()
    cr.restore()


def musica(datos, cr=None):
    L = base.Layout("musica", Si(520), cr)
    cr = L.cr
    tapa, gap = Si(72), Si(16)
    xt = L.xi + tapa + gap
    titulo, art = str(datos.get("titulo") or ""), str(datos.get("artista") or "")
    ht, ha = int(T16 * 1.3), _alto(cr, art, T14, 400, L.xi + L.wi - xt, 2)
    hq = max(tapa, ht + Si(4) + ha)

    def tema(cr, m, ui, y):
        if datos.get("tapa_img"):
            from . import caratula as _car
            _car.pintar(cr, L.xi, y, tapa, Si(10), datos["tapa_img"], titulo, True, 1.0)
        else:
            W.rect_redondo(cr, L.xi, y, tapa, tapa, Si(8), C.FILETE)
            W.rect_redondo(cr, L.xi + 1, y + 1, tapa - 2, tapa - 2, Si(8) - 1, C.RELLENO)
        ini = "" if datos.get("tapa_img") else str(datos.get("tapa") or "")
        W.texto(cr, ini, L.xi + (tapa - W.medir(cr, ini, T14, 400, mono=True)[0]) / 2, y + (tapa - W.medir(cr, ini, T14, 400, mono=True)[1]) / 2, T14, C.C3, 400, tapa, True)
        y0 = y + (hq - ht - Si(4) - ha) / 2
        W.texto(cr, titulo, xt, y0, T16, TXT, 600, L.xi + L.wi - xt)
        W.texto(cr, art, xt, y0 + ht + Si(4), T14, C.C2, 400, L.xi + L.wi - xt, False, 2)
        if datos.get("fuente"):
            ys = y0 + ht + Si(4) + ha + Si(6)
            W.circulo(cr, xt + 5, ys + Si(8), 5, C.SPOTIFY if datos["fuente"] == "Spotify" else C.LAV)
            W.texto(cr, datos["fuente"], xt + 16, ys, T12, C.C3, 400, L.xi + L.wi - xt - 16)
    L.bloque(hq, tema)
    pos, dur = str(datos.get("pos") or ""), str(datos.get("dur") or "")
    frac = max(0.0, min(1.0, float(datos.get("frac") or 0)))
    g3 = Si(12)

    def prog(cr, m, ui, y):
        hh = W.medir(cr, "0", T12, 400, mono=True)[1]
        W.texto(cr, pos, L.xi, y, T12, C.C3, 400, 10 ** 4, True)
        W.texto_der(cr, dur, L.xi + L.wi, y, T12, C.C3, 400, True)
        x0 = L.xi + W.medir(cr, pos, T12, 400, mono=True)[0] + g3
        x1 = L.xi + L.wi - W.medir(cr, dur, T12, 400, mono=True)[0] - g3
        yy = y + hh / 2 - Si(3) / 2
        W.rect_redondo(cr, x0, yy, x1 - x0, Si(3), Si(2), C.FILETE)
        if frac > 0:
            W.rect_redondo(cr, x0, yy, max(Si(3), (x1 - x0) * frac), Si(3), Si(2), TXT)
    L.bloque(int(T12 * 1.15), prog)
    despues = str(datos.get("despues") or "")
    mh = Si(48)

    def mandos(cr, m, ui, y):
        x = L.xi
        for id_, d, ic, prim in (("anterior", Si(40), "ant", False), ("pausar", Si(48), "pau", True), ("siguiente", Si(40), "sig", False)):
            cy = y + mh / 2
            if prim:
                W.circulo(cr, x + d / 2, cy, d / 2, TXT)
            else:
                W.circulo(cr, x + d / 2, cy, d / 2, C.FILETE2)
                W.circulo(cr, x + d / 2, cy, d / 2 - 1, C.con_alfa(C.INV[:3], .55))
            if ui.get("hover") == id_ and not prim:
                W.circulo(cr, x + d / 2, cy, d / 2, C.HOVER)
            _icono_mando(cr, ic, x + d / 2, cy, C.INV if prim else TXT)
            x += d + Si(8)
        lh = int(T12 * 1.4)
        for i, ln in enumerate(despues.split("\n")):
            W.texto_der(cr, ln, L.xi + L.wi, y + mh / 2 - lh + i * lh, T12, C.C3, 400, True)
    y = L.bloque(mh, mandos)
    x = L.xi
    for id_, d in (("anterior", Si(40)), ("pausar", Si(48)), ("siguiente", Si(40))):
        L.zona(id_, "btn", (x, y + (mh - d) / 2, d, d), foco=False)
        x += d + Si(8)
    pie = str(datos.get("ayuda") or "")
    if pie:
        L.bloque(int(T12 * 1.4), lambda cr, m, ui, y: W.texto(cr, pie, L.xi, y, T12, C.C3, 400, L.wi, True))
    _con_tira(L, datos, "musica")
    return L.fin()


def capacidades(datos, cr=None):
    L = base.Layout("capacidades", min(Si(584), M.PW), cr)  # el panel de Lexa topa en PW (560)
    cr = L.cr
    L.cabecera(str(datos.get("titulo") or "Qué puedo hacer"), str(datos.get("resumen") or "") or None)
    grupos = list(datos.get("grupos") or [])[:4]
    gx, gy = Si(24), Si(16)
    cw = (L.wi - gx) / 2
    l12, l14 = int(T12 * 1.4), int(T14 * 1.4)
    h3 = int(T12 * 1.2) + Si(4)
    hb = Si(8) * 2 + l14 + Si(2) + l12
    for i in range(0, len(grupos), 2):
        fila = grupos[i:i + 2]
        alto = h3 + max(len(g.get("items") or []) for g in fila) * hb
        y = L.y
        for c, g in enumerate(fila):
            for k, it in enumerate(g.get("items") or []):
                L.zona("ir:" + str(it.get("id")), "btn", (L.xi + c * (cw + gx), y + h3 + k * hb, cw, hb), foco=False, menu=it.get("id"))

        def fn(cr, m, ui, y, fila=fila):
            for c, g in enumerate(fila):
                x = L.xi + c * (cw + gx)
                W.texto(cr, str(g.get("nombre", "")), x, y, T12, C.C3, 500, cw)
                for k, it in enumerate(g.get("items") or []):
                    yy = y + h3 + k * hb
                    hov = ui.get("hover") == "ir:" + str(it.get("id"))
                    cr.set_source_rgba(*C.FILETE)
                    cr.rectangle(x, yy, cw, 1)
                    cr.fill()
                    W.texto(cr, str(it.get("titulo", "")), x, yy + Si(8), T14, TXT, 600, cw)
                    if hov:
                        tw = W.medir(cr, str(it.get("titulo", "")), T14, 600)[0]
                        cr.set_source_rgba(*C.FILETE2)
                        cr.rectangle(x, yy + Si(8) + l14 - 2, min(tw, cw), 1)
                        cr.fill()
                    W.texto(cr, str(it.get("ejemplo", "")), x, yy + Si(8) + l14 + Si(2), T12, C.C2, 400, cw)
        L.bloque(alto, fn, gy)
    _con_tira(L, datos, "mas")
    return L.fin()


# ------------------------------------------------------------------ tanda 10: resumen, ruta, buscar, clase, juego, correo
def _seg(L, id_pre, etiquetas, sel, ids):
    """Control .segi (pastilla con filete, activa rellena clara). Una zona '<id_pre><id>' por opción."""
    cr, h, m = L.cr, Si(32), Si(3)
    pad = Si(16)
    anchos = [W.medir(cr, e, Si(13), 500)[0] + 2 * pad for e in etiquetas]
    ow = max(anchos)
    w = ow * len(etiquetas) + 2 * m

    def fn(cr, mm, ui, y):
        hov = next((i for i, k in enumerate(ids) if ui.get("hover") == id_pre + k), None)
        W.segmentado(cr, L.xi, y, w, h, etiquetas, sel, hover=hov)
    y = L.bloque(h, fn)
    for i, k in enumerate(ids):
        L.zona(id_pre + k, "btn", (L.xi + m + i * ow, y, ow, h), foco=False)


def _meta(L, izq, der=None):
    def fn(cr, m, ui, y):
        W.texto(cr, izq, L.xi, y, T12, C.C3, 400, L.wi - (Si(120) if der else 0), True)
        if der:
            W.texto_der(cr, der, L.xi + L.wi, y, T12, C.C3, 400, True)
    L.bloque(int(T12 * 1.4), fn)


def resumen(datos, cr=None):
    L = base.Layout("resumen", min(Si(560), M.PW), cr)
    cr = L.cr
    L.cabecera("Resumen")
    modos = [("dia", "Del día"), ("pant", "De la pantalla")]
    modo = datos.get("modo") if datos.get("modo") in ("dia", "pant") else "dia"
    _seg(L, "r:", [e for _, e in modos], 0 if modo == "dia" else 1, [k for k, _ in modos])
    filas = [(str(k), str(v)) for k, v in (datos.get(modo) or [])][:6]
    cw, gx = Si(96), Si(16)
    lh = int(T14 * 1.5)
    alts = [_alto(cr, v, T14, 400, L.wi - cw - gx, 4, lh) for _, v in filas]
    g = Si(12)

    def fn(cr, m, ui, y):
        yy = y
        for (k, v), h in zip(filas, alts):
            W.texto(cr, k, L.xi, yy, T14, C.C3, 400, cw, False, 1, lh)
            W.texto(cr, v, L.xi + cw + gx, yy, T14, TXT, 400, L.wi - cw - gx, False, 4, lh)
            yy += h + g
    if filas:
        L.bloque(sum(alts) + g * (len(filas) - 1), fn)
    _con_tira(L, datos, "")
    return L.fin()


# ---- mapa de la ruta (SVG del v4 con cairo)
def _trazo(cr, d, k, ox, oy):
    """Path SVG con M H V L C Z absolutos, escalado k y desplazado (ox, oy)."""
    import re
    t = re.findall(r"[MHVLCZ]|-?\d+(?:\.\d+)?", d)
    i, cmd, x, y = 0, None, 0.0, 0.0
    P = lambda a, b: (ox + a * k, oy + b * k)
    while i < len(t):
        if t[i] in "MHVLCZ":
            cmd = t[i]
            i += 1
            if cmd == "Z":
                cr.close_path()
                continue
        if cmd == "M":
            x, y = float(t[i]), float(t[i + 1]); i += 2
            cr.move_to(*P(x, y)); cmd = "L"
        elif cmd == "L":
            x, y = float(t[i]), float(t[i + 1]); i += 2
            cr.line_to(*P(x, y))
        elif cmd == "H":
            x = float(t[i]); i += 1
            cr.line_to(*P(x, y))
        elif cmd == "V":
            y = float(t[i]); i += 1
            cr.line_to(*P(x, y))
        elif cmd == "C":
            v = [float(q) for q in t[i:i + 6]]; i += 6
            cr.curve_to(*P(v[0], v[1]), *P(v[2], v[3]), *P(v[4], v[5]))
            x, y = v[4], v[5]
        else:
            break


def _mapa(cr, x0, y0, w, r, bus):
    """Mapa 536x216 del v4 (calles, parque, agua, ruta lavanda, Casa y Biblioteca) dentro de (x0, y0, w, w*216/536)."""
    k = w / 536.0
    h = 216 * k
    cr.save()
    W.rect_redondo(cr, x0, y0, w, h, Si(12), C.FILETE)
    cr.new_path()
    cr.save()
    rr = Si(12) - 1
    cr.arc(x0 + 1 + rr, y0 + 1 + rr, rr, math.pi, 1.5 * math.pi)
    cr.arc(x0 + w - 1 - rr, y0 + 1 + rr, rr, 1.5 * math.pi, 2 * math.pi)
    cr.arc(x0 + w - 1 - rr, y0 + h - 1 - rr, rr, 0, .5 * math.pi)
    cr.arc(x0 + 1 + rr, y0 + h - 1 - rr, rr, .5 * math.pi, math.pi)
    cr.close_path()
    cr.clip()
    cr.set_source_rgba(0, 0, 0, .24)
    cr.paint()
    cr.set_source_rgba(150 / 255, 172 / 255, 205 / 255, .12)
    _trazo(cr, "M384 168C424 148 500 160 536 146V216H356C358 196 366 180 384 168Z", k, x0, y0)
    cr.fill()
    cr.set_source_rgba(120 / 255, 189 / 255, 153 / 255, .10)
    _trazo(cr, "M196 72L300 62L312 142L204 152Z", k, x0, y0)
    cr.fill()
    cr.set_line_width(max(1, k))
    cr.set_source_rgba(1, 1, 1, .06)
    for gx in (24, 120, 216, 264, 408, 480):
        _trazo(cr, "M%d 0V216" % gx, k, x0, y0)
    for gy in (96, 128, 200):
        _trazo(cr, "M0 %dH536" % gy, k, x0, y0)
    cr.stroke()
    cr.set_line_width(5 * k)
    cr.set_line_cap(1)
    cr.set_source_rgba(1, 1, 1, .15)
    for d in ("M336 0V216", "M0 176H336", "M0 40H536"):
        _trazo(cr, d, k, x0, y0)
        cr.stroke()
    cr.set_line_join(1)
    for ancho, col, pun in ((9, (205 / 255, 190 / 255, 250 / 255, .22), False), (3.5, tuple(LAV), True)):
        cr.set_line_width(ancho * k)
        cr.set_source_rgba(*col)
        _trazo(cr, r["d"], k, x0, y0)
        if pun and r.get("dash"):
            a, b = [float(q) for q in r["dash"].split()]
            cr.set_dash([a * k, b * k])
        cr.stroke()
        cr.set_dash([])
    if bus:
        for px, py in ((200, 176), (336, 60)):
            cr.arc(x0 + px * k, y0 + py * k, 4.5 * k, 0, 2 * math.pi)
            cr.set_source_rgba(*C.INV)
            cr.fill_preserve()
            cr.set_source_rgba(*LAV)
            cr.set_line_width(2 * k)
            cr.stroke()
    W.circulo(cr, x0 + 72 * k, y0 + 176 * k, 7 * k, C.con_alfa(TXT, .2))
    W.circulo(cr, x0 + 72 * k, y0 + 176 * k, 4 * k, TXT)
    W.circulo(cr, x0 + 452 * k, y0 + 40 * k, 7 * k, LAV)
    W.circulo(cr, x0 + 452 * k, y0 + 40 * k, 2.5 * k, C.INV)
    px = T12

    def et(s, x, y, col, peso=400, centro=True, mono=False):
        tw, th = W.medir(cr, s, px, peso, 10 ** 4, 1, None, mono)
        W.texto(cr, s, x0 + x * k - (tw / 2 if centro else 0), y0 + y * k - th * .8, px, col, peso, 10 ** 4, mono)
    et("Casa", 72, 200, C.con_alfa(TXT, .55))
    et("Biblioteca", 452, 24, TXT, 600)
    et("Parque", 276, 140, (160 / 255, 210 / 255, 180 / 255, .6))
    et("Av. 107", 344, 150, C.con_alfa(TXT, .4), 400, False)
    et("Calle 8", 16, 168, C.con_alfa(TXT, .4), 400, False)
    et("University", 16, 32, C.con_alfa(TXT, .4), 400, False)
    cr.set_source_rgba(*C.con_alfa(TXT, .45))
    cr.set_line_width(1.5 * k)
    cr.move_to(x0 + 496 * k, y0 + 204 * k)
    cr.line_to(x0 + 528 * k, y0 + 204 * k)
    cr.stroke()
    et("500 m", 512, 196, C.con_alfa(TXT, .45), 400, True, True)
    cr.restore()
    cr.restore()
    return h


def _hora_de(base_min, minutos):
    t = int(base_min) + int(minutos)
    return "%d:%02d" % (t // 60 % 24, t % 60)


def ruta(datos, cr=None):
    L = base.Layout("ruta", min(Si(584), M.PW), cr)
    cr = L.cr
    L.cabecera(str(datos.get("titulo") or "A la biblioteca del campus"), str(datos.get("desde") or "") or None)
    modos = datos.get("modos") or {}
    ids = [k for k in ("auto", "bici", "bus", "pie") if k in modos]
    if not ids:
        L.bloque(Si(60), lambda cr, m, ui, y: W.vacio(cr, L.w, y, "No encontré una ruta", Si(60)))
        _con_tira(L, datos, "llegar")
        return L.fin()
    modo = datos.get("modo") if datos.get("modo") in ids else ids[0]
    r = modos[modo]
    _seg(L, "modo:", ["%s %s′" % (modos[k].get("n", k), modos[k].get("min", "")) for k in ids], ids.index(modo), ids)
    hm = 216 * L.wi / 536.0
    L.bloque(int(hm), lambda cr, m, ui, y: _mapa(cr, L.xi, y, L.wi, r, modo == "bus"))
    hora = _hora_de(datos.get("base_min", 654), r.get("min", 0))
    bt = "Abrir en Google Maps"
    bw = W.medir(cr, bt, T14, 600)[0] + 2 * Si(16)
    s = "%s min · %s · %s" % (r.get("min", ""), r.get("km", ""), r.get("por", ""))
    hh = max(T28, W.BTN_H)
    hs = int(T14 * 1.4)

    def llega(cr, m, ui, y):
        tw = W.medir(cr, hora + " ", T28, 600)[0]
        W.texto(cr, hora + " ", L.xi, y + hh - T28 * 1.3, T28, TXT, 600, L.wi - bw)
        W.texto(cr, "llegás", L.xi + tw, y + hh - T28 * 1.3 + (T28 - T14) * .9, T14, C.C3, 400, L.wi - bw - tw)
        W.btn(cr, L.xi + L.wi - bw, y + hh - W.BTN_H, bw, W.BTN_H, bt, True, ui.get("hover") == "maps")
        W.texto(cr, s, L.xi, y + hh + Si(4), T14, C.C2, 400, L.wi)
    y = L.bloque(hh + Si(4) + hs, llega)
    modo_g = {"auto": "driving", "bici": "bicycling", "bus": "transit", "pie": "walking"}[modo]
    L.zona("maps", "btn", (L.xi + L.wi - bw, y + hh - W.BTN_H, bw, W.BTN_H), foco=False,
           link="https://www.google.com/maps/dir/?api=1&destination=biblioteca&travelmode=" + modo_g)
    pasos, mets = list(r.get("paso") or [])[:4], list(r.get("m") or [])
    ph_ = Si(20)

    def lista(cr, m, ui, y):
        yy = y
        for i, p in enumerate(pasos):
            cr.set_source_rgba(*C.FILETE)
            cr.rectangle(L.xi, yy, L.wi, 1)
            cr.fill()
            ty = yy + Si(10)
            W.texto(cr, str(i + 1), L.xi, ty + (ph_ - W.medir(cr, "0", T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, Si(24), True)
            mt = str(mets[i]) if i < len(mets) else ""
            mw = W.medir(cr, mt, T12, 400, mono=True)[0] if mt else 0
            W.texto(cr, p, L.xi + Si(24) + Si(12), ty + (ph_ - W.medir(cr, "Ag", T14, 400)[1]) / 2, T14, TXT, 400, L.wi - Si(36) - mw - Si(12))
            if mt:
                W.texto_der(cr, mt, L.xi + L.wi, ty + (ph_ - W.medir(cr, mt, T12, 400, mono=True)[1]) / 2, T12, C.C2, 400, True)
            yy += ph_ + 2 * Si(10)
    if pasos:
        L.bloque((ph_ + 2 * Si(10)) * len(pasos), lista)
    _con_tira(L, datos, "llegar")
    return L.fin()


def _selector_juegos(L, actual):
    """Fila de píldoras para elegir el juego (zonas g:<modo>)."""
    cr = L.cr
    h, gap, pad = Si(30), Si(6), Si(14)
    xs, x = [], L.xi
    for id_, nombre in JG.MODOS:
        w = W.medir(cr, nombre, T14, 500)[0] + 2 * pad
        xs.append((id_, nombre, x, w))
        x += w + gap
    y0 = L.y
    for id_, nombre, x, w in xs:
        L.zona("g:" + id_, "btn", (x, y0, w, h), foco=False)

    def fn(cr, m, ui, y):
        for id_, nombre, x, w in xs:
            act = id_ == actual
            if act:
                W.claro(cr, x, y, w, h, W.R_SEL)
            elif ui.get("hover") == "g:" + id_:
                W.rect_redondo(cr, x, y, w, h, W.R_SEL, C.HOVER)
            tw, th = W.medir(cr, nombre, T14, 500)
            W.texto(cr, nombre, x + pad, y + (h - th) / 2, T14, C.SOBRE_CLARO if act else C.C2, 500, w - pad)
    L.bloque(h, fn, Si(12))


def juego(datos, cr=None):
    modo = str(datos.get("modo_juego") or "tres")
    if modo in ("memoria", "trivia", "calculo"):
        return _juego_otro(modo, datos, cr)
    L = base.Layout("juego", Si(520), cr)
    cr = L.cr
    L.cabecera("Tres en raya", str(datos.get("dato") or "Vos sos X, ella O"))
    _selector_juegos(L, "tres")
    cel = Si(56)
    tab = [str(c) for c in (datos.get("tablero") or [])][:9]
    tab += [""] * (9 - len(tab))
    gana = list(datos.get("gana") or [])
    fin = bool(gana) or all(tab)
    gap = Si(24)
    xr = L.xi + 3 * cel + gap
    wr = L.xi + L.wi - xr
    dice = str(datos.get("dice") or "")
    mar = datos.get("marcador") or {}
    meta = "Vos %d · Lexa %d · empates %d" % (mar.get("v", 0), mar.get("l", 0), mar.get("e", 0))
    bt = "Otra partida"
    bw = W.medir(cr, bt, T14, 600)[0] + 2 * Si(16)
    lh = int(T16 * 1.4)
    hd = max(Si(44), _alto(cr, dice, T16, 400, wr, 3, lh))
    hm = int(T12 * 1.4)
    hr = hd + Si(16) + hm + Si(16) + W.BTN_H
    H = max(3 * cel, hr)

    def fn(cr, m, ui, y):
        for i in range(9):
            cx0, cy0 = L.xi + (i % 3) * cel, y + (H - 3 * cel) / 2 + (i // 3) * cel
            if i in gana:
                cr.set_source_rgba(*C.RELLENO)
                cr.rectangle(cx0, cy0, cel, cel)
                cr.fill()
            elif not tab[i] and not fin and ui.get("hover") == "c:%d" % i:
                cr.set_source_rgba(*C.HOVER)
                cr.rectangle(cx0, cy0, cel, cel)
                cr.fill()
            cr.set_source_rgba(*C.FILETE2)
            if i % 3 != 2:
                cr.rectangle(cx0 + cel - 1, cy0, 1, cel)
            if i < 6:
                cr.rectangle(cx0, cy0 + cel - 1, cel, 1)
            cr.fill()
            if tab[i]:
                s = tab[i].upper()
                tw, th = W.medir(cr, s, Si(24), 500)
                W.texto(cr, s, cx0 + (cel - tw) / 2, cy0 + (cel - th) / 2, Si(24), LAV if s == "O" else TXT, 500, cel)
        yy = y + (H - hr) / 2
        W.texto(cr, dice, xr, yy, T16, TXT, 400, wr, False, 3, lh)
        W.texto(cr, meta, xr, yy + hd + Si(16), T12, C.C3, 400, wr, True)
        W.btn(cr, xr, yy + hd + Si(16) + hm + Si(16), bw, W.BTN_H, bt, False, ui.get("hover") == "otra")
    y = L.bloque(H, fn)
    if not fin:
        for i in range(9):
            if not tab[i]:
                L.zona("c:%d" % i, "btn", (L.xi + (i % 3) * cel, y + (H - 3 * cel) / 2 + (i // 3) * cel, cel, cel), foco=False)
    L.zona("otra", "btn", (xr, y + (H - hr) / 2 + hd + Si(16) + hm + Si(16), bw, W.BTN_H), foco=False)
    _con_tira(L, datos, "")
    return L.fin()


def _juego_otro(modo, datos, cr=None):
    """Memoria, Trivia y Cálculo relámpago (lógica en juegos.py)."""
    L = base.Layout("juego", Si(520), cr)
    cr = L.cr
    nombre = dict(JG.MODOS)[modo]
    meta = ""
    if modo == "memoria":
        meta = "Jugadas %d · Pares %d de %d" % (datos.get("jugadas", 0), len(datos.get("hechas") or []) // 2, len(datos.get("cartas") or []) // 2)
    elif modo == "trivia":
        meta = "Pregunta %d de %d · %d punto%s" % (min(datos.get("pos", 0) + 1, len(datos.get("ids") or [1])), len(datos.get("ids") or []), datos.get("puntos", 0), "" if datos.get("puntos", 0) == 1 else "s")
    else:
        meta = "Aciertos %d de %d · Racha %d" % (datos.get("puntos", 0), datos.get("total", 0), datos.get("racha", 0))
    L.cabecera(nombre, meta)
    _selector_juegos(L, modo)
    dice = str(datos.get("dice") or "")
    lh = int(T16 * 1.4)
    fill = C.RELLENO
    if modo == "memoria":
        cartas, vistas, hechas = list(datos.get("cartas") or []), list(datos.get("vistas") or []), list(datos.get("hechas") or [])
        cel, gap = Si(48), Si(8)
        xr = L.xi + 4 * cel + 3 * gap + Si(24)
        wr = L.xi + L.wi - xr
        H = 4 * cel + 3 * gap
        bt = "Otra partida"
        bw = W.medir(cr, bt, T14, 600)[0] + 2 * Si(16)
        y = L.y
        for i in range(len(cartas)):
            if i not in hechas and i not in vistas:
                L.zona("m:%d" % i, "btn", (L.xi + (i % 4) * (cel + gap), y + (i // 4) * (cel + gap), cel, cel), foco=False)
        L.zona("otra", "btn", (xr, y + H - W.BTN_H, bw, W.BTN_H), foco=False)

        def fn(cr, m, ui, y):
            for i, c in enumerate(cartas):
                cx0, cy0 = L.xi + (i % 4) * (cel + gap), y + (i // 4) * (cel + gap)
                vis, hec = i in vistas, i in hechas
                col = C.con_alfa(LAV[:3], .16) if hec else (C.HOVER if ui.get("hover") == "m:%d" % i else fill)
                W.rect_redondo(cr, cx0, cy0, cel, cel, Si(10), col)
                if vis or hec:
                    tw, th = W.medir(cr, c, Si(22), 500)
                    W.texto(cr, c, cx0 + (cel - tw) / 2, cy0 + (cel - th) / 2, Si(22), LAV if hec else TXT, 500, cel)
            W.texto(cr, dice, xr, y, T16, TXT, 400, wr, False, 3, lh)
            W.btn(cr, xr, y + H - W.BTN_H, bw, W.BTN_H, bt, False, ui.get("hover") == "otra")
        L.bloque(H, fn)
    elif modo == "trivia":
        fin = bool(datos.get("fin"))
        resp = datos.get("resp")
        if fin:
            q, ops, ok = "", [], -1
        else:
            q, ops, ok = JG.trivia_vista(datos)
        hq = _alto(cr, q, T16, 500, L.wi, 3, lh) if q else int(T20 * 1.4)
        oh, ogap = Si(36), Si(8)
        bt = "Otra ronda" if fin else "Siguiente"
        bw = W.medir(cr, bt, T14, 600)[0] + 2 * Si(16)
        H = hq + Si(12) + (0 if fin else 4 * oh + 3 * ogap + Si(12)) + W.BTN_H
        y = L.y
        yo = y + hq + Si(12)
        if not fin and resp is None:
            for i in range(4):
                L.zona("t:%d" % i, "btn", (L.xi, yo + i * (oh + ogap), L.wi, oh), foco=False)
        yb = y + H - W.BTN_H
        if fin or resp is not None:
            L.zona("sig", "btn", (L.xi + L.wi - bw, yb, bw, W.BTN_H), foco=False)

        def fn(cr, m, ui, y):
            if fin:
                W.texto(cr, dice, L.xi, y, T20, TXT, 500, L.wi)
            else:
                W.texto(cr, q, L.xi, y, T16, TXT, 500, L.wi, False, 3, lh)
                for i, o in enumerate(ops):
                    oy = y + hq + Si(12) + i * (oh + ogap)
                    col = C.HOVER if (resp is None and ui.get("hover") == "t:%d" % i) else fill
                    if resp is not None and i == ok:
                        col = C.con_alfa(LAV[:3], .28)
                    elif resp is not None and i == resp:
                        col = C.con_alfa(C.PELIGRO[:3], .22)
                    W.rect_redondo(cr, L.xi, oy, L.wi, oh, Si(10), col)
                    th = W.medir(cr, o, T14, 400)[1]
                    W.texto(cr, o, L.xi + Si(14), oy + (oh - th) / 2, T14, TXT, 400, L.wi - Si(28))
            if fin or resp is not None:
                if not fin:
                    W.texto(cr, dice, L.xi, y + H - W.BTN_H + (W.BTN_H - W.medir(cr, dice, T14, 400)[1]) / 2, T14, C.C2, 400, L.wi - bw - Si(12))
                W.btn(cr, L.xi + L.wi - bw, y + H - W.BTN_H, bw, W.BTN_H, bt, True, ui.get("hover") == "sig")
        L.bloque(H, fn)
    else:
        a, b, op = datos.get("a", 0), datos.get("b", 0), datos.get("op", "+")
        expr = "%s %s %s" % (a, op, b)
        ops = list(datos.get("opciones") or [])
        bh, gap = Si(52), Si(8)
        he = Si(56)
        H = he + Si(16) + bh + Si(12) + int(T16 * 1.4)
        y = L.y
        cw = (L.wi - 3 * gap) / 4
        for i in range(len(ops)):
            L.zona("k:%d" % i, "btn", (L.xi + i * (cw + gap), y + he + Si(16), cw, bh), foco=False)

        def fn(cr, m, ui, y):
            tw, th = W.medir(cr, expr, Si(40), 500)
            W.texto(cr, expr, L.xi + (L.wi - tw) / 2, y + (he - th) / 2, Si(40), TXT, 500, L.wi)
            for i, o in enumerate(ops):
                bx = L.xi + i * (cw + gap)
                W.rect_redondo(cr, bx, y + he + Si(16), cw, bh, Si(12), C.HOVER if ui.get("hover") == "k:%d" % i else fill)
                s_ = str(o)
                tw, th = W.medir(cr, s_, Si(22), 500, True)
                W.texto(cr, s_, bx + (cw - tw) / 2, y + he + Si(16) + (bh - th) / 2, Si(22), TXT, 500, cw, True)
            W.texto(cr, dice, L.xi, y + he + Si(16) + bh + Si(12), T16, C.C2, 400, L.wi)
        L.bloque(H, fn)
    _con_tira(L, datos, "")
    return L.fin()


LINEAS_JUEGO = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))


def juego_ganador(tab):
    """Casillas de la línea ganadora ([] si no hay)."""
    for a, b, c in LINEAS_JUEGO:
        if tab[a] and tab[a] == tab[b] == tab[c]:
            return [a, b, c]
    return []


def juego_lexa(tab):
    """Jugada de Lexa (O): gana si puede, bloquea, centro, esquina, lado. None si no hay lugar."""
    libres = [i for i in range(9) if not tab[i]]
    for quien in ("O", "X"):
        for i in libres:
            t = list(tab)
            t[i] = quien
            if juego_ganador(t):
                return i
    for i in (4, 0, 2, 6, 8, 1, 3, 5, 7):
        if i in libres:
            return i
    return None


def juego_jugar(datos, i):
    """Datos nuevos tras tocar la casilla i (X) y contestar Lexa (O). Sin cambios si la casilla está ocupada o terminó."""
    d = copy_datos(datos)
    tab = list(d.get("tablero") or [""] * 9)
    tab += [""] * (9 - len(tab))
    mar = dict(d.get("marcador") or {"v": 0, "l": 0, "e": 0})
    if not (0 <= i < 9) or tab[i] or juego_ganador(tab) or all(tab):
        return d
    tab[i] = "X"
    g = juego_ganador(tab)
    if g:
        mar["v"] = mar.get("v", 0) + 1
        dice = "Ganaste. Revancha cuando quieras."
    elif all(tab):
        mar["e"] = mar.get("e", 0) + 1
        dice = "Empate. ¿Otra?"
    else:
        j = juego_lexa(tab)
        tab[j] = "O"
        g = juego_ganador(tab)
        if g:
            mar["l"] = mar.get("l", 0) + 1
            dice = "Gané yo. ¿Otra partida?"
        elif all(tab):
            mar["e"] = mar.get("e", 0) + 1
            dice = "Empate. ¿Otra?"
        else:
            dice = "Tu turno."
    return dict(d, tablero=tab, gana=g, dice=dice, marcador=mar)


def juego_otra(datos):
    d = copy_datos(datos)
    return dict(d, tablero=[""] * 9, gana=[], dice="Empezá vos. Prometo no ser muy buena.")


def juego_reiniciar(datos, rng=None):
    """Botón 'Otra partida / Otra ronda' de cada juego."""
    modo = str((datos or {}).get("modo_juego") or "tres")
    if modo == "tres":
        return dict(juego_otra(datos), modo_juego="tres")
    return JG.nuevo(modo, rng)


def juego_modo(modo, datos=None, rng=None):
    """Datos al elegir un juego en el selector."""
    if modo == "tres":
        return dict(juego_otra(datos or {}), modo_juego="tres")
    return JG.nuevo(modo, rng)


def copy_datos(d):
    import copy
    return copy.deepcopy(d or {})


def correo(datos, cr=None):
    L = base.Layout("correo", min(Si(584), M.PW), cr)
    cr = L.cr
    L.cabecera("Correo de hoy", str(datos.get("resumen") or "") or None)
    f = datos.get("foco") or {}
    pad, r = Si(16), Si(12)
    lh = int(T14 * 1.4)
    if f:
        de, hr, tx = str(f.get("de", "")), str(f.get("hora", "")), str(f.get("texto", ""))
        b1, b2 = "Responder por voz", "Ver los importantes"
        w1, w2 = (W.medir(cr, b, T14, 600)[0] + 2 * Si(16) for b in (b1, b2))
        iw = L.wi - 2 * pad
        ht = _alto(cr, tx, T14, 400, iw, 4, lh)
        hf = pad + lh + Si(4) + ht + Si(8) + W.BTN_H + pad

        def foco(cr, m, ui, y):
            W.rect_redondo(cr, L.xi, y, L.wi, hf, r, C.RELLENO)
            W.texto(cr, de, L.xi + pad, y + pad, T14, TXT, 600, iw - Si(60))
            W.texto_der(cr, hr, L.xi + L.wi - pad, y + pad + (lh - W.medir(cr, hr, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
            W.texto(cr, tx, L.xi + pad, y + pad + lh + Si(4), T14, TXT, 400, iw, False, 4, lh)
            yb = y + hf - pad - W.BTN_H
            W.btn(cr, L.xi + pad, yb, w1, W.BTN_H, b1, True, ui.get("hover") == "responder")
            W.btn(cr, L.xi + pad + w1 + Si(8), yb, w2, W.BTN_H, b2, False, ui.get("hover") == "importantes")
        y = L.bloque(hf, foco)
        yb = y + hf - pad - W.BTN_H
        L.zona("responder", "btn", (L.xi + pad, yb, w1, W.BTN_H), foco=False)
        L.zona("importantes", "btn", (L.xi + pad + w1 + Si(8), yb, w2, W.BTN_H), foco=False, menu="correo")
    otros = [x for x in (datos.get("otros") or []) if isinstance(x, dict)][:4]
    if otros:
        g = Si(12)
        hm = g + lh + Si(4) + lh + g

        def fn(cr, m, ui, y):
            for i, x in enumerate(otros):
                yy = y + i * hm
                cr.set_source_rgba(*C.FILETE)
                cr.rectangle(L.xi, yy, L.wi, 1)
                cr.fill()
                hr = str(x.get("hora", ""))
                W.texto(cr, str(x.get("de", "")), L.xi, yy + g, T14, TXT, 600, L.wi - Si(60))
                W.texto_der(cr, hr, L.xi + L.wi, yy + g + (lh - W.medir(cr, hr, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
                W.texto(cr, str(x.get("texto", "")), L.xi, yy + g + lh + Si(4), T14, C.C2, 400, L.wi)
        L.bloque(hm * len(otros) - (0), fn)
    _meta(L, str(datos.get("resto") or ""), str(datos.get("nota") or "solo lectura"))
    _con_tira(L, datos, "correo")
    return L.fin()


def buscar(datos, cr=None):
    L = base.Layout("buscar", min(Si(584), M.PW), cr)
    cr = L.cr
    preg = str(datos.get("pregunta") or "").strip()
    if preg:
        L.bloque(_alto(cr, preg, T14, 400, L.wi, 2), lambda cr, m, ui, y: W.texto(cr, preg, L.xi, y, T14, C.C3, 400, L.wi, False, 2))
    resp = str(datos.get("respuesta") or datos.get("texto") or "").strip()
    lh = int(T16 * 1.5)
    if resp:
        L.bloque(_alto(cr, resp, T16, 400, L.wi, 6, lh), lambda cr, m, ui, y: texto_citas(cr, L.xi, y, resp, T16, L.wi, 6, lh))
    fuentes = [x for x in (datos.get("fuentes") or []) if isinstance(x, dict)][:5]
    if fuentes:
        hf = Si(20) + 2 * Si(10)

        def fn(cr, m, ui, y):
            for i, x in enumerate(fuentes):
                yy = y + i * hf
                cr.set_source_rgba(*C.FILETE)
                cr.rectangle(L.xi, yy, L.wi, 1)
                cr.fill()
                ty = yy + Si(10)
                dom = str(x.get("dominio", ""))
                dw = W.medir(cr, dom, T12, 400, mono=True)[0]
                W.texto(cr, str(i + 1), L.xi, ty + (Si(20) - W.medir(cr, "0", T12, 400, mono=True)[1]) / 2, T12, LAV, 400, Si(24), True)
                W.texto(cr, str(x.get("titulo", "")), L.xi + Si(36), ty + (Si(20) - W.medir(cr, "Ag", T14, 400)[1]) / 2, T14, TXT, 400, L.wi - Si(36) - dw - Si(12))
                W.texto_der(cr, dom, L.xi + L.wi, ty + (Si(20) - W.medir(cr, dom, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
        L.bloque(hf * len(fuentes), fn)
    _acciones(L, [("fuentes", "Abrir las fuentes", True), ("guardar", "Guardar en Notas", False)])
    for z in L.zonas:
        if z["id"] == "fuentes":
            z["link"] = next((str(x.get("url")) for x in fuentes if str(x.get("url") or "").startswith("https://")), None)
    _con_tira(L, datos, "")
    return L.fin()


def clase(datos, cr=None):
    L = base.Layout("clase", min(Si(584), M.PW), cr)
    cr = L.cr
    titulo, reloj = str(datos.get("titulo") or "Modo clase"), str(datos.get("reloj") or "")
    th = W.medir(cr, titulo, W.T_HDR, 600)[1]
    h = max(th, W.BTN_CHICO)

    def cab(cr, m, ui, y):
        W.texto(cr, titulo, L.xi + Si(4), y + (h - th) / 2, W.T_HDR, TXT, 600, L.wi - Si(100))
        rw = W.medir(cr, reloj, T12, 500, mono=True)[0]
        xr = L.xi + L.wi - Si(4)
        W.texto_der(cr, reloj, xr, y + (h - W.medir(cr, reloj, T12, 500, mono=True)[1]) / 2, T12, C.C2, 500, True)
        pulso = .65 + .35 * math.cos(ui.get("t", 0.0) * 2 * math.pi / 1.6)
        W.circulo(cr, xr - rw - Si(8) - Si(4), y + h / 2, Si(4), C.con_alfa(LAV, pulso))
    L.bloque(h, cab)
    vivo = str(datos.get("vivo") or "").split()
    lh28 = Si(28)
    while len(vivo) > 1 and V._medir_t(cr, " ".join(vivo), T20, 500, L.wi, 4, lh28)[1] > 3 * lh28:
        vivo = vivo[1:]
    txt = " ".join(vivo)
    hd = Si(84)

    def dic(cr, m, ui, y):
        if not txt:
            return
        hh = V._medir_t(cr, txt, T20, 500, L.wi, 3, lh28)[1]
        cr.save()
        cr.rectangle(L.xi, y, L.wi, hd)
        cr.clip()
        W.texto(cr, txt, L.xi, y + hd - hh, T20, TXT, 500, L.wi, False, 3, lh28)
        cr.restore()
    L.bloque(hd, dic)
    L.bloque(int(T12 * 1.4), lambda cr, m, ui, y: W.texto(cr, "Resumen en vivo", L.xi, y, T12, C.C3, 400, L.wi))
    puntos = [x for x in (datos.get("puntos") or []) if isinstance(x, dict)][-4:]
    lh14 = int(T14 * 1.4)
    wt = L.wi - Si(48) - Si(12)
    alts = [_alto(cr, str(p.get("texto", "")), T14, 400, wt, 3, lh14) for p in puntos]
    g = Si(8)

    def pts(cr, m, ui, y):
        yy = y
        for p, ah in zip(puntos, alts):
            W.texto(cr, str(p.get("hora", "")), L.xi, yy + (Si(20) - W.medir(cr, "0", T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, Si(48), True)
            W.texto(cr, str(p.get("texto", "")), L.xi + Si(48) + Si(12), yy, T14, TXT, 400, wt, False, 3, lh14)
            yy += ah + g
    if puntos:
        L.bloque(sum(alts) + g * (len(puntos) - 1), pts)
    _acciones(L, [("marcar", "Marcar este momento", False), ("terminar", "Terminar y guardar", True)], "no habla en clase")
    _con_tira(L, datos, "")
    return L.fin()


# ------------------------------------------------------------------ mirar (voz-ojos): pregunta, miniatura, texto que llega de a poco, compras
MINI_LADO, MINI_R = Si(36), Si(8)          # miniatura chica con esquinas redondeadas
LINEAS_MIRAR, LINEAS_MIRAR_COMPRA = 12, 3


def _barrido(cr, L, y, ui):
    """La barrita fina que corre de 'Pensando' (mismo dibujo que la escena pensando)."""
    hb = max(2, Si(2))
    cr.set_source_rgba(*C.FILETE)
    cr.rectangle(L.xi, y, L.wi, hb)
    cr.fill()
    t = ui.get("t", 0.0)
    ancho = L.wi * 0.28
    x0 = L.xi - ancho + (L.wi + ancho) * ((t % 1.4) / 1.4)
    a, b = max(x0, L.xi), min(x0 + ancho, L.xi + L.wi)
    if b > a:
        cr.save()
        cr.rectangle(a, y, b - a, hb)
        cr.clip()
        g = cairo.LinearGradient(x0, 0, x0 + ancho, 0)
        g.add_color_stop_rgba(0, LAV[0], LAV[1], LAV[2], 0)
        g.add_color_stop_rgba(0.4, LAV[0], LAV[1], LAV[2], 1)
        g.add_color_stop_rgba(1, LAV[0], LAV[1], LAV[2], 1)
        cr.set_source(g)
        cr.rectangle(x0, y, ancho, hb)
        cr.fill()
        cr.restore()


def _fila_opcion(L, cr, o, i, ancho_col):
    """Una opción de compra: (alto, dibujo, ancho del botón Buscar). Etiqueta CHICA (ajustada al texto) solo en la recomendada;
    nombre y precio comparten línea con el nombre acortado (elipsis) para que nunca se encimen; el motivo va debajo."""
    pad = Si(10)
    hb = Si(28)
    bw = W.ancho_btn_chico(cr, "Buscar")
    colw = ancho_col - bw - 3 * pad
    pw_ = W.medir(cr, o["precio"], Si(13), 500, mono=True)[0] if o["precio"] else 0
    nw = colw - (pw_ + Si(10) if pw_ else 0)
    hn = W.medir(cr, "Ag", T14, 600)[1]
    lh = int(Si(12) * 1.6)
    hm = _alto(cr, o["motivo"], Si(12), 400, colw, 2, lh) if o["motivo"] else 0
    ph_ = Si(16)                                   # alto de la etiqueta
    chip = ("Recomendada", W.medir(cr, "Recomendada", Si(10), 600)[0] + 2 * Si(8)) if o["recomendada"] else None
    h = pad + (ph_ + Si(4) if chip else 0) + hn + (Si(3) + hm if hm else 0) + pad
    h = max(h, hb + 2 * pad)

    def fn(cr, m, ui, y, x=None):
        x = L.xi if x is None else x
        if o["recomendada"]:
            W.rect_redondo(cr, x, y, ancho_col, h, Si(12), C.con_alfa(LAV[:3], .55))
            W.rect_redondo(cr, x + 1, y + 1, ancho_col - 2, h - 2, Si(12) - 1, C.INV)
            W.rect_redondo(cr, x + 1, y + 1, ancho_col - 2, h - 2, Si(12) - 1, C.LAV_SUAVE)
        else:
            W.rect_redondo(cr, x, y, ancho_col, h, Si(12), C.FILETE)
            W.rect_redondo(cr, x + 1, y + 1, ancho_col - 2, h - 2, Si(12) - 1, C.INV)
        yy = y + pad
        xt = x + pad
        if chip:
            W.rect_redondo(cr, xt, yy, chip[1], ph_, ph_ / 2, C.LAV)
            W.texto(cr, chip[0], xt + Si(8), yy + (ph_ - W.medir(cr, chip[0], Si(10), 600)[1]) / 2, Si(10), C.INV, 600, chip[1])
            yy += ph_ + Si(4)
        W.texto(cr, o["nombre"], xt, yy, T14, TXT, 600, nw)
        if pw_:
            W.texto_der(cr, o["precio"], xt + colw, yy + (hn - W.medir(cr, o["precio"], Si(13), 500, mono=True)[1]) / 2, Si(13), C.C2, 500, True)
        if hm:
            W.texto(cr, o["motivo"], xt, yy + hn + Si(3), Si(12), C.C2, 400, colw, False, 2, lh)
        W.btn_chico(cr, x + ancho_col - pad - bw, y + (h - hb) / 2, hb, "Buscar", None, bool(o["recomendada"]), ui.get("hover") == f"ojos_buscar:{i}")
    return h, fn, bw, hb


def mirar(datos, cr=None):
    """Panel de voz-ojos mirar, en la barra: pregunta + miniatura, 'Pensando' o el texto que va llegando, hasta 3 opciones
    de compra (recomendada destacada, Buscar en Google por nombre), Copiar y cerrar (Esc / ×). Todo el texto es dato."""
    from . import caratula as _car, ojos as OJ
    L = base.Layout("mirar", M.PW_C, cr)
    cr = L.cr
    fase = datos.get("fase") or "pensando"
    preg = str(datos.get("pregunta") or "").strip() or "¿Qué hay en la pantalla?"
    txt = str(datos.get("texto") or "").strip()
    err = str(datos.get("error") or "").strip()
    ops = [o for o in (datos.get("opciones") or []) if isinstance(o, dict)][:3] if fase == "fin" else []
    hx = Si(22)                                         # lado de la × de cerrar
    hh = max(hx, VI.CINTA_NUDO + 10)                    # alto: entra el Nudo con su aro

    def cab(cr, m, ui, y):
        titulo = "MIRANDO LA PANTALLA" if fase in ("pensando", "texto") else ("NO PUDE MIRAR" if fase == "error" else "LO QUE VEO")
        nx, ny, t = L.xi + VI.CINTA_NUDO / 2 + 4, y + hh / 2, ui.get("t", 0.0)
        VI.dibujar_nudo(cr, nx, ny, t, estado="oido", tam=VI.CINTA_NUDO)   # el logo de Lexa, con su aro violeta
        if fase in ("pensando", "texto"):
            VI._aro_carga(cr, nx, ny, t)
        W.texto(cr, titulo, L.xi + VI.CINTA_NUDO + Si(14), y + (hh - W.medir(cr, titulo, T12, 500, mono=True)[1]) / 2, T12, LAV, 500, L.wi - hx - Si(60) - VI.CINTA_NUDO - Si(14), True)
        xc = L.xi + L.wi - hx
        if ui.get("hover") == "ojos_cerrar":
            W.circulo(cr, xc + hx / 2, y + hh / 2, hx / 2, C.HOVER)
        d = hx * .22
        cr.set_source_rgba(*C.C2)
        cr.set_line_width(max(1.5, Si(1.2)))
        cx_, cy_ = xc + hx / 2, y + hh / 2
        for a, b in ((-1, -1), (-1, 1)):
            cr.move_to(cx_ + a * d, cy_ + b * d)
            cr.line_to(cx_ - a * d, cy_ - b * d)
        cr.stroke()
        W.texto_der(cr, "Esc", xc - Si(6), y + (hh - W.medir(cr, "Esc", T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
    y0 = L.bloque(hh, cab, Si(10))
    L.zona("ojos_cerrar", "btn", (L.xi + L.wi - hx, y0, hx, hx), foco=False)
    # pregunta + miniatura
    wq = L.wi - MINI_LADO - Si(10)
    hq = _alto(cr, preg, T14, 400, wq, 2)
    hf = max(MINI_LADO, hq)
    mini = datos.get("mini") or ""

    def fila_preg(cr, m, ui, y):
        _car.pintar(cr, L.xi, y + (hf - MINI_LADO) / 2, MINI_LADO, MINI_R, mini, preg, False, 1.0)
        W.texto(cr, preg, L.xi + MINI_LADO + Si(10), y + (hf - hq) / 2, T14, C.C2, 400, wq, False, 2)
    L.bloque(hf, fila_preg, Si(10))
    L.bloque(1, lambda cr, m, ui, y: (cr.set_source_rgba(*C.FILETE), cr.rectangle(L.xi, y, L.wi, 1), cr.fill()), Si(10))
    lh = int(T16 * 1.5)
    if err:
        L.bloque(_alto(cr, err, T16, 400, L.wi, 4, lh), lambda cr, m, ui, y: W.texto(cr, err, L.xi, y, T16, C.PELIGRO, 400, L.wi, False, 4, lh), Si(8))
    elif not txt:
        hp = Si(24)
        L.bloque(hp, lambda cr, m, ui, y: W.texto(cr, "Pensando", L.xi, y + (hp - W.medir(cr, "Ag", T16, 500)[1]) / 2, T16, TXT, 500, L.wi), Si(8))
    else:
        n = LINEAS_MIRAR_COMPRA if ops else LINEAS_MIRAR
        L.bloque(_alto(cr, txt, T16, 400, L.wi, n, lh), lambda cr, m, ui, y: W.texto(cr, txt, L.xi, y, T16, TXT, 400, L.wi, False, n, lh), Si(10))
    if fase in ("pensando", "texto"):
        hb = max(2, Si(2))
        L.bloque(hb, lambda cr, m, ui, y: _barrido(cr, L, y, ui), Si(6))
    for i, o in enumerate(ops):
        h, fn, bw, hb = _fila_opcion(L, cr, o, i, L.wi)
        y = L.bloque(h, lambda cr, m, ui, y, fn=fn: fn(cr, m, ui, y), Si(8))
        L.zona(f"ojos_buscar:{i}", "btn", (L.xi + L.wi - Si(10) - bw, y + (h - hb) / 2, bw, hb), foco=False, nombre=o["nombre"])
    if fase in ("fin", "error") and (txt or err):
        h = W.BTN_H
        bw = W.medir(cr, "Copiar", T14, 600)[0] + 2 * Si(16)

        def pie(cr, m, ui, y):
            W.btn(cr, L.xi, y, bw, h, "Copiar", False, ui.get("hover") == "copiar")
            nota = "Buscar solo busca el nombre en Google" if ops else "La voz dice un resumen"
            W.texto_der(cr, nota, L.xi + L.wi, y + (h - W.medir(cr, nota, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
        y = L.bloque(h, pie)
        L.zona("copiar", "btn", (L.xi, y, bw, h), foco=False, texto=OJ.texto_copia(datos))
    return L.fin()


class EscenaMirar:
    """Envuelve la escena 'mirar' en Escala (F_CONV) y pinta antes el fondo del panel casi OPACO, para que el texto de las
    ventanas de atrás no se transparente. Mismas zonas, pw y ph que Escala."""
    FONDO = (0.043, 0.043, 0.051, 0.985)

    def __init__(self, esc):
        self.e = Escala(esc, M.F_CONV)
        self.pw, self.ph = self.e.pw, self.e.ph

    def __getattr__(self, k):
        return getattr(self.__dict__["e"], k)

    def zonas(self, cx=M.CX, scroll=0):
        return self.e.zonas(cx, scroll)

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        from . import forma
        pw_, ph_ = (self.pw if pw is None else pw), (self.ph if ph is None else ph)
        if ph_ >= 1:
            cr.save()
            forma.camino(cr, pw_, ph_, cx)
            cr.clip()
            cr.rectangle(0, M.YB, M.SUPERFICIE_W, M.SUPERFICIE_H)
            cr.set_source_rgba(*self.FONDO)
            cr.fill()
            cr.restore()
        self.e.dibujar(cr, cx, pw, ph, prog, ui)


# ------------------------------------------------------------------ registro
CONSTRUCTORES = {"escuchando": escuchando, "pensando": pensando, "hablando": hablando, "respuesta": respuesta,
                 "orden": orden, "agenda": agenda, "reuniones": reuniones, "aviso": aviso,
                 "charla": charla, "clima": clima, "recordatorios": recordatorios, "notas": notas, "musica": musica,
                 "capacidades": capacidades, "resumen": resumen, "ruta": ruta, "buscar": buscar, "clase": clase,
                 "juego": juego, "correo": correo, "tira": tira, "cinta": cinta, "mirar": mirar}


class Escala:
    """Escena de voz dibujada a M.F_VOZ del tamaño original, centrada en cx (centro de pantalla) y pegada a la barra (YB).
    Un solo factor para ancho, alto, tipografías y paddings: la escena se arma y se dibuja en sus medidas de siempre y
    Cairo la achica (vectorial, sin repintar de más). Las zonas de clic se llevan al mismo sistema."""

    def __init__(self, esc, f=None):
        self.esc, self.f = esc, (M.F_VOZ if f is None else f)
        self.pw, self.ph = int(round(esc.pw * self.f)), int(round(esc.ph * self.f))

    def __getattr__(self, k):
        return getattr(self.__dict__["esc"], k)

    def zonas(self, cx=M.CX, scroll=0):
        f = self.f
        out = []
        for z in self.esc.zonas(cx, scroll):
            x, y, w, h = z["rect"]
            out.append(dict(z, rect=(cx + (x - cx) * f, M.YB + (y - M.YB) * f, w * f, h * f)))
        return out

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        f = self.f
        cr.save()
        cr.translate(cx, M.YB)
        cr.scale(f, f)
        cr.translate(-cx, -M.YB)
        self.esc.dibujar(cr, cx, (self.pw if pw is None else pw) / f, (self.ph if ph is None else ph) / f, prog, ui)
        cr.restore()


CONVERSACION = ("escuchando", "pensando", "hablando", "respuesta", "orden", "charla")


def construir(nombre, datos, cr=None):
    esc = CONSTRUCTORES[nombre](datos or {}, cr)
    if nombre == "mirar":
        return EscenaMirar(esc)
    if nombre in CONVERSACION:
        return Escala(esc, M.F_CHARLA if nombre == "charla" else M.F_CONV)
    return esc if nombre in ("aviso", "cinta") else Escala(esc)     # el aviso con botones tiene su propio ancho (M.AV_W)


# ------------------------------------------------------------------ PNG (cairo puro, sin GTK ni pantalla)
def escena_voz(nombre, charla="on", ahora=None):
    """(decisión, escena | None) de una escena con los datos de ejemplo de fixtures/voz.json, como si la hubieran forzado."""
    from . import vozlexa
    m = vozlexa.muestras()
    ahora = m["ahora_ts"] if ahora is None else ahora
    if nombre.startswith("mirar:"):          # variantes de ejemplo: mirar:pensando | mirar:texto | mirar:compra
        d = dict(m.get("mirar_" + nombre[6:], {}))
        d["mini"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), d.get("mini", ""))
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, "on", None, ("mirar", d), ahora)
    elif nombre == "reposo":          # oído abierto sin nadie hablando: la cinta en reposo
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, charla, None, None, ahora, fija=False)
        dec["datos"]["oido_desde"] = ahora - 754
    elif nombre == "ninguna":
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, charla, None, None, ahora)
    else:
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, charla, None, (nombre, m.get(nombre, {})), ahora)
        if dec["escena"] in ("cinta", "charla"):
            dec["datos"].setdefault("oido_desde", ahora - 754)       # 0:12:34 de oído, para la foto
    return dec, (construir(dec["escena"], dec["datos"]) if dec["escena"] else None)


def escena_png(nombre, ruta, prueba=True, t=1.0, charla="on"):
    """Renderiza la barra con la escena de la voz (panel abierto, sin animación). Devuelve (pw, ph, decisión)."""
    from . import dibujo, estado as E, panel as P, vozlexa
    dec, esc = escena_voz(nombre, charla)
    est = (E.Estado(E.cargar_fixture("estado")) if prueba else E.Estado()).copia()
    est.update(vozlexa.para_barra(dec))
    pn = P.Panel(reduce=True)
    if esc:
        pn.abrir("lexa", tam=(esc.pw, esc.ph))
    pw, ph, cx = pn.forma()
    ui = {"t": t, "ahora": vozlexa.muestras()["ahora_ts"]}
    dibujo.render_png(ruta, est, t, None, pw, ph, cx, prueba=prueba,
                      contenido=(lambda cr, cx_, pw_, ph_: esc.dibujar(cr, cx_, pw_, ph_, 10.0, ui)) if esc else None)
    return pw, ph, dec
