"""Barra Lexa (GTK4 + gtk4-layer-shell + Cairo). Lógica pura (medidas, colores, forma, datos) separada de GTK.
Solo app.py toca GTK; todo lo demás se prueba sin pantalla (bin/voz-test-barra)."""
import os
import sys

# bin/ en el camino para reutilizar voz_isla (motor Cairo) y voz_estado sin modificarlos
BIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BIN not in sys.path:
    sys.path.insert(0, BIN)

__version__ = "t2"
