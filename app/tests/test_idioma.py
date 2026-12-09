"""Español e inglés: mismas claves y el selector elige bien."""
import importlib
import os


def _cargar(idioma):
    os.environ["FLOW_LEXA_IDIOMA"] = idioma
    from flow_lexa import textos
    return importlib.reload(textos)


def test_ingles_cubre_todo_el_catalogo():
    from flow_lexa import textos_en
    t = _cargar("es")
    internas = {"IDIOMAS", "IDIOMA_ACTUAL", "JERGA_PROHIBIDA", "TILDES_OK", "VENTANA"}
    claves = {k for k in vars(t) if k.isupper() and not k.startswith("_")}
    faltan = []
    for k in sorted(claves - set(textos_en.EN) - set(textos_en.NO_TRADUCIR) - internas):
        v = getattr(t, k)
        # Vacíos, URLs, teclas y códigos cortos (p1, {tiempo}) no se traducen.
        if isinstance(v, str) and (not v or v.startswith("http") or len(v) <= 9):
            continue
        faltan.append(k)
    assert not faltan, f"Faltan en inglés: {faltan}"


def test_selector_cambia_textos():
    en = _cargar("en")
    assert en.IDIOMA_ACTUAL == "en"
    assert en.TITULO_PAGINA["ajustes"] == "Settings"
    es = _cargar("es")
    assert es.IDIOMA_ACTUAL == "es"
    assert es.TITULO_PAGINA["ajustes"] == "Ajustes"
