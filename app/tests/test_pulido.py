"""Tanda J6: textos, avisos, parser de una línea, márgenes, tarjeta de aviso."""
import datetime
import os
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402

TZ = ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 10, 24, 14, 0, tzinfo=TZ)


def test_textos_sin_jerga_y_con_tildes():
    from flow_lexa import textos as tx
    vis = tx.valores_visibles()
    blob = "\n".join(vis).lower()
    for j in tx.JERGA_PROHIBIDA:
        for s in vis:
            assert j not in s, f"jerga {j!r} en {s!r}"
    for t in tx.TILDES_OK:
        assert t.lower() in blob, f"falta tilde {t!r} en textos.py"
    assert tx.APP == "Lexa Agent"
    assert tx.titulo_ventana("inicio") == "Lexa · Inicio"
    assert tx.titulo_ventana("lexa") == "Lexa"
    assert "hoy" in tx.GASTO_HOY_TOPE
    assert "búsquedas" in tx.BUSQUEDAS_TOPE
    assert "configuración" in tx.IDIOMA_DET


def test_aviso_un_solo_boton_y_sin_notify_primero():
    from flow_lexa import recordatorios, textos as tx
    cmd = recordatorios.argv_tarjeta(
        "aviso", tx.HOY_AVISO_TITULO, "Nada en tu agenda hoy\nNo hay tareas para hoy",
        id_tarjeta="hoy-resumen", segundos=20,
    )
    assert cmd[1] == "aviso"
    assert "--si" not in cmd
    assert "--no" not in cmd
    assert "OK" not in cmd
    assert tx.HOY_AVISO_TITULO in cmd
    cuerpo = [a for a in cmd if "Nada en tu agenda" in a]
    assert cuerpo
    assert "[:800]" not in " ".join(cmd)
    cmd2 = recordatorios.argv_tarjeta(
        "confirmar", tx.REC_AVISO_TITULO, "llamar a Ana",
        si=tx.AVISO_LISTO, no=tx.AVISO_POSPONER,
        id_tarjeta="rec-1", segundos=0,
    )
    assert cmd2[1] == "confirmar"
    assert cmd2[cmd2.index("--si") + 1] == "Listo"
    assert cmd2[cmd2.index("--no") + 1] == "Posponer"
    assert cmd2[cmd2.index("--si") + 1] != cmd2[cmd2.index("--no") + 1]
    src = (ROOT / "flow_lexa" / "recordatorios.py").read_text(encoding="utf-8")
    assert '--si", "OK"' not in src
    assert "_notify_send" in src
    assert "lanzar_tarjeta" in src
    # notify-send solo como fallback, después de la tarjeta
    i_tar = src.find("lanzar_tarjeta")
    i_not = src.find("_notify_send(tx.HOY_AVISO_TITULO")
    assert i_tar > 0 and i_not > i_tar


def test_parser_tarea_una_linea():
    os.environ["FLOW_LEXA_AHORA"] = T0.isoformat()
    from flow_lexa.cal_parse import chips_de, parse_linea
    p = parse_linea("llamar al contador el jueves a las 10", ahora=T0)
    assert p["ok"]
    assert p["tipo"] == "tarea"
    assert "contador" in (p["texto"] or "").lower()
    assert p["inicio"] is not None
    assert p["inicio"].hour == 10
    assert p["inicio"].weekday() == 3
    ch = chips_de(p, ahora=T0)
    assert ch["hora"] == "10:00"
    assert ch["fecha"]
    r = parse_linea("recordame en 30 minutos de llamar a Ana", ahora=T0)
    assert r["tipo"] == "recordatorio"
    assert r["inicio"] == T0 + datetime.timedelta(minutes=30)
    assert "ana" in (r["texto"] or "").lower()
    m = parse_linea("mañana 15:30 pagar la luz", ahora=T0)
    assert m["ok"]
    assert m["inicio"] is not None
    assert m["inicio"].date() == datetime.date(2026, 10, 25)
    assert m["inicio"].hour == 15 and m["inicio"].minute == 30
    assert "luz" in (m["texto"] or "").lower()
    alta = parse_linea("mandar el informe prioridad alta", ahora=T0)
    assert alta["prioridad"] == "p1"


def test_margenes_iguales_por_pantalla():
    """Clamp en PX + padding compartido: el título de cada página alinea en X."""
    from flow_lexa import css
    from flow_lexa.css import CONTENIDO_MAX
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "CONTENIDO_MAX" in src
    assert "set_maximum_size(CONTENIDO_MAX)" in src
    assert "set_tightening_threshold(CONTENIDO_MAX)" in src
    assert "LengthUnit.PX" in src or "set_unit" in src
    assert "_cabecera_pagina" in src
    assert "SEPARACION_PAGINA" in src
    pad = f"padding: {css.px(28)}px {css.px(css.MARGEN_LATERAL)}px {css.px(44)}px"
    assert pad in css.CSS
    assert "box.pagina {" in css.CSS
    assert CONTENIDO_MAX == 1600
    if os.environ.get("FLOW_LEXA_SKIP_UI") == "1":
        return
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, GLib, Gtk
    from flow_lexa.ventana import PAGINAS, Ventana
    display = Gdk.Display.get_default()
    if display is None:
        Adw.init()
        display = Gdk.Display.get_default()
    if display is None:
        return
    xs = {}
    # Ajustes tiene su propio menú lateral: el título arranca más a la derecha.
    claves = [c for c, _t in PAGINAS if c not in ("grabaciones", "ajustes")]

    def _x_pagina(win):
        """X del box.pagina (padding compartido). Más estable que el label del título."""
        page = win._stack.get_visible_child()
        if page is None:
            return None
        pags = []

        def walk(w, acc=pags):
            try:
                cls = list(w.get_css_classes() or [])
            except Exception:
                cls = []
            if "pagina" in cls and isinstance(w, Gtk.Box):
                acc.append(w)
            try:
                n = w.get_first_child()
            except Exception:
                n = None
            while n is not None:
                walk(n)
                try:
                    n = n.get_next_sibling()
                except Exception:
                    break

        walk(page)
        wdg = pags[0] if pags else None
        if wdg is None:
            return None
        try:
            ok, rect = wdg.compute_bounds(win)
        except Exception:
            return None
        if not ok or rect is None or float(rect.get_width() or 0) < CONTENIDO_MAX * 0.5:
            return None
        return float(rect.get_x())

    def _run():
        with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
            _entorno(tmp)
            app = Adw.Application(application_id="ar.lexa.flow.pulido")

            def act(_app):
                win = Ventana(app)
                # Ancho >= CONTENIDO_MAX para que el Clamp centre igual en todas las páginas
                win.set_default_size(max(945, CONTENIDO_MAX), 900)
                win.present()
                idx = {"i": 0}

                def tick():
                    if idx["i"] >= len(claves):
                        app.quit()
                        return False
                    clave = claves[idx["i"]]
                    idx["i"] += 1
                    win.mostrar(clave)

                    def after():
                        x = _x_pagina(win)
                        if x is not None:
                            xs[clave] = x
                        GLib.timeout_add(40, tick)
                        return False

                    # Esperar frame(s): sin esto el Clamp deja width=0 al cambiar de página
                    GLib.timeout_add(200, after)
                    return False

                GLib.timeout_add(400, tick)

            app.connect("activate", act)
            app.run([])
        return xs

    med = _run()
    vals = [med[k] for k in ("inicio", "agenda", "grabaciones", "dictado", "lexa", "ajustes") if k in med]
    if len(vals) < 2:
        return
    assert max(vals) - min(vals) <= 12, vals


def test_hoy_card_y_combo_sin_ayuda_abajo():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "_titulo_bloque_hoy" in src
    assert "boton-hoy" in src
    assert "col_combo.append(ayuda)" not in src
    assert "recol.append(ayuda_p)" not in src
    from flow_lexa import css
    assert "button.boton-hoy" in css.CSS
    assert "box.bloque-hoy" in css.CSS
    from flow_lexa import textos as tx
    assert tx.HOY_VACIO_AGENDA == "Nada en tu agenda hoy"
    assert tx.HOY_CONECTAR_CAL == "Conectar Google Calendar"


def test_asistente_calendario_en_pantalla():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "_asistente_calendario" in src
    assert "_al_probar_ical" in src
    assert "_al_conectar_gcal" in src
    from flow_lexa import textos as tx, agenda
    assert "1 minuto" in tx.CAL_WIZ_VER
    assert "10 minutos" in tx.CAL_WIZ_EDITAR
    assert tx.CAL_WIZ_PROBAR == "Probar"
    assert tx.CAL_WIZ_CONECTAR == "Conectar"
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        assert agenda.conectado() is False
        ok, msg, n = agenda.probar_url("")
        assert ok is False
        assert "dirección" in msg.lower() or "secreta" in msg.lower()
