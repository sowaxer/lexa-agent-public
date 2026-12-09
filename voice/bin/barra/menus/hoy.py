"""Menú Hoy (ancho 847, ancla = hora), calcado del v4: cabecera 'Jueves 5 de noviembre' + '10:54 · Hoy' y dos columnas.
Izquierda: tarjeta de clima (27° grande, descripción, máx/mín y aviso de lluvia, fila de 6 horas con % de lluvia, lav
si >= 50 %), Agenda (hora DM Mono, barrita de color, 'en 36 min' en lav, botón Entrar) con enlace 'Ver calendario'.
Derecha: Tareas (círculo / check lav, hora DM Mono) y Recordatorios (campana). Pie 'Fuente de datos'.
Fuentes: voz-clima --json, voz-agenda hoy --json, voz-tarea lista --json (caché 5 min)."""
import datetime

from .. import colores as C, estado as E, iconos, medidas as M, widgets as W
from ..fuentes import menus as D
from .base import Layout
from .calendario import COLORES_EV, fila_agenda

NOMBRE, ANCHO = "hoy", M.MENUS["hoy"][0]
Si = M.Si
MAX_AGENDA, MAX_TAREAS, MAX_RECORD = 3, 5, 3
COL_GAP = Si(20)                                            # 28 (v4 .dos: gap 12 20)
DIAS_LARGO = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
CK = Si(18)
LLUVIA = C._c("#64D2FF")                                    # celeste del Tiempo de Apple (lluvia probable)                                                 # 25: círculo de la tarea


def fixture():
    ag = E.cargar_fixture("agenda")["hoy"]
    return {"clima": E.cargar_fixture("clima"), "agenda": ag, "tareas": E.cargar_fixture("tareas"), "_aviso": ""}


def cargar(io=None):
    """Datos reales; lo que falte se completa con el fixture y se anota en `_aviso` (y en barra.log)."""
    d = D.cargar_hoy()
    fx, faltan = fixture(), []
    for k in ("clima", "agenda", "tareas"):
        if not d.get(k):
            d[k], _ = ({"eventos": []} if k == "agenda" else [] if k == "tareas" else {}), faltan.append(k)   # vacío, nunca de ejemplo
    d["_aviso"] = ""
    if faltan:
        D.anotar_fixture("hoy", faltan)
    return d


def eventos(datos):
    return D.normalizar_eventos(datos.get("agenda"))


def cuando_corto(iso, ahora):
    """'18:00' (hoy con hora) · 'hoy' · 'mañana 9:00' · '6/11' · '' (sin fecha)."""
    d = D.a_naive(iso) if iso else None
    if d is None:
        return "hoy" if iso == "" else ""
    hora = f"{d.hour}:{d.minute:02d}" if (d.hour or d.minute) else ""
    dias = (d.date() - ahora.date()).days
    if dias == 0:
        return f"{d.hour:02d}:{d.minute:02d}" if hora else "hoy"
    if dias == 1:
        return f"mañana {hora}".strip()
    return f"{d.day}/{d.month}" + (f" {hora}" if hora else "")


def partir_tareas(datos):
    lst = [t for t in (datos.get("tareas") or {}).get("tareas", []) if isinstance(t, dict) and t.get("texto")]
    rec = [t for t in lst if t.get("tipo") == "recordatorio"]
    tar = [t for t in lst if t.get("tipo") != "recordatorio"]
    tar = [t for t in tar if not t.get("hecha")] + [t for t in tar if t.get("hecha")]
    return tar, [t for t in rec if not t.get("hecha")]


# ------------------------------------------------------------------ piezas
def tarjeta_clima(L, cl):
    """v4 .clima-c: padding 12/14, 27° (500 36 px) + descripción; fila de 6 horas bajo un filete."""
    cr = L.cr
    cd = cl.get("datos") or {}
    px, py = Si(14), Si(12)
    xg = L.xi + px
    grande = f"{cd['temp']}°" if cd.get("temp") is not None else ""
    gw, gh = W.medir(cr, grande, Si(36), 500) if grande else (0, 0)
    xd = xg + gw + (Si(14) if grande else 0)
    wd = L.xi + L.wi - px - xd
    cond = cd.get("cond") or ""
    partes = []
    if cd.get("max") is not None and cd.get("min") is not None:
        partes.append(f"Máx {cd['max']}°, mín {cd['min']}°.")
    if cd.get("aviso"):
        partes.append(cd["aviso"])
    det = " ".join(partes) if partes else (cl.get("frase") or "Clima no disponible")
    ic = Si(16)
    bh = max(W.medir(cr, cond or "A", W.T_TIT, 500, wd - ic - Si(6))[1], ic) if cond else 0
    sh = W.medir(cr, det, Si(12), 400, wd, 4, Si(17))[1]
    hd = bh + (Si(2) if cond else 0) + sh
    h_sup = max(gh, hd)
    horas = (cd.get("horas") or [])[:6]
    h6 = 0
    if horas:
        lh = W.medir(cr, "10%", Si(11), 400, mono=True)[1]
        h6 = Si(8) + Si(10) + lh + Si(4) + W.medir(cr, "27°", Si(13), 500)[1] + Si(4) + lh
    h = py + h_sup + h6 + py

    def fn(cr, m, ui, y):
        W.tarjeta(cr, L.xi, y, L.wi, h, Si(14))
        yt = y + py
        if grande:
            W.texto(cr, grande, xg, yt + (h_sup - gh) / 2, Si(36), C.TEXTO_C, 500, gw + 6)
        yd = yt + (h_sup - hd) / 2
        if cond:
            iconos.dibujar(cr, "nubeSol", xd, yd + (bh - ic) / 2, ic, C.TEXTO_C)
            W.texto(cr, cond, xd + ic + Si(6), yd, W.T_TIT, C.TEXTO_C, 500, wd - ic - Si(6))
            yd += bh + Si(2)
        W.texto(cr, det, xd, yd, Si(12), C.C2, 400, wd, False, 4, Si(17))
        if horas:
            yf = yt + h_sup + Si(8)
            cr.rectangle(L.xi + px, yf, L.wi - 2 * px, 1)
            cr.set_source_rgba(*C.FILETE)
            cr.fill()
            yf += Si(10)
            cw = (L.wi - 2 * px) / 6
            lh = W.medir(cr, "10%", Si(11), 400, mono=True)[1]
            th = W.medir(cr, "27°", Si(13), 500)[1]
            for i, hr in enumerate(horas):
                cx = L.xi + px + cw * (i + .5)
                ll = int(hr.get("lluvia") or 0)
                for s_, yy, tam, peso, mono, col in ((f"{ll}%", yf, Si(11), 400, True, LLUVIA if ll >= 50 else C.C3),
                                                     (f"{hr.get('temp')}°", yf + lh + Si(4), Si(13), 500, False, C.TEXTO_C),
                                                     (str(hr.get("h", "")), yf + lh + Si(4) + th + Si(4), Si(11), 400, True, C.C3)):
                    tw = W.medir(cr, s_, tam, peso, mono=mono)[0]
                    W.texto(cr, s_, cx - tw / 2, yy, tam, col, peso, tw + 4, mono)
    L.bloque(h, fn, gap=Si(14))


def fila_tarea(L, t, ahora):
    """v4 .tarea: círculo 18 (anillo c3, o lav con check si está hecha), texto 400 14 (2 renglones), hora DM Mono."""
    cr = L.cr
    xi, wi = L.xi, L.wi
    der = cuando_corto(t.get("cuando", ""), ahora)
    dw = W.medir(cr, der, Si(12), 400, mono=True)[0] if der else 0
    xt = xi + Si(8) + CK + Si(12)
    wt = xi + wi - Si(8) - (dw + Si(10) if der else 0) - xt
    th = W.medir(cr, t["texto"], W.T_TIT, 400, wt, 2)[1]
    h = max(W.FILA_H, th + 2 * Si(8))
    hecha = bool(t.get("hecha"))

    def fn(cr, m, ui, y):
        cy = y + h / 2
        cx = xi + Si(8) + CK / 2
        if hecha:
            W.circulo(cr, cx, cy, CK / 2 * 1.06, C.con_alfa((1, 1, 1), .88))      # Recordatorios de Apple: círculo lleno
            s = Si(12)
            iconos.dibujar(cr, "check", cx - s / 2, cy - s / 2, s, C.INV, 2.2)
        else:
            cr.new_path()
            cr.arc(cx, cy, CK / 2 - Si(1.5) / 2, 0, 6.2832)
            cr.set_source_rgba(*C.C3)
            cr.set_line_width(Si(1.5))
            cr.stroke()
        col = C.C3 if hecha else C.TEXTO_C
        ty = cy - th / 2
        W.texto(cr, t["texto"], xt, ty, W.T_TIT, col, 400, wt, False, 2)
        if hecha:            # tachado: una raya por renglón, del ancho de cada renglón
            from .. import texto as T
            from ..avisos import vista as V
            lo = V._lay(cr, t["texto"], W.T_TIT, 400, wt, 2)
            if lo is not None:
                it = lo.get_iter()
                while True:
                    ink, log = it.get_line_extents()
                    lx, ly, lw, lh = (v / T.Pango.SCALE for v in (log.x, log.y, log.width, log.height))
                    cr.rectangle(xt + lx, ty + ly + lh * .55, lw, 1)
                    cr.set_source_rgba(*C.C3)
                    cr.fill()
                    if not it.next_line():
                        break
        if der:
            dh = W.medir(cr, der, Si(12), 400, mono=True)[1]
            W.texto_der(cr, der, xi + wi - Si(8), cy - dh / 2, Si(12), C.C3, 400, True)
    L.bloque(h, fn, gap=Si(2))


def fila_recordatorio(L, r, ahora):
    """v4 .fila fija: campana en círculo 40, título 500 14 (2 renglones), origen 12 c3, hora DM Mono a la derecha."""
    cr = L.cr
    xi, wi = L.xi, L.wi
    der = cuando_corto(r.get("cuando", ""), ahora)
    dw = W.medir(cr, der, Si(12), 400, mono=True)[0] if der else 0
    xt = xi + Si(6) + W.FILA_ICONO + Si(12)
    wt = xi + wi - Si(8) - (dw + Si(10) if der else 0) - xt
    sub = r.get("origen") or "Flow Lexa"
    th = W.medir(cr, r["texto"], W.T_TIT, 500, wt, 2)[1]
    sh = W.medir(cr, sub, W.T_FILA_SUB, 400)[1]
    h = max(W.FILA_H, th + Si(2) + sh + 2 * Si(8))

    def fn(cr, m, ui, y):
        cy = y + h / 2
        W.circulo(cr, xi + Si(6) + W.FILA_ICONO / 2, cy, W.FILA_ICONO / 2, C.con_alfa((1, 1, 1), .10))
        s = Si(16)
        iconos.dibujar(cr, "campana", xi + Si(6) + (W.FILA_ICONO - s) / 2, cy - s / 2, s, C.TEXTO_C)
        y0 = cy - (th + Si(2) + sh) / 2
        W.texto(cr, r["texto"], xt, y0, W.T_TIT, C.TEXTO_C, 500, wt, False, 2)
        W.texto(cr, sub, xt, y0 + th + Si(2), W.T_FILA_SUB, C.C3, 400, wt)
        if der:
            dh = W.medir(cr, der, Si(12), 400, mono=True)[1]
            W.texto_der(cr, der, xi + wi - Si(8), cy - dh / 2, Si(12), C.C3, 400, True)
    L.bloque(h, fn, gap=Si(2))


def vacio_corto(L, s):
    xi, wi = L.xi, L.wi

    def fn(cr, m, ui, y):
        W.texto(cr, s, xi + Si(8), y + Si(6), W.T_SEC, C.C3, 400, wi - Si(16), False, 2)
    L.bloque(int(W.medir(L.cr, s, W.T_SEC, 400, L.wi - Si(16), 2)[1]) + Si(12), fn, gap=Si(2))


# ------------------------------------------------------------------ menú
def construir(datos, ahora=None, cr=None):
    ahora = ahora or D.ahora_prueba()
    L = Layout(NOMBRE, ANCHO, cr)
    L.cabecera(f"{DIAS_LARGO[ahora.weekday()].capitalize()} {ahora.day} de {D.nombre_mes(ahora.month)}",
               der=f"{ahora.hour:02d}:{ahora.minute:02d} · Hoy")
    cw = (L.wi - COL_GAP) / 2
    izq, der = L.columnas([cw, cw], COL_GAP)

    # ---- izquierda: clima + agenda
    cl = datos.get("clima") or {}
    if cl.get("datos") or cl.get("frase"):
        tarjeta_clima(izq, cl)
    else:
        tarjeta_clima(izq, {"frase": "Clima no disponible"})
    izq.sec_et("Agenda", "Ver calendario", id_der="ver-cal", gap=Si(10))
    evs = eventos(datos)
    futuros = [e for e in evs if e["ini"] and (e["fin"] or e["ini"]) >= ahora and e["hora"]][:MAX_AGENDA]
    prox = next((e for e in futuros if e["link"]), None)
    izq.tarjeta_abrir(Si(6))
    if futuros:
        for k, e in enumerate(futuros):
            i = evs.index(e)
            cuando = (D.en_cuanto(e["ini"], ahora) or "ahora") if k == 0 else None
            fila_agenda(izq, e, f"ev{i}" if e["link"] else None, e is prox, COLORES_EV[i % len(COLORES_EV)], cuando)
    else:
        vacio_corto(izq, "Nada más en la agenda de hoy.")
    izq.tarjeta_cerrar()

    # ---- derecha: tareas + recordatorios
    tar, rec = partir_tareas(datos)
    pend = sum(1 for t in tar if not t.get("hecha"))
    der.sec_et("Tareas", f"{pend} pendiente" if pend == 1 else f"{pend} pendientes", gap=Si(6))
    der.tarjeta_abrir(Si(6))
    if tar:
        for t in tar[:MAX_TAREAS]:
            fila_tarea(der, t, ahora)
    else:
        vacio_corto(der, "Sin tareas. Decí “Lexa, anotá…”.")
    der.tarjeta_cerrar(gap=Si(14))
    der.sec_et("Recordatorios", gap=Si(6))
    der.tarjeta_abrir(Si(6))
    if rec:
        for r in rec[:MAX_RECORD]:
            fila_recordatorio(der, r, ahora)
    else:
        vacio_corto(der, "Nada pendiente. Decí “Lexa, recordame…”.")
    der.tarjeta_cerrar()
    L.unir([izq, der])
    if datos.get("_aviso"):
        L.texto_libre(datos["_aviso"], W.T_MONO, C.C3, 1)
    L.pie_fuente(["voz-clima --json · voz-agenda hoy --json", "voz-tarea lista --json"])
    return L.fin()


def reducir(datos, accion, io):
    if accion.get("id") == "ver-cal":
        return dict(datos, ir_menu="calendario")
    if accion.get("tipo") == "entrar":
        i = int(accion["id"][2:]) if accion["id"].startswith("ev") else -1
        evs = eventos(datos)
        if 0 <= i < len(evs) and evs[i]["link"]:
            io.abrir(evs[i]["link"])
    return datos
