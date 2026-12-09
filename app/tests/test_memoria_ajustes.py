"""La memoria de Lexa se lee y se borra desde la nota de Obsidian."""
from flow_lexa import memoria


def test_leer_y_borrar_respeta_la_nota(tmp_path, monkeypatch):
    monkeypatch.setenv("FLOW_LEXA_CEREBRO", str(tmp_path))
    ruta = tmp_path / "Lexa" / "Memoria.md"
    ruta.parent.mkdir()
    ruta.write_text("# Memoria\\n\\nTexto mío\\n\\n- Le gusta River (2026-11-01)\\n- Vive en Denver\\n".replace("\\n", "\n"), encoding="utf-8")
    assert [d["texto"] for d in memoria.leer()] == ["Le gusta River", "Vive en Denver"]
    memoria.borrar("Le gusta River")
    assert [d["texto"] for d in memoria.leer()] == ["Vive en Denver"]
    assert "Texto mío" in ruta.read_text(encoding="utf-8")
    memoria.borrar()
    assert memoria.leer() == []
