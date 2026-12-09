"""Menú Calendario (ancho 847, ancla = fecha), calcado del v4 (.cal2): dos columnas.
Izquierda (378): 'Noviembre 2026' (mes 600 + año 400 c3), flechas y botón 'Hoy' en píldora, cabecera L M M J V S D
centrada sobre la misma grilla que las cifras, días del mes anterior/siguiente atenuados, hoy en círculo claro, día
elegido con anillo, punto lav en los días con eventos. Derecha (filete a la izquierda): agenda del día elegido (título +
'libre' o 'N en total'), hora en DM Mono, barrita de color y botón Entrar si hay link; vacío con icono de calendario.
Pie 'Fuente de datos'. Fuente: voz-agenda mes AAAA-MM --json (caché 5 min). Flechas del teclado eligen el día."""
import calendar
import datetime

from .. import colores as C, estado as E, iconos, medidas as M, widgets as W
from ..fuentes import menus as D
from .base import Layout

NOMBRE, ANCHO = "calendario", M.MENUS["calendario"][0]
Si = M.Si
COL_IZQ, COL_GAP = Si(268), Si(20)          # 378, 28 (v4 .cal2: 268px 1fr, gap 20)
DER_PAD = Si(16)                            # 23: padding-left de la columna derecha (después del filete)
CAB_H, IB = Si(28), Si(28)                  # 40: cabecera y botones redondos
DN_H = Si(24)                               # 34: fila de iniciales (11 px / 24 px)
CIRC, PASO_FILA = Si(32), Si(34)            # 45 de círculo, 48 por semana (32 + 2 de row-gap)
CELDA_H = PASO_FILA                         # (compat: alto de la zona de un día)
SEMANA = ["L", "M", "M", "J", "V", "S", "D"]
DIAS_N = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
FUERA = C.con_alfa(C.TEXTO_C[:3], .36)
COLORES_EV = (C.LAV, C._c("#A9DCC9"), C._c("#F2B8B5"), C._c("#B8C4D6"))   # los usa la pestaña Hoy: NO cambiar
COLORES_CAL = C.PALETA          # pestaña Calendario (v4): lav, menta, ámbar, rosa, azul
T_DIA, T_DN = Si(13), Si(11)                # 18, 16
AG_HORA, AG_GAP, AG_BARRA = Si(44), Si(10), Si(3)
ENTRAR_H = Si(26)                           # 37


def fixture(anio=2026, mes=11):
    mes_f = E.cargar_fixture("agenda")["mes"]
    h = D.ahora_prueba()
    return {"anio": anio, "mes": mes, "sel": None, "mes_datos": mes_f if (anio, mes) == (2026, 11) else {"eventos": []},
            "_aviso": "", "hoy": [h.year, h.month, h.day]}


def cargar(io=None, ahora=None):
    ahora = ahora or datetime.datetime.now()
    d = D.cargar_mes(ahora.year, ahora.month)
    aviso = ""
    if d is None:
        d, aviso = {"eventos": []}, "Sin conexión con voz-agenda: no se ven los eventos"
        D.anotar_fixture("calendario", "voz-agenda")
    return {"anio": ahora.year, "mes": ahora.month, "sel": None, "mes_datos": d, "_aviso": aviso,
            "hoy": [ahora.year, ahora.month, ahora.day]}


def eventos_dia(datos, dia):
    evs = D.normalizar_eventos(datos.get("mes_datos"))
    return [e for e in evs if e["ini"] and (e["ini"].year, e["ini"].month, e["ini"].day) == (datos["anio"], datos["mes"], dia)]


def dias_con_eventos(datos):
    return {e["ini"].day for e in D.normalizar_eventos(datos.get("mes_datos"))
            if e["ini"] and (e["ini"].year, e["ini"].month) == (datos["anio"], datos["mes"])}


def cuenta_dia(datos):
    out = {}
    for e in D.normalizar_eventos(datos.get("mes_datos")):
        if e["ini"] and (e["ini"].year, e["ini"].month) == (datos["anio"], datos["mes"]):
            out[e["ini"].day] = out.get(e["ini"].day, 0) + 1
    return out


def dia_elegido(datos, ahora):
    if datos.get("sel"):
        return datos["sel"]
    return ahora.day if (ahora.year, ahora.month) == (datos["anio"], datos["mes"]) else 1


def celdas(anio, mes):
    """Grilla completa lunes primero: [(año, mes, día, fuera_del_mes)], múltiplo de 7 (como el v4: off + días)."""
    out = []
    for semana in calendar.Calendar(0).monthdatescalendar(anio, mes):
        for d in semana:
            out.append((d.year, d.month, d.day, d.month != mes))
    return out


def titulo_dia(datos, sel, ahora):
    a, m = datos["anio"], datos["mes"]
    dt = datetime.date(a, m, sel)
    if (a, m, sel) == (ahora.year, ahora.month, ahora.day):
        return f"Hoy, {DIAS_N[dt.weekday()]} {sel}"
    t = f"{DIAS_N[dt.weekday()].capitalize()} {sel}"
    return t if (a, m) == (ahora.year, ahora.month) else f"{t} de {D.nombre_mes(m)}"


def _alto_ev(cr, e, w):
    th = W.medir(cr, e["titulo"], W.T_TIT, 500, w, 2)[1]
    h = th
    if e.get("_sub"):
        h += Si(1) + W.medir(cr, e["_sub"], W.T_FILA_SUB, 400, w, 2)[1]
    if e["link"]:
        h += Si(8) + ENTRAR_H
    return max(Si(36), h + 2 * Si(6))


def fila_agenda(L, e, id_, prim, color, en_cuanto=None, pasado=False):
    """Fila de agenda del v4 (.ag li): hora mono 44 · barrita 3 · título 500 14 + secundario 12 c3 (+ 'en N min' lav
    mono) y botón Entrar (prim en la próxima). Agrega la zona del botón."""
    cr = L.cr
    xi, wi = L.xi, L.wi
    xt = xi + Si(8) + AG_HORA + AG_GAP + AG_BARRA + AG_GAP
    wt = xi + wi - Si(8) - xt
    sub = " · ".join(x for x in (e["lugar"] or ("Reunión en línea" if e["link"] else ""),) if x)
    e = dict(e, _sub=(sub + (" · " if sub and en_cuanto else "") + (en_cuanto or "")) or None)
    h = _alto_ev(cr, e, wt)
    y = y_arm = L.y
    th = W.medir(cr, e["titulo"], W.T_TIT, 500, wt, 2)[1]
    sh = W.medir(cr, e["_sub"], W.T_FILA_SUB, 400, wt, 2)[1] if e["_sub"] else 0
    yb = y + Si(6) + th + (Si(1) + sh if e["_sub"] else 0) + Si(8)
    bw = W.ancho_btn_chico(cr, "Entrar", "video", Si(12))
    if e["link"] and id_:
        L.zona(id_, "entrar", (xt, yb, bw, ENTRAR_H), link=e["link"])

    def fn(cr, m, ui, y):
        col_t = C.C3 if pasado else C.TEXTO_C
        W.texto(cr, e["hora"] or "todo el día", xi + Si(8), y + Si(6) + Si(2), Si(12), C.C3 if pasado else C.C2, 500,
                AG_HORA + Si(4), True)
        bx = xi + Si(8) + AG_HORA + AG_GAP
        W.rect_redondo(cr, bx, y + Si(6), AG_BARRA, h - 2 * Si(6), AG_BARRA / 2, C.con_alfa(color[:3], .4 if pasado else 1))
        W.texto(cr, e["titulo"], xt, y + Si(6), W.T_TIT, col_t, 500, wt, False, 2)
        if e["_sub"]:
            ys = y + Si(6) + th + Si(1)
            if en_cuanto and en_cuanto in e["_sub"]:
                base = e["_sub"][:len(e["_sub"]) - len(en_cuanto)]
                W.texto(cr, base, xt, ys, W.T_FILA_SUB, C.C3, 400, wt)
                bw0 = W.medir(cr, base, W.T_FILA_SUB, 400)[0]
                if bw0 + W.medir(cr, en_cuanto, W.T_FILA_SUB, 400, mono=True)[0] <= wt:
                    W.texto(cr, en_cuanto, xt + bw0, ys + Si(1), W.T_FILA_SUB, C.TEXTO_C, 400, wt - bw0, True)
                else:
                    W.texto(cr, en_cuanto, xt, ys + W.medir(cr, base, W.T_FILA_SUB, 400)[1], W.T_FILA_SUB, C.TEXTO_C, 400, wt, True)
            else:
                W.texto(cr, e["_sub"], xt, ys, W.T_FILA_SUB, C.C3, 400, wt, False, 2)
        if e["link"] and id_:
            W.btn_chico(cr, xt, yb - y_arm + y, ENTRAR_H, "Entrar", "video", prim, ui.get("hover") == id_, ui.get("foco") == id_, Si(12))
    return L.bloque(h, fn, gap=Si(2))


def construir(datos, ahora=None, cr=None):
    ahora = ahora or D.ahora_prueba()
    a, m = datos["anio"], datos["mes"]
    L = Layout(NOMBRE, ANCHO, cr)
    L.extra["foco_elige"] = "dia"          # flechas: el día enfocado pasa a ser el elegido (cambia la agenda de la derecha)
    izq, der = L.columnas([COL_IZQ, L.wi - COL_IZQ - COL_GAP], COL_GAP)
    sel, cuentas = dia_elegido(datos, ahora), cuenta_dia(datos)

    # ---------------- izquierda: cabecera del mes
    xs = izq.xi + izq.wi - IB
    wh = W.ancho_btn_chico(izq.cr, "Hoy")
    xh = xs - Si(2) - wh
    xp = xh - Si(2) - IB
    y = izq.y
    izq.zona("prev", "nav", (xp, y, IB, CAB_H), valor=-1)
    izq.zona("hoy", "btn", (xh, y, wh, CAB_H))
    izq.zona("sig", "nav", (xs, y, IB, CAB_H), valor=1)
    mes_t, anio_t = D.nombre_mes(m).capitalize(), str(a)

    def cab(cr, mn, ui, y):
        tw, th = W.medir(cr, mes_t, W.T_HDR, 600)
        W.texto(cr, mes_t, izq.xi + Si(4), y + (CAB_H - th) / 2, W.T_HDR, C.TEXTO_C, 600, xp - izq.xi)
        W.texto(cr, anio_t, izq.xi + Si(4) + tw + Si(5), y + (CAB_H - th) / 2, W.T_HDR, C.C3, 400, Si(80))
        for idb, x, ic in (("prev", xp, "chevL"), ("sig", xs, "chev")):
            W.fondo_zona(cr, x, y, IB, CAB_H, CAB_H / 2, ui.get("hover") == idb, False, ui.get("foco") == idb)
            s = Si(16)
            iconos.dibujar(cr, ic, x + (IB - s) / 2, y + (CAB_H - s) / 2, s, C.C2)
        W.btn_chico(cr, xh, y, CAB_H, "Hoy", None, False, ui.get("hover") == "hoy", ui.get("foco") == "hoy")
    izq.bloque(CAB_H, cab, gap=Si(10))

    # ---------------- grilla: iniciales y días sobre las MISMAS 7 columnas (centro = xi + colw * (i + .5))
    colw = izq.wi / 7

    def centro(i):
        return izq.xi + colw * (i + .5)

    def sem(cr, mn, ui, y):
        for i, d in enumerate(SEMANA):
            tw, th = W.medir(cr, d, T_DN, 500)
            W.texto(cr, d, centro(i) - tw / 2, y + (DN_H - th) / 2, T_DN, C.C3, 500, colw)
    izq.bloque(DN_H, sem, gap=Si(2))
    cs = celdas(a, m)
    hoy_t = (ahora.year, ahora.month, ahora.day)
    for f in range(len(cs) // 7):
        fila = cs[f * 7:(f + 1) * 7]
        y = izq.y
        for i, (yy, mm, dd, fuera) in enumerate(fila):
            if fuera:
                izq.zona(f"otro:{yy}-{mm:02d}-{dd:02d}", "dia", (centro(i) - CIRC / 2, y, CIRC, CIRC), foco=False)
            else:
                izq.zona(f"dia{dd}", "dia", (izq.xi + colw * i, y, colw, CIRC), valor=dd)

        def fn(cr, mn, ui, y, fila=fila):
            for i, (yy, mm, dd, fuera) in enumerate(fila):
                cx, cy = centro(i), y + CIRC / 2
                zid = f"otro:{yy}-{mm:02d}-{dd:02d}" if fuera else f"dia{dd}"
                es_hoy = (yy, mm, dd) == hoy_t
                es_sel = not fuera and dd == sel
                if es_hoy:                                  # Calendario de Apple: hoy en círculo rojo del sistema
                    W.circulo(cr, cx, cy, CIRC / 2, C.ROJO_APPLE)
                elif es_sel:                                # día elegido: círculo gris de vidrio, sin anillo
                    W.circulo(cr, cx, cy, CIRC / 2, C.con_alfa((1, 1, 1), .16))
                elif ui.get("hover") == zid:
                    W.circulo(cr, cx, cy, CIRC / 2, C.HOVER)
                if ui.get("foco") == zid:
                    cr.new_path()
                    cr.arc(cx, cy, CIRC / 2 + 2, 0, 6.2832)
                    cr.set_source_rgba(*C.FOCO)
                    cr.set_line_width(2)
                    cr.stroke()
                t = str(dd)
                peso = 600 if es_hoy else 500
                tw, th = W.medir(cr, t, T_DIA, peso)
                col = (1, 1, 1, 1) if es_hoy else (FUERA if fuera else (C.C2 if i > 4 else C.TEXTO_C))
                W.texto(cr, t, cx - tw / 2, cy - th / 2, T_DIA, col, peso, colw)
                n = 0 if fuera else min(3, cuentas.get(dd, 0))
                if n:
                    dd_ = Si(4)
                    x0 = cx - (n * dd_ + (n - 1) * Si(2)) / 2
                    for k in range(n):
                        W.circulo(cr, x0 + dd_ / 2 + k * (dd_ + Si(2)), y + CIRC - Si(3) - dd_ / 2, dd_ / 2, (1, 1, 1, .9) if es_hoy else C.PUNTO)
        izq.bloque(CIRC, fn, gap=PASO_FILA - CIRC)

    # ---------------- derecha: agenda del día elegido
    der.xi, der.wi = der.xi + DER_PAD, der.wi - DER_PAD
    der.y += Si(2)
    evs = eventos_dia(datos, sel)
    reu = sum(1 for e in evs if e["link"])
    resumen = ((f"{reu} reunión" if reu == 1 else f"{reu} reuniones") + " · " if reu else "") + f"{len(evs)} en total" if evs else "libre"
    der.sec_et(titulo_dia(datos, sel, ahora), resumen, gap=Si(12))
    if not evs:
        msg = "Nada agendado. Decí “Lexa, agendá…”."

        def vacio(cr, mn, ui, y):
            s = Si(20)
            iconos.dibujar(cr, "cal", der.xi + (der.wi - s) / 2, y + Si(16), s, C.C3)
            W.texto_centrado(cr, msg, der.xi + Si(8), y + Si(16) + s + Si(6), der.wi - Si(16), W.T_SEC, C.C3)
        der.bloque(Si(16) + Si(20) + Si(6) + int(W.medir(der.cr, msg, W.T_SEC, 400, der.wi - Si(16), 2)[1]) + Si(16), vacio)
    else:
        es_hoy = (a, m, sel) == hoy_t
        pasados = [e for e in evs if es_hoy and (e["fin"] or e["ini"]) < ahora]
        futuros = [e for e in evs if e not in pasados]
        if pasados:
            fila_agenda(der, {"titulo": f"{len(pasados)} antes", "hora": pasados[0]["hora"], "link": "",
                              "lugar": " · ".join(e["titulo"] for e in pasados)}, None, False, C.C3, pasado=True)
        prox = next((e for e in futuros if e["link"]), None) if es_hoy else None
        for j, e in enumerate(evs):
            if e in pasados:
                continue
            if es_hoy and e is futuros[0]:
                def ahora_fn(cr, mn, ui, y, d=der):
                    t = f"{ahora.hour:02d}:{ahora.minute:02d}"
                    th = W.medir(cr, t, Si(12), 500, mono=True)[1]
                    W.texto(cr, t, d.xi + Si(8), y, Si(12), C.ROJO_APPLE, 500, AG_HORA + Si(4), True)
                    x0 = d.xi + Si(8) + AG_HORA + AG_GAP
                    cr.rectangle(x0, y + th / 2, d.xi + d.wi - Si(8) - x0, 1)
                    cr.set_source_rgba(*C.ROJO_APPLE)
                    cr.fill()
                der.bloque(int(W.medir(der.cr, "10:54", Si(12), 500, mono=True)[1]), ahora_fn, gap=Si(4))
            cuando = D.en_cuanto(e["ini"], ahora) if es_hoy and e is futuros[0] else None
            fila_agenda(der, e, f"ev{sel}-{j}" if e["link"] else None, e is prox, COLORES_CAL[j % len(COLORES_CAL)], cuando)
    if datos.get("_aviso"):
        der.texto_libre(datos["_aviso"], W.T_MONO, C.C3, 2)

    # filete vertical entre columnas (v4 .cal-der border-left)
    L.unir([izq, der], gap=0)
    y0, y1 = izq.bloques[0][0], L.y
    xf = der.xi - DER_PAD

    def filete(cr, mn, ui, y):
        cr.rectangle(xf, y, 1, y1 - y0)
        cr.set_source_rgba(*C.FILETE)
        cr.fill()
    L.bloques.append((y0, y1 - y0, filete))
    L._gap = 0
    L.pie_fuente([f"voz-agenda mes {a}-{m:02d} --json", "# Entrar: abrir-aqui url <link de Meet o Zoom>"])
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos)
    t, i = accion.get("tipo"), accion.get("id", "")
    if t == "nav":
        z = accion.get("valor", 1)
        if "valor" not in accion:
            z = -1 if i == "prev" else 1
        d["anio"], d["mes"] = D.mes_mas(d["anio"], d["mes"], z)
        d["sel"] = None
        r = io.cargar_mes(d["anio"], d["mes"])
        d["mes_datos"] = r if r is not None else {"eventos": []}
    elif i == "hoy":
        h = d.get("hoy") or [datetime.date.today().year, datetime.date.today().month, datetime.date.today().day]
        if (d["anio"], d["mes"]) != (h[0], h[1]):
            d["anio"], d["mes"] = h[0], h[1]
            r = io.cargar_mes(d["anio"], d["mes"])
            d["mes_datos"] = r if r is not None else {"eventos": []}
        d["sel"] = h[2]
    elif t == "dia" and i.startswith("otro:"):
        yy, mm, dd = (int(x) for x in i[5:].split("-"))
        d["anio"], d["mes"], d["sel"] = yy, mm, dd
        r = io.cargar_mes(yy, mm)
        d["mes_datos"] = r if r is not None else {"eventos": []}
    elif t == "dia":
        d["sel"] = int(i[3:])
    elif t == "entrar":
        sel, j = (int(x) for x in i[2:].split("-"))      # el id lleva día y posición: "ev5-2"
        evs = eventos_dia(d, sel)
        if 0 <= j < len(evs) and evs[j]["link"]:
            io.abrir(evs[j]["link"])
    return d
