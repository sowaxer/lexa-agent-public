#!/usr/bin/env python3
"""Genera pruebas/t3-<menu>.json (reglas para pixeles.py) a partir de la geometría REAL de cada menú en --prueba.
Uso: python3 pruebas/gen_t3.py   (lo corre el autor; voz-test-menus solo verifica los JSON ya guardados)."""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(AQUI)))
os.environ["TZ"] = "UTC"
from barra import app, dibujo, estado as E, medidas as M, menus as MM, panel as P, widgets as W  # noqa: E402

VIDRIO, CLARO, LAV = [8, 8, 10], [242, 242, 244], [205, 190, 250]


def geometria(nombre):
    est = E.Estado(E.cargar_fixture("estado"))
    barra = dibujo.Barra(prueba=True)
    it = next((i for i in barra.items(est.copia()) if i.get("menu") == nombre), None)
    ahora = app.ahora_de(True)
    m = app.construir_menu(nombre, MM.fixture(nombre, ahora), True)
    pn = P.Panel(reduce=True)
    pn.abrir(nombre, dibujo.centro_x(it) if it else None, it["w"] if it else 0, (m.pw, m.ph))
    return m, it, pn.forma()


def reglas(nombre):
    m, it, (pw, ph, cx) = geometria(nombre)
    cx, ph = int(round(cx)), int(ph)
    a = int(round(cx - pw / 2))
    R = [
        {"nombre": f"{nombre}: dentro del panel, abajo ({cx},{M.YB + ph - 12}) es vidrio", "xy": [cx, M.YB + ph - 12], "rgb": VIDRIO, "tol": 6},
        {"nombre": f"{nombre}: bajo el panel ({cx},{M.YB + ph + 6}) no es vidrio", "xy": [cx, M.YB + ph + 6], "no_rgb": VIDRIO, "tol": 8},
        {"nombre": f"{nombre}: título del menú", "caja": [a + W.PAD_X, M.YB + W.PAD_ARRIBA, a + W.PAD_X + 220, M.YB + W.PAD_ARRIBA + 34], "brillo_min": 200, "cuenta_min": 30},
    ]
    if a - 30 > 0:
        R.append({"nombre": f"{nombre}: fuera del panel a la izquierda no es vidrio", "xy": [a - 30, M.YB + ph // 2], "no_rgb": VIDRIO, "tol": 8})
    # filas con texto (hasta 3): caja sobre el título de la fila
    n = 0
    for (y, h, _fn) in m.bloques:
        if h == W.FILA_H and n < 3 and nombre in ("hoy", "correo", "red", "audio", "apagar"):
            R.append({"nombre": f"{nombre}: fila {n + 1} con texto", "caja": [a + W.PAD_X + 60, M.YB + y, a + W.PAD_X + 330, M.YB + y + h], "brillo_min": 200, "cuenta_min": 30})
            n += 1
    if nombre == "calendario":
        R.append({"nombre": "calendario: filete cóncavo, (a-6, 82) vidrio", "xy": [a - 6, 82], "rgb": VIDRIO, "tol": 8})
        R.append({"nombre": "calendario: filete cóncavo, (a-6, 100) no vidrio", "xy": [a - 6, 100], "no_rgb": VIDRIO, "tol": 8})
        zs = {z["id"]: z for z in m.zonas(cx, 0)}
        zx, zy, zw, zh = zs["dia5"]["rect"]
        R.append({"nombre": "calendario: hoy (5) círculo claro de 45", "caja": [int(zx), int(zy), int(zx + zw), int(zy + zh)], "brillo_min": 40, "cuenta_min": 500})
        R.append({"nombre": "calendario: borde izq. del círculo de hoy es CLARO", "xy": [int(zx + zw / 2 - 18), int(zy + zh / 2 - 2)], "rgb": CLARO, "tol": 10})
        R.append({"nombre": "calendario: los días 3 y 4 NO tienen círculo", "xy": [int(zs["dia4"]["rect"][0] + zs["dia4"]["rect"][2] / 2 + 18), int(zy + zh / 2 - 2)], "rgb": VIDRIO, "tol": 6})
    if nombre in ("audio", "control"):
        z = m.zona("vol")
        zx, zy, zw, zh = z["rect"]
        R.append({"nombre": f"{nombre}: deslizador de volumen relleno al 30 % (CLARO)", "xy": [int(a + zx + zw * .3), int(M.YB + zy + zh / 2 + 8)], "rgb": CLARO, "tol": 10})
        R.append({"nombre": f"{nombre}: deslizador de volumen vacío al 90 % (no CLARO)", "xy": [int(a + zx + zw * .9), int(M.YB + zy + zh / 2 + 8)], "no_rgb": CLARO, "tol": 30})
    if nombre == "control":
        z = m.zona("wifi")
        R.append({"nombre": "control: tile Wi-Fi encendido (fondo lav suave ≠ vidrio)", "xy": [int(a + z["rect"][0] + z["rect"][2] - 12), int(M.YB + z["rect"][1] + 8)], "no_rgb": VIDRIO, "tol": 8})
    if nombre == "bateria":
        R.append({"nombre": "bateria: barra de carga con lav", "caja": [a + W.PAD_X, M.YB + 100, int(a + pw - W.PAD_X), M.YB + 240], "brillo_min": 200, "cuenta_min": 30})
    return {"reglas": R}


if __name__ == "__main__":
    for n in MM.NUEVOS:
        with open(os.path.join(AQUI, f"t3-{n}.json"), "w", encoding="utf-8") as f:
            json.dump(reglas(n), f, ensure_ascii=False, indent=1)
        print("t3-%s.json" % n)
