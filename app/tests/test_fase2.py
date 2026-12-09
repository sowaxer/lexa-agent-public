"""Tests de la fase 2: grabador, transcripción, resumen, SQLite, cerebro.
Audio falso y LLM falso. Nunca micrófono real ni red.
"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402


def _entorno(tmp):
    p = entorno_falso(tmp)
    os.environ["FLOW_LEXA_FAKE_LLM"] = "1"
    os.environ["FLOW_LEXA_FAKE_ASR"] = "1"
    os.environ["FLOW_LEXA_FAKE_RECORD"] = "1"
    os.environ["FLOW_LEXA_SIN_PILDORA"] = "1"
    for k in (
        "FLOW_LEXA_ICS", "FLOW_LEXA_PLANTILLA", "FLOW_LEXA_PROVEEDOR",
        "FLOW_LEXA_MONITOR", "FLOW_LEXA_MIC",
        "FLOW_LEXA_PILDORA_PRUEBA", "FLOW_LEXA_PILDORA_DETENER", "FLOW_LEXA_BIN",
    ):
        os.environ.pop(k, None)
    cerebro = Path(tmp) / "cerebro"
    os.environ["FLOW_LEXA_CEREBRO"] = str(cerebro)
    rec = Path(tmp) / "recording_status"
    rec.write_text("false\n", encoding="utf-8")
    os.environ["FLOW_LEXA_RECORDING_STATUS"] = str(rec)
    run = Path(tmp) / "run"
    run.mkdir(parents=True, exist_ok=True)
    os.environ["XDG_RUNTIME_DIR"] = str(run)
    os.environ["VOZ_AVISO_LOG"] = str(Path(tmp) / "aviso.log")
    os.environ["VOZ_GASTO"] = str(p["gasto"])
    os.environ["VOZ_GASTO_HOY"] = os.environ.get("FLOW_LEXA_HOY", "2026-10-24")
    os.environ["VOZ_CONFIG"] = str(p["cfg"])
    p["cerebro"] = cerebro
    p["rec"] = rec
    p["run"] = run
    return p


def _uso_mes_sobre_presupuesto(p, usd_mes=61.0, dia="2026-10-24"):
    """Carga uso.jsonl del bot para que llm_permitido() bloquee (presupuesto 60 USD)."""
    uso = Path(p["bot_data"]) / "uso.jsonl"
    uso.write_text(
        json.dumps({
            "ts": f"{dia}T12:00:00",
            "modelo": "claude-haiku-4-5",
            "input_tokens": 1000,
            "output_tokens": 100,
            "usd": float(usd_mes),
            "usd_ok": True,
        }, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def test_transcribir_intercala_por_tiempo():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import transcribir
        segs = transcribir.intercalar([
            {"t": 12, "quien": "Yo", "texto": "te los mando"},
            {"t": 5, "quien": "Otra persona", "texto": "¿viste los papeles?"},
            {"t": 5.0, "quien": "Yo", "texto": "sí"},
            {"t": 0, "quien": "Otra persona", "texto": ""},
        ])
        assert [s["quien"] for s in segs] == ["Yo", "Otra persona", "Yo"]
        assert segs[0]["marca"] == "00:05"
        assert segs[-1]["marca"] == "00:12"
        assert segs[0]["texto"] == "sí"
        texto = transcribir.como_texto(segs)
        assert "Otra persona:" in texto and "Yo:" in texto


def test_transcribir_pistas_falsas_etiquetan_yo_y_otra():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import transcribir
        yo = Path(tmp) / "yo.wav"
        otra = Path(tmp) / "otra.wav"
        transcribir._wav_silencio(yo, 1.5)
        transcribir._wav_silencio(otra, 1.5)
        segs = transcribir.transcribir_llamada(yo, otra)
        quienes = {s["quien"] for s in segs}
        assert quienes == {"Yo", "Otra persona"}
        assert any("micrófono" in s["texto"] for s in segs)
        assert any("monitor" in s["texto"] for s in segs)


def test_resumen_fake_no_toca_red():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import resumen
        llamado = {"n": 0}
        orig = resumen._pedir

        def boom(*_a, **_k):
            llamado["n"] += 1
            raise AssertionError("no debía llamar a Anthropic")

        resumen._pedir = boom
        try:
            d = resumen.resumir("00:01 Yo: hola\n00:03 Otra persona: chau")
        finally:
            resumen._pedir = orig
        assert llamado["n"] == 0
        assert d["titulo"]
        assert d["tareas"]
        assert "resumen" in d


def test_resumen_respeta_tope():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        _uso_mes_sobre_presupuesto(p)
        os.environ["VOZ_GASTO"] = str(p["gasto"])
        os.environ["VOZ_GASTO_HOY"] = "2026-10-24"
        from flow_lexa import resumen
        assert resumen.permitir() is False
        d = resumen.resumir("texto de la llamada")
        assert "presupuesto" in d["resumen"].lower() or "tope" in d["resumen"].lower()
        assert d["tareas"] == []


def test_llamadas_sqlite_cerebro_y_borrar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import llamadas, transcribir
        yo = Path(tmp) / "audio" / "yo.wav"
        otra = Path(tmp) / "audio" / "otra.wav"
        transcribir._wav_silencio(yo, 0.5)
        transcribir._wav_silencio(otra, 0.5)
        lid = llamadas.guardar(
            titulo="Reunión con Ana",
            fecha="2026-10-24T17:30:00-04:00",
            duracion=34 * 60,
            resumen="Cierre del mes y próximos pasos.",
            tareas=[
                {"texto": "Entregar documentos", "responsable": "Yo"},
                "Confirmar el martes",
            ],
            decisiones=["Reunión el martes a las 10"],
            transcripcion=[
                {"t": 12, "marca": "00:12", "quien": "Otra persona", "texto": "¿viste?"},
                {"t": 18, "marca": "00:18", "quien": "Yo", "texto": "sí"},
            ],
            audio_yo=yo,
            audio_otra=otra,
        )
        assert lid > 0
        lista = llamadas.listar()
        assert lista[0]["titulo"] == "Reunión con Ana"
        assert len(lista[0]["tareas"]) == 2
        assert lista[0]["tareas"][0]["responsable"] == "Yo"
        assert lista[0]["tareas"][1]["responsable"] == ""
        assert llamadas.marcar_tarea(lista[0]["tareas"][0]["id"], True)
        nota = llamadas.nota_cerebro(lid)
        assert "Reunión con Ana" in nota
        assert "Cierre del mes" in nota
        assert "Entregar documentos" in nota
        assert "Yo" in nota
        assert "¿viste?" not in nota
        dest = llamadas.enviar_cerebro(lid)
        assert dest is not None
        assert dest.is_file()
        assert dest.parent == p["cerebro"] / "Inbox"
        cerebro_txt = dest.read_text(encoding="utf-8")
        assert "¿viste?" not in cerebro_txt
        local = yo.parent / "nota.md"
        assert local.is_file()
        local_txt = local.read_text(encoding="utf-8")
        assert "Cierre del mes" in local_txt
        assert "¿viste?" in local_txt
        assert yo.is_file() and otra.is_file()
        assert llamadas.borrar(lid) is True
        assert not yo.exists()
        assert not otra.exists()
        assert not local.exists()
        assert llamadas.obtener(lid) is None
        from flow_lexa import papelera
        items = papelera.listar()
        assert len(items) == 1
        assert items[0]["tipo"] == "llamada"
        dest = Path(items[0]["audio_dir"])
        assert (dest / "yo.wav").is_file()
        assert (dest / "otra.wav").is_file()
        assert (dest / "nota.md").is_file()
        db = p["data"] / "flow-lexa.db"
        assert stat.S_IMODE(db.stat().st_mode) == 0o600


def test_grabar_falso_crea_dos_wav_y_sqlite():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        os.environ["FLOW_LEXA_MAX_SEG"] = "1"
        from flow_lexa import grabador, llamadas
        assert grabador.cmd_grabar() == 0
        wavs = list(p["data"].glob("llamadas/*/*/*.wav"))
        nombres = sorted(x.name for x in wavs)
        assert "yo.wav" in nombres and "otra.wav" in nombres
        assert all(w.stat().st_size > 44 for w in wavs)
        lista = llamadas.listar()
        assert len(lista) == 1
        assert lista[0]["transcripcion"]
        quienes = {s["quien"] for s in lista[0]["transcripcion"]}
        assert "Yo" in quienes and "Otra persona" in quienes


def test_no_arranca_si_dictado():
    """Convivencia: dictado + llamada pueden coexistir (PipeWire).

    Antes se bloqueaba; ahora solo se bloquea otra llamada en curso.
    """
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        p["rec"].write_text("true\n", encoding="utf-8")
        from flow_lexa import grabador, llamadas
        assert grabador.dictado_grabando() is True
        # Permitido junto al dictado: arranca (fake) y deja una llamada.
        assert grabador.cmd_grabar() == 0
        assert len(llamadas.listar()) == 1


def test_un_solo_grabador_a_la_vez():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT)
        holder = subprocess.Popen(
            [sys.executable, "-c",
             "import time; from flow_lexa.grabador import adquirir_lock, soltar_lock\n"
             "fd = adquirir_lock()\n"
             "time.sleep(6)\n"
             "soltar_lock(fd)\n"],
            env=env, cwd=str(ROOT),
        )
        try:
            time.sleep(0.4)
            from flow_lexa import grabador, llamadas
            assert grabador.esta_grabando() is True
            assert grabador.cmd_grabar() == 1
            assert llamadas.listar() == []
        finally:
            holder.terminate()
            try:
                holder.wait(timeout=3)
            except subprocess.TimeoutExpired:
                holder.kill()


def test_no_arranca_solo_al_importar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import grabador  # noqa: F401
        assert grabador.esta_grabando() is False
        assert list(p["data"].glob("llamadas/**/*.wav")) == []


def test_resumen_no_imprime_key():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        env = Path(os.environ["FLOW_LEXA_VOZ_ENV"])
        env.write_text("LEXA_ANTHROPIC_KEY=SUPER-SECRETA-XYZ\n", encoding="utf-8")
        from flow_lexa import resumen
        import io
        from contextlib import redirect_stdout, redirect_stderr
        buf = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            resumen.resumir("hola")
        todo = buf.getvalue() + err.getvalue()
        assert "SUPER-SECRETA-XYZ" not in todo
        assert resumen._leer_key() == ""  # fake mode no lee


def test_cli_grabar_detener_help():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        env = dict(os.environ)
        r = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "flow-lexa"), "--help"],
            env=env, cwd=str(ROOT), timeout=10, capture_output=True, text=True,
        )
        assert r.returncode == 0
        assert "grabar" in r.stdout and "detener" in r.stdout
        assert "grabacion" in r.stdout
        r2 = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "flow-lexa"), "detener"],
            env=env, cwd=str(ROOT), timeout=10, capture_output=True, text=True,
        )
        assert r2.returncode == 1
