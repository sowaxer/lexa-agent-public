"""Iconos de caja 20x20 (los del objeto ICON de la maqueta v4). Mini-parser de paths SVG
(M L H V A C Z, mayúsculas y minúsculas, más S Q T por si acaso) que traza en Cairo. Sin GTK."""
import math
import re

# elementos: ("path", d) | ("circle", cx, cy, r, relleno) | ("rect", x, y, w, h, rx) | ("ellipse", cx, cy, rx, ry, rot)
ICON = {
    "buscar": [("circle", 8.5, 8.5, 5.5), ("path", "M13 13l4 4")],
    "ram": [("rect", 2, 5, 16, 9, 2), ("path", "M5.5 14v3M9 14v3M11 14v3M14.5 14v3M6 8.5h2M12 8.5h2")],
    "wifi": [("path", "M2.5 8a11 11 0 0 1 15 0M5 11a7.4 7.4 0 0 1 10 0M7.6 14a3.5 3.5 0 0 1 4.8 0"),
             ("circle", 10, 16.5, .8, True)],
    "wifiNo": [("path", "M2.5 8a11 11 0 0 1 15 0M5 11a7.4 7.4 0 0 1 10 0M7.6 14a3.5 3.5 0 0 1 4.8 0", .35),
               ("path", "M3.5 3.5l13 13")],
    "vpn": [("path", "M10 2l6 2.5v5c0 4-2.6 6.6-6 8.5-3.4-1.9-6-4.5-6-8.5v-5z"), ("path", "M7.4 10l1.8 1.8 3.4-3.6")],
    "escudo": [("path", "M10 2l6 2.5v5c0 4-2.6 6.6-6 8.5-3.4-1.9-6-4.5-6-8.5v-5z")],
    "vol": [("path", "M3 8h3l4-3.5v11L6 12H3z"), ("path", "M13 7.5a3.5 3.5 0 0 1 0 5M15.5 5a7 7 0 0 1 0 10")],
    "volBajo": [("path", "M3 8h3l4-3.5v11L6 12H3z"), ("path", "M13 7.5a3.5 3.5 0 0 1 0 5")],
    "volNo": [("path", "M3 8h3l4-3.5v11L6 12H3z"), ("path", "M13.5 8l4 4M17.5 8l-4 4")],
    "campana": [("path", "M5 14V9a5 5 0 0 1 10 0v5l1.5 1.5h-13zM8.5 17.5a1.6 1.6 0 0 0 3 0")],
    "luna": [("path", "M16 12.6A6.6 6.6 0 0 1 7.4 4a6.6 6.6 0 1 0 8.6 8.6z")],
    "apagar": [("path", "M10 2.5v7M6 5.2a6.5 6.5 0 1 0 8 0")],
    "chev": [("path", "M8 5l5 5-5 5")],
    "chevL": [("path", "M12 5l-5 5 5 5")],
    "check": [("path", "M5 10.5l3.2 3.2L15 7")],
    "x": [("path", "M6 6l8 8M14 6l-8 8")],
    "mas": [("path", "M10 4.5v11M4.5 10h11")],
    "lock": [("rect", 5, 9, 10, 8, 2), ("path", "M7 9V7a3 3 0 0 1 6 0v2")],
    "sol": [("circle", 10, 10, 3.2), ("path", "M10 2.5v1.8M10 15.7v1.8M2.5 10h1.8M15.7 10h1.8M4.7 4.7l1.3 1.3M14 14l1.3 1.3M4.7 15.3L6 14M14 6l1.3-1.3")],
    "bt": [("path", "M6 6.5l8 7-4 3.5V3l4 3.5-8 7")],
    "mic": [("rect", 7.5, 2.5, 5, 9, 2.5), ("path", "M4.5 9.5a5.5 5.5 0 0 0 11 0M10 15v2.5")],
    "cal": [("rect", 3, 4, 14, 13, 2.5), ("path", "M3 8h14M7 2.5v3M13 2.5v3")],
    "mail": [("rect", 2.5, 4.5, 15, 11, 2.2), ("path", "M3 5.5l7 5.5 7-5.5")],
    "salir": [("path", "M8 3.5H5a1.5 1.5 0 0 0-1.5 1.5v10A1.5 1.5 0 0 0 5 16.5h3M12 6.5L15.5 10 12 13.5M15.5 10H7.5")],
    "reiniciar": [("path", "M15.5 10A5.5 5.5 0 1 1 13.8 6"), ("path", "M14.5 2.5v3.8h-3.8")],
    "rayo": [("path", "M11 2.5L4.5 11H10l-1 6.5L15.5 9H10z")],
    "circulo": [("circle", 10, 10, 6.5)],
    "libro": [("path", "M3.5 4.5H8a2 2 0 0 1 2 2V16a2 2 0 0 0-2-2H3.5zM16.5 4.5H12a2 2 0 0 0-2 2V16a2 2 0 0 1 2-2h4.5z")],
    "nube": [("path", "M6 15.5h8a3 3 0 0 0 .5-5.95A4.5 4.5 0 0 0 6 9a3.3 3.3 0 0 0 0 6.5z")],
    "video": [("rect", 2.5, 5.5, 10.5, 9, 2), ("path", "M13 9l4.5-2.5v7L13 11")],
    "pantalla": [("rect", 2.5, 3.5, 15, 10, 2), ("path", "M7 17h6M10 13.5V17")],
    "clase": [("path", "M2 8l8-4 8 4-8 4z"), ("path", "M5.5 9.8V13c0 1.4 2 2.5 4.5 2.5s4.5-1.1 4.5-2.5V9.8M18 8v4.5")],
    "hoja": [("path", "M4.5 15.5C4 9 8 4.5 16 4.5c0 7.5-4 11.5-11 11"), ("path", "M4.5 15.5l6-6")],
    "medio": [("path", "M3.5 14a6.5 6.5 0 1 1 13 0"), ("path", "M10 14l3-4")],
    "term": [("rect", 2.5, 3.5, 15, 13, 2), ("path", "M6 8l2.5 2L6 12M10.5 12.5H14")],
    "nubeSol": [("path", "M6 16h7.5a3.2 3.2 0 0 0 .4-6.4 4.4 4.4 0 0 0-8.4 1A2.7 2.7 0 0 0 6 16z"), ("path", "M13.6 3.2v1.3M17.4 5.6l-.9.9M18.6 9.6h-1.3")],
    "laptop": [("rect", 4, 4.5, 12, 8, 1.5), ("path", "M2 15.5h16")],
    "auri": [("path", "M4 12V10a6 6 0 0 1 12 0v2"), ("rect", 3, 11.5, 3, 5, 1.2), ("rect", 14, 11.5, 3, 5, 1.2)],
    "chispa": [("path", "M10 3l1.6 4.4L16 9l-4.4 1.6L10 15l-1.6-4.4L4 9l4.4-1.6z")],
    "spotify": [("circle", 10, 10, 7.5), ("path", "M6.2 8.2c2.6-.8 5.4-.6 7.8.7M6.7 10.9c2-.6 4.2-.4 6 .6M7.3 13.3c1.5-.4 3-.2 4.3.4")],
}
TRAZO = 1.7   # unidades de la caja de 20

_TOK = re.compile(r"[MmLlHhVvAaCcSsQqTtZz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?")
_NARG = {"M": 2, "L": 2, "H": 1, "V": 1, "A": 7, "C": 6, "S": 4, "Q": 4, "T": 2, "Z": 0}


def parsear_path(d):
    """'M13 13l4 4' -> [('M', [13, 13]), ('l', [4, 4])]. Un comando con más argumentos se repite (M -> L)."""
    toks = _TOK.findall(d)
    out, i = [], 0
    while i < len(toks):
        c = toks[i]
        i += 1
        n = _NARG[c.upper()]
        if n == 0:
            out.append((c, []))
            continue
        primero = True
        while i < len(toks) and not toks[i].isalpha():
            args = []
            # los flags del arco pueden ir pegados ("0 0 1"), aquí vienen separados por espacios
            for _ in range(n):
                args.append(float(toks[i]))
                i += 1
            cc = c if primero else ("L" if c == "M" else "l" if c == "m" else c)
            out.append((cc, args))
            primero = False
    return out


def _arco(cr, x0, y0, rx, ry, fi, fa, fs, x, y):
    """Arco SVG (parametrización de extremos) -> arcos Cairo (conversión del apéndice B.2.4 de SVG)."""
    if (x0, y0) == (x, y):
        return
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0:
        cr.line_to(x, y)
        return
    ph = math.radians(fi)
    c, s = math.cos(ph), math.sin(ph)
    dx, dy = (x0 - x) / 2, (y0 - y) / 2
    x1p, y1p = c * dx + s * dy, -s * dx + c * dy
    lam = x1p ** 2 / rx ** 2 + y1p ** 2 / ry ** 2
    if lam > 1:
        k = math.sqrt(lam)
        rx, ry = rx * k, ry * k
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    co = math.sqrt(max(0.0, num / den)) if den else 0.0
    if fa == fs:
        co = -co
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx = c * cxp - s * cyp + (x0 + x) / 2
    cy = s * cxp + c * cyp + (y0 + y) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a
    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not fs and dt > 0:
        dt -= 2 * math.pi
    elif fs and dt < 0:
        dt += 2 * math.pi
    cr.save()
    cr.translate(cx, cy)
    cr.rotate(ph)
    cr.scale(rx, ry)
    (cr.arc if dt > 0 else cr.arc_negative)(0, 0, 1, t1, t1 + dt)
    cr.restore()


def trazar_path(cr, d):
    """Agrega el path SVG d al camino actual de cr (coordenadas de la caja de 20)."""
    x = y = sx = sy = 0.0     # punto actual e inicio del subcamino
    px = py = None            # último punto de control (para S y T)
    for cmd, a in parsear_path(d):
        rel = cmd.islower()
        C = cmd.upper()
        if C == "Z":
            cr.close_path()
            x, y = sx, sy
            px = py = None
            continue
        if C == "H":
            nx, ny = (x + a[0] if rel else a[0]), y
        elif C == "V":
            nx, ny = x, (y + a[0] if rel else a[0])
        else:
            nx, ny = (x + a[-2] if rel else a[-2]), (y + a[-1] if rel else a[-1])
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if C == "M":
            cr.move_to(nx, ny)
            sx, sy = nx, ny
            px = py = None
        elif C in "LHV":
            cr.line_to(nx, ny)
            px = py = None
        elif C == "C":
            cr.curve_to(a[0] + ox, a[1] + oy, a[2] + ox, a[3] + oy, nx, ny)
            px, py = a[2] + ox, a[3] + oy
        elif C == "S":
            c1x, c1y = (2 * x - px, 2 * y - py) if px is not None else (x, y)
            cr.curve_to(c1x, c1y, a[0] + ox, a[1] + oy, nx, ny)
            px, py = a[0] + ox, a[1] + oy
        elif C in "QT":
            if C == "Q":
                qx, qy = a[0] + ox, a[1] + oy
            else:
                qx, qy = (2 * x - px, 2 * y - py) if px is not None else (x, y)
            cr.curve_to(x + 2 / 3 * (qx - x), y + 2 / 3 * (qy - y), nx + 2 / 3 * (qx - nx), ny + 2 / 3 * (qy - ny), nx, ny)
            px, py = qx, qy
        elif C == "A":
            _arco(cr, x, y, a[0], a[1], a[2], int(a[3]), int(a[4]), nx, ny)
            px = py = None
        x, y = nx, ny


def _rect(cr, x, y, w, h, rx):
    rx = min(rx, w / 2, h / 2)
    if rx <= 0:
        cr.rectangle(x, y, w, h)
        return
    cr.new_sub_path()
    cr.arc(x + w - rx, y + rx, rx, -math.pi / 2, 0)
    cr.arc(x + w - rx, y + h - rx, rx, 0, math.pi / 2)
    cr.arc(x + rx, y + h - rx, rx, math.pi / 2, math.pi)
    cr.arc(x + rx, y + rx, rx, math.pi, 1.5 * math.pi)
    cr.close_path()


def dibujar(cr, nombre, x, y, tam, color, trazo=TRAZO):
    """Dibuja el icono `nombre` con la esquina sup. izq. en (x, y) y lado `tam` px. Trazo 1.7 unidades,
    puntas y uniones redondas, sin relleno (salvo los puntos marcados)."""
    elementos = ICON.get(nombre)
    if not elementos:
        return False
    cr.save()
    cr.translate(x, y)
    cr.scale(tam / 20.0, tam / 20.0)
    cr.set_line_width(trazo)
    cr.set_line_cap(0 + 1)      # LINE_CAP_ROUND
    cr.set_line_join(1)         # LINE_JOIN_ROUND
    for el in elementos:
        alfa = 1.0
        cr.new_path()
        if el[0] == "path":
            trazar_path(cr, el[1])
            alfa = el[2] if len(el) > 2 else 1.0
        elif el[0] == "circle":
            cr.new_sub_path()
            cr.arc(el[1], el[2], el[3], 0, 2 * math.pi)
        elif el[0] == "rect":
            _rect(cr, *el[1:6])
        r, g, b = color[0], color[1], color[2]
        a0 = color[3] if len(color) > 3 else 1.0
        cr.set_source_rgba(r, g, b, a0 * alfa)
        if el[0] == "circle" and len(el) > 4 and el[4]:
            cr.fill()
        else:
            cr.stroke()
    cr.restore()
    return True


def dibujar_bateria(cr, x, y, alto, pct, color, relleno=None):
    """icBat: caja de 22x20 unidades; el relleno mide 11.6*p/100 de ancho. Devuelve el ancho en px."""
    s = alto / 20.0
    cr.save()
    cr.translate(x, y)
    cr.scale(s, s)
    cr.set_source_rgba(*color)
    cr.set_line_width(TRAZO)
    cr.set_line_cap(1)
    cr.set_line_join(1)
    _rect(cr, 2, 6, 15, 8, 2.4)
    cr.stroke()
    cr.move_to(19.4, 9)
    cr.line_to(19.4, 11)
    cr.stroke()
    p = max(0.0, min(100.0, pct))
    if p > 0:
        cr.set_source_rgba(*(relleno or color))
        _rect(cr, 3.7, 7.7, 11.6 * p / 100.0, 4.6, 1.1)
        cr.fill()
    cr.restore()
    return 22 * s


def ancho_bateria(alto):
    return 22 * alto / 20.0
