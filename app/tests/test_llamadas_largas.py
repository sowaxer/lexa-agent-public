"""Llamadas largas: tope, disco, WAV incompleto, trozos, map-reduce. Fakes."""
import os
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


class DiscoFalso:
    def __init__(self, bytes_libres):
        self.bytes_libres = int(bytes_libres)

    def __call__(self, _path):
        class S:
            pass
        s = S()
        s.f_frsize = 4096
        s.f_bavail = max(0, self.bytes_libres // 4096)
        return s


class RelojFalso:
    def __init__(self, t=0.0):
        self.t = float(t)

    def __call__(self):
        return self.t

    def avanzar(self, s):
        self.t += float(s)


def test_motivo_corte_tope_y_disco():
    from flow_lexa import grabador
    assert grabador.motivo_corte(10, 0, 10 * 1024 ** 3) is None
    assert grabador.motivo_corte(3600, 3600, 10 * 1024 ** 3) == "tope"
    assert grabador.motivo_corte(10, 0, 100 * 1024 ** 2) == "disco"
    assert grabador.motivo_corte(10, 0, 2 * 1024 ** 3) is None


def test_espacio_libre_inyectable():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import grabador
        grabador.set_disco(DiscoFalso(800 * 1024 ** 2))
        try:
            n = grabador.espacio_libre()
            assert 700 * 1024 ** 2 < n < 900 * 1024 ** 2
        finally:
            grabador.set_disco(None)


def test_grabar_no_arranca_si_menos_de_500mb():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import grabador
        grabador.set_disco(DiscoFalso(200 * 1024 ** 2))
        try:
            assert grabador.grabar() == 1
        finally:
            grabador.set_disco(None)


def test_ajustes_horas_llamada():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ.pop("FLOW_LEXA_MAX_HORAS", None)
        os.environ.pop("FLOW_LEXA_AVISO_HORAS", None)
        os.environ.pop("FLOW_LEXA_MAX_SEG", None)
        from flow_lexa import ajustes
        assert ajustes.llamada_max_horas() == 4
        assert ajustes.llamada_aviso_horas() == 2
        ajustes.guardar("llamada_max_horas", "0")
        ajustes.guardar("llamada_aviso_horas", "3")
        assert ajustes.llamada_max_horas() == 0
        assert ajustes.llamada_aviso_horas() == 3


def test_pildora_texto_aviso_2h():
    from flow_lexa import pildora
    assert pildora.texto_pildora(10, 7200).startswith("Grabando")
    t = pildora.texto_pildora(7200, 7200)
    assert "Llevás 2 h grabando" in t
    t0, mx, av = pildora._parse_args(["--t0", "1", "--max-seg", "10", "--aviso-seg", "7200"])
    assert t0 == 1
    assert mx == 10
    assert av == 7200


def test_wav_incompleto_reparar_y_90min_cabecera():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import transcribir
        p = Path(tmp) / "roto.wav"
        transcribir._wav_silencio(p, 1.0)
        size = p.stat().st_size
        with open(p, "r+b") as f:
            f.seek(4)
            f.write(struct.pack("<I", 0xFFFFFFFF))
            f.seek(40)
            f.write(struct.pack("<I", 0xFFFFFFFF))
        assert transcribir.wav_incompleto(p)
        assert transcribir.reparar_cabecera_wav(p)
        assert not transcribir.wav_incompleto(p)
        assert abs(transcribir.duracion_wav(p) - 1.0) < 0.05
        assert p.stat().st_size == size
        cab = Path(tmp) / "90min.wav"
        transcribir.wav_solo_cabecera(cab, 90 * 60)
        assert cab.stat().st_size == 44
        assert abs(transcribir.duracion_wav(cab) - 90 * 60) < 1.0


def test_transcribir_progreso_90min_sin_gb():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import transcribir
        cab = Path(tmp) / "90.wav"
        transcribir.wav_solo_cabecera(cab, 90 * 60)
        seen = []

        def prog(hecho, total):
            seen.append((hecho, total))

        segs = transcribir.transcribir_pista(cab, transcribir.YO, progreso=prog)
        assert segs
        assert seen
        totales = {t for _h, t in seen}
        assert 90 in totales
        assert any(h >= 12 for h, _t in seen) or seen[-1][0] == 90
        txt = transcribir.texto_progreso({"fase": "transcribiendo", "hecho_min": 12, "total_min": 80})
        assert txt == "Transcribiendo 12 de 80 min"


def test_partir_wav_por_partes_pequenas():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import transcribir
        p = Path(tmp) / "3s.wav"
        transcribir._wav_silencio(p, 3.0)
        trozos = list(transcribir.partir_wav(p, 1.0))
        assert len(trozos) == 3
        for off, t in trozos:
            assert t.is_file()
            assert t.stat().st_size < 100_000
            t.unlink()


def test_recuperar_wav_huerfano_queda_interrumpida():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import grabador, llamadas, transcribir
        carpeta = Path(p["data"]) / "llamadas" / "2026-10-24" / "101500"
        carpeta.mkdir(parents=True, exist_ok=True)
        yo = carpeta / "yo.wav"
        otra = carpeta / "otra.wav"
        transcribir._wav_silencio(yo, 1.2)
        transcribir._wav_tono(otra, 1.2)
        with open(yo, "r+b") as f:
            f.seek(4)
            f.write(b"\xff\xff\xff\xff")
        assert transcribir.wav_incompleto(yo)
        lids = grabador.recuperar_incompletas()
        assert lids
        d = llamadas.obtener(lids[-1])
        assert d["estado"] == "interrumpida"
        assert d["subtitulo"] == "Interrumpida"
        assert not transcribir.wav_incompleto(yo)
        lid2 = grabador.procesar_incompleta(d["id"])
        d2 = llamadas.obtener(lid2)
        assert d2["estado"] == ""
        assert d2.get("transcripcion")


def test_stale_transcribiendo_pasa_a_interrumpida():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import grabador, llamadas
        lid = llamadas.guardar(
            titulo="Cortada", fecha="2026-10-24T10:00:00",
            duracion=30, estado="transcribiendo",
        )
        grabador.recuperar_incompletas()
        d = llamadas.obtener(lid)
        assert d["estado"] == "interrumpida"


def test_resumen_map_reduce_y_aviso_005():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import resumen
        corto = "hola " * 20
        assert resumen.estimado_usd(corto) == resumen.usd_turno()
        largo = ("minuto de la reunión. " * 4000)
        assert len(largo) > resumen.UMBRAL_LARGO
        os.environ["FLOW_LEXA_USD_TURNO"] = "0.02"
        try:
            est = resumen.estimado_usd(largo)
            assert est > 0.05
            assert resumen.necesita_confirmar(largo)
            r = resumen.resumir(largo)
            assert r.get("pide_confirmar") is True
            assert "0,05" in (r.get("resumen") or "") or "0.05" in (r.get("resumen") or "")
            r2 = resumen.resumir(largo, confirmar_usd=True)
            assert r2.get("ok") is True
            assert not r2.get("pide_confirmar")
        finally:
            os.environ.pop("FLOW_LEXA_USD_TURNO", None)


def test_muestras_wav_no_lee_mas_de_60s():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import grabador, transcribir
        p = Path(tmp) / "90.wav"
        transcribir.wav_solo_cabecera(p, 90 * 60)
        m = grabador._muestras_wav(p, max_seg=2)
        assert len(m) == 0  # cabecera sola, sin PCM
        p2 = Path(tmp) / "3s.wav"
        transcribir._wav_silencio(p2, 3.0)
        m2 = grabador._muestras_wav(p2, max_seg=1)
        assert 0 < len(m2) <= 16000 + 100


def test_esperar_corta_por_disco_con_reloj_falso():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_SIN_PILDORA"] = "1"
        from flow_lexa import grabador
        disco = DiscoFalso(100 * 1024 ** 2)
        grabador.set_disco(disco)
        reloj = RelojFalso(0)
        grabador.set_reloj(reloj)
        parar = threading.Event()
        t0 = 0.0
        try:
            th = threading.Thread(
                target=grabador._esperar,
                args=(parar, t0, 0),
                kwargs={"con_pildora": False},
                daemon=True,
            )
            th.start()
            th.join(timeout=2)
            assert parar.is_set()
        finally:
            grabador.set_disco(None)
            grabador.set_reloj(None)


def test_detalle_muestra_tamano_y_duracion():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import llamadas, transcribir
        from flow_lexa.util import formatear_bytes, formatear_duracion
        yo = Path(p["data"]) / "yo.wav"
        transcribir._wav_silencio(yo, 2.0)
        lid = llamadas.guardar(
            titulo="Larga", fecha="2026-10-24T10:00:00",
            duracion=5400, audio_yo=yo,
        )
        d = llamadas.obtener(lid)
        assert d["bytes"] == yo.stat().st_size
        assert "MB" in formatear_bytes(d["bytes"]) or "KB" in formatear_bytes(d["bytes"])
        assert formatear_duracion(5400) == "90 min"
        assert "h" in formatear_duracion(7200)
