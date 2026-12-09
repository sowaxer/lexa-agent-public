"""Presupuesto, registro JSONL, avisos 50/80/ritmo/corte."""
from __future__ import annotations

from datetime import date

from lexa_bot import gasto


def test_calcular_usd_haiku(precios_ok):
    precios = gasto.cargar_precios(precios_ok)
    usd = gasto.calcular_usd(
        "claude-haiku-5-5",
        input_tokens=1_000_000,
        output_tokens=1_000_000,
        precios=precios,
    )
    assert usd == 0.10 + 0.50


def test_registrar_y_sumar_mes(tmp_data, precios_ok):
    uso = tmp_data / "uso.jsonl"
    from datetime import datetime

    gasto.registrar(
        "claude-haiku-5-5",
        input_tokens=2_000_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 10, 12, 0),
    )
    gasto.registrar(
        "claude-sonnet-5-5",
        input_tokens=500_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 12, 12, 0),
    )
    # otro mes no suma
    gasto.registrar(
        "claude-haiku-5-5",
        input_tokens=9_000_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 9, 1, 12, 0),
    )
    total = gasto.gasto_mes(uso_path=uso, dia=date(2026, 10, 15))
    # haiku 2M * 0.10 = 0.20; sonnet 0.5M * 2.0 = 1.0
    assert abs(total - 1.20) < 1e-6


def test_corte_al_100(tmp_data, precios_ok):
    uso = tmp_data / "uso.jsonl"
    from datetime import datetime

    # Con presupuesto 1 USD, un millón de tokens sonnet input = 2 USD → corte
    gasto.registrar(
        "claude-sonnet-5-5",
        input_tokens=1_000_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 5, 9, 0),
    )
    assert gasto.llm_permitido(presupuesto=1.0, uso_path=uso, dia=date(2026, 10, 15)) is False
    assert gasto.llm_permitido(presupuesto=10.0, uso_path=uso, dia=date(2026, 10, 15)) is True


def test_avisos_50_80_no_repiten(tmp_data, precios_ok):
    uso = tmp_data / "uso.jsonl"
    estado = tmp_data / "gasto_estado.json"
    from datetime import datetime

    # 0.55 USD con presupuesto 1 → 55 % → aviso_50
    gasto.registrar(
        "claude-haiku-5-5",
        input_tokens=5_500_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 3, 10, 0),
    )
    a1 = gasto.evaluar_avisos(
        presupuesto=1.0, uso_path=uso, estado_path=estado, dia=date(2026, 10, 15),
    )
    assert any("50 %" in m or "55 %" in m for m in a1)
    a2 = gasto.evaluar_avisos(
        presupuesto=1.0, uso_path=uso, estado_path=estado, dia=date(2026, 10, 15),
    )
    assert a2 == []  # no repetir

    # Subir a 85 %
    gasto.registrar(
        "claude-haiku-5-5",
        input_tokens=3_000_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 4, 10, 0),
    )
    a3 = gasto.evaluar_avisos(
        presupuesto=1.0, uso_path=uso, estado_path=estado, dia=date(2026, 10, 15),
    )
    assert any("80 %" in m or "85 %" in m for m in a3)
    # aviso_50 ya se mandó: no se repite
    assert not any(m for m in a3 if "50 %" in m or ("55 %" in m and "80" not in m and "85" not in m))


def test_aviso_corte_100(tmp_data, precios_ok):
    uso = tmp_data / "uso.jsonl"
    estado = tmp_data / "gasto_estado.json"
    from datetime import datetime

    gasto.registrar(
        "claude-sonnet-5-5",
        input_tokens=1_000_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 2, 8, 0),
    )
    msgs = gasto.evaluar_avisos(
        presupuesto=1.0, uso_path=uso, estado_path=estado, dia=date(2026, 10, 15),
    )
    assert any("agotado" in m.lower() or "100" in m or "cortados" in m for m in msgs)


def test_aviso_ritmo(tmp_data, precios_ok):
    uso = tmp_data / "uso.jsonl"
    estado = tmp_data / "gasto_estado.json"
    from datetime import datetime

    # Día 15: gastó 2 USD con presupuesto 60 → proyección ~4, no dispara ritmo
    # Día 15: gastó 40 USD → proyección 40*(31/15)≈82.7 > 60 → ritmo
    gasto.registrar(
        "claude-sonnet-5-5",
        input_tokens=20_000_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 10, 8, 0),
    )
    msgs = gasto.evaluar_avisos(
        presupuesto=60.0, uso_path=uso, estado_path=estado, dia=date(2026, 10, 15),
    )
    assert any("ritmo" in m.lower() for m in msgs)


def test_modelo_sin_precio_usa_el_mas_caro(tmp_data, precios_ok):
    from datetime import datetime

    uso = tmp_data / "uso.jsonl"
    fila = gasto.registrar(
        "modelo-que-no-existe",
        input_tokens=1_000_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 5, 9, 0),
    )
    assert fila["usd"] == 2.0  # sonnet es el más caro en precios_ok
    assert fila["usd"] > 0
    assert fila["usd_ok"] is False and fila["precio_estimado"] is True
    assert gasto.calcular_usd("modelo-que-no-existe", input_tokens=1, precios=gasto.cargar_precios(precios_ok)) is None


def test_modelo_conocido_no_marca_estimado(tmp_data, precios_ok):
    fila = gasto.registrar("claude-haiku-5-5", input_tokens=10, uso_path=tmp_data / "uso.jsonl",
                           precios_path=precios_ok)
    assert fila["usd_ok"] is True and "precio_estimado" not in fila


def test_gratis_no_estima(tmp_data, precios_ok):
    fila = gasto.registrar("llama-local", input_tokens=5_000_000, uso_path=tmp_data / "uso.jsonl",
                           precios_path=precios_ok, gratis=True)
    assert fila["usd"] == 0.0


def test_llm_permitido_corta_con_modelo_desconocido(tmp_data, precios_ok):
    from datetime import datetime

    uso = tmp_data / "uso.jsonl"
    gasto.registrar(
        "modelo-que-no-existe",
        input_tokens=1_000_000,
        output_tokens=0,
        uso_path=uso,
        precios_path=precios_ok,
        ahora=datetime(2026, 10, 5, 9, 0),
    )
    assert gasto.llm_permitido(presupuesto=1.0, uso_path=uso, dia=date(2026, 10, 15)) is False
    assert gasto.llm_permitido(presupuesto=10.0, uso_path=uso, dia=date(2026, 10, 15)) is True


def test_rotacion_conserva_mes_en_curso(tmp_data, precios_ok, monkeypatch):
    from datetime import datetime

    uso = tmp_data / "uso.jsonl"
    monkeypatch.setattr(gasto, "USO_MAX_BYTES", 300)
    for dia in (3, 4, 5):
        gasto.registrar("claude-haiku-5-5", input_tokens=1_000_000, uso_path=uso, precios_path=precios_ok,
                        ahora=datetime(2026, 9, dia, 9, 0))
    # Archivo ya pasado de tope: la próxima fila (octubre) manda septiembre a .1 y deja octubre.
    gasto.registrar("claude-haiku-5-5", input_tokens=1_000_000, uso_path=uso, precios_path=precios_ok,
                    ahora=datetime(2026, 10, 1, 9, 0))
    gasto.registrar("claude-haiku-5-5", input_tokens=1_000_000, uso_path=uso, precios_path=precios_ok,
                    ahora=datetime(2026, 10, 2, 9, 0))
    viejo = uso.with_name("uso.jsonl.1")
    assert viejo.exists()
    assert viejo.read_text().count("2026-09") == 3
    assert "2026-09" not in uso.read_text()
    # El mes en curso sigue completo.
    assert gasto.gasto_mes(uso_path=uso, dia=date(2026, 10, 15)) == 0.20
    # Mes en curso solo (nada anterior): no rota aunque pase el tope.
    antes = uso.read_text()
    assert gasto.rotar_uso(uso, "2026-10", max_bytes=1) is False
    assert uso.read_text() == antes
