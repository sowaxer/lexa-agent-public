"""Tanda 5: el doctor y el primer arranque avisan cuando la limpieza del dictado es la básica (sin IA),
y el primer arranque explica Groq vs motor local. Sin red ni claves reales."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["FLOW_LEXA_TEST"] = "1"
os.environ.setdefault("FLOW_LEXA_IDIOMA", "es")

from flow_lexa import doctor, textos as tx  # noqa: E402
from flow_lexa import textos_en  # noqa: E402


def test_sin_ia_avisa_limpieza_basica():
    it = doctor._chequeo_limpieza(tiene_ia_fn=lambda: False)
    assert it["id"] == "limpieza" and it["estado"] == doctor.AVISO
    assert it["detalle"] == tx.DOC_LIMPIEZA_BASICA and "lexa config" in it["accion"]


def test_con_ia_dice_proveedor():
    it = doctor._chequeo_limpieza(tiene_ia_fn=lambda: True, leer_ia_fn=lambda: {"proveedor": "groq"})
    assert it["estado"] == doctor.OK and "groq" in it["detalle"]


def test_doctor_incluye_limpieza_y_no_es_falta():
    items = doctor.diagnosticar(filas=[], audio_fn=lambda: (True, True), run=lambda *a, **k: None, which_fn=lambda x: None)
    lim = [i for i in items if i["id"] == "limpieza"]
    assert len(lim) == 1 and lim[0]["estado"] != doctor.FALTA


def test_textos_en_ingles_y_castellano():
    for k in ("ARRANQUE_GROQ_VS_LOCAL", "DICTADO_LIMPIEZA_BASICA", "DOC_LIMPIEZA", "DOC_LIMPIEZA_IA", "DOC_LIMPIEZA_BASICA"):
        en = {**textos_en.EN, **getattr(textos_en, "EN_NUEVOS", {})}
        assert getattr(tx, k) and en.get(k) and en[k] != getattr(tx, k)
    assert "Groq" in tx.ARRANQUE_GROQ_VS_LOCAL and "local" in tx.ARRANQUE_GROQ_VS_LOCAL
