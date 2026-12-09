"""Juegos del panel Juegos (lógica pura, sin dibujo): Memoria, Trivia y Cálculo relámpago.
Cada juego es un dict de datos (`modo_juego` dice cuál); cada jugada devuelve un dict nuevo. El tres en raya vive en
escenas_voz (juego_jugar / juego_otra). `rng` es un random.Random (se pasa uno con semilla en las pruebas)."""
import copy
import random

MODOS = (("tres", "Tres en raya"), ("memoria", "Memoria"), ("trivia", "Trivia"), ("calculo", "Cálculo"))
SIMBOLOS = "ABCDEFGH"                     # 8 pares = 16 cartas (letras, sin emojis)
RONDA = 5                                 # preguntas por ronda de trivia

# (pregunta, [la correcta primero, y tres incorrectas]) — cultura general y de clases de facultad
PREGUNTAS = (
    ("¿Cuál es la derivada de x²?", ["2x", "x", "x²", "2"]),
    ("¿Cuál es la derivada de una constante?", ["0", "1", "La misma constante", "Infinito"]),
    ("¿Cuánto es la derivada de sen(x)?", ["cos(x)", "-cos(x)", "-sen(x)", "tan(x)"]),
    ("¿Cuál es la derivada de eˣ?", ["eˣ", "x·eˣ⁻¹", "ln(x)", "1"]),
    ("En el cálculo, ¿qué mide la derivada?", ["La razón de cambio", "El área bajo la curva", "El promedio", "El máximo"]),
    ("¿Qué mide la integral definida?", ["El área bajo la curva", "La pendiente", "El límite", "La velocidad"]),
    ("¿Cuál es la capital de Colombia?", ["Bogotá", "Medellín", "Cali", "Cartagena"]),
    ("¿Cuál es la capital de Argentina?", ["Buenos Aires", "Córdoba", "Rosario", "Mendoza"]),
    ("¿Cuál es el planeta más grande del sistema solar?", ["Júpiter", "Saturno", "Neptuno", "La Tierra"]),
    ("¿Cuántos huesos tiene un adulto?", ["206", "180", "250", "300"]),
    ("¿En qué año llegó el hombre a la Luna?", ["1969", "1959", "1972", "1981"]),
    ("¿Cuál es el océano más grande?", ["Pacífico", "Atlántico", "Índico", "Ártico"]),
    ("¿Quién pintó la Mona Lisa?", ["Leonardo da Vinci", "Miguel Ángel", "Rafael", "Van Gogh"]),
    ("¿Cuál es el río más largo de Sudamérica?", ["El Amazonas", "El Orinoco", "El Paraná", "El Magdalena"]),
    ("¿Cuál es el elemento químico del oro?", ["Au", "Ag", "Or", "Go"]),
    ("¿Cuántos lados tiene un hexágono?", ["6", "5", "7", "8"]),
    ("¿Cuánto es 7 × 8?", ["56", "54", "48", "63"]),
    ("¿Cuál es la raíz cuadrada de 144?", ["12", "14", "11", "13"]),
    ("¿En qué continente está Egipto?", ["África", "Asia", "Europa", "Oceanía"]),
    ("¿Qué gas respiramos para vivir?", ["Oxígeno", "Nitrógeno", "Helio", "Hidrógeno"]),
    ("¿Cuál es el animal terrestre más rápido?", ["El guepardo", "El león", "El caballo", "La gacela"]),
    ("¿Cuántos minutos tiene un día?", ["1440", "1200", "1600", "2400"]),
)


def _copia(d):
    return copy.deepcopy(d or {})


# ------------------------------------------------------------------ memoria
def memoria_nueva(rng=None):
    rng = rng or random
    c = list(SIMBOLOS * 2)
    rng.shuffle(c)
    return {"modo_juego": "memoria", "cartas": c, "vistas": [], "hechas": [], "jugadas": 0, "dice": "Encontrá los pares."}


def memoria_tocar(datos, i):
    """Da vuelta la carta i. Con dos a la vista que no coinciden, la próxima carta las tapa y sigue."""
    d = _copia(datos)
    c, v, h = list(d.get("cartas") or []), list(d.get("vistas") or []), list(d.get("hechas") or [])
    if not (0 <= i < len(c)) or i in h or i in v:
        return d
    if len(v) == 2:
        v = []
    v.append(i)
    jug, dice = int(d.get("jugadas") or 0), "Ahora la segunda."
    if len(v) == 2:
        jug += 1
        if c[v[0]] == c[v[1]]:
            h += v
            v = []
            dice = "Listo en %d jugadas. ¿Otra?" % jug if len(h) == len(c) else "¡Par!"
        else:
            dice = "No coinciden. Tocá otra carta."
    return dict(d, vistas=v, hechas=h, jugadas=jug, dice=dice)


# ------------------------------------------------------------------ trivia
def _perm(rng):
    p = [0, 1, 2, 3]
    rng.shuffle(p)
    return p


def trivia_nueva(rng=None, puntos_antes=0):
    rng = rng or random
    return {"modo_juego": "trivia", "ids": rng.sample(range(len(PREGUNTAS)), RONDA), "pos": 0, "puntos": 0,
            "perm": _perm(rng), "resp": None, "fin": False, "dice": "Elegí una opción."}


def trivia_vista(datos):
    """(pregunta, opciones en el orden mostrado, índice de la correcta)."""
    q, ops = PREGUNTAS[datos["ids"][datos["pos"]]]
    p = datos["perm"]
    return q, [ops[k] for k in p], p.index(0)


def trivia_responder(datos, i):
    d = _copia(datos)
    if d.get("resp") is not None or d.get("fin") or not 0 <= i < 4:
        return d
    _, ops, ok = trivia_vista(d)
    if i == ok:
        d["puntos"] += 1
        d["dice"] = "Correcto."
    else:
        d["dice"] = "Era: %s." % ops[ok]
    d["resp"] = i
    return d


def trivia_siguiente(datos, rng=None):
    """Pasa a la pregunta siguiente (solo si ya contestaste); al final de la ronda cierra con el puntaje."""
    rng = rng or random
    d = _copia(datos)
    if d.get("fin"):
        return trivia_nueva(rng)
    if d.get("resp") is None:
        return d
    if d["pos"] + 1 >= len(d["ids"]):
        d["fin"] = True
        d["dice"] = "Sacaste %d de %d." % (d["puntos"], len(d["ids"]))
        return d
    d["pos"] += 1
    d["perm"] = _perm(rng)
    d["resp"] = None
    d["dice"] = "Elegí una opción."
    return d


# ------------------------------------------------------------------ cálculo relámpago
def calculo_nueva(rng=None, puntos=0, racha=0, total=0):
    """Una cuenta de sumar, restar o multiplicar con 4 opciones (una correcta)."""
    rng = rng or random
    op = rng.choice("+-×")
    if op == "+":
        a, b = rng.randint(10, 99), rng.randint(10, 99)
        r = a + b
    elif op == "-":
        a = rng.randint(20, 99)
        b = rng.randint(10, a)
        r = a - b
    else:
        a, b = rng.randint(3, 12), rng.randint(3, 12)
        r = a * b
    ops = {r}
    while len(ops) < 4:
        x = r + rng.choice((-10, -3, -2, -1, 1, 2, 3, 10))
        if x >= 0:
            ops.add(x)
    ops = list(ops)
    rng.shuffle(ops)
    return {"modo_juego": "calculo", "a": a, "b": b, "op": op, "opciones": ops, "res": r, "puntos": puntos, "racha": racha,
            "total": total, "dice": "Rápido."}


def calculo_responder(datos, i, rng=None):
    d = _copia(datos)
    if not 0 <= i < len(d.get("opciones") or []):
        return d
    ok = d["opciones"][i] == d["res"]
    n = calculo_nueva(rng, d["puntos"] + (1 if ok else 0), d["racha"] + 1 if ok else 0, d["total"] + 1)
    n["dice"] = "Bien." if ok else "Era %d." % d["res"]
    return n


def nuevo(modo, rng=None):
    """Datos de arranque de memoria / trivia / cálculo (el tres en raya lo arma escenas_voz)."""
    return {"memoria": memoria_nueva, "trivia": trivia_nueva, "calculo": calculo_nueva}[modo](rng)
