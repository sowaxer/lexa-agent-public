"""Rutas y constantes del registro de gasto de IA y del clima. Sin secretos hardcodeados."""
from __future__ import annotations

import os
from pathlib import Path

PRESUPUESTO_DEFAULT_USD = 60.0
AVISO_50 = 0.50
AVISO_80 = 0.80

VOZ_ENV_DEFAULT = Path.home() / ".config" / "voz" / ".env"

DATA_DIR_DEFAULT = Path.home() / ".local" / "share" / "lexa-bot"
USO_JSONL_NAME = "uso.jsonl"
GASTO_ESTADO_NAME = "gasto_estado.json"

MODULO_DIR = Path(__file__).resolve().parent
PRECIOS_PATH = MODULO_DIR / "precios.json"


def data_dir(override: Path | None = None) -> Path:
    if override is not None:
        return Path(override)
    env = os.environ.get("LEXA_BOT_DATA")
    if env:
        return Path(env)
    return DATA_DIR_DEFAULT


def uso_path(base: Path | None = None) -> Path:
    return data_dir(base) / USO_JSONL_NAME


def gasto_estado_path(base: Path | None = None) -> Path:
    return data_dir(base) / GASTO_ESTADO_NAME


def _parse_env_file(path: Path) -> dict[str, str]:
    """Lee KEY=VAL de un .env. No imprime valores. Ignora líneas rotas."""
    out: dict[str, str] = {}
    try:
        texto = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in texto.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, _, v = s.partition("=")
        k = k.strip()
        v = v.strip().strip("'").strip('"')
        if k:
            out[k] = v
    return out


def cargar_env(voz_env: Path | None = None) -> dict[str, str]:
    """Lee ~/.config/voz/.env (sin pisar os.environ)."""
    p = Path(voz_env or VOZ_ENV_DEFAULT)
    return _parse_env_file(p) if p.is_file() else {}


def presupuesto_usd(env: dict[str, str] | None = None) -> float:
    raw = None
    if env:
        raw = env.get("LEXA_BOT_BUDGET_USD")
    if raw is None:
        raw = os.environ.get("LEXA_BOT_BUDGET_USD")
    if raw is None and env is None:
        raw = cargar_env().get("LEXA_BOT_BUDGET_USD")
    if raw is None or str(raw).strip() == "":
        return PRESUPUESTO_DEFAULT_USD
    try:
        v = float(raw)
        return v if v > 0 else PRESUPUESTO_DEFAULT_USD
    except (TypeError, ValueError):
        return PRESUPUESTO_DEFAULT_USD


def asegurar_data_dir(base: Path | None = None) -> Path:
    d = data_dir(base)
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d
