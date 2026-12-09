"""Atajos de teclado de la pantalla Tareas. Lógica pura, sin GTK.

Se pueden personalizar desde Ajustes (persistidos en ajustes.atajos_json).
"""
import json
from flow_lexa import textos as tx

ACCIONES = (
    ("n", "nueva", tx.ATAJO_NUEVA),
    ("x", "completar", tx.ATAJO_COMPLETAR),
    ("slash", "buscar", tx.ATAJO_BUSCAR),
    ("Up", "arriba", tx.ATAJO_ARRIBA),
    ("Down", "abajo", tx.ATAJO_ABAJO),
    ("e", "editar", tx.ATAJO_EDITAR),
    ("Delete", "papelera", tx.ATAJO_PAPELERA),
    ("question", "ayuda", tx.ATAJO_VER),
)

# (clave_accion, tecla_por_defecto, descripción UI)
EDITABLES = (
    ("nueva", "n", tx.ATAJO_NUEVA),
    ("completar", "x", tx.ATAJO_COMPLETAR),
    ("buscar", "/", tx.ATAJO_BUSCAR),
    ("arriba", "Up", tx.ATAJO_ARRIBA),
    ("abajo", "Down", tx.ATAJO_ABAJO),
    ("editar", "e", tx.ATAJO_EDITAR),
    ("papelera", "Delete", tx.ATAJO_PAPELERA),
    ("ayuda", "?", tx.ATAJO_VER),
)

TECLAS_BASE = {
    "n": "nueva",
    "N": "nueva",
    "x": "completar",
    "X": "completar",
    "/": "buscar",
    "slash": "buscar",
    "Up": "arriba",
    "uparrow": "arriba",
    "Down": "abajo",
    "downarrow": "abajo",
    "e": "editar",
    "E": "editar",
    "Delete": "papelera",
    "KP_Delete": "papelera",
    "?": "ayuda",
    "question": "ayuda",
}

FOCO_TEXTO = ("Entry", "TextView", "SearchEntry", "Text", "PasswordEntry")


def foco_es_texto(tipo):
    """True si el widget con foco es un campo de texto (por nombre de clase)."""
    if tipo is None:
        return False
    if not isinstance(tipo, str):
        tipo = type(tipo).__name__
    return tipo in FOCO_TEXTO or tipo.endswith("Entry")


def mapa_actual(path=None):
    """clave_accion → tecla guardada (o default)."""
    out = {clave: tecla for clave, tecla, _d in EDITABLES}
    try:
        from flow_lexa import ajustes
        bruto = ajustes.leer("atajos_json", path=path) or "{}"
        data = json.loads(bruto) if isinstance(bruto, str) else (bruto or {})
    except Exception:
        data = {}
    if isinstance(data, dict):
        for k, v in data.items():
            if k in out and str(v or "").strip():
                out[k] = str(v).strip()
    return out


def guardar_tecla(accion, tecla, path=None):
    accion = str(accion or "").strip()
    tecla = str(tecla or "").strip()
    if not accion or not tecla:
        return False
    mapa = mapa_actual(path=path)
    if accion not in mapa:
        return False
    # Una tecla = una acción: si otra ya la usa, esa quedaría muerta.
    def _canon(t):
        t = {"slash": "/", "question": "?", "uparrow": "Up", "downarrow": "Down",
             "KP_Delete": "Delete"}.get(t, t)
        return t.lower() if len(t) == 1 else t
    for otra, t in mapa.items():
        if otra != accion and _canon(t) == _canon(tecla):
            return False
    mapa[accion] = tecla
    try:
        from flow_lexa import ajustes
        ajustes.guardar("atajos_json", json.dumps(mapa, ensure_ascii=False), path=path)
    except Exception:
        return False
    return True


def _teclas_efectivas(path=None):
    """Mapa tecla → acción incluyendo personalizaciones."""
    out = dict(TECLAS_BASE)
    mapa = mapa_actual(path=path)
    # quitar viejas teclas de esas acciones y poner las nuevas
    for accion, tecla in mapa.items():
        for k, a in list(out.items()):
            if a == accion:
                del out[k]
        out[tecla] = accion
        if len(tecla) == 1 and tecla.isalpha():
            out[tecla.lower()] = accion
            out[tecla.upper()] = accion
    return out


# Compat: código viejo lee TECLAS
TECLAS = TECLAS_BASE


def interpretar(tecla, *, foco_texto=False, pagina="tareas", hay_seleccion=False, ctrl=False, path=None):
    """Devuelve {'accion': str} o None.

    Los atajos de Tareas solo corren en esa pantalla y si no hay un campo
    de texto con foco. Ctrl no los activa (dejan paso a Ctrl+N / Ctrl+K).
    """
    if ctrl:
        return None
    # Menú nuevo: sección «agenda» (pestaña tareas) o clave vieja «tareas».
    if (pagina or "") not in ("tareas", "agenda"):
        return None
    if foco_texto:
        return None
    acc = _teclas_efectivas(path=path).get(str(tecla or ""))
    if not acc:
        return None
    return {"accion": acc, "requiere_sel": acc in ("completar", "editar", "papelera")}


def _etiqueta_tecla(tecla):
    t = str(tecla or "")
    if t in ("Delete", "KP_Delete"):
        return "Supr"
    if t in ("Up", "uparrow"):
        return "↑"
    if t in ("Down", "downarrow"):
        return "↓"
    return t


def ayuda(path=None):
    """Lista (tecla, descripción) para el diálogo '?'."""
    mapa = mapa_actual(path=path)
    return [
        (_etiqueta_tecla(mapa.get("nueva", "n")), tx.ATAJO_NUEVA),
        (_etiqueta_tecla(mapa.get("completar", "x")), tx.ATAJO_COMPLETAR),
        (_etiqueta_tecla(mapa.get("buscar", "/")), tx.ATAJO_BUSCAR),
        ("↑ ↓", tx.ATAJO_MOVERSE),
        (_etiqueta_tecla(mapa.get("editar", "e")), tx.ATAJO_EDITAR),
        (_etiqueta_tecla(mapa.get("papelera", "Delete")), tx.ATAJO_PAPELERA_UNDO),
        (_etiqueta_tecla(mapa.get("ayuda", "?")), tx.ATAJO_VER_LISTA),
    ]
