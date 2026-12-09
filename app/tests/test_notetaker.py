"""Bugs del notetaker: pista del sistema, pistas idénticas, transcripción vacía, píldora aparte."""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


def test_cmd_pista_sistema_capture_sink():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_MONITOR"] = "alsa_output.pci-sink"
        from flow_lexa import grabador
        sink = grabador.sink_default()
        assert sink == "alsa_output.pci-sink"
        cmd = grabador._cmd_pista("/tmp/otra.wav", sink, capture_sink=True)
        joined = " ".join(cmd)
        assert "-P" in cmd
        assert "stream.capture.sink=true" in joined
        assert "--target" in cmd
        assert "alsa_output.pci-sink" in cmd
        assert "alsa_output.pci-sink.monitor" not in joined
        cmd_mic = grabador._cmd_pista("/tmp/yo.wav", None, capture_sink=False)
        assert "capture.sink" not in " ".join(cmd_mic)
        assert "--target" not in cmd_mic
        os.environ["FLOW_LEXA_MONITOR"] = "alsa_output.pci-sink.monitor"
        assert grabador.sink_default() == "alsa_output.pci-sink"


def test_pistas_identicas_detecta_mismo_audio():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import grabador, transcribir
        a = Path(tmp) / "a.wav"
        b = Path(tmp) / "b.wav"
        c = Path(tmp) / "c.wav"
        transcribir._wav_tono(a, 0.4, hz=440)
        shutil.copy2(a, b)
        transcribir._wav_silencio(c, 0.4)
        assert grabador.pistas_identicas(a, b) is True
        assert grabador.pistas_identicas(a, c) is False
        assert grabador.rms_wav(a) > grabador.UMBRAL_RMS_VOZ
        assert grabador.rms_wav(c) < grabador.UMBRAL_RMS_VOZ


def test_pistas_identicas_aviso_en_resumen_sin_duplicar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_RESUMIR_AUTO"] = "1"
        from flow_lexa import grabador, llamadas, transcribir
        carpeta = Path(tmp) / "ses"
        carpeta.mkdir()
        yo = carpeta / "yo.wav"
        otra = carpeta / "otra.wav"
        transcribir._wav_tono(yo, 0.4, hz=440)
        shutil.copy2(yo, otra)
        lid = grabador._procesar({
            "dir": carpeta,
            "yo": yo,
            "otra": otra,
            "inicio_iso": "2026-10-24T10:00:00-04:00",
            "duracion": 1,
        })
        d = llamadas.obtener(lid)
        assert grabador.AVISO_PISTAS in (d["resumen"] or "").lower()
        quienes = [s["quien"] for s in d["transcripcion"]]
        assert "Otra persona" not in quienes
        assert "Yo" in quienes


def test_sin_resumen_auto_no_manda_nada_a_la_ia():
    """Por defecto la llamada queda transcripta y nada sale a la IA hasta tocar «Resumir con Lexa»."""
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ.pop("FLOW_LEXA_RESUMIR_AUTO", None)
        from flow_lexa import grabador, llamadas, resumen, transcribir
        llamados = []
        orig = resumen.resumir
        resumen.resumir = lambda *a, **k: llamados.append(a) or {"ok": True}
        try:
            carpeta = Path(tmp) / "ses"
            carpeta.mkdir()
            yo = carpeta / "yo.wav"
            otra = carpeta / "otra.wav"
            transcribir._wav_tono(yo, 0.4, hz=440)
            transcribir._wav_tono(otra, 0.4, hz=660)
            lid = grabador._procesar({
                "dir": carpeta, "yo": yo, "otra": otra,
                "inicio_iso": "2026-10-24T10:00:00-04:00", "duracion": 1,
            })
        finally:
            resumen.resumir = orig
        d = llamadas.obtener(lid)
        assert llamados == []
        assert (d["resumen"] or "") == ""
        assert d["transcripcion"]
        assert (d.get("estado") or "") == ""


def test_transcripcion_vacia_aviso():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import resumen
        d = resumen.resumir("")
        assert d["ok"] is False
        assert d["resumen"] == resumen.AVISO_SIN_VOZ
        assert "no tuvo texto" not in (d["resumen"] or "").lower()
        d2 = resumen.resumir("   ")
        assert d2["resumen"] == resumen.AVISO_SIN_VOZ


def test_pildora_proceso_aparte_detener_crea_stop():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import grabador, pildora
        cmd = grabador._cmd_pildora(12.5, max_seg=6)
        assert "pildora" in cmd
        assert "--t0" in cmd
        assert "12.5" in cmd
        assert cmd[0] == sys.executable
        assert not grabador.stop_path().is_file()
        assert pildora.detener() is True
        assert grabador.stop_path().is_file()
        grabador.stop_path().unlink()
        env = dict(os.environ)
        env["FLOW_LEXA_PILDORA_PRUEBA"] = "1"
        env.pop("FLOW_LEXA_PILDORA_DETENER", None)
        r = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "flow-lexa"), "pildora", "--t0", "1.25"],
            env=env, cwd=str(ROOT), timeout=10, capture_output=True, text=True,
        )
        assert r.returncode == 0
        assert "pildora" in r.stdout
        assert not grabador.stop_path().is_file()
        env["FLOW_LEXA_PILDORA_PRUEBA"] = "detener"
        r2 = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "flow-lexa"), "pildora", "--t0", "1.25"],
            env=env, cwd=str(ROOT), timeout=10, capture_output=True, text=True,
        )
        assert r2.returncode == 0
        assert grabador.stop_path().is_file()
        r3 = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "flow-lexa"), "--help"],
            env=env, cwd=str(ROOT), timeout=10, capture_output=True, text=True,
        )
        assert r3.returncode == 0
        assert "pildora" in r3.stdout


def test_esperar_pildora_muere_no_corta_y_detener_si():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ.pop("FLOW_LEXA_SIN_PILDORA", None)
        os.environ["FLOW_LEXA_PILDORA_PRUEBA"] = "1"
        os.environ.pop("FLOW_LEXA_PILDORA_DETENER", None)
        from flow_lexa import grabador
        parar = threading.Event()
        t0 = time.monotonic()
        grabador._esperar(parar, t0, 0.7, con_pildora=True)
        elapsed = time.monotonic() - t0
        assert elapsed >= 0.45
        assert parar.is_set()
        try:
            grabador.stop_path().unlink()
        except OSError:
            pass
        os.environ["FLOW_LEXA_PILDORA_PRUEBA"] = "detener"
        parar2 = threading.Event()
        t1 = time.monotonic()
        grabador._esperar(parar2, t1, 5.0, con_pildora=True)
        elapsed2 = time.monotonic() - t1
        assert parar2.is_set()
        assert elapsed2 < 2.0
        assert grabador.stop_path().is_file()
