"""Textos visibles de Lexa. Español rioplatense (vos). Cambiá acá, no en la UI.

Sin jerga interna: nada de nombres de archivos, variables ni formatos técnicos.
"""
import os

APP = "Lexa Agent"
VENTANA = "Lexa"

# Palabras que no deben aparecer en los textos que ve el usuario.
JERGA_PROHIBIDA = (
    "DICTADO_ESC",
    "DICTADO_MANOS_LIBRES",
    "DICTADO_MAX_SEGUNDOS",
    "DICTADO_IDIOMA",
    "voz_gasto",
    "config.txt",
    "RRULE",
    "snapshot",
    "client_id",
    "client_secret",
    "AAAA-MM-DD",
    "PAPELERA_DIAS",
    "word_overrides",
    "FLOW_LEXA",
    "whisper-large",
    "gtk-enable-animations",
)

# Tildes que tienen que estar bien en el copy.
TILDES_OK = (
    "día",
    "días",
    "búsquedas",
    "configuración",
    "también",
    "después",
    "más",
    "fácil",
    "aquí",
    "así",
    "está",
    "están",
    "próximas",
    "próximos",
)

NAV = (
    ("inicio", "Inicio", "go-home-symbolic"),
    ("lexa", "Lexa", "audio-input-microphone-symbolic"),
    ("agenda", "Agenda", "x-office-calendar-symbolic"),
    ("grabaciones", "Grabaciones", "audio-x-generic-symbolic"),
    ("dictado", "Dictado", "document-open-recent-symbolic"),
)
NAV_PIE = (
    ("ajustes", "Ajustes", "emblem-system-symbolic"),
)

TITULO_PAGINA = {
    "inicio": "Inicio",
    "agenda": "Agenda",
    "grabaciones": "Grabaciones",
    "dictado": "Dictado",
    "lexa": "Lexa",
    "ajustes": "Ajustes",
    # Claves viejas (CLI / voz / títulos de pestaña) → misma sección
    "llamadas": "Grabaciones",
    "notas": "Grabaciones",
    "tareas": "Tareas",
    "calendario": "Calendario",
    "historial": "Historial",
    "gastos": "Uso y gasto",
    "diccionario": "Diccionario",
    "snippets": "Atajos de texto",
    "estilos": "Estilos",
    "papelera": "Papelera",
    "general": "General",
    "lexa_voz": "Voz y atajos",
    "claves": "Claves API",
    "atajos": "Atajos de teclado",
    "uso": "Uso y gasto",
    "privacidad": "Privacidad",
    "sistema": "Sistema",
}

USO_GASTO_NAV = "Uso y gasto"
NAV_MENU = "Menú"
USO_GASTO_HOY = "Hoy {usd}"
USO_GASTO_MES = "Mes {usd}"
KPI_GASTO_HOY = "Gasto de hoy"
PISTA_TAREAS_VOZ = (
    "y decí: tareas: comprar leche, llamar al contador…"
)
TECLA_F12 = "F12"
TEMA_CLARO = "Claro"
TEMA_OSCURO = "Oscuro"
TEMA_SISTEMA = "Sistema"
MODO_SILENCIO = "No molestar"
MODO_SILENCIO_DET = "Sin sonido de recordatorios ni avisos hablados."
ATAJO_CAMBIAR = "Cambiar"
ATAJO_CAPTURANDO = "Apretá la nueva combinación…"
GRABACIONES_SUB = ""
LLAMADAS_SUB = GRABACIONES_SUB  # alias legacy
LLAMADAS_ESTADO_IDLE = "Grabar"
LLAMADAS_ESTADO_ON = "{tiempo}"
LLAMADAS_NIVEL = "Nivel de audio"
LLAMADAS_LISTA = "Grabaciones"
GRABAR_TIT = "Grabar llamada"
GRABAR_SUB = "Lexa la transcribe y la resume"
GRABACIONES_VACIO = "Todavía no hay grabaciones. Tocá Grabar arriba."
LLAMADAS_VACIO = GRABACIONES_VACIO
GRABACION_LISTA = "Grabación lista"
NOTAS_SUB = ""

# --- Privacidad (Dictado, primer arranque, Ajustes) ---
PRIVACIDAD = (
    "El audio del dictado y de la charla con Lexa se transcribe en Groq si cargaste su clave. "
    "Lexa manda texto al proveedor de IA que elijas (por ejemplo Gemini o Claude). "
    "La pantalla, los mails y las transcripciones de llamadas solo salen cuando los pedís. "
    "Una vez por día Lexa pregunta a GitHub si hay versión nueva (se apaga en Ajustes › General)."
)

# --- Menú / pestañas ---
AGENDA_SUB = ""
DICTADO_SUB = ""
PESTANA_ATAJOS = "Atajos de texto"
BUSCAR_PALETA = "Ir a…, acciones o buscar"
BUSCAR_VACIO = "Escribí para ir a una sección, buscar o correr una acción. Esc cierra."
BUSCAR_NADA = "Nada con esa búsqueda."
ACCION_NUEVA_TAREA = "Nueva tarea"
ACCION_GRABAR = "Grabar"
ACCION_DETENER = "Detener grabación"
ACCION_CAPTURA = "Captura rápida al Inbox"
ACCION_IR = "Ir a {nombre}"

# --- Estado del sistema ---
ESTADO_SIST = "Estado del sistema"
ESTADO_SIST_DET = "Micrófono, dictado, claves y servicios. Nunca muestra el valor de una clave."
COMO_ARREGLAR = "Cómo arreglarlo"
CARGAR_CLAVE = "Cargar clave"
COMANDO_COPIADO = "Comando copiado"

# --- Claves API (Ajustes) ---
CLAVES_ANTHROPIC = "Anthropic (Claude)"
CLAVES_GROQ = "Transcripción (Groq)"
CLAVES_GCAL = "Google Calendar"
CLAVES_GCAL_SI = "Conectado"
CLAVES_GCAL_NO = "No conectado"
CLAVES_GCAL_PASOS = (
    "1. Abrí Google Cloud y creá un proyecto (por ejemplo, Lexa).",
    "2. Activá la API de Google Calendar.",
    "3. Creá un ID de cliente de tipo Aplicación de escritorio.",
    "4. Pegá acá el ID y el secreto, y tocá Conectar.",
)
CLAVES_ANTHROPIC_DESBLOQUEA = "Órdenes con F12, charla y resúmenes. La búsqueda web y el gasto en dólares funcionan solo con Claude."
CLAVES_GROQ_DESBLOQUEA = "Pasa tu voz a texto: dictado y transcripción de grabaciones. Es Groq (no Grok) y tiene un plan gratis para empezar."
CLAVES_GCAL_DESBLOQUEA = "Agenda con tu calendario"
CLAVES_AYUDA = "Las claves se guardan solo en esta compu y nunca se muestran completas."
CLAVES_CIFRADAS = "Las claves se guardan cifradas en el llavero del sistema, solo en esta compu, y nunca se muestran completas."
CLAVES_SIN_LLAVERO = ("Tu sistema no tiene llavero (gnome-keyring o KWallet): las claves se guardan SIN cifrar, "
                      "solo legibles por tu usuario. Instalá gnome-keyring y volvé a abrir Lexa para cifrarlas.")
CLAVES_SIN_LLAVERO_AVISO = "Claves sin cifrar: tu sistema no tiene llavero. Lexa sigue andando igual (más en Ajustes › Claves)."
CLAVES_MIGRADAS = "Listo: tus claves ahora están cifradas en el llavero del sistema."
CLAVES_SIN_CLAVE = "Sin claves la app funciona igual: agenda y tareas quedan locales."
TECLA_LEXA_NOTA = "La tecla de Lexa se aplica en Hyprland."
CLAVES_PROBAR = "Probar"
CLAVES_GUARDAR = "Guardar"
CLAVES_CAMPO_ANTHROPIC = "Clave de Anthropic"
CLAVES_CAMPO_GROQ = "Clave de Groq"
CLAVES_XAI = "Voz premium (xAI)"
CLAVES_CAMPO_XAI = "Clave de xAI"
ARRANQUE_XAI_DET = "Opcional: con clave de xAI, Lexa habla con una voz natural (Eve). Sin clave habla la voz local, robótica pero sin internet. Podés ponerla después en Ajustes › Claves."
CLAVES_XAI_DESBLOQUEA = "La voz de Lexa suena con Eve de xAI. Sin clave o sin activar, habla la voz local (robótica, sin internet). El texto que se lee viaja a xAI."
CLAVES_XAI_SWITCH = "Hablar con la voz premium"
CLAVE_XAI_CORTA = 'La clave de xAI es muy corta'
IA_TIT = "Proveedor de IA"
IA_SIN_CLAVE = "Sin clave de IA, Lexa solo entiende comandos simples; la charla, los resúmenes y las órdenes más libres necesitan una."
IA_CAMPO_CLAVE = "Clave de API (pegala acá)"
IA_CAMPO_CLAVE_OPC = "Clave de API (opcional)"
IA_PROVEEDORES = ("Gemini", "Claude", "ChatGPT", "OpenRouter", "Ollama (local, sin clave)", "Otro compatible con OpenAI")  # mismo orden que claves.PROVEEDORES_IA
IA_ELEGIR = "Elegí un proveedor…"
IA_ETIQ_GEMINI = "Gemini · Sugerido (nivel gratis)"
IA_ETIQ_CLAUDE = "Claude · simple, muy buena calidad"
IA_SUGERENCIA = "Sugerido: Google Gemini (lo más fácil, tiene nivel gratis). También Claude (simple, muy buena calidad), ChatGPT, OpenRouter u Ollama (local, gratis, sin clave)."
IA_NO_CONFIGURADA = "No hay proveedor de IA configurado. Elegí uno en Ajustes → Claves (sugerido: Google Gemini, tiene nivel gratis; también Claude, OpenAI, OpenRouter u Ollama)."
IA_CONSEGUIR_CLAVE = "Conseguir la clave de {nombre}"
IA_DETECTADO = "Detectado: {nombre}"
IA_URL = "Dirección (URL)"
IA_AVANZADO = "Avanzado"
IA_MODELO = "Modelo (opcional)"
IA_CONFIGURADO = "{nombre} configurado ({mascara})"
IA_CONFIGURADO_SIN = "{nombre} configurado"
IA_ELEGI_PROVEEDOR = "Elegí un proveedor de IA."
CLAVE_IA_CORTA = "La clave es demasiado corta."
IA_FALTA_URL = "Falta la dirección (URL) del servicio."
GCAL_DESCONECTAR = "Desconectar"
GCAL_DESCONECTAR_PREG = "¿Desconectar Google Calendar?"
GCAL_DESCONECTAR_DET = "Lexa deja de ver y crear eventos en tu calendario. Podés volver a conectarlo."
CLAVES_OK = "Funciona"
CLAVES_MALA = "Clave inválida"
CLAVES_SIN_RED = "Sin conexión"
CLAVES_GUARDADA = "Clave guardada ({mascara})"
CLAVES_FALTA = "Pegá la clave y tocá Probar o Guardar."

# --- Primer arranque ---
ARRANQUE_TIT = "Primeros pasos"
ARRANQUE_PASO1 = "Micrófono"
ARRANQUE_PASO1_DET = "Lexa necesita el micrófono para el dictado y las llamadas."
ARRANQUE_PASO2 = "Claves"
ARRANQUE_PASO2_DET = (
    "Groq para el dictado y el proveedor de IA que elijas para Lexa. "
    "Podés cargarlas acá; nunca se muestran enteras."
)
ARRANQUE_PASO3 = "Probar F12 y Copilot"
ARRANQUE_PASO3_DET = (
    "Copilot = dictado. F12 = Lexa. Probá los dos cuando quieras; "
    "no hace falta hacerlo ahora."
)
ARRANQUE_SIGUIENTE = "Siguiente"
ARRANQUE_ATRAS = "Atrás"
ARRANQUE_LISTO = "Listo"
ARRANQUE_SALTEAR = "Saltear"
ARRANQUE_REABRIR = "Volver a ver la guía"
ARRANQUE_REABRIR_DET = "Repasá idioma, claves, calendario, Obsidian y micrófono."

# --- Primer arranque: guía de 6 pasos ---
ARRANQUE_SUB = "Ocho pasos cortos. Podés saltearlos y volver desde Ajustes. Lexa no trae claves: cada persona usa las suyas, guardadas solo en su compu."
ARRANQUE_PASO_DE = "{n} de {total}"
ARRANQUE_P_IDIOMA = "Idioma"
ARRANQUE_P_SISTEMA = "Tu sistema"
ARRANQUE_P_CLAVES = "Claves"
ARRANQUE_P_GCAL = "Calendario (opcional)"
ARRANQUE_P_OBSIDIAN = "Obsidian (opcional)"
ARRANQUE_P_MIC = "Micrófono"
ARRANQUE_IDIOMA_DET = "Elegí el idioma de la app. Se aplica al terminar la guía."
ARRANQUE_IDIOMA_REINICIA = "La app se reinicia al terminar para aplicar el idioma."
ARRANQUE_SISTEMA_DET = "Esto es lo que encontramos en esta compu."
SISTEMA_HYPR_OK = "{escritorio} detectado: F12 y dictado disponibles."
SISTEMA_HYPR_SIN_HW = "{escritorio} detectado: F12 disponible; el dictado necesita hyprwhspr."
SISTEMA_OTRO = "{escritorio} detectado: la app funciona; F12 con un atajo de tu escritorio (flow-lexa atajos instalar) y dictado con hyprwhspr."
SISTEMA_DESCONOCIDO = "No pudimos identificar tu escritorio: la app funciona; F12 con un atajo de tu escritorio (flow-lexa atajos instalar) y dictado con hyprwhspr."
SISTEMA_MIC_SI = "Micrófono detectado."
SISTEMA_MIC_NO = "No encontramos un micrófono; podés seguir y revisarlo después."
ARRANQUE_CLAVES_DET = "Son opcionales. Pegá la clave, tocá Probar y después Guardar."
CLAVES_CONSEGUIR = "Conseguir clave"
CLAVES_PROBANDO = "Probando…"
CLAVES_VALIDA = "Válida"
CLAVES_INVALIDA = "Inválida"
ARRANQUE_GCAL_DET = "Para ver tu agenda en Lexa. Lo más fácil es el link secreto de tu calendario. Podés hacerlo después."
ARRANQUE_OBSIDIAN_DET = "Si usás Obsidian, elegí tu carpeta para guardar notas ahí. Podés hacerlo después."
ARRANQUE_MIC_DET = "Lexa usa el micrófono para el dictado y las grabaciones."
ARRANQUE_RESUMEN_TIT = "Todo listo"
ARRANQUE_RESUMEN_DET = "Esto es lo que quedó configurado. Lo podés cambiar cuando quieras en Ajustes."
ARRANQUE_RES_SI = "Listo"
ARRANQUE_RES_NO = "Sin configurar"
ARRANQUE_EMPEZAR = "Empezar"

# --- Primer arranque: paso Dictado ---
ARRANQUE_P_DICTADO = "Dictado"
ARRANQUE_DICTADO_DET = "Una tecla para dictar ({dictar}) y otra para hablar con Lexa ({lexa})."
DICTADO_HW_OK = "hyprwhspr está instalado y andando: el dictado ya funciona."
DICTADO_HW_FALTA = "Falta hyprwhspr, el motor del dictado. Instalalo con este comando y volvé a abrir la guía:"
DICTADO_HW_APAGADO = "hyprwhspr está instalado pero apagado. Tocá Arreglar para encenderlo."
DICTADO_COPIAR_CMD = "Copiar comando"
DICTADO_ARREGLAR = "Arreglar"
DICTADO_PRUEBA_TIT = "Probalo (opcional)"
DICTADO_PRUEBA_DET = "Hacé clic en el campo, apretá {dictar} y decí algo: tu voz se escribe acá."
DICTADO_PRUEBA_PH = "Tu dictado aparece acá…"
DICTADO_PRUEBA_OK = "Funciona: el dictado escribió lo que dijiste."

# --- Dictado: pestañas movidas desde Ajustes ---
DICT_HUB_MOVIDO_TIT = "Diccionario, atajos de texto y estilos"
DICT_HUB_MOVIDO_DET = "Ahora están en Dictado, en sus propias pestañas."
DICT_HUB_IR = "Abrir en Dictado"

# --- Tareas ↔ calendario (detalle) ---
TAREAS_EN_CAL = "En el calendario"
TAREAS_EN_CAL_DET = (
    "Si tiene fecha, Lexa mantiene el evento al día. "
    "Al completar la tarea, el evento queda."
)


def titulo_ventana(pagina="inicio"):
    nom = TITULO_PAGINA.get(pagina) or "Inicio"
    if nom == VENTANA:
        return VENTANA
    return f"{VENTANA} · {nom}"


# --- Inicio / Hoy ---
HOY_AGENDA = "Agenda"
HOY_TAREAS = "Tareas"
HOY_INBOX = "Inbox"
HOY_VACIO_AGENDA = "Nada en tu agenda hoy"
HOY_VACIO_TAREAS = "No hay tareas para hoy"
TAREAS_AL_DIA = "Todo al día"
HOY_VACIO_INBOX = "No hay notas nuevas"
HOY_CONECTAR_CAL = "Conectar Google Calendar"
HOY_GASTO_AYER = "Ayer gastaste {usd} USD"
HOY_MAILS = "Mails"
HOY_MAILS_ERROR = "No pude leer los mails"
HOY_NOTICIAS = "Noticias"
MEMORIA_TIT = "Lo que Lexa recuerda de vos"
MEMORIA_DET = 'Lo aprende de lo que le decís en la charla. Se guarda en tu carpeta de Obsidian.'
MEMORIA_VACIA = "Todavía no recuerda nada."
MEMORIA_BORRAR = "Borrar"
MEMORIA_BORRAR_TODO = "Borrar todo"
HOY_RESUMEN = "Resumen del día"
HOY_LEER = "Leer en voz alta"
HOY_NOTA = "Nota"
BTN_GRABAR = "Grabar"
BTN_GRABAR_CLASE = "Grabar clase"
BTN_DETENER = "Detener"
TIP_GRABAR = "Grabá el micrófono y el audio de la otra persona. Avisale que se graba."
KPI_DICTADO_HOY = "Dictado hoy"
KPI_ORDENES_HOY = "Órdenes Lexa hoy"
KPI_LLAMADAS_MES = "Llamadas del mes"
KPI_RACHA = "Racha"
KPI_PALABRAS = "Palabras"
KPI_VELOCIDAD = "Velocidad"
KPI_TIEMPO = "Tiempo ahorrado en total (estimado)"
UNIDAD_PALABRAS = "palabras"
UNIDAD_ORDENES = "órdenes"
UNIDAD_DIAS = "días"
UNIDAD_PPM = "ppm"
SEMANA = "Esta semana"
ULTIMOS_DICTADOS = "Últimos dictados"
VACIO_DICTADOS = "Todavía no hay dictados. Tocá Copilot y van a aparecer acá."
PLANTILLA_TIP = "Plantilla del resumen de la nota"

# --- Grabaciones (lista + detalle) ---
NOTAS_BUSCAR = "Buscar en las grabaciones"
NOTAS_FILTRO_TODAS = "Todas"
NOTAS_FILTRO_CLASES = "Clases"
NOTAS_FILTRO_LLAMADAS = "Llamadas"
NOTAS_VACIO_LISTA = GRABACIONES_VACIO
NOTAS_VACIO_FILTRO = "Nada con ese filtro."
NOTAS_VACIO_DETALLE = "Elegí una grabación a la izquierda, o grabá una nueva arriba."
NOTAS_MIS = "Mis notas"
NOTAS_MIS_PLACEHOLDER = "Escribí durante o después de la llamada o clase…"
NOTAS_AGREGAR_ESCRITA = "Agregar nota escrita"
NOTAS_LEXA = "Resumen"
NOTAS_RESUMIR = "Resumir con Lexa"
NOTAS_RERESUMIR = "Volver a resumir"
NOTAS_VER_TRANS = "Ver transcripción"
NOTAS_TRANS_TIT = "Transcripción"
NOTAS_SIN_VOZ = "No se detectó voz"
NOTAS_SIN_VOZ_AYUDA = "El audio quedó guardado. Podés procesarlo de nuevo."
NOTAS_PROCESAR_NUEVO = "Procesar de nuevo"
NOTAS_SIN_TAREAS = "No salió ninguna tarea."
NOTAS_TIPO_CLASE = "Clase"
NOTAS_TIPO_LLAMADA = "Llamada"
NOTAS_MENU_COPIAR = "Copiar resumen"
NOTAS_MENU_EJECUTIVO = "Resumen ejecutivo"
NOTAS_MENU_PUNTOS = "Puntos clave"
NOTAS_MENU_MAIL = "Mail de seguimiento"
NOTAS_MENU_GUARDAR = "Guardar como…"
NOTAS_MENU_CEREBRO = 'Enviar a Obsidian'
NOTAS_MENU_ACTUALIZAR = "Actualizar nota"
NOTAS_MENU_QUITAR = 'Quitar de Obsidian'
NOTAS_MENU_BORRAR = "Borrar"
NOTAS_COPIAR_TRANS = "Copiar transcripción"

# --- Lexa ---
LEXA_SUB = ""
LEXA_ESTADO = "Estado"
LEXA_DICTADO = "Dictado: {dictado} · {mic}"
LEXA_CHARLA = "Modo charla"
LEXA_HABLAR = "Hablar con Lexa"
TECLA_DICTAR_TIT = "Tecla de dictado"
ARRANQUE_P_TECLAS = "Tus teclas"
ARRANQUE_TECLAS_DET = "Elegí con qué tecla querés dictar y con cuál hablar con Lexa. Tocá una y apretá la combinación nueva."
TECLAS_DICTAR_TIT = "Dictar"
TECLAS_DICTAR_SUB = "Hablás y se escribe donde tengas el cursor"
TECLAS_LEXA_TIT = "Hablar con Lexa"
TECLAS_LEXA_SUB = "Pedile cosas, charlá, que abra apps por vos"
TECLAS_COMO_TIT = "Cómo se usan"
TECLAS_COMO = "Un toque empieza y otro toque termina. Si la mantenés apretada, graba mientras la sostenés. Doble toque: manos libres. Esc cancela."
TECLAS_CAMBIAR_DESPUES = "Las podés cambiar cuando quieras en Ajustes › Voz y atajos."
TECLA_REPETIDA = "Esa tecla ya la usa la otra acción. Elegí una distinta."
LEXA_BURBUJA = "Burbuja en pantalla"
ACC_HABLAR = "Hablar con Lexa"
ACC_GRABAR = "Grabar llamada"
ACC_TAREA = "Nueva tarea"
ACC_LEER_DIA = "Leer el día"
EVENTO_EN_CURSO = "En curso"
EVENTO_PROXIMO = "Próximo"
EVENTO_QUEDAN = "Quedan {t}"
EVENTO_FALTAN = "Empieza en {t}"
LEXA_CUANDO_HABLAS = "Cuándo le hablás"
LEXA_MAPA_CALOR = "Tus últimas 4 semanas"
LEXA_NO_ENTENDI = "Lo que Lexa no entendió"
LEXA_NO_ENTENDI_DET = "Las frases de este mes que no pudo resolver. Enseñale qué querías decir."
LEXA_ENSENAR = "Enseñarle"
LEXA_REPASO = "Lo que aprendió solo"
LEXA_REPASO_DET = "Cada noche repasa tus órdenes. Si algo no te sirve, deshacelo."
LEXA_REPASO_VACIO = "Todavía no aprendió nada nuevo."
LEXA_REPASO_DESHACER = "Deshacer"
LEXA_ENSENAR_TIT = "Enseñarle a Lexa"
KPI_ORDENES_MES = "Órdenes del mes"
KPI_RESUELTAS = "Resueltas"
KPI_LOCAL = "Local (0 USD)"
GASTO_CLAUDE = "Gasto de Claude (Anthropic)"
GASTO_HOY_TOPE = "{usd} USD hoy  ·  {n} llamadas"
GASTO_MES_PRESU = "{mes} USD este mes  ·  presupuesto {tope} USD"
ULTIMOS_14 = "Últimos 14 días"
BUSQUEDAS = "Búsquedas"
BUSQUEDAS_CUENTA = "{n} de {tope}  ·  aviso a las {aviso}"
BUSQUEDAS_TOPE = "Llegaste al tope de búsquedas de este mes."
BUSQUEDAS_AVISO = "Aviso: ya van {n} búsquedas (tope {tope})."
MODO_CHARLA = "Modo charla"
OLVIDAR = "Olvidar lo aprendido"
ABRIR_LOG = "Abrir el registro"
ULTIMAS_ORDENES = "Últimas órdenes"
LO_QUE_MAS = "Lo que más pedís"
ATAJOS_LEXA = "Atajos"
USO_GASTO_TIT = "Uso y gasto"
USO_GASTO_SUB = "Órdenes, búsquedas y gasto (Claude + Groq)."

# --- Tareas / recordatorios ---
TAREAS_SUB = ""
FILTRO_HOY = "Hoy"
FILTRO_PROXIMAS = "Próximas"
FILTRO_PROYECTOS = "Proyectos"
FILTRO_HECHAS = "Hechas"
TAREAS_NUEVA = "Nueva"
TAREAS_PLACEHOLDER = "llamar a Ana mañana 4pm #casa p2"
TAREAS_TIP = "Apretá F12 y decí: tareas: comprar leche, llamar al contador…"
TAREAS_DECILE = "Decile a Lexa"
TAREAS_PISTA_F12 = "Apretá"
TAREAS_AVANZADO = "Más opciones"
TAREAS_RESPONSABLE = "Quién"
TAREAS_PRIORIDAD = "Prioridad"
TAREAS_FECHA = "Fecha"
TAREAS_HORA = "Hora"
TAREAS_NOTAS = "Notas"
TAREAS_PROYECTO = "Proyecto"
TAREAS_REPETIR = "Se repite"
TAREAS_RECORDAR = "Recordarme"
TAREAS_CALENDARIO = "En el calendario"
TAREAS_CALENDARIO_DETALLE = (
    "Si tiene fecha, Lexa crea o actualiza el evento. "
    "Con hora suena en el celular. Al completar la tarea, el evento queda."
)
TAREAS_VACIO = "No hay tareas acá. Decile a Lexa arriba: es más fácil así."
TAREAS_VACIO_PROY = "Todavía no hay proyectos."
TAREAS_CREADA = "Tarea creada"
TAREAS_BORRAR = "Borrar"
TAREAS_EDITAR = "Editar"
TAREAS_EDITAR_TIT = "Editar tarea"
TAREAS_EDITAR_TEXTO = "Tarea"
TAREAS_EDITAR_FECHA = "Fecha: 25/12/2026"
TAREAS_EDITAR_HORA = "Hora: 18:30"
TAREAS_EDITAR_VACIA = "Escribí la tarea"
TAREAS_EDITAR_MAL_FECHA = "Revisá la fecha o la hora"
TAREAS_EDITADA = "Tarea actualizada"
TAREAS_SELECCIONAR = "Seleccionar"
TAREAS_SEL_TODO = "Seleccionar todo"
TAREAS_SEL_NINGUNA = "Quitar todo"
TAREAS_SEL_CANCELAR = "Cancelar"
TAREAS_BUSCAR = "Buscar tareas…"
TAREAS_DETALLE = "Detalle"
TAREAS_SIN_SEL = "Elegí una tarea para ver el detalle."
TAREAS_COMPLETAR_ESTA = "Completar solo esta"
TAREAS_DETENER_SERIE = "Detener la serie"
TAREAS_SERIE_TIT = "Esta tarea se repite"
TAREAS_SERIE_BODY = "¿Completás solo esta y queda la próxima, o cortás la serie?"
TAREAS_VENCIDAS = "Vencidas"
TAREAS_SIN_FECHA = "Sin fecha"
TAREAS_VOLVER = "Todos los proyectos"
CHIP_SIN_FECHA = "sin fecha"
CHIP_SIN_HORA = "sin hora"
CHIP_SIN_QUIEN = "quién"
CHIP_SIN_PROY = "proyecto"
CHIP_SIN_REPITE = "no se repite"
CHIP_SIN_AVISO = "sin aviso"
CHIP_A_LA_HORA = "a la hora"
CHIP_MIN_ANTES = "{n} min antes"
CHIP_H_ANTES = "{n} h antes"
PRIO_NORMAL = "p2"
PRIO_ALTA = "p1"
PRIO_BAJA = "p3"
PRIO_P1 = "p1"
PRIO_P2 = "p2"
PRIO_P3 = "p3"
ATAJOS_TAREAS_TIT = "Atajos en Tareas"
ATAJOS_TAREAS_SUB = "Andan cuando no estás escribiendo en un campo."
REC_TITULO = "Recordatorios"
REC_PLACEHOLDER = "recordame en 30 minutos de llamar a Ana"
REC_VACIO = "Ninguno pendiente."
REC_LISTO = "Listo"
REC_POSPONER = "Posponer"
REC_CREADO = "Te aviso"
REC_FALTA = "Decime qué y cuándo. Por ejemplo: recordame en 30 minutos de llamar a Ana."
REC_EN_10 = "En 10 min"
REC_AVISO_TITULO = "Recordatorio"
HOY_AVISO_TITULO = "Hoy"

# --- Calendario ---
CAL_SUB_SIN = "Elegí cómo ver tu agenda. Después podés cambiar de camino."
CAL_NUEVO = "Nuevo"
CAL_PLACEHOLDER = "mañana a las 10 teléfono con el dentista"
CAL_PREVIEW = "Enter para interpretar. Se guarda cuando confirmás."
CAL_VACIO = "No hay eventos en esta vista."
CAL_SYNC = "Sincronizar"
CAL_ORDENAR = "Ordenar"
CAL_DESHACER = "Deshacer"
CAL_EDITAR = "Editar"
CAL_MOVER = "Mover"
CAL_BORRAR = "Borrar"
CAL_HOY = "Hoy"
CAL_SEMANA = "Semana"
CAL_TODO_EL_DIA = "Todo el día"
CAL_CREADO = "Evento creado"
CAL_EDITADO = "Evento editado"
CAL_MOVIDO = "Evento movido"
CAL_BORRADO = "Evento enviado a la papelera de Google"
CAL_AL_DIA = "Calendario al día"
CAL_SIN_HORA = "¿A qué hora?"
CAL_WIZ_VER = "Solo ver mi agenda (1 minuto)"
CAL_WIZ_EDITAR = "Ver y editar desde Lexa (10 minutos)"
CAL_WIZ_VER_INTRO = "Pegá la dirección secreta del calendario. Lexa solo lee: no puede crear ni mover eventos."
CAL_WIZ_PASO1 = "Entrá a Google Calendar en el navegador."
CAL_WIZ_PASO2 = "Tocá el calendario → Ajustes y uso compartido → Integrar calendario."
CAL_WIZ_PASO3 = "Copiá la dirección secreta en formato iCal y pegala acá."
CAL_WIZ_URL = "Pegá acá la dirección secreta"
CAL_WIZ_PROBAR = "Probar"
CAL_WIZ_ABRIR_CLOUD = "Abrir Google Cloud"
CAL_WIZ_CONECTAR = "Conectar"
CAL_WIZ_ID = "ID de cliente (el código largo que te da Google)"
CAL_WIZ_SECRETO = "Secreto de cliente"
CAL_WIZ_EDITAR_INTRO = "Hace falta un proyecto tuyo en Google Cloud. Lexa va a poder crear, mover y borrar eventos. Los próximos pasos están numerados."
CAL_WIZ_E1 = "Creá un proyecto. Nombre sugerido: Lexa."
CAL_WIZ_E2 = "Activá la API de Google Calendar (Biblioteca → Calendar API → Habilitar)."
CAL_WIZ_E3 = "Pantalla de consentimiento: tipo Externo, nombre Lexa, y tu Gmail como usuario de prueba."
CAL_WIZ_E4 = "Credenciales → Crear → ID de cliente → Aplicación de escritorio. Pegá el ID y el secreto acá."
CAL_PASO_HECHO = "Listo"
CAL_PASO_PENDIENTE = "Pendiente"
CAL_PROBAR_OK = "Anduvo. Encontré {n} evento(s)."
CAL_PROBAR_VACIO = "Anduvo, pero no vi eventos. El enlace está bien: si el calendario está vacío, es normal."
CAL_PROBAR_MAL = "No pude leer esa dirección. Revisá que sea la secreta y que esté completa."
CAL_PROBAR_HOST = "Solo sirve un enlace de Google Calendar (o de un sitio que hayas permitido en Ajustes)."
CAL_CLOUD_URL = "https://console.cloud.google.com/"
CAL_CREAR_EVENTO = "¿Crear este evento?"
CAL_BTN_CREAR = "Crear"
CAL_ESTADO_SIN = "Todavía no hay una agenda conectada."
CAL_ESTADO_ICAL = "Agenda en modo lectura (dirección secreta)."
CAL_ESTADO_ARCHIVO = 'Agenda desde un archivo de calendario (solo lectura).'
CAL_ESTADO_SIN_CUENTA = "Falta entrar con Google. Tocá Conectar."
CAL_ESTADO_OFFLINE = "Sin conexión: te muestro lo último que bajé · {cuenta}"
CAL_ESTADO_VENCIDO = "Venció el permiso de Google: volvé a entrar · {cuenta}"
CAL_ESTADO_SYNC = "{cuenta} · última sync {hora}"
CAL_ESTADO_OK = "{cuenta} · aún no sincronicé"
CAL_CLIENT_FALTA = "Pegá el ID de cliente y el secreto en Calendario o en Ajustes."
CAL_LOGIN_MAL = "Google no dio el permiso. Revisá el ID de cliente y que tu Gmail esté como usuario de prueba."
CAL_PROPUESTAS = "Propuestas (solo se aplican las casillas)"
CAL_NADA_ORDENAR = "Nada para ordenar."
CAL_APLICAR = "Aplicar"
CAL_CANCELAR = "Cancelar"
CAL_ORDENAR_IA = "Ordenar con IA"
CAL_ORDENAR_IA_TIT = "¿Ordenar con IA?"
CAL_ORDENAR_IA_BODY = "Sale ~{costo:.4f} USD del presupuesto mensual. Claude solo ve títulos y horarios."
CAL_APLIQUE = "Apliqué {n} cambio(s)"
CAL_MOVER_TIT = "Mover evento"
CAL_MOVER_BODY = "Escribí el nuevo horario como hablás: mañana a las 11."
CAL_MOVER_CAMPO = "nuevo horario"
CAL_EDITAR_TIT = "Editar evento"
CAL_TITULO_CAMPO = "título"
CAL_LUGAR_CAMPO = "lugar"
CAL_BORRAR_TIT = "¿Borrar este evento?"
CAL_CONFIRMAR_SI = "Sí"
CAL_CONFIRMAR_NO = "No"

# --- Historial ---
HIST_SUB = ""
HIST_BUSCAR = "Buscar en dictados…"
HIST_RESUMIR = "Resumir"
HIST_HOY = "Los de hoy"
HIST_PEGAR = "Pegar texto"
HIST_VACIO_Q = "No hay dictados con esa búsqueda."
HIST_VACIO = "Todavía no hay dictados. Hablá con Copilot y van a aparecer acá."
HIST_COPIAR = "Copiar"
HIST_BORRAR = "Borrar"
HIST_MENU = "Más"

# --- Gastos ---
GASTOS_SUB = "Lo que gastó Claude/Anthropic (número real) y una estimación del dictado. El dictado hay que chequearlo en la consola de Groq."
GASTOS_PRESU = "Presupuesto del mes"
GASTOS_DE = "{usd} USD de {tope} USD"
GASTOS_TOPE = "tope"
GASTOS_AVISO80 = "aviso 80 %"
GASTOS_PROY = "Proyección a fin de mes: {proy} USD"
GASTOS_CLAUDE_TEXTO = "Claude texto"
GASTOS_CLAUDE_VISION = "Claude capturas y búsquedas"
GASTOS_GROQ = "Groq dictado (estimación)"
GASTOS_ESTIM = "Estimación · mirá la consola de Groq"
GASTOS_TOTAL = "Total  {usd} USD"
GASTOS_HOY = "Hoy"
GASTOS_MES = "Este mes"
GASTOS_30 = "Últimos 30 días"
GASTOS_DIA_TOPE = "tope {tope} USD/día"

# --- Diccionario / snippets / estilos ---
DICC_SUB = "Correcciones del dictado: lo que entiende mal → lo correcto. Se guarda con copia de seguridad."
DICC_MAL = "lo que entiende mal"
DICC_BIEN = "lo correcto"
SNIP_SUB = "Atajo → texto largo. El dictado los usa en cuanto los guardás."
ESTILOS_SUB = "Tono según la app (mail, chat, terminal, código). Gana la primera regla que calza."
SNIP_USA = "El dictado usa estos snippets"
ESTILOS_USA = "El dictado usa estos estilos"
BTN_PROBAR = "Probar"
PROBAR_TIT = "Probar dictado"
PROBAR_DET = "Escribí una frase como si la dictaras. No graba. Los snippets se expanden acá."
PROBAR_CAMPO = "ej. pegá mi firma"
PROBAR_ESTILO = "Estilo: {estilo}"
PROBAR_SIN_CAMBIO = "Sin cambios: no hay un snippet que calce."

# --- Papelera ---
PAPELERA_SUB = "Lo borrado se queda {n} días. Después se va solo."
PAPELERA_VACIAR = "Vaciar"
PAPELERA_VACIAR_LARGO = "Vaciar papelera"
PAPELERA_RESTAURAR = "Restaurar"
PAPELERA_ELIMINAR = "Eliminar"
PAPELERA_ELIMINAR_SIEMPRE = "Eliminar para siempre"
PAPELERA_VACIA = "No hay nada en la papelera."
PAPELERA_VACIA_DET = (
    "La papelera está vacía. Lo que borres se queda acá unos días, por si te arrepentís."
)

# --- Ajustes ---
AJUSTES_SUB = ""
AJUSTES_CAT_GENERAL = "General"
AJUSTES_CAT_LEXA = "Voz y atajos"
AJUSTES_CAT_VOZ_ATAJOS = AJUSTES_CAT_LEXA
AJUSTES_CAT_DICTADO = "Dictado y grabaciones"
AJUSTES_CAT_DICTADO_GRAB = AJUSTES_CAT_DICTADO
AJUSTES_CAT_NOTAS = "Grabaciones"
AJUSTES_CAT_GRABACIONES = AJUSTES_CAT_NOTAS
AJUSTES_CAT_CAL = "Calendario"
AJUSTES_CAT_CLAVES = "Claves API"
AJUSTES_CAT_ATAJOS = "Atajos de teclado"
AJUSTES_CAT_USO = "Uso y gasto"
AJUSTES_CAT_PRIV = "Privacidad"
BORRAR_DATOS = "Borrar mis datos"
BORRAR_DATOS_DET = (
    "Elimina llamadas, notas, tareas, papelera, ajustes y la sesión de Google Calendar. "
    "No toca el historial de dictado ni tu carpeta de Obsidian."
)
BORRAR_DATOS_TIT = "¿Borrar todos tus datos?"
BORRAR_DATOS_CUERPO = "Se eliminan {n} archivos ({tam}) de Lexa para siempre. No se puede deshacer."
BORRAR_DATOS_OK = "Datos borrados"
AJUSTES_CAT_SIST = "Sistema"
AJUSTES_CAT_PAPELERA = "Papelera"
MOVIMIENTO = "Movimiento"
REDUCIR = "Reducir movimiento"
REDUCIR_DET = "Sin animaciones en la app. También se respeta el ajuste del sistema."
DICTADO = "Dictado"
DICTADO_INTRO = "Estos tres ajustes se guardan con copia de seguridad. El resto no se toca."
ESC_CANCELA = "Esc cancela la grabación"
ESC_CANCELA_DET = "Mientras grabás o transcribís, Esc no pega el texto."
MANOS_LIBRES = "Manos libres"
MANOS_LIBRES_DET = "Doble toque de Copilot para dictar sin mantener."
TOPE_GRAB = "Tope de grabación (segundos)"
TOPE_GRAB_DET = "0 = sin tope."
TOPE_GRAB_CAMPO = "segundos (0 = sin tope)"
GUARDAR_SEG = "Guardar"
LLAMADAS_LARGAS = "Llamadas largas"
LLAMADAS_MAX = "Duración máxima de la llamada (horas). 0 = sin tope. Por defecto 4."
LLAMADAS_MAX_CAMPO = "horas (0 = sin tope)"
LLAMADAS_AVISO = "Aviso en la píldora (horas). Por defecto 2: «Llevás 2 h grabando»."
LLAMADAS_AVISO_CAMPO = "horas de aviso"
GUARDAR_DUR = "Guardar"
CEREBRO = 'Obsidian'
CEREBRO_CONF = 'Confirmar antes de enviar a Obsidian'
CEREBRO_CONF_DET = "Muestra una vista previa (sin transcripción) y pide OK. Nunca escribe fuera de Inbox."
ATAJOS = "Atajos"
IDIOMA = "Idioma del dictado"
IDIOMA_DET = "Se lee de la configuración del dictado. No se edita desde aquí."
IDIOMA_AUTO = "automático (el que se habló)"
IDIOMA_ES = "español"
IDIOMA_EN = "inglés"
CLAUDE = "Claude (Anthropic)"
CLAUDE_HOY = "{usd} USD hoy  ·  {n} llamadas"
CLAUDE_PRESU = "Presupuesto {mes} USD/mes (Lexa + dictado + búsqueda)."
GROQ = "Groq (dictado, estimación)"
GROQ_DET = (
    "Dólares por hora de audio. Valor inicial 0,04. Está marcado como estimación: "
    "verificá el gasto real en la consola de Groq. Si el dictado no trae "
    "duración, se usa palabras/150 por minuto."
)
GROQ_HORA = "USD por hora (0,04)"
GROQ_TOPE = "Tope de Groq (USD al mes, solo aviso, no bloquea)"
GROQ_TOPE_CAMPO = "tope en USD"
GUARDAR_GROQ = "Guardar"
RESUMEN_LLAMADAS = "Resumen de llamadas"
RESUMEN_DET = "Los resúmenes van por tu proveedor de IA (solo texto, nunca audio)."
GCAL_CUENTA = "Google Calendar (cuenta)"
GCAL_CUENTA_DET = (
    "La agenda de Google es la que vale. El conector de Claude y Lexa escriben en el mismo calendario. "
    "El ID y el secreto se guardan solo en tu máquina, nunca en el chat."
)
GUARDAR_CREDS = "Guardar"
ENTRAR = "Entrar"
SALIR = "Salir"
GCAL_LISTA = "Calendarios que lee y escribe Lexa (por defecto solo el principal)"
GCAL_ENTRA_LISTA = "Entrá a la cuenta para listar calendarios."
ICS_LOCAL = "Calendario en un archivo"
ICS_LOCAL_DET = "Sin red ni cuentas. Si hay un evento a esa hora, ese es el título."
ICS_RUTA = "ruta al archivo .ics"
GUARDAR_CAL = "Guardar"
ICS_SECRETA = "Google Calendar (dirección secreta)"
ICS_SECRETA_DET = (
    "Solo enlaces de Google Calendar (u otros sitios que permitas abajo). "
    "Se guarda en tu máquina, nunca en el chat ni en el repo."
)
MOSTRAR = "Mostrar"
OCULTAR = "Ocultar"
GUARDAR_URL = "Guardar"
HOSTS_EXTRA = "Sitios extra permitidos (separados por coma)"
HOSTS_CAMPO = "calendar.google.com ya está"
GUARDAR_HOSTS = "Guardar"
REC_AJUSTES = "Recordatorios"
REC_SONIDO = "Sonido"
REC_SONIDO_DET = "Al disparar un recordatorio, Lexa habla si tenés la voz instalada."
REC_BG = "En segundo plano Lexa revisa sola los avisos (queda de la instalación)."
PAPELERA_DIAS = "Papelera (días)"
PAPELERA_DIAS_DET = "Cuántos días se guarda lo borrado. Mínimo 1."
GUARDAR_DIAS = "Guardar"
LEER_RESUMEN_VOZ = "Leer el resumen de la mañana en voz alta"
LEER_RESUMEN_VOZ_DET = "Si está instalada la voz, Lexa lee la agenda a la hora que elijas."

# --- Botones / diálogos comunes ---
BTN_GUARDAR = "Guardar"
BTN_CANCELAR = "Cancelar"
BTN_CERRAR = "Cerrar"
BTN_OK = "Listo"
BTN_BORRAR = "Borrar"
BTN_DESHACER = "Deshacer"
BTN_COPIAR = "Copiar"
BTN_ABRIR = "Abrir"
COPIADO = "Copiado"
RESTAURADO = "Restaurado"
DESHECHO = "Deshecho"
NO_PUDE = "No pude terminar. Reintentá."
NO_PUDE_BORRAR = "No pude borrar"
NO_PUDE_COPIAR = "No pude copiar"
NO_VOZ = "No está la voz instalada. El texto queda acá igual."
NO_VOZ_HABLAR = "No está la voz instalada."
SESION_CERRADA = "Sesión cerrada"
CREDS_OK = "Datos guardados"
ENTRASTE = "Entraste como {cuenta}"
ABRE_NAVEGADOR = "Se abre el navegador…"
CONFIRMA_COSTO = "Confirmá el costo"
RESUMEN_LISTO = "Resumen listo"
RESUMIENDO = "Resumiendo…"
LEXA_RESUMIENDO = "Lexa está resumiendo…"
ESCRIBIENDO_DIARIO = "Escribiendo diario…"
DIARIO_OK = "Diario {nombre}"
NOTA_OK = "Nota guardada"
LLAMADA_LISTA = "Llamada lista"
LLAMADA_GUARDADA = "Llamada guardada"
GRABANDO_AVISO = "Grabando. Avisá a la otra persona que se graba."
SIN_DISCO = "No hay espacio en el disco. Liberá un poco y reintentá."
POCO_DISCO = "Quedan menos de 2 GB libres. La grabación puede cortarse."
DETENIENDO = "Deteniendo…"
PLANTILLA_TIT = "Plantilla personalizada"
PLANTILLA_BODY = "Escribí la instrucción. Lexa extrae tareas con quién las hace, si lo pedís. Se guarda como plantilla tuya."
DIARIO_TIT = "Resumen del día"
DIARIO_DET = "Actualiza el bloque automático del diario. Lo que escribiste afuera no se toca."
DIARIO_ESCRIBIR = "Escribir diario"
BORRAR_LLAMADA = "¿Borrar esta nota?"
BORRAR_LLAMADA_BODY = "Va a la papelera {dias} días, con el audio de «{titulo}»."
EXPORTAR = "Exportar"
CAPTURA_RAPIDA = "Captura rápida"

# --- Avisos de voz-tarjeta ---
AVISO_LISTO = "Listo"
AVISO_POSPONER = "Posponer"
AVISO_SI = "Sí"
AVISO_NO = "No"

# --- Estados / errores ---
ERR_TEXTO_VACIO = "Escribí qué hay que hacer."
ERR_FECHA = "No entendí la fecha. Probá con «mañana a las 10»."
ERR_HORA = "Hora tipo 08:00"
ERR_NUMERO_DIAS = "Escribí un número de días (1 o más)."
ERR_MIN_DIA = "Mínimo 1 día"
ERR_SEGUNDOS = "Escribí segundos (0 = sin tope)."
ERR_HORAS = "Escribí horas (0 = sin tope)."
ERR_GROQ_NUM = "Escribí números (USD) para Groq."
ERR_ICS_LOCAL = "Acá va un archivo de tu computadora, no un enlace."
ERR_ICS_HOST = "Solo un enlace de Google Calendar (o de un sitio de la lista)."
ERR_COMPLETA_DOS = "Completá las dos palabras."
ERR_COMPLETA_DISPARADOR = "Completá el disparador."
ERR_COMPLETA_ESTILO = "Completá el patrón y un estilo válido."
ERR_NO_MARCA = "No hay esa marca de tiempo."
ERR_NO_NOTA = "No pude escribir la nota."
ERR_NO_CEREBRO = 'No había nota en Obsidian.'
ERR_NO_RESUMEN = "No pude resumir esta llamada."
ERR_NO_CHARLA = "No pude abrir el modo charla."
ERR_CHARLA_NO = "Modo charla no está instalado."
ERR_NO_OLVIDAR = "No pude olvidar"
ERR_NO_APRENDIDAS = "No hay frases aprendidas"
ERR_NO_VOZ_OLVIDAR = "No está instalado el olvido de frases."
ERR_NO_LOG = "No pude abrir el registro"
OK_OLVIDE = "Olvidé esa frase"
OK_LOG = "Registro"
OK_CHARLA = "Modo charla"
OK_DICTADO = "Dictado guardado"
OK_LLAMADA_HORAS = "Duración de llamada guardada"
OK_CEREBRO = 'Ajuste de Obsidian guardado'
OK_GROQ = "Ajustes de Groq guardados"
OK_HORA_RESUMEN = "Hora del resumen guardada"
OK_CAL_GUARDADO = "Calendario guardado"
OK_CAL_QUITADO = "Calendario quitado"
OK_URL_GUARDADA = "Dirección guardada"
OK_URL_QUITADA = "Dirección quitada"
OK_HOSTS = "Sitios guardados"
OK_PAPELERA_DIAS = "Se guarda {n} día"
OK_PAPELERA_DIAS_N = "Se guarda {n} días"
OK_SNIP = "Snippet guardado"
OK_ESTILO = "Estilo guardado"
OK_CORR = "Guardado (con copia de seguridad)"
PAPELERA_OK_VACIA = "Papelera vacía"
PAPELERA_YA_VACIA = "Ya estaba vacía"
ELIMINADO = "Eliminado"
NOTA_PAPELERA = "Nota a la papelera"
NO_DESHACER_NOTA = "No pude deshacer la nota"
NO_DESHACER = "No pude deshacer"
NO_RESTAURAR = "No pude restaurar"
NO_ELIMINAR = "No pude eliminar"
TOPE_API = "Llegué al presupuesto mensual de la API."
TOPE_API_TRANS = "Llegué al presupuesto mensual de la API. La transcripción quedó guardada."

# --- CLI ---
CLI_RECORDAR_USO = 'uso: flow-lexa recordar "texto" --en 30m | --a 15:30 | --el 2026-11-02 09:00'
CLI_RECORDAR_OK = "Listo: te aviso el {hora} (#{rid})"
CLI_BG_YA = "flow-lexa: ya hay un proceso en segundo plano"
CLI_FALTA_TEXTO = "falta el texto"
CLI_DURACION_VACIA = "duración vacía"
CLI_DURACION_INV = "duración inválida"
CLI_HORA_INV = "hora inválida"
CLI_FECHA_INV = "fecha inválida"
CLI_TEXTO_VACIO = "texto vacío"
CLI_USO_EN = "usá una de --en / --a / --el"

# --- Parser ---
PARSE_NO = "No entendí. Decime título y cuándo."
PARSE_PASADO = "Esa fecha ya pasó. Decime un día de ahora en adelante."
PARSE_HORA_PASADA = "Esa hora ya pasó. Decime otra."
PARSE_DIA = "¿Qué día? Decime uno solo."
PARSE_FECHA = "No entendí la fecha. Probá con «mañana a las 10»."
PARSE_HORA = "¿A qué hora?"
PARSE_TOPE = "Llegué al presupuesto mensual de Claude."

# --- Inbox / diario overlay ---
NOTA_TIT = "Nota rápida"
BUSCAR_TIT = "Buscar"
RESUMIR_TIT = "Resumir"


# --- Idioma y catálogo ampliado ---
NOTA_PISTA = 'Ctrl+N · se guarda en Inbox. Sin commit en Obsidian.'
NO_PUDE_GUARDAR = 'No pude guardar'
ORDENANDO = 'Ordenando…'
NO_PUDE_ORDENAR = 'No pude ordenar'
PROPUESTA_NOTA = 'Propuesta (un llamado a Claude). Guardá para aplicar.'
ROT_TITULO = 'Título: '
ROT_ETIQUETAS = 'Etiquetas: '
ROT_CARPETA = 'Carpeta: '
PROPUESTA_LISTA = 'Propuesta lista'
RESUMIR_PISTA = 'Solo texto a tu proveedor de IA. El mail es un borrador copiable: nunca se envía.'
CONFIRMAR_COSTO_BTN = 'Confirmar costo'
NO_PUDE_RESUMIR = 'No pude resumir'
TIPO_ACCION = 'Acción'
ABRI_NOTA = 'Abrí la nota'
NO_PUDE_ABRIR_NOTA = 'No pude abrir la nota (xdg-open)'
BORRADO_PUNTO = 'Borrado ·'
VER_DETALLE_GASTO = 'Ver el detalle del gasto'
HOY_NADA_AGENDADO = 'Nada agendado hoy'
EVENTO = 'Evento'
PASO = 'pasó'
KPI_TAREAS_HOY = 'Tareas hoy'
AL_DIA = 'al día'
KPI_HECHAS_HOY = 'Hechas hoy'
SIN_TAREAS_AUN = 'sin tareas aún'
PROXIMOS_7 = 'Próximos 7 días'
POR_DIA = 'por día'
PLANTILLA_BODY2 = 'Escribí la instrucción. Lexa extrae tareas con responsable si lo pedís. Se guarda como plantilla propia.'
PERSONALIZADA = 'Personalizada'
FMT_TXT = 'Texto (.txt)'
GUARDADO = 'Guardado'
MOSTRAR_CARPETA = 'Mostrar carpeta'
NO_PUDE_GRABAR = 'No pude grabar. Reintentá.'
CHARLAR = 'Charlar'
TERMINAR = 'Terminar'
TRANSCRIBIENDO = 'Transcribiendo…'
VER_DETALLE = 'Ver detalle'
MES = 'Mes'
ORDENES = 'Órdenes'
HABLAR = 'Hablar'
CHARLA = 'Charla'
BARRA_OIDO = 'Oído'
BARRA_OIDO_TIP = 'El oído de la burbuja: con el oído prendido, Lexa obedece cuando decís "Lexa, <orden>".'
BARRA_HABLAR_TIP = 'Dictale una orden a Lexa por voz (F12)'
BARRA_CAMPO_PH = 'Escribile a Lexa…  (Enter = orden)'
BARRA_CAMPO_TIP = 'Escribí una orden y apretá Enter. Ctrl+L para venir acá.'
BARRA_CHARLAR_TIP = 'Con texto escrito, charlás por escrito con Lexa. Vacío, empieza o termina la charla de voz.'
BARRA_PENSANDO = 'Pensando…'
BARRA_HECHO = 'Hecho'
BARRA_NO_ENTENDI = 'No entendí'
BARRA_NO_CHARLA = 'No pude charlar ahora'
BARRA_TOPE = 'Llegaste al tope de gasto de hoy.'
BARRA_SIN_VOZ = 'No encontré el comando de voz de Lexa.'
BARRA_SIN_ISLA = 'No encontré la burbuja de Lexa (voz-isla).'
BARRA_NO_LANZO = 'No pude abrir la burbuja de Lexa.'
BARRA_COPIAR_TIP = 'Copiar la respuesta'
SIN_ORDENES_AUN = 'sin órdenes aún'
ORDENES_HOY = 'Órdenes hoy'
ENTENDIO = 'Entendió'
HORA_PICO = 'Hora pico'
SIN_DATOS = 'sin datos'
SIN_GASTAR_IA = 'Sin gastar IA'
SE_RESUELVEN_LOCAL = 'se resuelven en local'
SIN_REPETIDOS = 'Todavía no hay comandos repetidos este mes.'
SIN_ORDENES_4S = 'Todavía no hay órdenes en las últimas 4 semanas.'
LEXA_MEJORA = '¿Lexa mejora?'
MEJORA_FALTAN = 'Hacen falta al menos 2 semanas con 5 órdenes para ver la tendencia.'
MEJORA_PORCENTAJE = 'Porcentaje de órdenes que Lexa entendió, por semana'
COMO_SE_RESOLVIO = 'Cómo se resolvió este mes'
IA = 'IA'
NO_ENTENDIO = 'No entendió'
SIN_NO_ENTENDIDAS = 'Este mes no hubo frases sin entender.'
VER_MENOS = 'Ver menos'
VER_MAS = 'Ver más'
LISTO_DESHICE = 'Listo, lo deshice'
EJ_ABRI_YOUTUBE = 'Ej: abrí YouTube'
ESCRIBI_QUE_QUERIAS = 'Escribí qué querías decir'
PROBANDO_SEGUROS = 'Probando que no rompa nada, unos segundos…'
NO_PUDE_ABRIR_LEXA = 'No pude abrir Lexa'
SIN_ORDENES_LOG = 'Todavía no hay órdenes en el log de Lexa.'
PUNTO_IA = ' · IA'
LOG_LEXA = 'Log de Lexa'
NO_PUDE_ABRIR_LOG = 'No pude abrir el log'
CHARLA_NO_INSTALADO = 'Modo charla no está instalado'
NO_PUDE_ABRIR_CHARLA = 'No pude abrir el modo charla'
SIN_RESUMEN = '(sin resumen)'
GRAB_SIN_TRANS = 'Esta grabación no tiene transcripción'
ARMANDO_PUNTOS = 'Armando los puntos clave…'
NO_PUDE_PUNTOS = 'No pude armar los puntos clave'
DESCARGAR = 'Descargar'
FMT_DOCX = 'Word (.docx)'
SOLO_TRANS_TXT = 'Solo transcripción (.txt)'
ENVIADO_CEREBRO = 'Enviado a Obsidian'
GRAB_CORTADA = 'La grabación se cortó. El audio quedó guardado.'
NO_MARCA_TIEMPO = 'No hay esa marca de tiempo'
VISTA_PREVIA_CEREBRO = 'Vista previa (sin transcripción). Se escribe solo en Inbox.'
ACTUALIZAR = 'Actualizar'
ENVIAR = 'Enviar'
NO_PUDE_ESCRIBIR_NOTA = 'No pude escribir la nota'
NOTA_ACTUALIZADA = 'Nota actualizada'
QUITAR_CEREBRO_TIT = '¿Quitar de Obsidian?'
QUITAR = 'Quitar'
NO_HABIA_NOTA = 'No había nota en Obsidian'
PROCESANDO_INTERRUMPIDA = 'Procesando llamada interrumpida…'
RESUMEN_LARGO = 'Resumen largo'
RESUMEN_ACTUALIZADO = 'Resumen actualizado'
BORRAR_LLAMADA_TIT = '¿Borrar esta llamada?'
SINCRONIZADO = 'Sincronizado '
CAL_CHIP_SYNC = 'Sincronizado {hora}'
MAS_NUEVO = '+ Nuevo'
MOVER_HINT = "Inicio en ISO (2026-10-25T10:00:00) o 'mañana a las 11'."
NUEVO_INICIO = 'nuevo inicio'
NO_ENTENDI_HORA = 'No entendí la hora'
EVENTO_BASURA = 'Evento a la basura de Google'
NO_PUDE_BORRAR_TODAS = 'No pude borrar todas'
REPETIR_EJEMPLOS = 'todos los lunes · cada 2 semanas · cada 1 del mes'
DICTADOS_SEL = 'Dictados seleccionados'
DICTADOS_HOY = 'Dictados de hoy'
NO_PUDE_COPIAR_WL = 'No pude copiar (wl-copy)'
BORRAR_DICTADO_TIT = '¿Borrar este dictado?'
AGREGAR = 'Agregar'
DICCIONARIO = 'Diccionario'
DICC_VACIO = 'No hay palabras corregidas todavía. Escribí lo que entiende mal y lo correcto.'
COMPLETA_DOS = 'Completá las dos palabras'
GUARDADO_BACKUP = 'Guardado (backup .bak)'
SACAR_CORRECCION = '¿Sacar esta corrección?'
DISPARADOR_EJ = 'disparador (ej. firma)'
SNIP_VACIO = 'No hay snippets todavía. Un disparador (ej. firma) y el texto largo.'
BORRAR_SNIPPET_TIT = '¿Borrar este snippet?'
PATRON_EJ = 'patrón (class:firefox, title:gmail, *)'
BORRAR_ESTILO_TIT = '¿Borrar esta regla de estilo?'
ELIMINAR_SIEMPRE_TIT = '¿Eliminar para siempre?'
VACIAR_PAPELERA_TIT = '¿Vaciar la papelera?'
VACIAR_PAPELERA_BODY = 'Se elimina para siempre todo lo que está acá. No se puede deshacer.'
TEMA_DET = 'Claro, oscuro o del sistema.'
TEMA = 'Tema'
REDUCIR_DET2 = 'Sin animaciones en la app.'
SONIDO_REC = 'Sonido de recordatorios'
SONIDO_REC_DET = 'Lexa habla al disparar un recordatorio.'
RECORRIDO_DET = 'Volvé a ver el recorrido inicial.'
CEREBRO_CONF_DET2 = 'Vista previa antes de enviar (sin transcripción).'
ESC_DET2 = 'Esc no pega mientras grabás.'
MANOS_LIBRES_DET2 = 'Doble Copilot para dictar sin mantener.'
TOPE_GRAB_TIT = 'Tope de grabación'
TOPE_GRAB_DET2 = 'Segundos máximos por dictado (0 = sin tope).'
IDIOMA_FILA = 'Idioma'
DEL_SISTEMA = 'Del sistema.'
ESTILOS = 'Estilos'
MAX_HORAS = 'Máx. horas'
MAX_HORAS_DET = 'Corta la grabación sola después de este tiempo.'
RESUMIR_AUTO_SW = 'Resumir llamadas solas'
RESUMIR_AUTO_DET = ('Al cortar, manda la transcripción a tu proveedor de IA sin preguntar. '
                    'Apagado: queda la transcripción y vos tocás «Resumir con Lexa».')
LLAMADA_LISTA_SIN_RESUMEN = 'Transcripción lista. Para el resumen, tocá «Resumir con Lexa».'
AVISO_PILDORA = 'Aviso píldora'
AVISO_PILDORA_DET = 'La píldora avisa cuando la grabación llega a este tiempo.'
PRESU_API = 'Presupuesto mensual de la API'
CLIC_CAMBIAR = 'Clic para cambiar'
CLIC_TECLA = 'Clic en la tecla para cambiarla.'
BUSQUEDAS_MES = 'Búsquedas del mes'
GROQ_ESTIM = 'Groq (estimación)'
USD_HORA_TOPE = 'USD por hora / tope mes'
RETENCION = 'Retención'
TAREAS_A_CAL = 'Tareas → calendario'
TAREAS_A_CAL_DET = 'Si tienen hora, crean evento con alerta.'
SIN_CUENTA = 'Sin cuenta conectada.'
PRINCIPAL_PAR = ' (principal)'
PRINCIPAL = 'Principal'
DONDE_EVENTOS = 'Dónde se crean los eventos nuevos.'
INCLUIR_AGENDA = 'Incluir en la agenda de Lexa.'
PARSER_CLAUDE = 'Parser con Claude'
PARSER_CLAUDE_DET = 'Solo si el local falla. Cuenta para el presupuesto mensual.'
RESUMEN_DIARIO = 'Resumen diario'
RESUMEN_HORA_DET = 'Agenda del día a esta hora.'
LEER_EL_RESUMEN = 'Leer el resumen'
LEER_EL_RESUMEN_DET = 'Con voz-hablar si está instalado.'
ARCHIVO_CAL = 'Archivo de calendario'
AVANZADO = 'Avanzado'
SOLO_TU_MAQUINA = 'Solo en tu máquina.'
NO_SE_SUBE = 'No se sube a ningún lado.'
SECRETO = 'Secreto'
GUARDAR_CREDENCIALES = 'Guardar credenciales'
ENTRAR_DE_NUEVO = 'Entrar de nuevo'
ICS_LOCAL_CORTO = '.ics local'
ICS_DISCO = 'Archivo de calendario en tu disco.'
GUARDAR_URL2 = 'Guardar URL'
ICAL_PRIVADA = 'Dirección iCal privada (Google, Outlook o iCloud).'
URL_SECRETA = 'URL secreta'
GUARDAR_HOSTS2 = 'Guardar hosts'
DOMINIOS_ICS = 'Dominios de los que se puede bajar el .ics.'
HOSTS_PERMITIDOS = 'Hosts permitidos'
SIN_DETALLE = 'Sin detalle'
SERVICIO = 'Servicio'
MAXIMA = 'máxima'
NO_MOLESTAR_ON = 'No molestar activado'
NO_MOLESTAR_OFF = 'No molestar desactivado'
TECLA_LEXA_TIT = 'Tecla de Lexa'
TECLA_LEXA_BODY = 'Apretá la tecla o la combinación que querés usar (por ejemplo F12 o SUPER+F10).'
TECLA_LEXA_RELOAD = 'Guardé la tecla, pero no pude recargar Hyprland. Corré: hyprctl reload'
ERR_GROQ_NUM2 = 'Escribí números (USD) para Groq'
CREDS_GUARDADAS = 'Credenciales guardadas'
ENTRASTE_COMO = 'Entraste como '
SOLO_ICS_LOCAL = 'Solo un archivo local .ics, sin red'
SOLO_HTTPS = 'Solo links https de Google, Outlook o iCloud (o un host de la lista)'
URL_GUARDADA = 'URL guardada'
URL_QUITADA = 'URL quitada'
HOSTS_GUARDADOS = 'Hosts guardados'
TIPO_IR = 'Ir'
EN_UN_MOMENTO = 'en un momento'
EN_1_MIN = 'en 1 min'
EN_N_MIN = 'en {n} min'
EN_1_H = 'en 1 h'
EN_N_H = 'en {n} h'
EN_H_MIN = 'en {h} h {m} min'
MANANA_MIN = 'mañana'
EN_N_DIAS = 'en {n} días'
ATAJO_NUEVA = 'Nueva tarea'
ATAJO_BUSCAR = 'Buscar'
ATAJO_EDITAR = 'Editar'
ATAJO_COMPLETAR = 'Completar la seleccionada'
ATAJO_ARRIBA = 'Moverse hacia arriba'
ATAJO_ABAJO = 'Moverse hacia abajo'
ATAJO_PAPELERA = 'Mandar a la papelera'
ATAJO_VER = 'Ver atajos'
ATAJO_MOVERSE = 'Moverse'
ATAJO_PAPELERA_UNDO = 'A la papelera (se puede deshacer)'
ATAJO_VER_LISTA = 'Ver esta lista'
ESCRIBI_NOTA = 'Escribí una nota.'
PARECE_CLAVE_GUARDE = 'Parece una clave o contraseña. No la guardé.'
PARECE_CLAVE_CLAUDE = 'Parece una clave o contraseña. No la mandé a la IA.'
NOTA_EN = 'Nota en {ruta}'
CLAVE_ANTHROPIC_CORTA = 'La clave de Anthropic es muy corta'
CLAVE_GROQ_CORTA = 'La clave de Groq es muy corta'
A11Y_NUDO = 'Nudo de Lexa, decorativo'
A11Y_BARRA = 'Barra de uso'
A11Y_PORC_SEMANA = 'Porcentaje de órdenes entendidas por semana'
A11Y_ESCUCHANDO = 'Lexa está escuchando'
A11Y_ORDENES_HORA = 'Órdenes por hora del día'
PASA_MOUSE = 'Pasá el mouse por una celda'
A11Y_MAPA = 'Mapa de calor: órdenes por día y hora, últimas 4 semanas'
A11Y_EVOLUCION = 'Evolución de los últimos días'
A11Y_RESOLVIERON = 'Cómo se resolvieron las órdenes: '
SIST_SIN_PLACA = 'No se detectó placa de sonido'
SIST_HYPRWHSPR = 'Servicio hyprwhspr'
SIST_ACTIVO = 'Activo'
SIST_APAGADO = 'Apagado o no instalado'
SIST_CLAVE_GROQ = 'Clave Groq'
SIST_GROQ_OK = 'Configurada en hyprwhspr'
SIST_GROQ_FALTA = 'Falta la clave de Groq'
SIST_VAR_ANTHROPIC = 'Variable de IA (LEXA_IA_KEY)'
SIST_ANTHROPIC_FALTA = IA_NO_CONFIGURADA
SIST_CLAVE_ANTHROPIC = 'Clave de IA'
SIST_YDOTOOL = 'Servicio ydotool'
SIST_EN_PATH = 'En el PATH'
SIST_NO_PATH = 'No está en el PATH (hace falta para pegar y atajos)'
SIST_CMD_YDOTOOL = 'pacman -S ydotool   # o el paquete de tu distro; después: systemctl --user enable --now ydotool'
SIST_PIPER = 'Piper (voz hablada)'
SIST_PIPER_FALTA = 'Falta Piper: Lexa responde por escrito, sin voz'
SIST_CMD_PIPER = 'bash "$(cat ~/.config/voz/repo)/voice/install.sh" --skip-system   # arma Piper (Python 3.10–3.14 o uv) y baja las voces'
SIST_TOKEN_OK = 'Token guardado'
SIST_TOKEN_FALTA = 'Sin token: entrá desde Calendario o Ajustes'
SIST_CMD_GCAL = 'flow-lexa   # abrí Calendario → Conectar, o Ajustes → Google Calendar'
GASTO_SOLO_HOY = 'Solo está el gasto de hoy: no hay log diario del mes.'
GASTO_DIAS_ABIERTA = 'Gasto de los días en que se abrió Lexa (no hay historial diario de voz).'
AT_COPILOT_TOCAR = 'Empieza a dictar; otro toque, para y pega'
AT_COPILOT_MANTENER = 'Dicta mientras la tenés apretada; al soltar, pega'
AT_LEXA_ORDEN = 'Lexa: una orden'
AT_HISTORIAL = 'Historial de dictado'
AT_COMANDO = 'Modo comando sobre el texto seleccionado'
AT_BUSCAR = 'Buscar (incluye Obsidian)'
PRESU_LLEGASTE = 'Llegaste al presupuesto de {presu} USD este mes (Claude/Anthropic).'
PRESU_80 = 'Vas por el 80 % del presupuesto de {presu} USD (Claude/Anthropic).'
GROQ_TOPE_AVISO = 'El Groq estimado ({gasto} USD) llegó al tope de aviso ({tope} USD). Verificá la consola de Groq.'
AVISO_DICTANDO = 'Estoy dictando: esperá a que termine Copilot y después reintentá.'
AVISO_LOCK = 'Ya hay una grabación de llamada en curso.'
AVISO_CONSENT = 'Avisá a la otra persona que se graba'
AVISO_PILDORA_MUERTA = 'La píldora se cerró. La grabación sigue. Para parar: flow-lexa detener'
AVISO_DISCO_STOP = 'Queda poco espacio. Guardo la llamada y la proceso.'
GRABAR_TIT_TARJETA = 'Grabando llamada'
PARA_PARAR = 'Para parar: flow-lexa detener'
PROCESANDO = 'Procesando…'
LLAMADA_INTERRUMPIDA = 'Llamada interrumpida'
TODO_EL_DIA_MIN = 'todo el día'
MENOS_DE_1_MIN = 'menos de 1 min'
Y_N_MAS = 'y {n} más'
INBOX_N = 'Inbox: {n} nueva'
NO_ENCONTRE_LLAMADA = 'No encontré esa llamada.'
INTERRUMPIDA = 'Interrumpida'
AVISO_YA_DICTANDO = 'Ya estás dictando. Soltá Copilot y después reintentá.'
AVISO_LEXA_ESCUCHA = 'Lexa ya está escuchando.'
AVISO_OTRA_SESION = 'Ya hay otra sesión de audio.'
ESTADO_GRABANDO = 'Grabando'
ESTADO_DICTANDO = 'Dictando'
ESTADO_PENSANDO = 'Lexa pensando'
ESTADO_HABLANDO = 'Lexa hablando'
ESTADO_ESCUCHANDO = 'Lexa escuchando'
LLEVAS_H_MARCA = 'Llevás {h} h grabando · {marca}'
GRABANDO_MARCA = 'Grabando · {marca}'
LLEVAS_H = 'Llevás {h} h grabando'
GRABANDO_CERO = 'Grabando · 0:00'
ESCONDER = 'Esconder'
TIPO_SNIPPET = 'Snippet'
TIPO_ESTILO = 'Estilo'
TIPO_TAREA = 'Tarea'
PRESU_NUMERO = 'Escribí un número, por ejemplo 20.'
PRESU_MAYOR_0 = 'El presupuesto tiene que ser mayor que 0.'
TECLA_NO_ENTIENDO = 'No entiendo esa tecla.'
TECLA_FALTA = 'Falta la tecla.'
NO_ENCONTRE_LISTA = 'No encontré la lista {nombre}.'
TRANSCRIBIENDO_N = 'Transcribiendo {hecho} de {total} min'
AT_DICTADO = 'Dictado'
AT_DOBLE_TOQUE = 'Doble toque'
LEXA_NOMBRE = 'Lexa'
AT_MODO_COMANDO = 'Modo comando'
AT_HISTORIAL_CORTO = 'Historial'
FILTRO_APRENDIDO = 'Aprendido'
NO_ENTENDI = 'No entendí'
CHARLA_NO_INSTALADA_DET = 'No está instalado voz-modo-charla (ni ~/.local/bin ni LEXA_AGENT_ROOT/voice/bin).'
VOZ_NO_INSTALADA = 'No está instalado voz (F12).'
EN_MODO_CHARLA = 'En modo charla'
LEXA_LISTA = 'Lexa lista'
LEXA_NO_INSTALADA = 'Lexa no instalada'
HW_ACTIVO = 'hyprwhspr activo'
MIC_LISTO = 'micrófono listo'
CHARLA_CORRIENDO = 'corriendo'
APRENDIDO_MIN = 'aprendido'
CHARLA_MIN = 'charla'
ETQ_CORTESIA = 'Cortesía'
ETQ_SIN_ORDEN = 'No era una orden'
ETQ_NO_ESCUCHE = 'No escuché'
ETQ_NO_LATINO = 'No latino'
ETQ_BLOQUEADO = 'Bloqueado'
MAIL_REDACTADO = 'Mail redactado'
DOC_NUEVO = 'Documento nuevo'
APRENDER_NO_INSTALADO = 'No está instalado voz-aprender.'
ESCRIBI_QUE_QUERIAS2 = 'Escribí qué querías decir.'
NO_PUDE_ENSENAR = 'No pude enseñarle.'
NO_SE_PUDO_SUMAR = 'No se pudo sumar.'
NO_LA_SUME = 'No la sumé: rompería frases que ya funcionan.'
MSG_LEXA_APRENDIO = 'Lexa aprendió esa frase'
OLVIDAR_NO_INSTALADO = 'No está instalado voz-olvidar.'
ELEGI_FRASE = 'Elegí una frase.'
NO_PUDE_OLVIDAR_FRASE = 'No pude olvidar esa frase.'
NO_ENCONTRE_FRASE = 'No encontré esa frase aprendida.'
FALTA_KEY_TRANS = IA_NO_CONFIGURADA + ' La transcripción quedó guardada.'
AVISO_SIN_VOZ = 'No se detectó voz en la grabación'
NO_HAY_TEXTO = 'No hay texto para resumir.'
RESUMEN_COSTO_SEGUIR = 'El resumen estimado sale {usd} USD (más de 0,03). Confirmá para seguir.'
TRANS_LISTA_COSTO = 'Transcripción lista. El resumen estimado sale {usd} USD (más de 0,05). Resumí con Lexa desde Grabaciones para confirmar.'
GCAL_SIN_INTERNET = 'No hay internet. Mostrando la caché.'
GCAL_REVOCADO = 'Google revocó el acceso. Entrá de nuevo: flow-lexa cal login'
GCAL_CUOTA = 'Google dijo que llegaste a la cuota. Probá más tarde.'
GCAL_PERMISO = 'Google no dejó hacer eso (permiso o API apagada). Revisá docs/google-calendar.md'
GCAL_NO_RESPONDIO = 'Google no respondió. Probá de nuevo.'
GCAL_CANCELO = 'Google canceló el acceso.'
GCAL_SIN_CODIGO = 'No llegó el código. Probá de nuevo.'
GCAL_OAUTH_ESTADO = 'El estado de OAuth no coincidió. Probá de nuevo.'
GCAL_NO_CUENTA = 'No hay cuenta. flow-lexa cal login'
GCAL_NO_ELEGIDO = 'Ese calendario no está elegido en Ajustes.'
GCAL_FALTA_INICIO = 'Falta la hora de inicio.'
GCAL_NO_EVENTO = 'No encontré ese evento.'
GCAL_CLAUDE_NO_ORDENO = 'Claude no pudo ordenar.'
GCAL_CLAUDE_NO_JSON = 'Claude no devolvió JSON.'
GCAL_CLAUDE_NO_LISTA = 'Claude no devolvió una lista.'
GCAL_DUPLICADO = 'Duplicado de «{titulo}»'
GCAL_TITULO_CONFUSO = 'Título confuso: «{titulo}»'
GCAL_SIN_HORA = 'Sin hora: «{titulo}»'
SIN_EVENTOS = 'Sin eventos.'
VENCIDA = 'vencida'
VENCIDA_HACE = 'vencida hace {dias}'
HOY_MIN = 'hoy'
NO_ENCONTRE_TAREA = 'No encontré esa tarea.'
TAREA_SIN_FECHA_CAL = 'La tarea no tiene fecha, así que no va al calendario.'
TAREA_YA_CAL = 'Ya estaba en el calendario.'
TAREA_SIN_SESION1 = 'No hay sesión de Google: la tarea quedó solo con aviso en la compu.'
TAREA_FECHA_MAL = 'No entendí la fecha de la tarea.'
ERROR_RED = 'error de red'
TAREA_NO_CREO = 'No pude crear el evento ({motivo}). La tarea quedó con aviso local.'
TAREA_CAL_ALERTA = 'Listo: quedó en el calendario con alerta.'
TAREA_CAL_TODO_DIA = 'Listo: quedó en el calendario (todo el día).'
TAREA_SIN_SESION2 = 'No hay sesión de Google: el evento del calendario quedó como estaba.'
TAREA_NO_MOVIO = 'No pude mover el evento del calendario ({motivo}). Quedó como estaba.'
TAREA_EVENTO_MOVIDO = 'El evento del calendario se movió con la tarea.'
TAREA_SIN_SESION3 = 'No hay sesión de Google: el evento quedó en el calendario.'
TAREA_NO_BORRO = 'No pude borrar el evento del calendario ({motivo}). Quedó ahí.'
TAREA_BORRO_EVENTO = 'También borré el evento del calendario.'
CUAL_TAREA = '¿Cuál tarea?'
NO_TAREA_DICE = 'No encontré una tarea que diga «{q}».'
VARIAS_COINCIDEN = 'Hay {n} coincidencias, no hice nada: {nombres}.'
SALUDO_MANANA = 'Buenos días'
SALUDO_TARDE = 'Buenas tardes'
SALUDO_NOCHE = 'Buenas noches'
ERR_PERMISOS = 'No pude escribir el archivo. Revisá permisos de la carpeta de Lexa.'
ERR_SIN_RESPUESTA = 'No hubo respuesta. Revisá internet y reintentá.'
ERR_FALTA_KEY = IA_NO_CONFIGURADA
ERR_YA_CARGADO = 'Eso ya está cargado.'
ERR_ACCION = 'No pude terminar esta acción. Reintentá.'
CELDA_ORDENES = '{dia} {h} h · {n} órdenes'
HW_APAGADO = 'hyprwhspr apagado'
MIC_NO_DETECTADO = 'micrófono no detectado'
CHARLA_APAGADO = 'apagado'
VERBO_ABRIR = 'Abrí'
VERBO_PONER = 'Poné'
VERBO_BUSCAR = 'Buscá'
VERBO_CERRAR = 'Cerrá'
VERBO_MANDAR = 'Mandé'
VACIO_PAREN = '(vacío)'
MANANA = 'Mañana'
AYER = 'Ayer'
FECHA_LARGA = '{dia} {d} de {mes}'
FECHA_GRUPO = '{dia} {d} {mes}'
COSTO_RESUMIR = 'Costo estimado {usd} USD (más de 0,03). Confirmá el costo para seguir.'
COSTO_ESTIMADO = 'Costo estimado {usd} USD'
MAS_N = '+{n} más'
VENCIDAS_N = '{n} vencidas'
DE_TOTAL_DIA = 'de {total} del día'
VS_AYER = '{signo}{cifra} vs ayer'
PALABRAS_N = '{n} palabras'
N_DE_TOPE = '{n} de {tope}'
MAS_HOY_N = '+{n} más hoy'
ORDENES_DE_MES = 'de {n} órdenes este mes'
ORDENES_A_HORA = '{n} órdenes a esa hora, este mes'
TOTAL_POR_HORA = 'Total por hora · pico {pico} h ({n} órdenes)'
PTS_VS_SEMANA = '{signo}{n} pts vs semana anterior'
AHORA_ES = '“{mala}” ahora es “{buena}”'
OLVIDO_FRASE = 'Olvidó “{frase}”'
LEXA_OYO = 'Lexa oyó “{frase}”. ¿Qué querías decirle?'
ENVIADO_CEREBRO_FECHA = 'Enviado a Obsidian ({fecha})'
QUITAR_CEREBRO_BODY = 'La nota va a la papelera {dias}. Se puede restaurar. No se borra definitivo.'
RESUMEN_COSTO_BODY = 'El resumen estimado sale {usd} USD (más de 0,05). ¿Seguimos?'
BORRAR_LLAMADA_BODY2 = 'Va a la papelera {dias}, con el audio de «{titulo}».'
VER_MAS_N = 'Ver más ({n})'
ELIMINAR_BODY = 'No se puede deshacer. «{titulo}»'
PRESU_GUARDADO = 'Presupuesto guardado: {v} USD al mes.'
PRESU_LLEVAS = 'Llevás {usd} USD este mes. Al llegar al tope, Lexa sigue solo con lo local hasta el mes que viene.'
USD_ESTE_MES = '{usd} USD este mes'
USD_HORA_TOPE_VAL = '{hora} USD/h · tope {tope} USD'
TEMA_AVISO = 'Tema: {tema}'
ATAJO_AVISO = 'Atajo: {nom}'
TECLA_LEXA_AVISO = 'Tecla de Lexa: {tecla}'
GASTO_SIN_HIST = 'Todavía no hay historial de gasto diario. Desde hoy se guarda al abrir la app.'
GROQ_ES_ESTIM = 'Groq es una ESTIMACIÓN (horas de audio × USD/hora). Verificá el gasto real en la consola de Groq.'
TECLA_SOLA = 'Esa tecla sola se usa para escribir. Elegí F1 a F24, una combinación con SUPER, CTRL o ALT, o una tecla especial.'
NO_PUDE_ORDENAR_NOTA = 'No pude ordenar la nota.'
DICTADO_TIPO = 'Dictado'
IDIOMA_APP = 'Idioma / Language'
IDIOMA_APP_DET = 'Idioma de la interfaz.'
IDIOMA_APP_ES = 'Español'
IDIOMA_APP_EN = 'English'
REINICIAR_APLICAR = 'Reiniciá la app para aplicar'
REINICIAR_BTN = 'Reiniciar'
PENDIENTES_HOY_1 = '{n} pendiente hoy'
PENDIENTES_HOY_N = '{n} pendientes hoy'
HECHAS_HOY_1 = '{n} hecha hoy'
HECHAS_HOY_N = '{n} hechas hoy'
N_DIA_1 = '{n} día'
N_DIA_N = '{n} días'
SE_ELIMINA_HOY = 'se elimina hoy'
SE_ELIMINA_1 = 'se elimina en 1 día'
SE_ELIMINA_N = 'se elimina en {n} días'
INBOX_NUEVA_1 = 'Inbox: {n} nueva'
INBOX_NUEVA_N = 'Inbox: {n} nuevas'
MESES_CORTO = ('ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic')
MESES_LARGO = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')
DIAS_LARGO = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
DIAS_CORTO = ('Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom')


OBSIDIAN_SIN_CARPETA = 'Elegí primero una carpeta de Obsidian en Ajustes > General.'
OBSIDIAN_CARPETA = 'Carpeta de Obsidian'
OBSIDIAN_CARPETA_DET = 'Las notas y envíos se guardan aquí. Sin carpeta, las opciones de Obsidian quedan ocultas.'
OBSIDIAN_NINGUNA = 'Ninguna'
OBSIDIAN_ELEGIR = 'Elegir…'
OBSIDIAN_QUITAR = 'Quitar'
OBSIDIAN_ELEGIR_TIT = 'Carpeta de Obsidian'
OK_OBSIDIAN_CARPETA = 'Carpeta de Obsidian guardada'


def valores_visibles():
    """Todos los strings de este módulo (para tests de jerga y tildes)."""
    out = []
    for k, v in globals().items():
        if k.startswith("_") or k in ("JERGA_PROHIBIDA", "TILDES_OK"):
            continue
        if k in ("NAV", "NAV_PIE"):
            for _c, lab, _i in v:
                out.append(lab)
            continue
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, dict):
            out.extend(str(x) for x in v.values() if isinstance(x, str))
        elif isinstance(v, (tuple, list)):
            for it in v:
                if isinstance(it, str):
                    out.append(it)
    return out

PLANT_REUNION = 'Reunión'
PLANT_CLIENTE = 'Cliente/seguimiento'
PLANT_ENTREVISTA = 'Entrevista'
PLANT_AYUDA_REUNION = 'Acuerdos, plazos y quién hace qué.'
PLANT_AYUDA_CLASE = 'Temas vistos, conceptos clave, fórmulas/definiciones, tarea y fechas de examen, dudas para repasar.'
PLANT_AYUDA_CLIENTE = 'Pendientes, follow-ups y lo que prometiste.'
PLANT_AYUDA_ENTREVISTA = 'Preguntas clave, impresiones y próximos pasos.'
PLANT_AYUDA_PERSONAL = 'Escribís vos la instrucción. Se guarda como plantilla propia.'
PLANT_PERSONAL = 'Personalizada…'
BUSCAR_SUB_TAREAS = 'Agenda · Tareas'
BUSCAR_SUB_PAPELERA = 'Ajustes · Papelera'
GRABACION = 'Grabación'

HACE_FALTA_ACLARAR = 'hace falta aclarar'


# --- Plurales y fechas (según idioma) ---
def n_dias(n):
    """7 → '7 días' / '7 days'; 1 → '1 día' / '1 day'."""
    n = int(n)
    return (N_DIA_1 if n == 1 else N_DIA_N).format(n=n)


def pendientes_hoy(n):
    n = int(n)
    return (PENDIENTES_HOY_1 if n == 1 else PENDIENTES_HOY_N).format(n=n)


def hechas_hoy(n):
    n = int(n)
    return (HECHAS_HOY_1 if n == 1 else HECHAS_HOY_N).format(n=n)


def inbox_nuevas(n):
    n = int(n)
    return (INBOX_NUEVA_1 if n == 1 else INBOX_NUEVA_N).format(n=n)


def papelera_se_guarda(n):
    n = int(n)
    return (OK_PAPELERA_DIAS if n == 1 else OK_PAPELERA_DIAS_N).format(n=n)


def se_elimina(n):
    n = int(n)
    if n <= 0:
        return SE_ELIMINA_HOY
    if n == 1:
        return SE_ELIMINA_1
    return SE_ELIMINA_N.format(n=n)


def fecha_corta(d):
    """date → 'Sáb 5 dic' / 'Sat 5 dec' (tablas propias, sin locale del sistema)."""
    if IDIOMA_ACTUAL == "en":
        return f"{DIAS_CORTO[d.weekday()]} {MESES_CORTO[d.month - 1]} {d.day}"
    return f"{DIAS_CORTO[d.weekday()]} {d.day} {MESES_CORTO[d.month - 1]}"


def fecha_dia(d):
    """'Sáb 05/12' / 'Sat Dec 5'."""
    if IDIOMA_ACTUAL == "en":
        return fecha_corta(d)
    return f"{DIAS_CORTO[d.weekday()]} {d.day:02d}/{d.month:02d}"


def fecha_dia_larga(d):
    """'Sábado 05/12' / 'Saturday, Dec 5'."""
    dia = DIAS_LARGO[d.weekday()].capitalize()
    if IDIOMA_ACTUAL == "en":
        return f"{dia}, {MESES_CORTO[d.month - 1]} {d.day}"
    return f"{dia} {d.day:02d}/{d.month:02d}"


# --- Selección de idioma ---
IDIOMAS = ("es", "en")
_ALIAS = {
    "LLAMADAS_SUB": "GRABACIONES_SUB",
    "LLAMADAS_VACIO": "GRABACIONES_VACIO",
    "NOTAS_VACIO_LISTA": "GRABACIONES_VACIO",
    "AJUSTES_CAT_VOZ_ATAJOS": "AJUSTES_CAT_LEXA",
    "AJUSTES_CAT_DICTADO_GRAB": "AJUSTES_CAT_DICTADO",
    "AJUSTES_CAT_GRABACIONES": "AJUSTES_CAT_NOTAS",
}


def _norm(v):
    v = str(v or "").strip().lower()
    return v[:2] if v[:2] in IDIOMAS else ""


def _idioma_guardado():
    """Lee el ajuste 'idioma' del mismo SQLite de ajustes, sin crearlo ni tocarlo."""
    try:
        import sqlite3
        from flow_lexa.paths import db_path
        ruta = db_path()
        if not os.path.exists(str(ruta)):
            return ""
        con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
        try:
            fila = con.execute("SELECT valor FROM ajustes WHERE clave = 'idioma'").fetchone()
        finally:
            con.close()
        return _norm(fila[0]) if fila else ""
    except Exception:
        return ""


def _idioma_sistema():
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var, "").strip()
        if v and v not in ("C", "POSIX"):
            return "es" if v.lower().startswith("es") else "en"
    return "en"


def elegir_idioma():
    """FLOW_LEXA_IDIOMA (tests) > ajuste guardado > locale del sistema (es* → es, resto → en)."""
    return (_norm(os.environ.get("FLOW_LEXA_IDIOMA")) or _idioma_guardado() or _idioma_sistema())


def _aplicar(idioma):
    """Vuelca el catálogo del idioma en este módulo. Lo que falta en inglés queda en español."""
    g = globals()
    if idioma == "en":
        from flow_lexa import textos_en
        for k, v in textos_en.EN.items():
            if k in g:
                g[k] = v
        for alias, origen in _ALIAS.items():
            g[alias] = g[origen]
    g["IDIOMA_ACTUAL"] = idioma


ATAJOS_N_LEXA = 'tecla de Lexa'
ATAJOS_N_DICTADO = 'dictado'
ATAJOS_N_CHARLA = 'modo charla'
ATAJOS_N_HISTORIAL = 'historial de voz'
ATAJOS_DICTADO_INVALIDO = 'Tecla de dictado: usá auto, copilot o alt.'
ATAJOS_SIN_CONFIG = 'No encontré hyprland.lua ni hyprland.conf en {dir}: no puse atajos.'
ATAJOS_MANUAL = 'En {escritorio} cargá estos atajos en Configuración → Teclado → Atajos personalizados (F12 alterna: apretás para hablar y otra vez para cortar):'
ATAJOS_TU_ESCRITORIO = 'tu escritorio'
ATAJOS_GNOME_LISTO = 'Listo: {n} atajos de Lexa en GNOME (Configuración → Teclado → Atajos personalizados). Se sacan con: flow-lexa atajos quitar'
ATAJOS_CINNAMON_LISTO = 'Listo: {n} atajos de Lexa en Cinnamon (Configuración → Teclado → Atajos → Atajos personalizados). Dictado: Super+Alt+D. Se sacan con: flow-lexa atajos quitar'
SIST_ATAJOS_GNOME_OK = 'Atajos de Lexa cargados en GNOME'
SIST_ATAJOS_GNOME_FALTA = 'Faltan los atajos de Lexa en GNOME (flow-lexa atajos instalar los pone)'
SIST_ATAJOS_CINNAMON_OK = 'Atajos de Lexa cargados en Cinnamon (dictado: Super+Alt+D)'
ATAJOS_ESC_LISTO = 'Listo: {n} atajos de Lexa en {escritorio} (Configuración → Teclado → Atajos). Dictado: Super+Alt+D. Se sacan con: flow-lexa atajos quitar'
SIST_ATAJOS_ESC_OK = 'Atajos de Lexa cargados en {escritorio} (dictado: Super+Alt+D)'
SIST_ATAJOS_ESC_FALTA = 'Faltan los atajos de Lexa en {escritorio} (flow-lexa atajos instalar los pone)'
SIST_ATAJOS_CINNAMON_FALTA = 'Faltan los atajos de Lexa en Cinnamon (flow-lexa atajos instalar los pone)'
ATAJOS_KDE_LISTO = 'Listo: {n} atajos de Lexa en KDE Plasma. Ya andan (los ves en Configuración del sistema → Teclado → Atajos). Se sacan con: flow-lexa atajos quitar'
SIST_ATAJOS_KDE_OK = 'Atajos de Lexa cargados en KDE Plasma'
SIST_ATAJOS_KDE_FALTA = 'Faltan los atajos de Lexa en KDE Plasma (flow-lexa atajos instalar los pone)'
SIST_ATAJOS_MANUAL = 'Sin Hyprland: cargá F12 → voz --f12 en los atajos de tu escritorio (flow-lexa atajos instalar muestra la lista)'
ATAJOS_YA_TUYOS = 'Ya tenés los atajos de Lexa en tu config de Hyprland: no toqué nada.'
ATAJOS_OMITIDO = 'Atajo sin poner: {nombre} ({combo}) ya lo usás para otra cosa.'
ATAJOS_NADA = 'Los atajos de Lexa ya estaban puestos: no cambié nada.'
ATAJOS_LISTO = 'Atajos de Lexa listos en {archivo} (dictado: {dictado}).'
ATAJOS_RECARGA = 'No pude recargar Hyprland. Corré: hyprctl reload'
ATAJOS_QUITADO = 'Saqué los atajos de Lexa (con backup .bak-FECHA).'
ATAJOS_NADA_QUITAR = 'No había atajos de Lexa para sacar.'
ATAJOS_FORMATO = 'Config de Hyprland'
ATAJOS_SIN_ARCHIVO = 'no encontrada'
ATAJOS_INCLUDE = 'Línea de include'
ATAJOS_SI = 'sí'
ATAJOS_NO = 'no'
ATAJOS_DICTADO_AJUSTE = 'Tecla de dictado'
CAL_LINK_TITULO = 'Conectar con link'
CAL_LINK_DET = 'Recomendado. Tu agenda en 1 minuto, sin cuentas ni Google Cloud (solo lectura).'
CAL_LINK_AYUDA = 'Google: calendar.google.com › Configuración › tu calendario › «Dirección secreta en formato iCal». Outlook: Configuración › Calendario › Calendarios compartidos › Publicar › link ICS. iCloud: compartí el calendario como público y copiá el link webcal://. El link es secreto: queda solo en esta compu.'
CAL_LINK_EJEMPLO = 'https://… o webcal://… (link .ics)'
CAL_LINK_CONECTAR = 'Conectar'
CAL_LINK_O_GOOGLE = '¿Querés crear y mover eventos desde Lexa? Eso necesita Google con credenciales propias (avanzado):'
GCAL_AVANZADO = 'Google Calendar con cuenta (avanzado: crear y mover eventos)'
ATAJOS_N_COMANDO = 'modo comando'
ATAJOS_SIN_ARCHIVO_BINDS = 'Todavía no hay archivo de atajos de Lexa.'

ARREGLAR = 'Arreglar'
ARREGLAR_TODO = 'Arreglar todo'
ARREGLANDO = 'Arreglando…'
ARREGLAR_NADA = 'No hay nada que arreglar solo.'
ARR_NO_EN_TEST = 'Arreglo desactivado en modo prueba.'
ARR_ERROR = 'No se pudo: {err}'
ARR_HW_NO_INSTALADO = 'hyprwhspr no está instalado. Instalalo en una terminal con: {cmd}'
ARR_HW_CONFIG_OK = 'Configuración de hyprwhspr creada (con copia de seguridad).'
ARR_HW_CONFIG_FALLO = 'No pude crear la configuración de hyprwhspr.'
ARR_HW_REINICIADO = 'hyprwhspr reiniciado.'
ARR_HW_REINICIO_FALLO = 'No pude reiniciar hyprwhspr. Mirá: journalctl --user -u hyprwhspr'
ARR_HW_SIN_SERVICIO = 'hyprwhspr no tiene servicio de usuario. Corré en una terminal: hyprwhspr setup'
ARR_HW_YA_OK = 'hyprwhspr ya está funcionando.'
ARR_ATAJOS_OK = 'Atajos de Lexa instalados. No toqué los tuyos.'
ARR_ATAJOS_YA = 'Los atajos de Lexa ya estaban.'
ARR_ATAJOS_FALLO = 'No pude instalar los atajos.'
ARR_MIC_OK = 'Audio reiniciado (PipeWire y WirePlumber).'
ARR_MIC_FALLO = 'No pude reiniciar el audio. Probá: systemctl --user restart pipewire pipewire-pulse wireplumber'
ARR_YD_NO_INSTALADO = 'ydotool no está instalado. Instalalo con el gestor de paquetes de tu distro (necesita sudo).'
ARR_YD_OK = 'Servicio ydotool activado.'
ARR_YD_FALLO = 'No pude activar el servicio ydotool.'
ARR_YD_SIN_SERVICIO = 'ydotool no tiene servicio de usuario en este equipo.'
ARR_YD_GRUPO = 'Falta estar en el grupo input (necesita sudo). Corré: sudo usermod -aG input $USER y cerrá sesión.'
ARR_YD_YA_OK = 'ydotool ya está funcionando.'
ARR_PIPER = 'Falta Piper (voz hablada). Corré install.sh del repo de Lexa (sin LEXA_SKIP_PIPER=1) con red; la app no descarga nada.'
ARR_PIPER_YA = 'Piper ya está instalado.'
ARR_SIN_ARREGLO = 'Ese punto no se arregla solo.'
ARR_TODO_RESUMEN = 'Arreglos: {ok} listos, {mal} pendientes.'
SIST_CLAVE_IA = 'IA'
SIST_IA_OK = 'Proveedor: {proveedor}'
SIST_IA_OK_LOCAL = 'Proveedor: {proveedor} (no necesita clave)'
SIST_IA_FALTA = IA_NO_CONFIGURADA
SIST_ATAJOS = 'Atajos de Lexa'
SIST_ATAJOS_OK = 'Incluidos en la configuración de Hyprland'
SIST_ATAJOS_TUYOS = 'Ya tenés atajos propios de Lexa'
SIST_ATAJOS_FALTA = 'No están incluidos en la configuración de Hyprland'
SIST_ATAJOS_SIN_HYPR = 'No se encontró configuración de Hyprland'

# --- lexa doctor (CLI) ---
DOC_AUDIO = "Audio"
DOC_WPCTL = "wpctl no responde"
DOC_MIC = "Micrófono por defecto"
DOC_MIC_MUTE = "en mute: Lexa no graba"
DOC_PARLANTE = "Parlante por defecto"
DOC_EN_MUTE = "en mute"
DOC_VOL_CERO = "volumen en 0"
DOC_ACTIVO = "activo"
DOC_APAGADO = "apagado"
DOC_VOZ_HABLAR = "Servicio voz-hablar"
DOC_CONFIG = "Configuración de Lexa"
DOC_ENV = ".env (claves)"
DOC_EXISTE = "existe"
DOC_NO_EXISTE = "no existe"
DOC_MARCA_AVISO = "[aviso]"
DOC_MARCA_FALTA = "[falta]"
DOC_RESUMEN = "{faltan} falta(n), {avisos} aviso(s) de {n} chequeos."
DOC_ARREGLAR = "Arreglar: {msg}"

ERR_MODELO_LOCAL = 'Falta el modelo para transcribir en tu compu (~{mb} MB). Bajalo con `lexa doctor --arreglar` (o desde el primer arranque). El audio quedó guardado: después reintentá.'
ARR_MODELO_OK = 'Modelo de transcripción local descargado.'
ARR_MODELO_YA = 'El modelo de transcripción local ya está.'
ARR_MODELO_FALLO = 'No se pudo bajar el modelo (¿hay internet y espacio? son ~670 MB). Reintentá más tarde.'
ARR_MODELO_SIN_VENV = 'Falta hyprwhspr (su venv trae onnx_asr). Instalalo y volvé a probar.'
DOC_MODELO = 'Transcripción local de grabaciones'
DOC_MODELO_OK = 'modelo listo (sin internet)'
DOC_MODELO_FALTA = 'falta el modelo (~{mb} MB); lo necesitan las grabaciones aunque dictes con Groq'
DOC_MODELO_SIN_VENV = 'falta hyprwhspr (venv con onnx_asr)'
ARRANQUE_MODELO_FALTA = 'Las grabaciones se transcriben en tu compu y falta el modelo (~670 MB, una sola vez).'
ARRANQUE_MODELO_OK = 'Transcripción local de grabaciones lista.'
ARRANQUE_MODELO_BAJAR = 'Bajar modelo (~670 MB)'
ARRANQUE_GROQ_VS_LOCAL = ('Dictado: con clave de Groq, tu voz se transcribe en la nube de Groq (rápido y gratis con límites; '
                          'el audio sale de tu compu). Sin clave, hyprwhspr puede usar un motor local: sin internet ni costo, '
                          'más lento en compus sin placa de video; se elige en la configuración de hyprwhspr. '
                          'Las grabaciones de reuniones siempre se transcriben en tu compu.')
DICTADO_LIMPIEZA_BASICA = ('Sin clave de IA, la limpieza del dictado es la básica: saca muletillas y repeticiones y pone '
                           'mayúscula y punto, pero no corrige ni da formato. Con una clave de IA queda pulido.')
DOC_LIMPIEZA = 'Limpieza del dictado'
DOC_LIMPIEZA_IA = 'con IA ({proveedor})'
DOC_LIMPIEZA_BASICA = 'básica, sin IA: saca muletillas y pone puntuación, no corrige ni da formato'

IDIOMA_ACTUAL = "es"
ARRANQUE_CIUDAD = "Tu ciudad (opcional, para el clima)"
ARRANQUE_CIUDAD_EJ = "Ej.: Córdoba, Argentina"
ARRANQUE_CIUDAD_DET = "Sin ciudad, Lexa te la pide cuando preguntes por el clima. La podés cambiar en Ajustes."
BORRAR_DATOS_DET2 = (
    "Elimina llamadas, notas, tareas, papelera, historial de dictado, gasto, memoria y charlas de Lexa, "
    "frases aprendidas y cachés de voz. No toca el resto de tu carpeta de Obsidian."
)
BORRAR_DATOS_LISTA = "Se borra:\n{rutas}"
BORRAR_DATOS_CLAVES = "También borrar mis claves y ajustes"
BORRAR_DATOS_CLAVES_DET = "Claves API (las cifradas del llavero y las del .env) y config de Lexa. Sin esto se conservan."
BORRAR_DATOS_LLAVERO = "Llavero del sistema: claves de Lexa (cifradas)"

# Actualizaciones con un botón
ACT_BANNER = 'Hay una versión nueva de Lexa'
ACT_BOTON = 'Actualizar'
ACT_TIT = 'Actualizar Lexa'
ACT_BAJANDO = 'Bajando…'
ACT_INSTALANDO = 'Instalando…'
ACT_LISTO = 'Listo'
ACT_OK_TIT = 'Lexa se actualizó'
ACT_OK_DET = 'Para usar la versión nueva, reiniciá Lexa.'
ACT_REINICIAR = 'Reiniciar Lexa'
ACT_FALLO_TIT = 'No se pudo actualizar'
ACT_REINTENTAR = 'Reintentar'
ACT_CERRAR = 'Cerrar'
ACT_AVISO_TIT = 'Hay una versión nueva de Lexa'
ACT_AVISO_CUERPO = 'Abrí Lexa y tocá «Actualizar».'
ACT_SW = 'Avisarme cuando haya una versión nueva'
ACT_SW_DET = 'Lexa mira una vez por día. No cambia nada hasta que vos toques «Actualizar».'
ACT_BUSCAR = 'Buscar ahora'
ACT_BUSCANDO = 'Buscando…'
ACT_AL_DIA = 'Lexa está al día.'
ACT_NO_COMPROBO = 'No pude comprobarlo ahora. Probá más tarde.'
ACT_DESARROLLO = 'Esta copia de Lexa se actualiza a mano.'
ACT_VERSION = 'Versión instalada: {v}'
DOC_VERSION = 'Versión de Lexa'
DOC_VERSION_AL_DIA = '{v} (al día)'
DOC_VERSION_NUEVA = '{v} (hay una nueva: {nueva})'
DOC_VERSION_NO = '{v} (no se pudo comprobar)'
DOC_VERSION_DEV = '{v} (copia de desarrollo; se actualiza con git)'

_aplicar(elegir_idioma())
