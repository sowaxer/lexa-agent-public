"""Formato del texto de las respuestas: párrafos y tabla corta (markdown) para charla, ojos y la isla/tarjeta."""
import re


def es_fila(linea):
    l = linea.strip()
    return l.count("|") >= 2 or (l.startswith("|") and len(l) > 1)


def _es_raya(celdas):
    return bool(celdas) and all(re.fullmatch(r":?-{2,}:?", c) or not c for c in celdas) and any(celdas)


def _celdas(linea):
    l = linea.strip()
    if l.startswith("|"):
        l = l[1:]
    if l.endswith("|"):
        l = l[:-1]
    return [c.strip() for c in l.split("|")]


def compactar(texto):
    """Saca los restos de markdown (* _ ` #) y deja párrafos separados por una línea en blanco; las filas de
    tabla siguen una por línea; lo demás de cada párrafo va en un solo renglón."""
    t = re.sub(r"[*_`#]+", "", (texto or "").replace("\r", ""))
    bloques = []
    for b in re.split(r"\n\s*\n", t):
        out, suelto = [], []
        for l in b.split("\n"):
            if es_fila(l):
                if suelto:
                    out.append(" ".join(" ".join(suelto).split()))
                    suelto = []
                out.append(" ".join(l.split()))
            elif l.strip():
                suelto.append(l.strip())
        if suelto:
            out.append(" ".join(" ".join(suelto).split()))
        if out:
            bloques.append("\n".join(out))
    return "\n\n".join(bloques)


def recortar(texto, maximo):
    """Hasta `maximo` caracteres, cortado en una oración completa."""
    if len(texto) <= maximo:
        return texto
    corte = texto[:maximo]
    fin = max(corte.rfind(s) for s in (". ", "! ", "? ", "… ", ".\n", "!\n", "?\n"))
    return corte[:fin + 1] if fin > 0 else corte.rsplit(" ", 1)[0] + "…"


def tabla_alineada(texto):
    """Para mostrar: cada tabla markdown pasa a columnas alineadas con espacios, sin | ni ---. Sin dibujo de tabla."""
    lineas, salida, i = (texto or "").split("\n"), [], 0
    while i < len(lineas):
        if not es_fila(lineas[i]):
            salida.append(lineas[i])
            i += 1
            continue
        j = i
        while j < len(lineas) and es_fila(lineas[j]):
            j += 1
        filas = [c for c in (_celdas(l) for l in lineas[i:j]) if not _es_raya(c)]
        n = max((len(f) for f in filas), default=0)
        filas = [f + [""] * (n - len(f)) for f in filas]
        anchos = [max(len(f[k]) for f in filas) for k in range(n)]
        for f in filas:
            salida.append("   ".join(c.ljust(anchos[k]) for k, c in enumerate(f)).rstrip())
        i = j
    return "\n".join(salida)


def texto_visible(texto):
    """Lo que se dibuja en la isla/tarjeta: tabla alineada y saltos de párrafo conservados."""
    return tabla_alineada(texto)


def bloques_visibles(texto):
    """[(tipo, texto)]: 'p' párrafo, 'tabla' tabla ya alineada (sin | ni ---). Para dibujar con espacio entre bloques."""
    salida = []
    for b in re.split(r"\n\s*\n", (texto or "").strip()):
        if not b.strip():
            continue
        lineas = b.split("\n")
        grupo, tipo = [], None
        for l in lineas + [None]:
            t = None if l is None else ("tabla" if es_fila(l) else "p")
            if grupo and t != tipo:
                salida.append((tipo, tabla_alineada("\n".join(grupo)) if tipo == "tabla" else "\n".join(grupo)))
                grupo = []
            if l is not None:
                grupo.append(l)
                tipo = t
    return salida
