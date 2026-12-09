"""Menú Correo (ancho 621, centrado): resumen de los mails sin leer de las últimas 24 h. Fuente: voz-mails-dia --json
(fuente externa de solo lectura que aporta la extensión local; NUNCA envía). Solo se consulta al abrir si la caché tiene > 15 min y
nunca en segundo plano. Si la fuente solo trae prosa, se muestra el texto en vez de filas.
Sin extensión local (D.hay_correo() falso) no hay fuente: el menú dice «Sin correo conectado» y no consulta nada."""
from .. import colores as C, estado as E, medidas as M, widgets as W
from ..fuentes import menus as D
from .base import Layout

NOMBRE, ANCHO = "correo", M.MENUS["correo"][0]
MAX_FILAS = 5


def fixture():
    return dict(E.cargar_fixture("mails"), _aviso="")


def cargar(io=None):
    if not D.hay_correo():
        return {"mails": [], "total": 0, "texto": "Sin correo conectado", "_aviso": ""}
    d = D.cargar_correo()
    if d is None:
        D.anotar_fixture("correo", "voz-mails-dia")
        return {"mails": [], "total": 0, "vacio": True, "texto": "No pude leer el correo", "_aviso": ""}   # nunca datos de ejemplo
    d = dict(d)
    d.setdefault("mails", [])
    d["_aviso"] = ""
    return d


T_NOMBRE, T_CUERPO, T_HORA = M.Si(14), M.Si(13), M.Si(12)


def _etq(m):
    e = m.get("etiqueta")
    return str(e).strip()[:18] if e else ""


def _de_y_etiqueta(cr, m, x, y, ancho):
    """Remitente en 600 y, si el mail trae etiqueta real (Facultad…), su chip al lado."""
    de = str(m.get("de", ""))
    W.texto(cr, de, x, y, T_NOMBRE, C.TEXTO_C, 600, ancho)
    e = _etq(m)
    if e:
        xe = x + min(ancho, W.medir(cr, de, T_NOMBRE, 600)[0]) + M.Si(8)
        if xe + W.ancho_etiqueta(cr, e) <= x + ancho + M.Si(60):
            W.etiqueta(cr, xe, y + M.Si(1), e)


def _tarjeta(L, m, hay_imp, solo_imp):
    """Mail destacado (v4 .mail-d): tarjeta con remitente y hora, resumen y botones."""
    cr, xi, wi = L.cr, L.xi, L.wi
    pad = M.Si(14)
    AV = M.Si(26)
    xt = xi + pad + AV + M.Si(10)                        # columna de texto, a la derecha del avatar
    wt = wi - 2 * pad - AV - M.Si(10)
    resumen = (m.get("resumen") or m.get("asunto") or "").strip()
    lh = int(T_CUERPO * 1.4)
    hr = int(W.medir(cr, resumen, T_CUERPO, 400, wt, 3, lh)[1]) if resumen else 0
    bh = M.Si(32)
    h = pad + int(T_NOMBRE * 1.3) + M.Si(6) + hr + M.Si(10) + bh + pad
    et2 = "Ver todos" if solo_imp else "Ver los importantes"
    px = M.Si(13)
    w1 = M.Si(12) * 2 + W.medir(cr, "Abrir en Gmail", px, 500)[0]
    w2 = M.Si(12) * 2 + W.medir(cr, et2, px, 500)[0]
    yb = L.y + h - pad - bh
    L.zona("gmail", "btn", (xi + pad, yb, w1, bh))
    if hay_imp:
        L.zona("importantes", "btn", (xi + pad + w1 + M.Si(8), yb, w2, bh))

    def fn(cr, mm, ui, y):
        W.tarjeta(cr, xi, y, wi, h)
        W.avatar(cr, xi + pad, y + pad, AV, m.get("de", ""))
        _de_y_etiqueta(cr, m, xt, y + pad, wt - M.Si(70))
        if m.get("hora"):
            W.texto_der(cr, str(m["hora"]), xi + wi - pad, y + pad + M.Si(2), T_HORA, C.C3, 400, True)
        if resumen:
            W.texto(cr, resumen, xt, y + pad + int(T_NOMBRE * 1.3) + M.Si(6), T_CUERPO, C.C2, 400, wt, False, 3, lh)
        yy = y + h - pad - bh
        W.btn_chico(cr, xi + pad, yy, bh, "Abrir en Gmail", prim=True, hover=ui.get("hover") == "gmail", px=px)
        if hay_imp:
            W.btn_chico(cr, xi + pad + w1 + M.Si(8), yy, bh, et2, hover=ui.get("hover") == "importantes", px=px)
    return L.bloque(h, fn)


def _fila_mail(L, id_, m, ultimo=False):
    """Fila de mail (v4 .mail): remitente en 600 y hora mono a la derecha; asunto debajo en c2; filete entre filas."""
    cr, xi, wi = L.cr, L.xi, L.wi
    h = int(T_NOMBRE * 1.3) + M.Si(4) + int(T_CUERPO * 1.3) + M.Si(14)
    AV = M.Si(26)
    xt = xi + M.Si(4) + AV + M.Si(10)

    def fn(cr, mm, ui, y):
        W.avatar(cr, xi + M.Si(4), y + M.Si(5), AV, m.get("de", ""))
        _de_y_etiqueta(cr, m, xt, y + M.Si(4), wi - AV - M.Si(100))
        if m.get("hora"):
            W.texto_der(cr, str(m["hora"]), xi + wi - M.Si(4), y + M.Si(6), T_HORA, C.C3, 400, True)
        W.texto(cr, m.get("asunto", ""), xt, y + M.Si(4) + int(T_NOMBRE * 1.3) + M.Si(4), T_CUERPO, C.C2, 400, wi - AV - M.Si(24))
        if not ultimo:                               # macOS: filete fino desde el texto, nunca bajo la última fila
            cr.rectangle(xt, y + h - 1, xi + wi - xt, 1)
            cr.set_source_rgba(*C.FILETE)
            cr.fill()
    return L.bloque(h, fn, gap=0)


def construir(datos, ahora=None, cr=None):
    L = Layout(NOMBRE, ANCHO, cr)
    mails = datos.get("mails") or []
    solo_imp = bool(datos.get("solo_imp"))
    imp = [m for m in mails if m.get("importante")]
    total = datos.get("total") if isinstance(datos.get("total"), int) else len(mails)
    if solo_imp and imp:
        mails = imp
    if mails:
        L.cabecera("Correo de hoy", f"{total} nuevos" + (f", {len(imp)} importan" if imp else ""))
        destacado = (imp or mails)[0]
        resto = [m for m in mails if m is not destacado][:MAX_FILAS - 1]
        _tarjeta(L, destacado, bool(imp), solo_imp)
        if resto:
            L.tarjeta_abrir(M.Si(6))
            for i, m in enumerate(resto):
                _fila_mail(L, f"mail{i}", m, i == len(resto) - 1)
            L.tarjeta_cerrar()
        if total > len(mails):
            L.texto_libre(f"y {total - len(mails)} más en la bandeja", W.T_SEC, C.C3, 1)
    elif datos.get("vacio"):
        L.vacio("Sin mails nuevos")
    elif datos.get("texto"):
        L.texto_libre(datos["texto"], W.T_TIT, C.C2, 8)
    else:
        L.vacio("Sin datos de correo")
    L.botones([{"id": "actualizar", "texto": "Actualizar"}, {"id": "gmail", "texto": "Abrir Gmail", "prim": True}])
    if datos.get("_aviso"):
        L.texto_libre(datos["_aviso"], W.T_MONO, C.C3, 2)
    return L.fin()


def reducir(datos, accion, io):
    if accion["id"] == "gmail":
        io.abrir("https://mail.google.com/mail/u/0/#inbox")
    elif accion["id"] == "importantes":
        datos = dict(datos, solo_imp=not datos.get("solo_imp"))
    elif accion["id"] == "actualizar":
        r = io.cargar_correo()
        if r is not None:
            datos = dict(r, mails=r.get("mails", []), _aviso="")
    return datos
