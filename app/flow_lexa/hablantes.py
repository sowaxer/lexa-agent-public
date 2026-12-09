"""Colores estables por hablante, agrupado de intervenciones y texto exportable.

Yo y Otra persona tienen tono fijo. El resto (Otra persona 2, nombres, …)
toma una paleta de 4 extras según el nombre, siempre el mismo.
"""
import re

YO = "Yo"
OTRA = "Otra persona"

# (fg, bg) — contraste de etiqueta sobre el fondo suave >= 4.5:1
YO_FG, YO_BG = "#2A2145", "#EFEDF5"          # lavanda del logo
OTRA_FG, OTRA_BG = "#4b7b63", "#f4faf6"      # verde salvia
EXTRAS = (
    ("#8a6a2f", "#f8f3e8"),  # ámbar
    ("#6b3d5c", "#f4eaf1"),  # ciruela
    ("#2d6a6a", "#e6f3f3"),  # teal
    ("#8b3a32", "#f6ebe9"),  # rojo ladrillo
)
PALETA = ((YO_FG, YO_BG), (OTRA_FG, OTRA_BG)) + EXTRAS
NOMBRES_PALETA = (YO, OTRA, "ámbar", "ciruela", "teal", "rojo ladrillo")


def _norm(nombre):
    return " ".join(str(nombre or "").strip().lower().split())


def _hash_estable(s):
    h = 2166136261
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def indice_hablante(nombre):
    """0=Yo, 1=Otra persona, 2–5 extras. Estable para el mismo nombre."""
    n = _norm(nombre)
    if n in ("yo", "vos", "me", "mí", "mi"):
        return 0
    if n in ("otra persona", "otra persona 1", "otra", "el otro", "la otra"):
        return 1
    m = re.fullmatch(r"otra persona (\d+)", n)
    if m:
        k = int(m.group(1))
        if k <= 1:
            return 1
        return 2 + ((k - 2) % 4)
    if not n:
        return 1
    return 2 + (_hash_estable(n) % 4)


def color_hablante(nombre):
    i = indice_hablante(nombre)
    fg, bg = PALETA[i]
    return {
        "indice": i,
        "fg": fg,
        "bg": bg,
        "clase": f"habla-{i}",
        "nombre": NOMBRES_PALETA[i],
    }


def agrupar_intervenciones(segs):
    """Junta intervenciones consecutivas del mismo hablante."""
    out = []
    for s in segs or []:
        if not isinstance(s, dict):
            continue
        texto = " ".join(str(s.get("texto") or "").split())
        if not texto:
            continue
        quien = str(s.get("quien") or "").strip() or OTRA
        try:
            t = float(s.get("t") or 0)
        except (TypeError, ValueError):
            t = 0.0
        marca = str(s.get("marca") or "")
        if out and out[-1]["quien"] == quien:
            out[-1]["textos"].append(texto)
            out[-1]["texto"] = " ".join(out[-1]["textos"])
            continue
        out.append({
            "t": t,
            "marca": marca,
            "quien": quien,
            "texto": texto,
            "textos": [texto],
        })
    return out


def transcripcion_md(segs):
    """Markdown sin colores: **Yo:** texto, grupos separados por línea en blanco."""
    grupos = agrupar_intervenciones(segs)
    if not grupos:
        return "(sin transcripción)\n"
    lineas = []
    for g in grupos:
        lineas.append(f"**{g['quien']}:** {g['texto']}")
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def coincidencias(texto, q):
    """Lista de (inicio, fin) en el texto, sin distinguir mayúsculas."""
    t = texto or ""
    nq = " ".join(str(q or "").split())
    if not nq:
        return []
    low = t.lower()
    needle = nq.lower()
    out = []
    i = 0
    step = max(1, len(needle))
    while True:
        j = low.find(needle, i)
        if j < 0:
            break
        out.append((j, j + len(needle)))
        i = j + step
    return out


def siguiente_hit(hits, actual, direccion=1):
    """Índice del siguiente/anterior hit. actual puede ser None."""
    if not hits:
        return None
    if actual is None:
        return 0 if direccion >= 0 else len(hits) - 1
    nxt = int(actual) + (1 if direccion >= 0 else -1)
    if nxt >= len(hits):
        return 0
    if nxt < 0:
        return len(hits) - 1
    return nxt


def indice_marca(grupos, marca):
    """Índice del grupo cuya marca coincide (00:12 / 0:12). None si no hay."""
    q = str(marca or "").strip()
    if not q:
        return None
    qn = q.replace(".", ":")
    for i, g in enumerate(grupos or []):
        m = str(g.get("marca") or "").strip().replace(".", ":")
        if m == qn or m.lstrip("0") == qn.lstrip("0"):
            return i
        # 1:02 == 01:02
        try:
            def _segs(s):
                a, b = s.split(":")
                return int(a) * 60 + int(b)
            if _segs(m) == _segs(qn):
                return i
        except (ValueError, TypeError):
            pass
    return None


def transcripcion_plana(segs):
    """Texto para copiar toda la transcripción (con marcas discretas)."""
    grupos = agrupar_intervenciones(segs)
    lineas = []
    for g in grupos:
        marca = g.get("marca") or ""
        quien = g.get("quien") or ""
        texto = g.get("texto") or ""
        if marca:
            lineas.append(f"{marca} {quien}: {texto}".strip())
        else:
            lineas.append(f"{quien}: {texto}".strip())
    return "\n".join(lineas)


def contraste(fg, bg):
    """Contraste WCAG de dos hex #rrggbb."""

    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def lum(h):
        h = str(h).lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

    L1, L2 = lum(fg), lum(bg)
    hi, lo = max(L1, L2), min(L1, L2)
    return (hi + 0.05) / (lo + 0.05)


def css_hablantes():
    """Reglas CSS para barras, etiquetas y fondos suaves."""
    partes = []
    for i, (fg, bg) in enumerate(PALETA):
        partes.append(f"""
box.intervencion.habla-{i} {{
    background: {bg};
}}
box.barra-habla.habla-{i} {{
    background: {fg};
}}
label.quien-habla.habla-{i}, .quien-habla.habla-{i} {{
    color: {fg};
}}
""")
    return "\n".join(partes)
