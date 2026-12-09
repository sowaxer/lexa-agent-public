"""Tokens de color (RGBA 0..1 para Cairo). Fuente: especificación v4 §1.2."""


def _c(hexa, a=1.0):
    h = hexa.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


PAGINA = _c("#0A0D0B")
TEXTO_C = _c("#F2F2F4")
C2 = _c("#F2F2F4", .70)
C3 = _c("#F2F2F4", .58)
FILETE = _c("#F2F2F4", .11)
FILETE2 = _c("#F2F2F4", .20)
RELLENO = _c("#F2F2F4", .07)
VIDRIO = _c("#000000", 0.45)  # negro de vidrio translúcido 58 % (2026-11-13; antes 1.0); Hyprland le hace blur a la capa lexa
VIDRIO_PRUEBA = _c("#08080A", 1.0)       # modo --prueba: opaco, píxeles deterministas
HAIRLINE = _c("#FFFFFF", .13)
PANEL_OPACO = _c("#0B0B0D", 0.90)   # menús que cuelgan de la barra: casi opacos para que se lean
VELO = _c("#FFFFFF", .08)    # velo claro sobre el vidrio (2026-11-13): se ve gris humo translúcido aun con fondo oscuro
INV = _c("#0A0A0C")
SOBRE_CLARO = _c("#F2F2F4")   # texto e iconos sobre el relleno claro (Raycast: gris translúcido plano, texto blanco)
LAV = _c("#CDBEFA")
LAV_SUAVE = _c("#CDBEFA", .22)
OK = _c("#78BD99")
PELIGRO = _c("#F2B8B5")
HOVER = _c("#FFFFFF", .08)
PRESS = _c("#FFFFFF", .14)
SEL = _c("#FFFFFF", .12)
CAPA2 = _c("#141417")          # capa opaca (la usan los paneles de voz: burbujas y campo de la charla)
TILE = _c("#FFFFFF", .065)     # tarjetas y mosaicos de los menús: vidrio (2026-11-13 opus; antes = CAPA2 opaco)
CAPSULA = _c("#FFFFFF", .06)
CAPSULA_BORDE = _c("#FFFFFF", .05)
TEXTO_BARRA = _c("#EAEAEC")
WS_LLENO = _c("#E3E6E1")
WS_VACIO = _c("#62675F")
WS_ACTIVO = _c("#F4F6F2")
SPOTIFY = _c("#1ED760")
ROSA = _c("#F2B8B5")
MENTA = _c("#A9DCC9")
AMBAR = _c("#F3D58A")
AZUL = _c("#B8C4D6")
VERDE_SPOT = _c("#7BE0A2")
PALETA = (LAV, MENTA, AMBAR, ROSA, AZUL)
CARD_AVISO = _c("#1C1C1E", .92)
# lenguaje Apple (2026-11-13 opus): sin lavanda en los menús; acento = blanco, rojo del sistema para "hoy"/"ahora"
ACENTO = _c("#F2F2F4")
ACENTO_SUAVE = _c("#FFFFFF", .30)
FOCO = _c("#FFFFFF", .55)
ROJO_APPLE = _c("#FF453A")
VERDE_APPLE = _c("#8CD9B0")
PUNTO = _c("#F2F2F4", .55)     # puntitos de eventos / leyendas

# enteros 0..255 para verificar píxeles (especificación §4 'Común')
VIDRIO_PRUEBA_RGB = [8, 8, 10]
TEXTO_RGB = [234, 234, 236]
LAV_RGB = [205, 190, 250]
CLARO_RGB = [42, 42, 44]      # relleno claro plano de widgets.claro (blanco translúcido 9-22 % sobre negro)


def vidrio(prueba=False):
    return VIDRIO_PRUEBA if prueba else VIDRIO


def con_alfa(c, a):
    return (c[0], c[1], c[2], a)


def de_texto(s):
    """Color estable de la paleta para un texto (avatares): mismo remitente, mismo color."""
    import zlib
    return PALETA[zlib.crc32(str(s or "").lower().encode()) % len(PALETA)]


def de_app(app, icono=""):
    """(color, icono) del aviso según la app emisora (v4 APPS): Gmail rosa, Calendario lav, Lexa claro."""
    k = f"{app} {icono}".lower()
    if "gmail" in k or "mail" in k or "correo" in k:
        return ROSA, "mail"
    if "calend" in k or "agenda" in k or "evolution" in k:
        return LAV, "cal"
    if "lexa" in k or "voz" in k:
        return _c("#F2F2F4"), "chispa"
    if "spotify" in k:
        return VERDE_SPOT, "spotify"
    if "github" in k or "term" in k:
        return AZUL, "term"
    return LAV, "campana"
