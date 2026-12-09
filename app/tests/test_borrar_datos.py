"""Borrar mis datos: todo lo de Lexa, nunca archivos ajenos; claves solo si se pide."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_VARS = ("FLOW_LEXA_DATA_DIR", "FLOW_LEXA_HISTORIAL", "VOZ_HISTORIAL", "FLOW_LEXA_ESTADISTICAS",
         "VOZ_ESTADISTICAS", "LEXA_BOT_USO", "LEXA_BOT_DATA", "FLOW_LEXA_CEREBRO", "FLOW_LEXA_CONFIG",
         "VOZ_CONFIG", "VOZ_FRASES", "FLOW_LEXA_APRENDIDAS", "FLOW_LEXA_CACHE", "LEXA_ENV", "VOZ_ENV",
         "FLOW_LEXA_VOZ_ENV", "FLOW_LEXA_HYPRWHSPR_CREDENTIALS", "XDG_DATA_HOME", "XDG_STATE_HOME",
         "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "FLOW_LEXA_GASTO", "VOZ_GASTO")


def _con_home(fn, vault=None):
    """HOME falso con todo lo de Lexa en sus lugares por defecto, más archivos ajenos."""
    guardado = {k: os.environ.get(k) for k in _VARS + ("HOME",)}
    with tempfile.TemporaryDirectory() as tmp:
        h = Path(tmp) / "casa"
        for k in _VARS:
            os.environ.pop(k, None)
        os.environ["HOME"] = str(h)
        if vault:
            os.environ["FLOW_LEXA_CEREBRO"] = str(vault(h))
        d = h / ".local" / "share" / "flow-lexa"
        (d / "gcal").mkdir(parents=True)
        (d / "gcal" / "token.json").write_text("x")
        (d / "flow-lexa.db").write_text("12345")
        f = {
            "hist": h / ".local" / "state" / "voz" / "historial.jsonl",
            "est": h / ".local" / "state" / "voz" / "estadisticas.jsonl",
            "uso": h / ".local" / "share" / "lexa-bot" / "uso.jsonl",
            "uso1": h / ".local" / "share" / "lexa-bot" / "uso.jsonl.1",
            "frases": h / ".config" / "voz" / "frases.txt",
            "apr": h / ".config" / "voz" / "aprendidas.txt",
            "cache": h / ".cache" / "voz" / "charla-historial.json",
            "run": h / ".cache" / "voz" / "run" / "sock",
            "env": h / ".config" / "voz" / ".env",
            "cfg": h / ".config" / "voz" / "config.txt",
            "ajeno1": h / ".local" / "state" / "voz" / "otra-cosa.txt",
            "ajeno2": h / ".config" / "voz" / "comandos.txt",
        }
        for p in f.values():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("dato")
        try:
            fn(h, d, f)
        finally:
            for k, v in guardado.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def test_borrar_datos_vacia_todo_lo_de_lexa_y_deja_lo_ajeno():
    from flow_lexa import borrar_datos, paths

    def caso(h, d, f):
        notas = paths.lexa_notas_dir()
        assert notas == d / "Lexa"          # sin Obsidian elegido: carpeta de datos de la app
        notas.mkdir(parents=True)
        (notas / "Memoria.md").write_text("- algo")
        n, _ = borrar_datos.resumen()
        # data: token, db, Lexa/Memoria.md (3) + hist, est (2) + uso, uso.1 (2) + frases, aprendidas (2) + cache (1)
        assert n == 3 + 2 + 2 + 2 + 1
        borrar_datos.borrar_todo()
        assert d.is_dir() and not list(d.iterdir())
        for k in ("hist", "est", "uso", "uso1", "frases", "apr", "cache"):
            assert not f[k].exists(), k
        for k in ("run", "env", "cfg", "ajeno1", "ajeno2"):
            assert f[k].exists(), k
        assert borrar_datos.borrar_todo() <= 1   # a lo sumo la base vacía que se recrea al consultar ajustes

    _con_home(caso)


def test_borrar_datos_claves_solo_si_se_pide():
    from flow_lexa import borrar_datos

    def caso(h, d, f):
        antes = borrar_datos.rutas()
        assert not any(".env" in r or "config.txt" in r for r in antes)
        con = borrar_datos.rutas(claves=True)
        assert any(r.endswith(".env") for r in con) and any(r.endswith("config.txt") for r in con)
        borrar_datos.borrar_todo()
        assert f["env"].exists() and f["cfg"].exists()
        borrar_datos.borrar_todo(claves=True)
        assert not f["env"].exists() and not f["cfg"].exists()
        assert f["ajeno2"].exists()

    _con_home(caso)


def test_borrar_datos_vault_solo_archivos_de_lexa():
    from flow_lexa import borrar_datos

    def caso(h, d, f):
        v = h / "MiVault"
        (v / ".obsidian").mkdir(parents=True)
        (v / "Lexa").mkdir()
        (v / "Lexa" / "Memoria.md").write_text("- a")
        (v / "Lexa" / "Charlas.md").write_text("b")
        (v / "Lexa" / "Mia.md").write_text("nota propia")
        (v / "Diario.md").write_text("diario")
        rs = borrar_datos.rutas()
        assert str(v / "Lexa" / "Memoria.md") in rs and str(v / "Lexa" / "Charlas.md") in rs
        assert not any("Diario" in r or "Mia.md" in r for r in rs)
        borrar_datos.borrar_todo()
        assert not (v / "Lexa" / "Memoria.md").exists() and not (v / "Lexa" / "Charlas.md").exists()
        assert (v / "Lexa" / "Mia.md").exists() and (v / "Diario.md").exists() and (v / ".obsidian").is_dir()

    _con_home(caso, vault=lambda h: h / "MiVault")


def test_borrar_datos_no_toca_la_home():
    from flow_lexa import borrar_datos, paths
    assert not borrar_datos._seguro(Path("/"))
    assert not borrar_datos._seguro(paths.home_login())


def test_ciudad_en_config_y_memoria_en_datos():
    from flow_lexa import claves, memoria

    def caso(h, d, f):
        cfg = h / ".config" / "voz" / "config.txt"
        cfg.write_text("OTRA=1\n")
        claves.guardar_ciudad("Córdoba, Argentina")
        assert claves.leer_ciudad() == "Córdoba, Argentina"
        assert "OTRA=1" in cfg.read_text()
        claves.guardar_ciudad("")
        assert claves.leer_ciudad() == "" and "OTRA=1" in cfg.read_text()
        assert memoria._ruta() == d / "Lexa" / "Memoria.md"

    _con_home(caso)
