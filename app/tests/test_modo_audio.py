"""Reglas de convivencia dictado / llamada / Lexa (modo_audio)."""
import os
import tempfile
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


def test_llamada_y_dictado_juntos_ok():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import modo_audio as m
        pid = os.getpid()
        m.tomar(m.MODO_LLAMADA, pid=pid)
        ok, aviso = m.puede_tomar(m.MODO_DICTADO, pid=pid)
        assert ok and not aviso
        m.tomar(m.MODO_DICTADO, pid=pid)
        r = m.resumen_ui()
        assert "Grabando" in r["partes"] and "Dictando" in r["partes"]
        txt = m.texto_pildora_combo(65)
        assert "Dictando" in txt
        assert "Grabando" in txt


def test_dos_llamadas_imposible():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import modo_audio as m
        m.tomar(m.MODO_LLAMADA, pid=os.getpid())
        ok, aviso = m.puede_tomar(m.MODO_LLAMADA, pid=os.getpid() + 99)
        assert not ok
        assert "grabación" in aviso.lower() or "llamada" in aviso.lower()


def test_dos_dictados_imposible():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import modo_audio as m
        m.tomar(m.MODO_DICTADO, pid=os.getpid())
        ok, aviso = m.puede_tomar(m.MODO_DICTADO, pid=os.getpid() + 1)
        assert not ok
        assert "dictando" in aviso.lower()


def test_f12_espera_si_dictando():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import modo_audio as m
        assert m.POLITICA_F12_CON_DICTADO == "esperar"
        m.tomar(m.MODO_DICTADO, pid=os.getpid())
        ok, aviso = m.puede_tomar(m.MODO_LEXA, pid=os.getpid() + 1)
        assert not ok
        assert "dictando" in aviso.lower()
        # esperar con timeout corto mientras sigue dictando
        assert m.esperar_dictado(timeout_s=0.2) is False
        m.soltar(m.MODO_DICTADO)
        assert m.esperar_dictado(timeout_s=0.5) is True


def test_llamada_y_lexa_ok_con_marca():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import modo_audio as m
        pid = os.getpid()
        m.tomar(m.MODO_LLAMADA, pid=pid)
        ok, _a = m.puede_tomar(m.MODO_LEXA, pid=pid)
        assert ok
        m.tomar(m.MODO_LEXA, pid=pid, fase=m.FASE_ESCUCHANDO)
        t0 = time.time()
        m.marcar_lexa_en_llamada(t0, t0 + 1.5)
        marcas = m.marcas_lexa(desde=t0 - 1)
        assert marcas and marcas[-1]["fin"] >= t0
        r = m.resumen_ui()
        assert "Lexa escuchando" in r["partes"]
        m.actualizar_fase(m.FASE_PENSANDO, pid=pid)
        assert "pensando" in m.resumen_ui()["texto"].lower()


def test_limpia_lock_muerto_por_pid():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import modo_audio as m
        # PID inventado que no vive
        path = m.estado_path()
        path.write_text(
            '{"modos":{"dictado":{"pid":999999,"desde":1},"llamada":{"pid":%d,"desde":1}}}'
            % os.getpid(),
            encoding="utf-8",
        )
        data = m.limpiar_muertos()
        assert "dictado" not in data["modos"]
        assert "llamada" in data["modos"]


def test_lexa_estado_alineado_con_pildora():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import modo_audio as m, lexa, pildora
        m.tomar(m.MODO_LLAMADA, pid=os.getpid())
        m.tomar(m.MODO_DICTADO, pid=os.getpid())  # mismo pid ok en tests
        uni = m.resumen_ui()
        est = lexa.estado()
        assert "Grabando" in uni["partes"]
        # lexa.estado usa sync + resumen
        assert est["texto"]
        assert "Dictando" in est["texto"] or "Dictando" in uni["texto"]
        tp = pildora.texto_pildora(12, unificado=True)
        assert "Dictando" in tp or "Grabando" in tp
