"""ES_CLAVE de instalar-lexa: solo el prompt de sudo recibe la contraseña."""
import re
from pathlib import Path

SRC = (Path(__file__).resolve().parents[2] / "instalar-lexa").read_text()


def _es_clave():
    m = re.search(r'^ES_CLAVE = (re\.compile\(.*\))$', SRC, re.M)
    assert m, "no encontré ES_CLAVE en instalar-lexa"
    return eval(m.group(1), {"re": re})


def test_prompts():
    r = _es_clave()
    assert r.search("[sudo] password for ana:")
    assert r.search("[sudo: authenticate] Password:")
    assert not r.search("Password for 'https://github.com':")
    assert not r.search("Enter passphrase:")


def test_hijo_en_ingles_y_sin_prompt_git():
    assert 'os.environ["LC_ALL"] = "C.UTF-8"' in SRC
    assert 'GIT_TERMINAL_PROMPT"] = "0"' in SRC
