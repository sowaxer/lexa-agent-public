"""Elección del control vecino con flechas (geometría pura)."""
from flow_lexa.teclado import elegir


def test_elegir():
    actual = (0, 0, 100, 40)
    otros = [(120, 0, 100, 40), (0, 60, 100, 40), (120, 60, 100, 40), (0, 300, 100, 40)]
    assert elegir(actual, otros, "der") == 0
    assert elegir(actual, otros, "abajo") == 1
    assert elegir(actual, otros, "izq") is None
    assert elegir(actual, otros, "arriba") is None
    assert elegir((120, 60, 100, 40), otros[:2] + otros[3:], "izq") == 1
