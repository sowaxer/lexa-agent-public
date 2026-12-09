import os
import webbrowser

import pytest

# La suite vieja asume la interfaz en español (el idioma se elige al importar textos).
os.environ["FLOW_LEXA_IDIOMA"] = "es"
# Los tests nunca tocan el llavero real (los de cifrado inyectan uno falso con secreto.set_backend).
os.environ["LEXA_SIN_LLAVERO"] = "1"


@pytest.fixture(autouse=True)
def _sin_ventanas_externas(monkeypatch):
    """Los tests nunca abren el navegador ni otras ventanas en el escritorio."""
    monkeypatch.setattr(webbrowser, "open", lambda *a, **k: True)
    monkeypatch.setenv("FLOW_LEXA_XDG_OPEN", "true")
    monkeypatch.setenv("FLOW_LEXA_AVISOS_AUTO", "1")   # los tests prueban el disparo; en uso real viene apagado


@pytest.fixture(autouse=True)
def _entorno_limpio():
    """Cada test arranca con el entorno, sys.path y carpeta de antes: lo que un test cambia
    (HOME, XDG_*, LEXA_BOT_*…) no se filtra al siguiente cuando corre todo en un proceso (CI)."""
    import sys
    env, ruta, cwd = dict(os.environ), list(sys.path), os.getcwd()
    yield
    os.environ.clear()
    os.environ.update(env)
    sys.path[:] = ruta
    try:
        os.chdir(cwd)
    except OSError:
        pass
