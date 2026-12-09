#!/usr/bin/env python3
"""Verificador de píxeles: pixeles.py <png> <esperado.json>. Sale 0 si todas las reglas pasan; si no, lista las que fallaron.
Reglas (coordenadas lógicas; el PNG debe ser 1920 de ancho, como `grim -s 1`):
  {"xy":[x,y],"rgb":[r,g,b],"tol":8}            el píxel está a <= tol de ese color (cada canal)
  {"xy":[x,y],"no_rgb":[r,g,b],"tol":8}         el píxel NO está a <= tol de ese color
  {"xy":[x,y],"mas_claro_que":[r,g,b],"min":15} cada canal supera al color en >= min
  {"caja":[x0,y0,x1,y1],"brillo_min":200,"cuenta_min":N}  >= N píxeles con brillo (promedio RGB) >= brillo_min
  {"xy":[x,y],"no_transparente":true}           alfa > 0 (si el PNG tiene alfa)
Los píxeles se leen como están en el PNG (RGB sin premultiplicar sobre negro, como lo vería un volcado de pantalla)."""
import json
import sys

import cairo


def cargar(ruta):
    sf = cairo.ImageSurface.create_from_png(ruta)
    sf.flush()
    w, h, st = sf.get_width(), sf.get_height(), sf.get_stride()
    return w, h, st, bytes(sf.get_data())


def pixel(img, x, y):
    """(r, g, b, a) del píxel; cairo guarda BGRA premultiplicado (little-endian): sobre fondo negro es el RGB visto."""
    w, h, st, d = img
    if not (0 <= x < w and 0 <= y < h):
        raise IndexError(f"({x},{y}) fuera de la imagen {w}x{h}")
    o = y * st + x * 4
    return d[o + 2], d[o + 1], d[o], d[o + 3]


def _cerca(a, b, tol):
    return all(abs(int(p) - int(q)) <= tol for p, q in zip(a[:3], b))


def evaluar(img, regla):
    """-> (ok, descripción)."""
    tol = regla.get("tol", 8)
    if "caja" in regla:
        x0, y0, x1, y1 = regla["caja"]
        minb, minc = regla.get("brillo_min", 200), regla.get("cuenta_min", 1)
        n = 0
        for y in range(y0, y1):
            for x in range(x0, x1):
                r, g, b, _ = pixel(img, x, y)
                if (r + g + b) / 3 >= minb:
                    n += 1
        return n >= minc, f"caja {regla['caja']}: {n} px con brillo >= {minb} (mín. {minc})"
    x, y = regla["xy"]
    px = pixel(img, x, y)
    if "rgb" in regla:
        return _cerca(px, regla["rgb"], tol), f"({x},{y}) = {list(px[:3])}, esperado {regla['rgb']} ±{tol}"
    if "no_rgb" in regla:
        return not _cerca(px, regla["no_rgb"], tol), f"({x},{y}) = {list(px[:3])}, debe ser distinto de {regla['no_rgb']} (±{tol})"
    if "mas_claro_que" in regla:
        m = regla.get("min", 15)
        ok = all(int(p) - int(q) >= m for p, q in zip(px[:3], regla["mas_claro_que"]))
        return ok, f"({x},{y}) = {list(px[:3])}, debe superar {regla['mas_claro_que']} en >= {m} por canal"
    if "no_transparente" in regla:
        return px[3] > 0, f"({x},{y}) alfa = {px[3]}"
    if "uno_de" in regla:   # vidrio o texto: cumple si está cerca de alguno
        ok = any(_cerca(px, c, tol) for c in regla["uno_de"])
        return ok, f"({x},{y}) = {list(px[:3])}, esperado uno de {regla['uno_de']} ±{tol}"
    return False, f"regla sin tipo conocido: {regla}"


def verificar(ruta_png, reglas):
    img = cargar(ruta_png)
    fallos = []
    for i, r in enumerate(reglas):
        try:
            ok, desc = evaluar(img, r)
        except IndexError as e:
            ok, desc = False, str(e)
        print(("✅ " if ok else "❌ ") + (r.get("nombre") or f"regla {i + 1}") + " — " + desc)
        if not ok:
            fallos.append(desc)
    return fallos


def main(argv):
    if len(argv) != 2:
        print("uso: pixeles.py <png> <esperado.json>", file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as f:
        reglas = json.load(f)
    reglas = reglas["reglas"] if isinstance(reglas, dict) else reglas
    fallos = verificar(argv[0], reglas)
    print(f"{len(reglas) - len(fallos)}/{len(reglas)} reglas OK")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
