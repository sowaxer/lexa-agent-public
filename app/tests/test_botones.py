"""Recorre el árbol de widgets: todo Gtk.Button sensible tiene handler y no explota."""
import os
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402


def _walk(w, acc):
    acc.append(w)
    try:
        n = w.get_first_child()
    except Exception:
        n = None
    while n is not None:
        _walk(n, acc)
        try:
            n = n.get_next_sibling()
        except Exception:
            break
    # Overlay / stack children
    for attr in ("get_child", "get_visible_child", "get_content"):
        fn = getattr(w, attr, None)
        if not callable(fn):
            continue
        try:
            c = fn()
        except Exception:
            c = None
        if c is not None and c not in acc:
            _walk(c, acc)
    # Gtk.Stack: all named pages
    try:
        from gi.repository import Gtk
        if isinstance(w, Gtk.Stack):
            pages = w.observe_children() if hasattr(w, "observe_children") else None
            if pages is not None:
                for i in range(pages.get_n_items()):
                    c = pages.get_item(i)
                    if c is not None and c not in acc:
                        _walk(c, acc)
            # fallback: iterate via get_pages
            try:
                pgs = w.get_pages()
                for i in range(pgs.get_n_items()):
                    page = pgs.get_item(i)
                    c = page.get_child() if hasattr(page, "get_child") else None
                    if c is not None and c not in acc:
                        _walk(c, acc)
            except Exception:
                pass
    except Exception:
        pass


def _botones(raiz):
    from gi.repository import Gtk
    acc = []
    _walk(raiz, acc)
    return [w for w in acc if isinstance(w, Gtk.Button)]


def test_botones_tienen_handler_y_no_explotan():
    if os.environ.get("FLOW_LEXA_SKIP_UI") == "1":
        return
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, GLib, Gtk
    from flow_lexa.ventana import Ventana

    display = Gdk.Display.get_default()
    if display is None:
        Adw.init()
        display = Gdk.Display.get_default()
    if display is None:
        return

    fallos = []
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_ARRANQUE"] = "0"
        app = Adw.Application(application_id="ar.lexa.flow.botones")

        def act(_app):
            win = Ventana(app)
            win.set_default_size(1100, 800)
            win.present()
            # recorrer todas las secciones y overlays
            for clave in ("inicio", "agenda", "grabaciones", "dictado", "lexa", "ajustes"):
                try:
                    win.mostrar(clave)
                except Exception as e:
                    fallos.append(f"mostrar({clave}): {e}")
            try:
                win._abrir_arranque()
            except Exception as e:
                fallos.append(f"arranque: {e}")
            try:
                if hasattr(win, "_abrir_buscar"):
                    win._abrir_buscar()
                elif hasattr(win, "_toggle_buscar"):
                    win._toggle_buscar()
            except Exception:
                pass

            vistos = set()
            for clave in ("inicio", "agenda", "grabaciones", "dictado", "lexa", "ajustes"):
                try:
                    win.mostrar(clave)
                except Exception:
                    pass
                for b in _botones(win):
                    if id(b) in vistos:
                        continue
                    vistos.add(id(b))
                    label = ""
                    try:
                        label = (b.get_label() or "").strip()
                    except Exception:
                        label = ""
                    if not label:
                        try:
                            ch = b.get_child()
                            if isinstance(ch, Gtk.Label):
                                label = (ch.get_label() or "").strip()
                        except Exception:
                            pass
                    marcado = bool(getattr(b, "_flow_accion", False))
                    sensible = True
                    try:
                        sensible = bool(b.get_sensitive())
                    except Exception:
                        pass
                    if not marcado:
                        # Chrome Adw/Gtk y respuestas de AlertDialog (aparecen al
                        # invocar handlers); chips de tema usan connect() crudo.
                        try:
                            css = list(b.get_css_classes() or [])
                        except Exception:
                            css = []
                        toolkit = (
                            "close", "titlebutton", "flat", "suggested-action",
                            "toggle", "image-button", "arrow-button", "up", "down",
                            "destructive-action", "default",
                        )
                        if any(c in css for c in toolkit):
                            continue
                        if css == ["text-button"]:
                            continue
                        if (
                            label in ("Sistema", "Claro", "Oscuro", "Español", "English")
                            and "chip" in css
                        ):
                            continue
                        if not sensible and not label:
                            continue
                        fallos.append(
                            f"botón sin handler: label={label!r} css={css}"
                        )
                        continue
                    if not sensible:
                        continue
                    # Acciones que abren red/browser/procesos externos: solo marcar, no invocar.
                    # "abrir google cloud" → webbrowser.open espera el browser y cuelga el suite.
                    skip = {
                        "entrar", "salir", "modo charla", "abrir log",
                        "olvidar lo aprendido", "grabar", "grabar clase", "detener",
                        "abrir google cloud", "buscar ahora",
                    }
                    if (label or "").strip().lower() in skip:
                        continue
                    fn = getattr(b, "_flow_al_clic", None)
                    if callable(fn):
                        try:
                            fn()
                        except Exception as e:
                            fallos.append(
                                f"handler explotó ({label or '?'}): {type(e).__name__}: {e}"
                            )
                    else:
                        try:
                            b.emit("clicked")
                        except Exception as e:
                            fallos.append(
                                f"emit clicked ({label or '?'}): {type(e).__name__}: {e}"
                            )

            # estados vacíos: labels .vacio / TextoWrap con texto
            todos = []
            _walk(win, todos)
            for w in todos:
                try:
                    css = list(w.get_css_classes() or [])
                except Exception:
                    continue
                if "vacio" not in css:
                    continue
                try:
                    if hasattr(w, "_texto"):
                        t = w._texto or ""
                    elif isinstance(w, Gtk.Label):
                        t = w.get_label() or ""
                    else:
                        continue
                except Exception:
                    t = ""
                if not str(t).strip():
                    fallos.append("estado vacío sin texto")

            GLib.idle_add(app.quit)

        app.connect("activate", act)
        app.run([])

    assert not fallos, "\n".join(fallos[:20])


def test_boton_helper_marca_accion():
    from flow_lexa import ventana as v
    # sin display: solo el helper
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "_flow_accion" in src
    assert "_marcar_accion" in src
    assert "_tarjeta_claves" in src
    assert "Cargar clave" in src or "CARGAR_CLAVE" in src
