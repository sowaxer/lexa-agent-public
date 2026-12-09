"""Navegación: 6 secciones + pestañas. Las claves viejas redirigen.

Sin GTK. La CLI y la voz siguen pudiendo pedir `tareas`, `historial`,
`llamadas`, `notas`, etc.
"""

# Secciones del menú (orden fijo). Grabaciones = llamadas + clases/notas.
SECCIONES = (
    "inicio",
    "lexa",
    "agenda",
    "grabaciones",
    "dictado",
    "ajustes",
)

# Pestañas dentro de una sección. Clave → (clave_pestana, etiqueta_ui).
# Diccionario/snippets/estilos viven en Dictado (los aliases viejos redirigen).
# Agenda abre siempre en Calendario (Google Calendar es lo principal).
PESTANAS = {
    "agenda": (
        ("calendario", "Calendario"),
        ("tareas", "Tareas"),
    ),
    "dictado": (
        ("historial", "Historial"),
        ("diccionario", "Diccionario"),
        ("snippets", "Snippets"),
        ("estilos", "Estilos"),
    ),
    "ajustes": (
        ("general", "General"),
        ("claves", "Claves API"),
        ("lexa_voz", "Voz y atajos"),
        ("dictado", "Dictado y grabaciones"),
        ("calendario", "Calendario"),
        ("privacidad", "Privacidad"),
        ("sistema", "Sistema"),
        ("papelera", "Papelera"),
    ),
}

# Claves históricas → (sección, pestaña o None).
# gastos → Inicio (detalle de uso/gasto en menú). papelera → Ajustes.
# llamadas / notas → Grabaciones (el filtro lo aplica ventana.mostrar).
ALIASES = {
    "inicio": ("inicio", None),
    "agenda": ("agenda", "calendario"),
    "grabaciones": ("grabaciones", None),
    "llamadas": ("grabaciones", None),
    "notas": ("grabaciones", None),
    "dictado": ("dictado", "historial"),
    "lexa": ("lexa", None),
    "ajustes": ("ajustes", "general"),
    "tareas": ("agenda", "tareas"),
    "calendario": ("agenda", "calendario"),
    "historial": ("dictado", "historial"),
    "diccionario": ("dictado", "diccionario"),
    "snippets": ("dictado", "snippets"),
    "estilos": ("dictado", "estilos"),
    "atajos_texto": ("dictado", "snippets"),
    "papelera": ("ajustes", "papelera"),
    "gastos": ("inicio", None),
    "uso": ("inicio", None),
    "privacidad": ("ajustes", "privacidad"),
    "claves": ("ajustes", "claves"),
    "sistema": ("ajustes", "sistema"),
}

# Orden para animaciones del stack (solo secciones del menú).
PAGINAS_ORDEN = SECCIONES


def normalizar_clave(clave):
    return str(clave or "").strip().lower()


def resolver(clave):
    """(seccion, pestana). pestana puede ser None.

    Claves desconocidas → inicio. `gastos` → inicio. `papelera` → ajustes.
    """
    k = normalizar_clave(clave)
    if not k:
        return "inicio", None
    if k in ALIASES:
        return ALIASES[k]
    if k in SECCIONES:
        return k, None
    return "inicio", None


def seccion_de(clave):
    return resolver(clave)[0]


def pestanas_de(seccion):
    """Lista de (clave, etiqueta) o ()."""
    return list(PESTANAS.get(seccion) or ())


def es_clave_conocida(clave):
    k = normalizar_clave(clave)
    return k in ALIASES or k in SECCIONES


def destino_stack(clave):
    """Nombre del hijo del Gtk.Stack (siempre una sección del menú)."""
    return seccion_de(clave)


def filtro_grabaciones(clave):
    """Filtro de lista al abrir Grabaciones por clave vieja o nueva.

    llamadas → solo no-clase; notas → todas; grabaciones → None (no tocar).
    """
    k = normalizar_clave(clave)
    if k == "llamadas":
        return "llamadas"
    if k == "notas":
        return "todas"
    return None
