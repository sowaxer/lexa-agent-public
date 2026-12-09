"""J9: export snippets/estilos, grabación rápida, sin Ollama, nav, 1.2.0."""
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402


def test_export_snippets_estilos_formato_600_atomico():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        from flow_lexa import export_dictado, store
        store.agregar_snippet("mi firma", "Saludos,\nNombre")
        store.agregar_estilo("class:thunderbird", "mail")
        d = Path(p["data"]) / "export"
        sn = json.loads((d / "snippets.json").read_text(encoding="utf-8"))
        es = json.loads((d / "estilos.json").read_text(encoding="utf-8"))
        assert sn[0] == {
            "disparador": "mi firma",
            "texto": "Saludos,\nNombre",
            "activo": True,
        }
        assert {"patron": "class:thunderbird", "estilo": "mail"} in es
        assert es[0]["patron"] and es[0]["estilo"]
        assert stat.S_IMODE((d / "snippets.json").stat().st_mode) == 0o600
        assert stat.S_IMODE((d / "estilos.json").stat().st_mode) == 0o600
        assert not (d / "snippets.json.tmp").exists()
        store.borrar_snippet(store.listar_snippets()[0]["id"])
        sn2 = json.loads((d / "snippets.json").read_text(encoding="utf-8"))
        assert sn2 == []
        export_dictado.exportar_todo()
        assert (d / "estilos.json").is_file()


def test_simular_frase_exacto_pega_y_estilo():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        from flow_lexa import export_dictado, store
        store.agregar_snippet("mi firma", "Saludos,\nNombre")
        r = export_dictado.simular_frase("pegá mi firma")
        assert r["exacto"] is True
        assert r["texto"] == "Saludos,\nNombre"
        r2 = export_dictado.simular_frase("mandale mi firma a Ana")
        assert "Saludos" in r2["texto"]
        assert "Ana" in r2["texto"]
        est = export_dictado.elegir_estilo(clase="thunderbird", titulo="")
        assert est == "mail"
        est2 = export_dictado.elegir_estilo(clase="otra", titulo="nvim")
        assert est2 == "codigo"


def test_papelera_reexporta_al_restaurar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        from flow_lexa import papelera, store
        sid = store.agregar_snippet("firma", "Hola")
        d = Path(p["data"]) / "export" / "snippets.json"
        pid = papelera.tirar_snippet(sid)
        assert json.loads(d.read_text(encoding="utf-8")) == []
        papelera.restaurar(pid)
        sn = json.loads(d.read_text(encoding="utf-8"))
        assert sn[0]["disparador"] == "firma"


def test_grabacion_alterna_y_no_arranca_si_dictado():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        from flow_lexa import grabador
        grabador._ultimos_avisos.clear()
        assert grabador.cmd_grabacion() == 0
        assert grabador.AVISO_TARJETA_GRABANDO in grabador._ultimos_avisos
        grabador._ultimos_avisos.clear()
        orig = grabador.esta_grabando
        orig_det = grabador.cmd_detener
        grabador.esta_grabando = lambda: True
        det = {"n": 0}

        def fake_det():
            det["n"] += 1
            return 0

        grabador.cmd_detener = fake_det
        try:
            assert grabador.cmd_grabacion() == 0
            assert det["n"] == 1
            assert grabador._ultimos_avisos[-1] == grabador.AVISO_TARJETA_PROCESANDO
        finally:
            grabador.esta_grabando = orig
            grabador.cmd_detener = orig_det
        # Dictado + llamada: permitido (convivencia). Solo bloquea 2ª llamada.
        Path(os.environ["FLOW_LEXA_RECORDING_STATUS"]).write_text(
            "true\n", encoding="utf-8"
        )
        grabador._ultimos_avisos.clear()
        assert grabador.cmd_grabacion() == 0
        assert grabador.AVISO_TARJETA_GRABANDO in grabador._ultimos_avisos
        assert p  # entorno vivo


def test_nav_orden_y_probar_en_ui():
    from flow_lexa import textos as tx
    from flow_lexa.motion import PAGINAS_ORDEN
    nav = [c for c, _t, _i in tx.NAV]
    pie = [c for c, _t, _i in tx.NAV_PIE]
    assert nav == [
        "inicio", "lexa", "agenda", "grabaciones", "dictado",
    ]
    assert pie == ["ajustes"]
    assert PAGINAS_ORDEN == tuple(nav + pie)
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "SNIP_USA" in src and "ESTILOS_USA" in src
    assert "_abrir_probar_dictado" in src
    assert "Ollama" not in src
    # Ollama solo existe como opción del desplegable "Proveedor de IA" (decisión posterior)
    blob = "\n".join(tx.valores_visibles()).replace("Ollama (local, sin clave)", "").replace(
        "Ollama (local, no key)", "")
    # ...y en los textos que sugieren/listan proveedores (selector de IA y aviso «no hay proveedor»)
    for k in ("IA_SUGERENCIA", "IA_NO_CONFIGURADA"):
        blob = blob.replace(getattr(tx, k), "")
    assert "Ollama" not in blob
    assert tx.SNIP_USA == "El dictado usa estos snippets"


def test_sin_ollama_en_codigo_y_readme():
    for rel in (
        "flow_lexa/resumen.py", "flow_lexa/ajustes.py", "flow_lexa/grabador.py",
    ):  # los README de la app ahora listan los proveedores a elegir (Ollama incluido)
        t = (ROOT / rel).read_text(encoding="utf-8")
        assert "ollama" not in t.lower(), rel
        assert "Ollama" not in t, rel
    from flow_lexa import __version__
    assert __version__ == (ROOT.parent / "VERSION").read_text(encoding="utf-8").strip()
    r = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "flow-lexa"), "--help"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0
    assert "grabacion" in r.stdout
