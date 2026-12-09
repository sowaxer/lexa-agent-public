"""Medidas de la barra en px lógicos (1920x1200). Regla: valor del v4 (1360) x K, redondeado. K una sola vez."""
import os

K = 1920 / 1360
if os.environ.get("LEXA_K"):
    try:
        K = float(os.environ["LEXA_K"])
    except ValueError:
        pass


def Si(v):
    """Valor del diseño v4 -> px lógicos enteros."""
    return int(round(v * K))


PANTALLA_W, PANTALLA_H = 1920, 1200
X0, Y0, X1, YB, R = Si(12), Si(8), 1920 - Si(12), Si(46), Si(18)   # 17, 11, 1903, 65, 25
BARRA_H = YB - Y0                                                    # 54
PAD = Si(12)                                                         # 17: padding interno
BB_H, BB_MIN, BB_PAD, BB_GAP = Si(32), Si(32), Si(9), Si(8)          # 45, 45, 13, 11
CAP_PAD, CAP_BOTON = Si(2), Si(30)                                   # 3, 42
GAP_IZQ, GAP_DER = Si(3), Si(6)                                      # 4, 8
WS_PUNTO, WS_ACT_W, WS_CELDA, WS_CELDA_ACT = Si(11), Si(28), Si(17), Si(34)   # 16, 40, 24, 48
BADGE, BADGE_BORDE, BADGE_OFF = Si(7), 2, Si(5)                      # 10, 2, 7
FILA_X, FILA_W = 660, 600                                            # fila de Lexa (Nudo, nombre, ticker, Charla) compacta; centro 960
CX = 960
PW, PW0, PH_MAX = Si(560), Si(512), Si(620)                          # 791, 723, 875
# Tanda 12: los paneles de VOZ (escuchando ... clase) se dibujan al 78 % (ancho, tipografías y paddings a la vez, un solo
# factor). Se aplica con una transformación de Cairo alrededor del centro de pantalla (escenas_voz.Escala): la barra de
# 79 px, los menús rápidos y W/Si() no cambian. PW_V/PH_V = tope escalado de esos paneles.
F_VOZ = 1.0                                                          # los paneles de voz van a tamaño completo; la charla es angosta (PW_C)
F_CONV = 0.8                                                          # paneles de conversación al 80 %
F_CHARLA = 0.75                                                       # panel Charla fijo al 75 %
PW_C = Si(560)                                                       # 790: ancho de los paneles de conversación, el del diseño v4 (560)
PW_V, PH_V = int(round(PW * F_VOZ)), int(round(PH_MAX * F_VOZ))       # 617, 683
AV_W = Si(460)                                                       # 650: ancho del aviso con botones (diseño v4: w:460)
R2, FILETE = Si(20), Si(16)                                          # 28, 23
SOMBRA_H = 60
SUPERFICIE_W, SUPERFICIE_H = PANTALLA_W, YB + PH_MAX + SOMBRA_H      # 1920 x 1000
ALTO_PIEZAS = YB + Si(4)                                              # filas que ocupan las piezas de la barra
ICONO_BARRA = 23

# chip de música (v4 x K: alto 28, tapa 20, radio 5, eq 3 barras de 2x12)
CHIP_H, CHIP_TAPA, CHIP_TAPA_R = Si(28), Si(20), Si(5)                # 40, 28, 7
CHIP_EQ_W, CHIP_EQ_H, CHIP_EQ_GAP = Si(2), Si(12), Si(2)              # 3, 17, 3
CHIP_PAD_IZQ, CHIP_GAP, CHIP_PAD_DER = Si(4), Si(7), Si(9)            # 6, 10, 13
CHIP_W = CHIP_PAD_IZQ + CHIP_TAPA + CHIP_GAP + 3 * CHIP_EQ_W + 2 * CHIP_EQ_GAP + CHIP_PAD_DER   # 72

# tamaños de letra (px lógicos): barra 21, etc.
T_BARRA = Si(16)   # 23 (antes Si(15) = 21)

# (ancho, alto de referencia) por menú; el layout lo reemplaza en la tanda 3
MENUS = {
    "buscar": (Si(480), Si(404)), "hoy": (Si(600), Si(390)), "calendario": (Si(600), Si(319)),
    "correo": (Si(440), Si(400)), "musica": (Si(400), Si(425)), "red": (Si(340), Si(383)), "vpn": (Si(340), Si(383)),
    "audio": (Si(340), Si(368)), "bateria": (Si(340), Si(478)), "control": (Si(360), Si(453)),
    "avisos": (Si(380), Si(468)), "apagar": (Si(264), Si(248)), "lexa": (PW, Si(300)),
}
# menús que se anclan al centro de pantalla (no al botón que los abre)
MENUS_CENTRO = {"correo", "musica", "lexa", "aviso", "buscar"}   # "aviso" = aviso emergente (no es un menú de la barra)


def ancla_panel(menu, cx_boton, pw):
    """cx del panel: al centro de pantalla (menús 'centro') o al botón acotado a [X0+R+34+w/2, 1920-(...)]."""
    if menu in MENUS_CENTRO or cx_boton is None:
        return float(CX)
    m = X0 + R + 34 + pw / 2
    return float(min(max(cx_boton, m), PANTALLA_W - m))
