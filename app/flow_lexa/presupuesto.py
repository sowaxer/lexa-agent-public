"""Presupuesto mensual de la API: lo gastado este mes y el tope (LEXA_BOT_BUDGET_USD en el .env de voz)."""
import os
import sys
from pathlib import Path

from flow_lexa import claves
from flow_lexa.paths import voz_env_path
from flow_lexa import textos as tx

DEFECTO_USD = 60.0


def _lexa_bot():
    raiz = Path(__file__).resolve().parents[2] / "service"
    if raiz.is_dir() and str(raiz) not in sys.path:
        sys.path.append(str(raiz))
    from lexa_bot import config, gasto
    return config, gasto


def leer():
    """{'gastado': USD del mes, 'presupuesto': USD}. Sin datos: 0 y el valor por defecto."""
    try:
        config, gasto = _lexa_bot()
        return {"gastado": float(gasto.gasto_mes()), "presupuesto": float(config.presupuesto_usd())}
    except Exception:
        try:
            tope = float(os.environ.get("LEXA_BOT_BUDGET_USD") or DEFECTO_USD)
        except ValueError:
            tope = DEFECTO_USD
        return {"gastado": 0.0, "presupuesto": tope}


def guardar(texto):
    """Guarda el tope mensual. ValueError si no es un número mayor que 0."""
    try:
        v = float(str(texto).strip().replace(",", "."))
    except ValueError:
        raise ValueError(tx.PRESU_NUMERO)
    if not (v > 0) or v == float("inf"):
        raise ValueError(tx.PRESU_MAYOR_0)
    claves._upsert_env(voz_env_path(), {"LEXA_BOT_BUDGET_USD": f"{v:g}"})
    os.environ["LEXA_BOT_BUDGET_USD"] = f"{v:g}"
    return v
