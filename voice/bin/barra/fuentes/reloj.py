"""Reloj: hora y fecha, con el próximo disparo alineado al minuto siguiente (sin consultar en bucle)."""
import time

from .. import estado as E


def ahora(prueba=False):
    """(hora 'HH:MM', fecha 'jue 5 nov'). En prueba: reloj fijo 10:54 jue 5 nov 2026."""
    if prueba:
        return E.fecha_hora(E.RELOJ_PRUEBA)
    t = time.localtime()
    return E.fecha_hora((t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_wday))


def ms_al_proximo_minuto(t=None):
    """Milisegundos hasta el próximo minuto en punto (mín. 50 para no disparar dos veces)."""
    t = time.time() if t is None else t
    return max(50, int(round((60 - (t % 60)) * 1000)) + 20)


class Reloj:
    """schedule(ms, fn) lo da la app (GLib.timeout_add); aquí solo la lógica."""

    def __init__(self, emitir, programar, prueba=False):
        self.emitir, self.programar, self.prueba = emitir, programar, prueba

    def iniciar(self):
        self._tic()

    def _tic(self):
        h, f = ahora(self.prueba)
        self.emitir("hora", h)
        self.emitir("fecha", f)
        if not self.prueba:
            self.programar(ms_al_proximo_minuto(), self._tic)
