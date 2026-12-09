"""Movimiento: easing, conteo, check, avisos apilados. Sin GTK.

Reloj inyectable (`elapsed_ms` / `ahora_ms`). Si reducir=True, el estado
final se aplica de una: nada que interpolar.
"""
import math

PAGINA_MS = 180
INDICADOR_MS = 200
CONTEO_MS = 600
CHECK_MS = 520
BARRA_MS = 560
BARRA_STAGGER = 0.09
ITEM_STAGGER_MS = 36
TOAST_IN_MS = 220
TOAST_OUT_MS = 180
TOAST_HOLD_MS = 2500
ITEM_MS = 220
PULSO_MS = 1400
ANILLO_CICLO_MS = 1100
SWITCH_MS = 180
AVISO_ALTO = 52
AVISO_GAP = 8
MAX_AVISOS = 4

# Orden del menú (6 secciones). Las claves viejas se resuelven en nav.py.
PAGINAS_ORDEN = (
    "inicio", "lexa", "agenda", "grabaciones", "dictado", "ajustes",
)


def clamp01(t):
    try:
        t = float(t)
    except (TypeError, ValueError):
        return 0.0
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    return t


def ease_out_cubic(t):
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t):
    t = clamp01(t)
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_quad(t):
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def t_switch(activo, elapsed_ms=0, t_desde=None, reducir=False):
    """Posición de la perilla 0=apagado, 1=encendido. Reloj = elapsed_ms.

    Si reducir=True o no hay origen, salta al destino (nada que interpolar).
    """
    dest = 1.0 if activo else 0.0
    if reducir or t_desde is None:
        return dest
    try:
        origen = float(t_desde)
    except (TypeError, ValueError):
        return dest
    k = progreso(elapsed_ms, SWITCH_MS, ease_out_cubic, reducir=False)
    return lerp(origen, dest, k)


def debe_animar(reducir=False, gtk_anim=True, visible=True):
    return (not reducir) and bool(gtk_anim) and bool(visible)


def gtk_animaciones_activas(settings=None):
    """Respeta gtk-enable-animations. True si no hay Settings (tests)."""
    if settings is None:
        try:
            from gi.repository import Gtk
            settings = Gtk.Settings.get_default()
        except Exception:
            return True
    if settings is None:
        return True
    try:
        return bool(settings.get_property("gtk-enable-animations"))
    except Exception:
        return True


def progreso(elapsed_ms, duracion_ms, easing=ease_out_cubic, reducir=False):
    if reducir:
        return 1.0
    try:
        duracion_ms = float(duracion_ms)
    except (TypeError, ValueError):
        duracion_ms = 0.0
    if duracion_ms <= 0:
        return 1.0
    try:
        elapsed_ms = float(elapsed_ms)
    except (TypeError, ValueError):
        elapsed_ms = 0.0
    return easing(elapsed_ms / duracion_ms)


def contar(destino, elapsed_ms, duracion_ms=CONTEO_MS, reducir=False):
    """Entero de 0 a destino en `duracion_ms`. Reloj = elapsed_ms."""
    try:
        destino = int(destino or 0)
    except (TypeError, ValueError):
        destino = 0
    if reducir:
        return destino
    t = progreso(elapsed_ms, duracion_ms, ease_out_cubic, reducir=False)
    return int(round(destino * t))


def check_trazo(t):
    """(arco 0–1, tilde 0–1). Primero el círculo, después el check."""
    t = clamp01(t)
    if t <= 0:
        return 0.0, 0.0
    if t >= 1:
        return 1.0, 1.0
    if t < 0.45:
        return t / 0.45, 0.0
    return 1.0, (t - 0.45) / 0.55


def check_puntos(cx, cy, r):
    """Tres puntos del tilde, relativos al centro del círculo."""
    r = float(r)
    p0 = (cx - 0.42 * r, cy + 0.04 * r)
    p1 = (cx - 0.10 * r, cy + 0.38 * r)
    p2 = (cx + 0.46 * r, cy - 0.36 * r)
    return p0, p1, p2


def punto_en_trazo(puntos, t):
    """Punto sobre la polilínea. t=0 primer vértice, t=1 último."""
    pts = list(puntos or [])
    t = clamp01(t)
    if not pts:
        return (0.0, 0.0)
    if len(pts) == 1 or t <= 0:
        return (float(pts[0][0]), float(pts[0][1]))
    if t >= 1:
        return (float(pts[-1][0]), float(pts[-1][1]))
    segs = len(pts) - 1
    x = t * segs
    i = min(segs - 1, int(x))
    u = x - i
    a, b = pts[i], pts[i + 1]
    return (lerp(a[0], b[0], u), lerp(a[1], b[1], u))


def progreso_barras(n, t, stagger=BARRA_STAGGER, reducir=False):
    """Progreso 0–1 de cada barra, escalonado. t global 0–1."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = 0
    if n <= 0:
        return []
    if reducir:
        return [1.0] * n
    t = clamp01(t)
    delay = max(0.0, float(stagger))
    span = max(0.2, 1.0 - (n - 1) * delay)
    out = []
    for i in range(n):
        local = (t - i * delay) / span
        out.append(ease_out_cubic(local))
    return out


def anillo_arco(elapsed_ms, ciclo_ms=ANILLO_CICLO_MS, reducir=False):
    """Arco indeterminado: (ángulo inicio rad, barrido rad)."""
    if reducir:
        return -math.pi / 2, math.pi * 1.5
    try:
        ciclo = max(1.0, float(ciclo_ms))
    except (TypeError, ValueError):
        ciclo = float(ANILLO_CICLO_MS)
    try:
        elapsed_ms = float(elapsed_ms)
    except (TypeError, ValueError):
        elapsed_ms = 0.0
    fase = (elapsed_ms % ciclo) / ciclo
    inicio = fase * 2 * math.pi - math.pi / 2
    sweep = (0.38 + 0.42 * (0.5 + 0.5 * math.sin(fase * 2 * math.pi))) * 2 * math.pi
    return inicio, sweep


def pulso_opacidad(elapsed_ms, ciclo_ms=PULSO_MS, lo=0.40, hi=1.0, reducir=False):
    if reducir:
        return float(hi)
    try:
        ciclo = max(1.0, float(ciclo_ms))
        elapsed_ms = float(elapsed_ms)
    except (TypeError, ValueError):
        return float(hi)
    fase = (elapsed_ms % ciclo) / ciclo
    k = 0.5 + 0.5 * math.cos(fase * 2 * math.pi)
    return float(lo) + (float(hi) - float(lo)) * k


def transicion_stack(desde, hasta, reducir=False):
    """('none'|'slide-left'|'slide-right'|'crossfade', ms).

    Fade + desplazamiento corto (slide) entre vecinas; crossfade en salto.
    Reducir: nada.
    """
    if reducir or not hasta or desde == hasta:
        return "none", 0
    try:
        i = PAGINAS_ORDEN.index(desde)
        j = PAGINAS_ORDEN.index(hasta)
    except ValueError:
        return "crossfade", PAGINA_MS
    dist = j - i
    if dist == 0:
        return "none", 0
    if abs(dist) == 1:
        return ("slide-left" if dist > 0 else "slide-right"), PAGINA_MS
    return "crossfade", PAGINA_MS


class PilaAvisos:
    """Avisos apilados sin taparse. Reloj = ahora_ms (falso en tests)."""

    def __init__(self, alto=AVISO_ALTO, gap=AVISO_GAP, max_n=MAX_AVISOS):
        self.alto = int(alto)
        self.gap = int(gap)
        self.max_n = int(max_n)
        self._seq = 0
        self.items = []

    def empujar(self, texto, ahora_ms=0, dura_ms=TOAST_HOLD_MS,
                con_deshacer=False, check=False, clave=None):
        self._seq += 1
        aid = clave or f"a{self._seq}"
        ahora = int(ahora_ms)
        self.items = [x for x in self.items if x["id"] != aid]
        self.items.append({
            "id": aid,
            "texto": texto or "",
            "nacio": ahora,
            "dura": int(dura_ms),
            "con_deshacer": bool(con_deshacer),
            "check": bool(check),
            "out_desde": None,
        })
        vivos = [x for x in self.items if x["out_desde"] is None]
        while len(vivos) > self.max_n:
            vivos[0]["out_desde"] = ahora
            vivos = [x for x in self.items if x["out_desde"] is None]
        return aid

    def quitar(self, aid, ahora_ms):
        for x in self.items:
            if x["id"] == aid and x["out_desde"] is None:
                x["out_desde"] = int(ahora_ms)
                return True
        return False

    def tick(self, ahora_ms, reducir=False):
        ahora = int(ahora_ms)
        out_ms = 0 if reducir else TOAST_OUT_MS
        for x in list(self.items):
            if x["out_desde"] is None and (ahora - x["nacio"]) >= x["dura"]:
                x["out_desde"] = ahora
            if x["out_desde"] is not None and (ahora - x["out_desde"]) >= out_ms:
                self.items.remove(x)
        vivos = list(self.items)
        n = len(vivos)
        frames = []
        paso = self.alto + self.gap
        for i, x in enumerate(vivos):
            # i=0 más viejo arriba; el último (nuevo) abajo, y=0.
            y_obj = float((n - 1 - i) * paso)
            if reducir:
                op = 0.0 if x["out_desde"] is not None else 1.0
                y = y_obj
                check_t = 1.0 if x["check"] else 0.0
            elif x["out_desde"] is not None:
                t_out = clamp01((ahora - x["out_desde"]) / max(1, TOAST_OUT_MS))
                te = ease_in_out_cubic(t_out)
                op = 1.0 - te
                y = y_obj - 14.0 * te
                check_t = 1.0 if x["check"] else 0.0
            else:
                t_in = clamp01((ahora - x["nacio"]) / max(1, TOAST_IN_MS))
                te = ease_out_cubic(t_in)
                op = te
                y = y_obj - 16.0 * (1.0 - te)
                check_t = (
                    clamp01((ahora - x["nacio"]) / CHECK_MS) if x["check"] else 0.0
                )
            frames.append({
                "id": x["id"],
                "texto": x["texto"],
                "y": y,
                "opacity": op,
                "alto": float(self.alto),
                "con_deshacer": x["con_deshacer"],
                "check": x["check"],
                "check_t": check_t,
            })
        return frames
