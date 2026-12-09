"""Menú Batería (ancho 480, ancla = batería), calcado del v4: porcentaje grande, estado y tiempo restante, barra verde,
consumo en W, gráfico de las últimas 24 h y modo de energía (segmentado Ahorro / Equilibrado / Rendimiento).
Fuente: UPower DisplayDevice (`upower -i`), powerprofilesctl y el historial propio que Lexa anota en cada cambio (~/.local/state/lexa/bateria.jsonl). Acción: powerprofilesctl set <perfil>."""
import time

from .. import colores as C, estado as E, medidas as M, widgets as W
from ..fuentes import menus as D
from .base import Layout

NOMBRE, ANCHO = "bateria", M.MENUS["bateria"][0]
Si = M.Si
GRAF_H = Si(70)
ETIQ = {"power-saver": "Ahorro", "balanced": "Equilibrado", "performance": "Rendimiento"}
ICONO_PERFIL = {"power-saver": "hoja", "balanced": "medio", "performance": "rayo"}
ESTADOS = {"charging": "Cargando", "discharging": "Descargando", "fully-charged": "Carga completa", "pending-charge": "Pendiente de carga",
           "pending-discharge": "En espera", "empty": "Vacía", "unknown": "Sin datos"}


def _ts(ahora):
    """datetime local -> epoch (el reloj de prueba es un datetime fijo); sin él, el reloj real."""
    return time.mktime(ahora.timetuple()) if ahora is not None else time.time()


def fixture(ahora=None):
    d = E.cargar_fixture("bateria")
    ahora_ts = _ts(ahora)
    d["historial"] = [{"ts": ahora_ts - 3600 * p["hace_h"], "pct": p["pct"], "cargando": p["cargando"]} for p in d["historial"]]
    d["_aviso"] = ""
    return d


def cargar(io=None):
    d = D.cargar_bateria()
    if d is None:
        D.anotar_fixture("bateria", "upower")
        return dict(fixture(), _aviso="Datos de ejemplo: UPower no responde")
    d["_aviso"] = ""
    return d


def texto_estado(d):
    est = ESTADOS.get(d.get("estado", "unknown"), "Sin datos")
    rest = d.get("restante")
    if rest and d.get("estado") == "discharging":
        return f"{est} · {rest} restantes"
    if rest and d.get("estado") == "charging":
        return f"{est} · {rest} para llenarse"
    return est


def puntos_grafico(hist, ahora_ts, w, h):
    """Historial -> polilínea (x, y) en un rectángulo w×h: eje x = últimas 24 h, eje y = 0..100 %."""
    pts = sorted((p for p in hist if ahora_ts - 86400 <= p["ts"] <= ahora_ts + 60), key=lambda p: p["ts"])
    return [(w * (1 - (ahora_ts - p["ts"]) / 86400.0), h * (1 - p["pct"] / 100.0)) for p in pts]


def barras_24h(hist, ahora_ts):
    """Historial -> 24 barras horarias (de hace 24 h a ahora): [(pct o None, cargando)]. Cada hora toma la última
    lectura de esa hora; si no hubo, arrastra la anterior (el nivel no cambió). Antes del primer dato: None."""
    pts = sorted((p for p in hist if p["ts"] <= ahora_ts + 60), key=lambda p: p["ts"])
    out, k, ult = [], 0, None
    for i in range(24):
        fin = ahora_ts - 86400 + (i + 1) * 3600
        carg = False
        while k < len(pts) and pts[k]["ts"] <= fin:
            if pts[k]["ts"] > fin - 3600 and pts[k]["cargando"]:
                carg = True
            ult = pts[k]
            k += 1
        out.append((ult["pct"] if ult else None, carg or bool(ult and ult["cargando"] and ult["ts"] > fin - 3600)))
    return out


def construir(datos, ahora=None, cr=None):
    """v4 'bateria': % grande + estado y tiempo, barra verde, Consumo en W, gráfico 'Últimas 24 horas' (24 barras; lav
    = cargando; ejes solo abajo: 'hace 24 h' y 'ahora', sin texto encima de las barras) y modo de energía."""
    ahora_ts = _ts(ahora)
    L = Layout(NOMBRE, ANCHO, cr)
    pct = int(datos.get("pct", 0))
    gt = f"{pct} %"
    gw, gh = W.medir(L.cr, gt, W.T_GRANDE, 500)
    est = texto_estado(datos)
    carg = datos.get("estado") in ("charging", "fully-charged")
    # estilo macOS: tarjeta de vidrio con el % grande y la pila; verde del sistema (rojo si queda poco)
    L.tarjeta_abrir(Si(12))
    x0, w0 = L.xi, L.wi

    def grande(cr, m, ui, y):
        W.texto(cr, gt, x0 + Si(4), y, W.T_GRANDE, C.TEXTO_C, 500, gw + 6)
        we = w0 - gw - Si(16)
        sw, sh = W.medir(cr, est, W.T_SEC, 400, we, 2)
        if sh < W.medir(cr, "A", W.T_SEC, 400)[1] * 1.5:        # un renglón: misma línea base que el número
            W.texto(cr, est, x0 + Si(4) + gw + Si(8), y + gh * .78 - sh * .78, W.T_SEC, C.C2, 400, we)
        else:                                                    # dos renglones: centrados con el número
            W.texto(cr, est, x0 + Si(4) + gw + Si(8), y + (gh - sh) / 2, W.T_SEC, C.C2, 400, we, False, 2)
    L.bloque(gh, grande, gap=Si(10))

    def pila(cr, m, ui, y):
        x, w, h = x0 + Si(4), w0 - Si(8), Si(8)
        W.rect_redondo(cr, x, y, w, h, h / 2, C.con_alfa((1, 1, 1), .10))
        if pct > 0:
            W.rect_redondo(cr, x, y, max(h, w * min(100, pct) / 100.0), h, h / 2,
                           C.ROJO_APPLE if pct <= 15 and not carg else C.VERDE_APPLE)
    L.bloque(Si(8), pila, gap=0)
    L.tarjeta_cerrar()
    # gráfico: viewBox del v4 (308 x 66) escalado al ancho, dentro de su tarjeta
    barras = barras_24h(datos.get("historial") or [], ahora_ts)
    hay = any(v is not None for v, _ in barras)
    L.tarjeta_abrir(Si(12))
    x0, w0 = L.xi, L.wi
    L.sec_et("Últimas 24 horas", gap=Si(10))
    if hay:          # leyenda a la derecha, en la misma línea: '■' verde + 'cargando' c3
        y_et = L.bloques[-1][0]

        def leyenda(cr, m, ui, y):
            xr = x0 + w0 - Si(6)
            w = W.texto_der(cr, "cargando", xr, y, W.T_SEC_ET, C.C3, 500)
            q = Si(7)
            W.rect_redondo(cr, xr - w - Si(5) - q, y + (W.alto_sec_et(cr) - q) / 2, q, q, 1.5, C.VERDE_APPLE)
        L.bloques.append((y_et, W.alto_sec_et(L.cr), leyenda))
    k = w0 / 308.0
    gh_ = 66 * k

    def graf(cr, m, ui, y):
        if not hay:
            W.texto(cr, "Sin historial todavía", x0 + Si(8), y + Si(16), W.T_SEC, C.C3, 400, w0)
        for i, (v, c) in enumerate(barras):
            if v is None:
                continue
            h = max(2 * k, round(v / 100 * 46) * k)
            W.rect_redondo(cr, x0 + (i * 12.8 + 1) * k, y + 50 * k - h, 9 * k, h, 2.5 * k,
                           C.VERDE_APPLE if c else C.con_alfa(C.TEXTO_C[:3], .42))
        px = round(10 * k)
        col = C.con_alfa(C.TEXTO_C[:3], .58)
        th = W.medir(cr, "hace 24 h", px, 400, mono=True)[1]
        W.texto(cr, "hace 24 h", x0, y + 64 * k - th * .8, px, col, 400, w0 / 2, True)
        W.texto_der(cr, "ahora", x0 + w0, y + 64 * k - th * .8, px, col, 400, True)
    L.bloque(int(gh_), graf, gap=0)
    L.tarjeta_cerrar()
    perfiles = datos.get("perfiles") or []
    L.sec_et("Modo de energía", gap=Si(8))
    if perfiles:
        L.segmentado("perfil", [ETIQ[p] for p in perfiles], perfiles.index(datos["perfil"]) if datos.get("perfil") in perfiles else 0,
                     [ICONO_PERFIL[p] for p in perfiles])
    else:
        L.texto_libre("powerprofilesctl no está instalado", col=C.C3)
    apps = datos.get("apps") or []
    if apps:
        L.sec_et("Usan más energía", "ahora", gap=Si(8))
        icos = {"Spotify": "spotify", "Terminal": "term", "Lexa (voz)": "mic"}
        L.tarjeta_abrir()
        for i, a_ in enumerate(apps[:3]):
            L.fila(None, icos.get(a_["nombre"], "pantalla"), a_["nombre"], None, f"{a_['pct']} %", foco=False)
        L.tarjeta_cerrar()
    if datos.get("_aviso"):
        L.texto_libre(datos["_aviso"], W.T_MONO, C.C3, 1)
    L.pie_fuente(["upower -i /org/freedesktop/UPower/devices/DisplayDevice",
                  f"powerprofilesctl set {datos.get('perfil') or 'balanced'}"])
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos)
    if accion["id"] == "perfil" and "valor" in accion:
        ps = d.get("perfiles") or []
        if 0 <= accion["valor"] < len(ps):
            if io.run(["powerprofilesctl", "set", ps[accion["valor"]]]):
                d["perfil"] = ps[accion["valor"]]
    return d
