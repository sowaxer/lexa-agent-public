"""Mails en "Leer el día": se reutilizan 2 horas, una falla se dice y no se guarda."""
import stat

from flow_lexa import hoy, textos as tx


def _programa(tmp_path, monkeypatch, cuerpo):
    p = tmp_path / "mails"
    p.write_text(f"#!/bin/sh\necho x >> {tmp_path}/llamadas\n{cuerpo}\n", encoding="utf-8")
    p.chmod(0o755)
    monkeypatch.setenv("FLOW_LEXA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("FLOW_LEXA_VOZ_MAILS", str(p))
    monkeypatch.setenv("FLOW_LEXA_NOTICIAS_URL", "file:///no/existe")


def _llamadas(tmp_path):
    return len((tmp_path / "llamadas").read_text(encoding="utf-8").splitlines())


def test_reutiliza_sin_volver_a_gastar(tmp_path, monkeypatch):
    _programa(tmp_path, monkeypatch, 'echo "Tres mails."')
    assert hoy.mails_del_dia() == "Tres mails."
    assert hoy.mails_del_dia() == "Tres mails."
    assert _llamadas(tmp_path) == 1
    assert stat.S_IMODE(hoy._mails_cache().stat().st_mode) == 0o600


def test_vencido_o_refrescar_vuelve_a_leer(tmp_path, monkeypatch):
    _programa(tmp_path, monkeypatch, 'echo "Tres mails."')
    hoy.mails_del_dia()
    hoy.mails_del_dia(refrescar=True)
    assert _llamadas(tmp_path) == 2
    monkeypatch.setattr(hoy, "MAILS_VIGENCIA_S", 0)
    hoy.mails_del_dia()
    assert _llamadas(tmp_path) == 3


def test_falla_se_dice_y_no_se_guarda(tmp_path, monkeypatch):
    _programa(tmp_path, monkeypatch, "exit 1")
    assert hoy.mails_del_dia() is None
    assert not hoy._mails_cache().exists()
    assert tx.HOY_MAILS_ERROR in hoy.texto_completo()
