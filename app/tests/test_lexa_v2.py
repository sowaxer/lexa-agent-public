"""Lexa v2: KPIs, gasto 14 días, búsquedas, estado real, olvidar (stub)."""
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_unificado import _log  # noqa: E402


def _seed_log(p):
    _log(p["log"], [
        "2026-10-24 09:00:00 | abrí youtube | OK-IA: abrir youtube",
        "2026-10-24 09:05:00 | abrí youtube | OK-APR: abrir youtube",
        "2026-10-24 10:00:00 | poné spotify | OK: spotify",
        "2026-10-24 11:00:00 | buscá el clima | NOMATCH",
        "2026-10-23 18:00:00 | abrí youtube | OK: abrir youtube",
        "2026-10-24 12:00:00 | mandale un mail a papá diciendo secreto | OK-IA: mail cuerpo",
        "2026-10-10 08:00:00 | abrí gmail | OK: gmail",
        "2026-09-01 08:00:00 | abrí chrome | OK: chrome",
    ])


def test_kpis_hoy_mes_resueltas_local():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        _seed_log(p)
        from flow_lexa import lexa
        k = lexa.kpis()
        assert k["hoy"] == 4  # youtube ia, youtube apr, spotify, mail (nomatch no es orden)
        assert k["mes"] == 6  # + ayer youtube + gmail 10-10 (no septiembre)
        assert k["resueltas_hoy"] == 80  # 4/5
        assert k["local_hoy"] == 40  # OK + OK-APR = 2/5
        assert k["ia_hoy"] == 40  # 2/5 (youtube ia + mail)


def test_resultado_legible_ia_y_sensible():
    from flow_lexa import lexa
    assert lexa.resultado_legible("abrí youtube", "OK-IA: abrir youtube") == "Abrí YouTube · IA"
    assert lexa.resultado_legible("poné spotify", "OK: spotify") == "Spotify"
    assert lexa.resultado_legible("clima", "NOMATCH") == "No entendí"
    assert lexa.resultado_legible(
        "mandale un mail a papá diciendo hola", "OK-IA: mail hola"
    ) == "Mail redactado"
    assert lexa.resultado_legible(
        "hacé un documento que diga claves", "OK-IA: documento XYZ"
    ) == "Documento nuevo"
    assert lexa.resultado_legible("abrí gmail", "OK: gmail") != "Mail redactado"


def test_top_pedidos_y_ordenes_14_dias():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        _seed_log(p)
        from flow_lexa import lexa
        top = lexa.top_pedidos(n=8)
        claves = [t["clave"] for t in top]
        assert "abrir youtube" in claves
        yt = [t for t in top if t["clave"] == "abrir youtube"][0]
        assert yt["n"] >= 2
        serie = lexa.ordenes_por_dia(n=14)
        assert len(serie) == 14
        assert serie[-1][0] == "2026-10-24"
        assert serie[-1][1] == 4
        assert serie[-2][0] == "2026-10-23"
        assert serie[-2][1] == 1


def test_filtro_ordenes_por_tipo():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        _seed_log(p)
        from flow_lexa import lexa
        ia = lexa.leer_ordenes(filtro="OK-IA")
        assert ia
        assert all(o["tipo"] == "OK-IA" for o in ia)
        nom = lexa.leer_ordenes(filtro="NOMATCH")
        assert nom and nom[0]["tipo"] == "NOMATCH"


def test_estado_hyprwhspr_mic_charla_sin_grabar():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        os.environ["FLOW_LEXA_HYPRWHSPR_ACTIVO"] = "1"
        os.environ["FLOW_LEXA_MIC_OK"] = "1"
        os.environ["FLOW_LEXA_CHARLA_LOCK"] = str(Path(tmp) / "charla.lock")
        Path(tmp, "charla.lock").write_text("99999999\n", encoding="utf-8")
        from flow_lexa import lexa
        est = lexa.estado()
        assert est["hyprwhspr"] is True
        assert est["microfono"] is True
        assert est["charla"] is False
        assert "hyprwhspr activo" in est["dictado_txt"]
        assert "micrófono listo" in est["mic_txt"]
        assert est["clave"] != "escuchando"
        os.environ["FLOW_LEXA_HYPRWHSPR_ACTIVO"] = "0"
        os.environ["FLOW_LEXA_MIC_OK"] = "0"


def test_busquedas_mes_aviso_240():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        p["cfg"].write_text("MAX_BUSQUEDAS=300\nAVISO_BUSQUEDAS=240\n", encoding="utf-8")
        cnt = Path(tmp) / "busquedas-2026-10.count"
        cnt.write_text("241\n", encoding="utf-8")
        os.environ["FLOW_LEXA_BUSQUEDAS_COUNT"] = str(cnt)
        from flow_lexa import lexa
        b = lexa.leer_busquedas()
        assert b["n"] == 241
        assert b["tope"] == 300
        assert b["aviso"] == 240
        assert b["alerta"] is True
        assert b["tope_lleno"] is False


def test_gasto_snapshot_y_serie_14_si_no_hay_log():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = entorno_falso(tmp)
        p["gasto"].write_text(json.dumps({
            "fecha": "2026-10-24", "usd": 0.02, "llamadas": 1,
        }) + "\n", encoding="utf-8")
        from flow_lexa import gasto
        s = gasto.snapshot_diario()
        assert s["usd"] == 0.02
        serie = gasto.serie_dias(14)
        assert len(serie["serie"]) == 14
        assert serie["serie"][-1] == ["2026-10-24", 0.02]
        assert serie["origen"] in ("solo_hoy", "snapshot", "log_diario")
        nota = (serie["nota"] or "").lower()
        if serie["origen"] != "log_diario":
            assert "snapshot" in nota or "historial" in nota
        from flow_lexa.store import conectar
        with conectar() as conn:
            conn.execute(
                "INSERT INTO gasto_snapshot (fecha, usd) VALUES (?, ?)",
                ("2026-10-20", 0.04),
            )
            conn.commit()
        serie2 = gasto.serie_dias(14)
        dias = dict(serie2["serie"])
        assert dias["2026-10-20"] == 0.04
        assert dias["2026-10-24"] == 0.02


def test_olvidar_usa_stub_nunca_el_real():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        logp = Path(tmp) / "olvidar.log"
        stub = Path(tmp) / "voz-olvidar"
        stub.write_text(
            "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$OLVIDAR_LOG\"\n",
            encoding="utf-8",
        )
        stub.chmod(0o755)
        os.environ["OLVIDAR_LOG"] = str(logp)
        os.environ["FLOW_LEXA_VOZ_OLVIDAR"] = str(stub)
        apr = Path(tmp) / "aprendidas.txt"
        apr.write_text("abrir youtube => youtube = voz-media youtube\n", encoding="utf-8")
        os.environ["FLOW_LEXA_APRENDIDAS"] = str(apr)
        from flow_lexa import lexa
        items = lexa.leer_aprendidas()
        assert items and items[0]["frase"] == "abrir youtube"
        ok, _m = lexa.olvidar("abrir youtube")
        assert ok
        assert "abrir youtube" in logp.read_text(encoding="utf-8")
        real = Path.home().resolve()
        # el stub es el de tmp, no ~/.local/bin
        assert lexa.voz_olvidar_cmd() == stub
        os.environ.pop("FLOW_LEXA_VOZ_OLVIDAR", None)
        assert lexa.voz_olvidar_cmd() is None
        assert apr.read_text(encoding="utf-8").startswith("abrir youtube")


def test_aprendidas_solo_lectura():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        os.environ.pop("FLOW_LEXA_VOZ_OLVIDAR", None)
        from flow_lexa import lexa
        ok, motivo = lexa.olvidar("frase")
        assert ok is False
        assert "voz-olvidar" in (motivo or "").lower()


def test_iniciar_dictado_sin_binario_en_tests():
    from flow_lexa import lexa
    ok, motivo = lexa.iniciar_dictado()
    assert ok is False and motivo
