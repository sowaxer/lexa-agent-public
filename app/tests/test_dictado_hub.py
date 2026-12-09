"""Paso Dictado del primer arranque y pestañas del hub de Dictado. Sin pantalla."""
from flow_lexa import arranque, nav, textos as tx, textos_en


def test_paso_dictado_al_final_de_la_guia():
    assert arranque.PASOS.index("dictado") == arranque.PASOS.index("microfono") + 1
    from flow_lexa import distro
    assert arranque.COMANDO_HYPRWHSPR == distro.comando_hyprwhspr()


def test_hyprwhspr_instalado_detecta_binario_o_unidad():
    assert arranque.hyprwhspr_instalado(which=lambda n: "/usr/bin/hyprwhspr")
    assert arranque.hyprwhspr_instalado(which=lambda n: None, unidad_fn=lambda: True)
    assert not arranque.hyprwhspr_instalado(which=lambda n: None, unidad_fn=lambda: False)


def test_estado_dictado():
    assert arranque.estado_dictado(instalado=False) == "falta"
    assert arranque.estado_dictado(instalado=True, activo=False) == "apagado"
    assert arranque.estado_dictado(instalado=True, activo=True) == "ok"


def test_teclas_dictado_explicitas_y_por_defecto():
    assert arranque.teclas_dictado("Copilot", "F12") == ("Copilot", "F12")
    d, l = arranque.teclas_dictado()
    assert d and l


def test_teclas_dictado_copilot_sin_keycode(monkeypatch):
    from flow_lexa import atajos_hypr, tecla_lexa
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "test")
    monkeypatch.setattr(tecla_lexa, "leer_dictar", lambda: "")
    monkeypatch.setattr(atajos_hypr, "elegir_dictado", lambda: "copilot")
    assert arranque.teclas_dictado(lexa="F12")[0] == "Copilot"
    monkeypatch.setattr(atajos_hypr, "elegir_dictado", lambda: "alt")
    assert arranque.teclas_dictado(lexa="F12")[0] == "SUPER+ALT+D"


def test_resumen_incluye_dictado():
    est = {"dictado": True}
    lin = dict(arranque.resumen_lineas(est))
    assert lin[tx.ARRANQUE_P_DICTADO] == tx.ARRANQUE_RES_SI
    assert dict(arranque.resumen_lineas({}))[tx.ARRANQUE_P_DICTADO] == tx.ARRANQUE_RES_NO


def test_pestanas_de_dictado():
    claves = [c for c, _ in nav.pestanas_de("dictado")]
    assert claves == ["historial", "diccionario", "snippets", "estilos"]


def test_aliases_viejos_siguen_y_llevan_al_hub():
    for k in ("diccionario", "snippets", "estilos", "historial", "dictado"):
        assert nav.es_clave_conocida(k)
        assert nav.seccion_de(k) == "dictado"
    assert nav.resolver("estilos") == ("dictado", "estilos")
    assert nav.resolver("atajos_texto") == ("dictado", "snippets")
    # Ajustes > Dictado sigue existiendo como pestaña
    assert nav.resolver("ajustes") == ("ajustes", "general")
    assert ("dictado", "Dictado y grabaciones") in nav.PESTANAS["ajustes"]


def test_titulos_de_pestanas_existen():
    for c, _ in nav.pestanas_de("dictado"):
        assert tx.TITULO_PAGINA.get(c)


def test_textos_nuevos_en_es_y_en():
    for k in ("ARRANQUE_P_DICTADO", "ARRANQUE_DICTADO_DET", "DICTADO_HW_FALTA",
              "DICTADO_PRUEBA_DET", "DICT_HUB_IR"):
        assert getattr(tx, k) and k in textos_en.EN
    tx.ARRANQUE_DICTADO_DET.format(dictar="x", lexa="y")
    textos_en.EN["ARRANQUE_DICTADO_DET"].format(dictar="x", lexa="y")
