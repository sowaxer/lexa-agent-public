"""Papelera y deshacer: fakes, tmpdir, reloj falso. Nunca toca datos reales."""
import datetime
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402

T0 = datetime.datetime(2026, 10, 24, 12, 0, 0, tzinfo=datetime.timezone.utc)


def test_borrar_llamada_va_a_papelera_con_audio():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import llamadas, papelera, transcribir
        yo = Path(tmp) / "audio" / "yo.wav"
        otra = Path(tmp) / "audio" / "otra.wav"
        transcribir._wav_silencio(yo, 0.3)
        transcribir._wav_silencio(otra, 0.3)
        lid = llamadas.guardar(
            titulo="Cierre con Ana",
            fecha="2026-10-24T17:30:00-04:00",
            duracion=90,
            resumen="Hablamos del mes.",
            tareas=[{"texto": "Mandar papeles", "hecha": 1, "responsable": "Yo"}],
            plantilla="cliente",
            audio_yo=yo,
            audio_otra=otra,
        )
        llamadas.guardar_nota_local(lid)
        pid = papelera.tirar_llamada(lid, ahora=T0)
        assert pid
        assert llamadas.obtener(lid) is None
        assert llamadas.listar() == []
        assert not yo.exists()
        items = papelera.listar(ahora=T0)
        assert len(items) == 1
        assert items[0]["tipo"] == "llamada"
        assert items[0]["titulo"] == "Cierre con Ana"
        dest = Path(items[0]["audio_dir"])
        assert dest.is_dir()
        assert dest.parent == p["data"] / "papelera"
        assert (dest / "yo.wav").is_file()
        assert (dest / "otra.wav").is_file()
        assert (dest / "nota.md").is_file()
        assert items[0]["dias_restantes"] == 7
        assert "7 días" in items[0]["plazo"]


def test_deshacer_restaura_llamada_tareas_plantilla_audio():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, papelera, transcribir
        yo = Path(tmp) / "sesion" / "yo.wav"
        transcribir._wav_silencio(yo, 0.2)
        lid = llamadas.guardar(
            titulo="Standup",
            fecha="2026-10-23T11:00:00-04:00",
            duracion=12,
            resumen="Corto.",
            tareas=[
                {"texto": "Subir el PR", "hecha": 1, "responsable": "Yo"},
                {"texto": "Avisar a Ana", "hecha": 0, "responsable": "Ana"},
            ],
            plantilla="reunion",
            audio_yo=yo,
        )
        orig = str(yo)
        pid = papelera.tirar_llamada(lid, ahora=T0)
        assert papelera.restaurar(pid) is True
        d = llamadas.obtener(lid)
        assert d is not None
        assert d["titulo"] == "Standup"
        assert d["plantilla"] == "reunion"
        assert d["tareas"][0]["texto"] == "Subir el PR"
        assert d["tareas"][0]["hecha"] == 1
        assert d["tareas"][1]["hecha"] == 0
        assert Path(d["audio_yo"]).is_file()
        assert Path(d["audio_yo"]).stat().st_size > 44
        assert Path(orig).is_file()
        assert papelera.listar() == []


def test_historial_oculto_no_escribe_jsonl():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        lineas = [
            {"fecha": "2026-10-22T10:00:00-04:00", "app": "kitty", "texto": "hola mundo"},
            {"fecha": "2026-10-24T12:00:00-04:00", "app": "discord", "texto": "abrí Gmail"},
        ]
        Path(p["hist"]).write_text(
            "".join(json.dumps(f, ensure_ascii=False) + "\n" for f in lineas),
            encoding="utf-8",
        )
        crudo = p["hist"].read_text(encoding="utf-8")
        mt = p["hist"].stat().st_mtime_ns
        from flow_lexa import historial, papelera
        todos = historial.leer()
        assert len(todos) == 2
        pid = papelera.tirar_historial(todos[0], ahora=T0)
        assert pid
        assert p["hist"].read_text(encoding="utf-8") == crudo
        assert p["hist"].stat().st_mtime_ns == mt
        queda = historial.leer()
        assert [e["texto"] for e in queda] == ["hola mundo"]
        assert papelera.restaurar(pid) is True
        assert [e["texto"] for e in historial.leer()] == ["abrí Gmail", "hola mundo"]
        assert p["hist"].read_text(encoding="utf-8") == crudo


def test_snippets_estilos_diccionario_deshacer():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        p["hw"].write_text(json.dumps({
            "transcription_backend": "onnx-asr",
            "word_overrides": {"clod": "Claude", "lexa": "Lexa"},
        }, indent=2) + "\n", encoding="utf-8")
        from flow_lexa import diccionario, papelera, store
        sid = store.agregar_snippet("firma", "Saludos,\nNombre")
        eid = store.agregar_estilo("class:foo", "mail")
        pid_s = papelera.tirar_snippet(sid, ahora=T0)
        pid_e = papelera.tirar_estilo(eid, ahora=T0)
        pid_d = papelera.tirar_diccionario("clod", ahora=T0)
        assert store.listar_snippets() == []
        assert all(r["patron"] != "class:foo" for r in store.listar_estilos())
        assert ("clod", "Claude") not in diccionario.leer()
        assert Path(str(p["hw"]) + ".bak").is_file()
        assert papelera.restaurar(pid_s)
        assert papelera.restaurar(pid_e)
        assert papelera.restaurar(pid_d)
        assert store.listar_snippets()[0]["trigger"] == "firma"
        assert any(r["patron"] == "class:foo" for r in store.listar_estilos())
        assert ("clod", "Claude") in diccionario.leer()


def test_purga_a_los_7_dias_no_a_los_6d23h():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, papelera, transcribir
        yo = Path(tmp) / "a" / "yo.wav"
        transcribir._wav_silencio(yo, 0.2)
        lid = llamadas.guardar(
            titulo="Vieja", fecha="2026-10-01T10:00:00", duracion=5,
            audio_yo=yo,
        )
        pid = papelera.tirar_llamada(lid, ahora=T0)
        dest = Path(papelera.obtener(pid)["audio_dir"])
        assert dest.is_dir()
        t6 = T0 + datetime.timedelta(days=6, hours=23)
        assert papelera.purgar(ahora=t6) == 0
        assert papelera.obtener(pid) is not None
        assert dest.is_dir()
        t7 = T0 + datetime.timedelta(days=7)
        assert papelera.purgar(ahora=t7) == 1
        assert papelera.obtener(pid) is None
        assert not dest.exists()
        assert llamadas.obtener(lid) is None


def test_vaciar_papelera():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        from flow_lexa import papelera, store
        sid = store.agregar_snippet("x", "y")
        papelera.tirar_snippet(sid, ahora=T0)
        assert papelera.listar()
        assert papelera.vaciar() == 1
        assert papelera.listar() == []


def test_seguridad_rutas_no_sigue_symlinks():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        from flow_lexa import papelera, store
        victima = Path(tmp) / "fuera" / "secreto.txt"
        victima.parent.mkdir(parents=True)
        victima.write_text("no borrar", encoding="utf-8")
        sid = store.agregar_snippet("a", "b")
        pid = papelera.tirar_snippet(sid, ahora=T0)
        raiz = p["data"] / "papelera"
        carpeta = raiz / str(pid)
        carpeta.mkdir(parents=True, exist_ok=True)
        enlace = carpeta / "link.txt"
        os.symlink(str(victima), str(enlace))
        from flow_lexa.store import conectar
        with conectar() as conn:
            conn.execute(
                "UPDATE papelera SET audio_dir = ? WHERE id = ?",
                (str(carpeta), pid),
            )
            conn.commit()
        assert papelera.eliminar_para_siempre(pid) is True
        assert victima.is_file()
        assert victima.read_text(encoding="utf-8") == "no borrar"
        assert not enlace.exists()

        sid2 = store.agregar_snippet("c", "d")
        pid2 = papelera.tirar_snippet(sid2, ahora=T0)
        trampolín = raiz / str(pid2)
        if trampolín.exists():
            trampolín.rmdir()
        os.symlink(str(victima.parent), str(trampolín))
        with conectar() as conn:
            conn.execute(
                "UPDATE papelera SET audio_dir = ? WHERE id = ?",
                (str(trampolín), pid2),
            )
            conn.commit()
        papelera.eliminar_para_siempre(pid2)
        assert victima.is_file()
        assert victima.read_text(encoding="utf-8") == "no borrar"


def test_migracion_no_toca_llamadas_viejas():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import llamadas, papelera, store
        lid = llamadas.guardar(
            titulo="Sigue ahí", fecha="2026-10-20T10:00:00", duracion=3,
        )
        conn = store.conectar()
        tablas = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
        conn.close()
        assert "papelera" in tablas
        assert llamadas.obtener(lid)["titulo"] == "Sigue ahí"
        assert papelera.listar() == []
        db = p["data"] / "flow-lexa.db"
        assert stat.S_IMODE(db.stat().st_mode) == 0o600


def test_historial_permanente_sigue_oculto():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        Path(p["hist"]).write_text(
            json.dumps({"fecha": "2026-10-24T12:00:00", "app": "a", "texto": "secreto"}) + "\n",
            encoding="utf-8",
        )
        from flow_lexa import historial, papelera
        e = historial.leer()[0]
        pid = papelera.tirar_historial(e, ahora=T0)
        assert papelera.eliminar_para_siempre(pid) is True
        assert historial.leer() == []
        assert "secreto" in p["hist"].read_text(encoding="utf-8")
        assert papelera.listar() == []


def test_ui_papelera_deshacer_y_constante():
    from flow_lexa import css, papelera
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8") + (ROOT / "flow_lexa" / "textos.py").read_text(encoding="utf-8")
    assert papelera.PAPELERA_DIAS == 7
    assert papelera.UNDO_MS == 8000
    from flow_lexa import textos as tx
    # Papelera vive dentro de Ajustes (alias CLI/voz sigue andando)
    from flow_lexa import nav
    assert nav.resolver("papelera") == ("ajustes", "papelera")
    assert any(c == "ajustes" and t == "Ajustes" for c, t, _i in tx.NAV_PIE)
    assert "Borrado ·" in src
    assert "Deshacer" in src
    assert "timeout_add(papelera.UNDO_MS" in src
    assert "timeout_add_seconds(3600" in src
    assert "KEY_z" in src
    assert "PAPELERA_DIAS" in src
    assert "_pag_papelera" in src
    assert tx.PAPELERA_VACIAR_LARGO == "Vaciar papelera"
    assert "tx.PAPELERA_VACIAR_LARGO" in src or "Vaciar papelera" in src
    assert "Eliminar para siempre" in src or "tx.PAPELERA_ELIMINAR_SIEMPRE" in src
    assert tx.PAPELERA_VACIA_DET.startswith("La papelera está vacía")
    assert "tx.PAPELERA_VACIA_DET" in src or "La papelera está vacía" in src
    assert "box.aviso-deshacer" in css.CSS
    assert "FLOW_LEXA_MOSTRAR_DESHACER" in src
