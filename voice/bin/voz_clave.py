import os
import re
import shlex
import sys
import json
import time
import base64
import difflib
import unicodedata
import urllib.request
from urllib.parse import quote_plus, urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voz_path  # noqa: F401
import voz_llm
from voz_texto import VOCABULARIO, UMBRAL_VOCAB, corregir, normalizar  # noqa: F401

LEXA = {
    "lexa", "lecsa", "leksa", "lekza", "lexxa", "lesa", "lex", "lexi", "lexia",
    "alexa", "alecsa", "aleksa", "alexia", "alex", "elexa",
    "lexah", "leixa", "laxa", "lexsa", "leska", "lexca", "lekse", "lexe",
    "alexia", "alexsa", "aleixa", "alaxa", "aleska", "alexca", "alexy",
    "lessa", "lecsha", "lexha", "elsa", "alesa", "alexis", "lexus", "lecture",
    "lecture", "lectura", "lexus", "lexie", "lesson", "alexis", "rexa", "exa",
}
NUMEROS = {
    "uno": 1, "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "won": 1, "to": 2, "too": 2, "tree": 3, "tri": 3, "free": 3,
    "for": 4, "fore": 4, "fife": 5,
}


def _numeros_volumen():
    """Texto ya normalizado -> número, de 0 a 100, en español e inglés ("setenta y cinco", "seventy five", "75")."""
    es_u = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce",
            "trece", "catorce", "quince", "dieciseis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno",
            "veintidos", "veintitres", "veinticuatro", "veinticinco", "veintiseis", "veintisiete", "veintiocho",
            "veintinueve"]
    es_d = {30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}
    en_u = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
            "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
    en_d = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"}
    tabla = {str(n): n for n in range(101)}
    tabla.update({w: n for n, w in enumerate(es_u)})
    tabla.update({w: n for n, w in enumerate(en_u)})
    for d, w in es_d.items():
        tabla[w] = d
        for u in range(1, 10):
            tabla[f"{w} y {es_u[u]}"] = tabla[f"{w} {es_u[u]}"] = d + u
    for d, w in en_d.items():
        tabla[w] = d
        for u in range(1, 10):
            tabla[f"{w} {en_u[u]}"] = tabla[w + en_u[u]] = d + u  # "seventy-five" llega como "seventyfive"
    tabla.update({"cien": 100, "ciento": 100, "one hundred": 100, "a hundred": 100, "hundred": 100, "un": 1})
    tabla.update({"mitad": 50, "medio": 50, "half": 50, "maximo": 100, "max": 100})  # "volumen a la mitad en spotify"
    return tabla


NUMEROS_VOLUMEN = _numeros_volumen()
PALABRAS_VOLUMEN = {w for k in NUMEROS_VOLUMEN for w in k.split()} | {"ciento", "porciento", "percent"}
_RE_VOLUMEN_BORDES = re.compile(r"^(?:(?:al|a|en|el|la|de|del|to|at)\s+)+|\s+(?:por\s+ciento|porciento|percent)$")
# Una frase corta que habla del volumen se resuelve solo con el match local: nunca va a aprendidas ni a la IA.
_RE_VOLUMEN = re.compile(r"(?<!\w)volum\w*")
_RE_SUBIR_BAJAR = re.compile(r"voz-media (?:subir|bajar)(?: \w+)?")
_RE_VOLUMEN_DIRECCION = re.compile(r"(?<!\w)(?:sub|baj|mas|menos|up|down|louder|quieter|fuerte)")


def numero_volumen(texto):
    """Número de 0 a 100 dicho en {v} ("50", "al 50 por ciento", "setenta y cinco"), o None."""
    anterior = None
    while texto != anterior:
        anterior = texto
        texto = _RE_VOLUMEN_BORDES.sub("", texto).strip()
    return NUMEROS_VOLUMEN.get(texto)


RELLENO = [
    "go into", "go to", "into", "the", "a", "el", "la", "al", "to", "me",
    "andate", "anda", "vete", "ir",
]
MULETILLAS = [
    "por favor", "quiero que", "gracias", "porfa", "dale", "che", "podes", "podrias",
    "a ver", "bueno", "este", "ahora", "mmm", "hmm", "eh", "euu", "euuu", "euh",
]


def quitar_palabra_clave(texto):
    palabras = texto.split()
    if not palabras:
        return texto, None
    candidatos = []
    if len(palabras) >= 2:
        candidatos.append((2, "".join(palabras[-2:])))
    candidatos.append((1, palabras[-1]))
    for n, cand in candidatos:
        if cand in LEXA:
            return " ".join(palabras[:-n]), "lexa"
    return texto, None


# En el medio de la frase solo las formas seguras (no "lesson", "elsa", "alex"...).
LEXA_MEDIO = {"lexa", "alexa"}


def quitar_palabra_clave_todas(texto):
    """Saca la palabra clave al principio, en el medio o al final."""
    texto, palabra = quitar_palabra_clave(texto)
    palabras = texto.split()
    for n in (2, 1):
        if len(palabras) >= n and "".join(palabras[:n]) in LEXA:
            palabras, palabra = palabras[n:], "lexa"
            break
    resto = [w for w in palabras if w not in LEXA_MEDIO]
    if len(resto) != len(palabras):
        palabra = "lexa"
    return " ".join(resto), palabra


def quitar_muletillas(texto):
    cambio = True
    while cambio:
        cambio = False
        for m in MULETILLAS:
            if texto == m:
                return ""
            if texto.startswith(m + " "):
                texto, cambio = texto[len(m) + 1:], True
            if texto.endswith(" " + m):
                texto, cambio = texto[: -(len(m) + 1)], True
    return texto


def quitar_relleno(texto):
    cambio = True
    while cambio:
        cambio = False
        for r in RELLENO:
            if texto.startswith(r + " "):
                texto, cambio = texto[len(r) + 1:], True
    return texto


def limpiar_parte(texto):
    return quitar_relleno(quitar_muletillas(texto.strip()))


def _patron(plantilla, exactas=()):
    # Cada palabra fija acepta variaciones de terminación: busca/buscá/busques, abrí/abras.
    # Las que van con "!" en comandos.txt ("!clima en {q}") se piden exactas: "clima" no se confunde con "clic".
    partes = []
    for w in plantilla.split():
        if w == "{q}":
            partes.append(r"(?P<q>.+?)")
        elif w == "{n}":
            partes.append(r"(?P<n>\w+)")
        elif w == "{v}":
            partes.append(r"(?P<v>.+?)")
        elif w in exactas:
            partes.append(re.escape(w))
        elif len(w) >= 4:
            partes.append(re.escape(w[: max(3, len(w) - 2)]) + r"\w*")
        else:
            partes.append(re.escape(w))
    return re.compile("^" + r"\s+".join(partes) + "$")


# Campos de texto libre (mail, documento, escribir). Van en base64 url-safe: el shell nunca interpreta lo dictado.
CAMPOS_LIBRES = ("contacto", "asunto", "cuerpo", "texto")
_RE_CAMPO_LIBRE = re.compile(r"\{(?:" + "|".join(CAMPOS_LIBRES) + r")\}")
# Pedidos de mail o documento: van directo a la IA aunque el match local encuentre algo parecido.
_RE_SOLO_IA = re.compile(
    r"(?<!\w)(?:mand|envi|escrib|redact|arm|cre|hac|nuev|send|writ|draft|creat|new)\w*"
    r"(?:\s+\w+){0,4}?\s+(?:mail|mails|email|correo|documento|document|doc)(?!\w)")


def codificar(valor):
    return base64.urlsafe_b64encode(valor.encode("utf-8")).decode("ascii")


def cargar_comandos(path):
    fijos, param = {}, []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or "=" not in line:
                continue
            frase, comando = line.split("=", 1)
            if _RE_CAMPO_LIBRE.search(comando):
                continue  # mail, documento y escribir: el texto libre lo arma solo la IA
            for fr in frase.split("|"):
                exactas = {normalizar(w) for w in re.findall(r"(?<!\S)!(\w+)", fr)}
                fr = re.sub(r"(?<!\S)!(?=\w)", "", fr)
                fr = normalizar(fr.replace("{q}", " QPARAM ").replace("{n}", " NPARAM ").replace("{v}", " VPARAM "))
                fr = fr.replace("qparam", "{q}").replace("nparam", "{n}").replace("vparam", "{v}")
                if "{q}" in fr or "{n}" in fr or "{v}" in fr:
                    param.append((_patron(fr, exactas), fr, comando))
                else:
                    fijos[quitar_muletillas(fr)] = comando
    return fijos, param


CONECTORES = [
    "y aparte", "y despues", "y tambien", "despues", "tambien", "luego", "aparte", "y",
    "and then", "and also", "and", "then", "also",
]
_RE_CONECTOR = re.compile(r"\s+(?:" + "|".join(re.escape(c) for c in CONECTORES) + r")\s+")


def _resolver(texto, fijos, param, solo_param=False):
    """Devuelve (frase, comando) o None."""
    if not texto:
        return None
    if texto in fijos:  # una frase fija exacta ("google docs") gana a las plantillas ("google {q}")
        return texto, fijos[texto]
    for patron, plantilla, comando in param:
        m = patron.match(texto)
        if not m:
            continue
        if "n" in m.groupdict():
            w = m.group("n")
            n = int(w) if w.isdigit() else NUMEROS.get(w)
            if n is None or not 1 <= n <= 10:
                continue
            return plantilla.replace("{n}", str(n)), comando.replace("{n}", str(n))
        if "v" in m.groupdict():
            v = numero_volumen(m.group("v").strip())
            if v is None:
                continue
            return plantilla.replace("{v}", str(v)), comando.replace("{v}", str(v))
        q = m.group("q").strip()
        return plantilla.replace("{q}", q), comando.replace("{q}", quote_plus(q))
    if solo_param:
        return None

    match = difflib.get_close_matches(texto, fijos.keys(), n=1, cutoff=0.75)
    if match:
        return match[0], fijos[match[0]]

    palabras = texto.split()
    mejor_por_comando = {}
    for frase, comando in fijos.items():
        if not frase or frase.split()[-1] not in palabras:
            continue
        if comando.startswith("voz-media "):  # "youtube" suelto sigue siendo "abrir youtube", no "pausa youtube"
            continue
        if comando.startswith("voz-agenda "):  # "manana" suelto no es "qué tengo mañana"
            continue
        if comando.startswith("voz-flow "):  # "llamada" suelta no es "grabá la llamada"
            continue
        if "voz-modo-charla" in comando:  # "una charla con mi papá" o "hablemos mañana" no abren el modo charla
            continue
        score = len(set(frase.split()) & set(palabras))
        actual = mejor_por_comando.get(comando)
        if actual is None or score > actual[1]:
            mejor_por_comando[comando] = (frase, score)

    if mejor_por_comando:
        max_score = max(s for _, s in mejor_por_comando.values())
        ganadores = [c for c, (_, s) in mejor_por_comando.items() if s == max_score]
        if len(ganadores) == 1:
            return mejor_por_comando[ganadores[0]][0], ganadores[0]
    return None


# Una parte abarca como mucho 6 tramos entre conectores ("busca pan y queso y jamon en google").
MAX_TRAMOS = 6


def _sin_busqueda(parte, r, param):
    """Si lo buscado en {q} tiene conectores, no cuenta como palabras usadas: así "youtube {q}" no se traga
    el resto de los pedidos ("youtube y tambien instagram y twitter")."""
    for patron, plantilla, _ in param:
        m = patron.match(parte)
        if m and "q" in m.groupdict():
            if _RE_CONECTOR.search(" " + m.group("q") + " "):
                return plantilla.replace("{q}", "")
            break
    return r[0]


def _mejor_division(texto, fijos, param):
    """Corta la frase en los conectores y elige la división que usa más palabras (a igual cobertura, la de menos
    partes). Cada parte tiene que resolver a un comando. Devuelve [(frase, comando), ...] o None."""
    cortes = list(_RE_CONECTOR.finditer(texto))
    inicios = [0] + [c.end() for c in cortes]
    fines = [c.start() for c in cortes] + [len(texto)]
    mejor = [None] * (len(inicios) + 1)  # mejor[j] = (palabras cubiertas, -partes, resueltos) de los tramos 0..j-1
    mejor[0] = (0, 0, [])
    cache = {}
    for j in range(1, len(inicios) + 1):
        for i in range(max(0, j - MAX_TRAMOS), j):
            if mejor[i] is None:
                continue
            parte = limpiar_bordes(texto[inicios[i]:fines[j - 1]])
            if parte not in cache:
                r = _resolver(parte, fijos, param)
                cache[parte] = (r, palabras_cubiertas(parte, [(_sin_busqueda(parte, r, param), "")])[0] if r else 0)
            r, cubiertas = cache[parte]
            if not r:
                continue
            cand = (mejor[i][0] + cubiertas, mejor[i][1] - 1, mejor[i][2] + [r])
            if mejor[j] is None or cand[:2] > mejor[j][:2]:
                mejor[j] = cand
    return mejor[-1][2] if mejor[-1] else None


# Comas y puntos entre palabras separan pedidos como un "y" ("abrí Spotify, el workspace tres, GitHub").
# La coma antes de "en/on/in" no corta ("buscá soda stereo, en Spotify").
_RE_PUNTUACION = re.compile(r"(?<=\w)\s*[,;:]\s+(?=\w)(?!(?:en|on|in)\s)|(?<=\w)[.!?]+\s+(?=\w)")
_RE_Y_BORDE = re.compile(r"^(?:y\s+)+|(?:\s+y)+$")


def puntuacion_a_conector(texto):
    return _RE_PUNTUACION.sub(" y ", texto)


def limpiar_bordes(texto):
    """limpiar_parte hasta que no cambie, sacando también los "y" sueltos de las puntas ("gracias y", "y abrime")."""
    anterior = None
    while texto != anterior:
        anterior = texto
        texto = limpiar_parte(_RE_Y_BORDE.sub("", texto))
    return texto


def interpretar(texto_raw, comandos_path):
    """Devuelve (status, [(frase, comando), ...], texto_limpio)."""
    texto = normalizar(texto_raw)
    texto = quitar_palabra_clave_todas(texto)[0]
    texto = limpiar_bordes(texto)
    texto = texto.replace("libre wolf", "librewolf")

    fijos, param = cargar_comandos(comandos_path)

    # Si la frase entera encaja en una plantilla ("busca pan y queso en google"), la "y" no es conector.
    r = _resolver(texto, fijos, param, solo_param=True)
    if r and r[1].startswith("voz-buscar ") and _RE_CONECTOR.search(texto):
        # El "busca {q}" genérico no se traga "busca X en spotify y abrí Y": si la división empieza con una
        # búsqueda en un sitio, gana la división.
        d = _mejor_division(texto, fijos, param)
        if d and not d[0][1].startswith("voz-buscar "):
            return "MATCH", d, texto
    if r:
        return "MATCH", [r], texto

    resueltos = _mejor_division(texto, fijos, param)
    if resueltos:
        return "MATCH", resueltos, texto

    r = _resolver(texto, fijos, param)
    if r:
        return "MATCH", [r], texto
    return "NOMATCH", [], texto


IA_TIMEOUT = 4
MAX_COMANDOS = 8
# La IA nunca puede elegir comandos que borren, apaguen o cierren algo.
_RE_PELIGROSO = re.compile(
    r"(?<!\w)(?:rm|rmdir|dd|mkfs|kill|pkill|killall|shutdown|poweroff|reboot|halt|systemctl|trash|shred)(?!\w)"
    r"|(?<!\w)loginctl(?!\s+lock-session(?!\w))"  # bloquear la pantalla es inofensivo; el resto de loginctl, no
    r"|killactive|dispatch\s+exit|closewindow|window\.close|--delete|>\s*[~/]", re.I)

# --- Autorización de acciones, 3 niveles (ÚNICO lugar donde se decide qué es sensible) ---
#   libre      lo normal: se ejecuta directo.
#   confirmar  ACCIONES_SENSIBLES: no se ejecuta; Lexa pregunta ("¿Cierro la ventana? Decí «sí»") y espera "sí" en la
#              orden siguiente (AUTORIZACION_VENCE segundos). Cualquier otra cosa, o "no", lo descarta. Las frases que
#              enseña el usuario (frases.txt) y las reglas propias de comandos.txt heredan el nivel de su comando.
#   nunca      _RE_PELIGROSO: la IA, el modo charla y la burbuja jamás lo ejecutan (ni con "sí").
# Para sumar algo sensible: una línea acá (regex sobre el comando, qué dice Lexa en español y en inglés).
# `voz-accion mail` solo arma un borrador (nunca envía) y voz-agenda/voz-flow borrar ya preguntan solos: no entran.
AUTORIZACION_VENCE = 20
# Los regex miran SOLO el programa que corre el comando (su primera palabra, tras setsid -f / VAR=x / sudo) y, para
# hyprctl/systemctl/loginctl, sus subcomandos: nunca el texto dictado ni las URL ("anotame que mande el mail").
_INI = r"^(?:setsid\s+-f\s+)?(?:\w+=\S+\s+)*(?:sudo\s+)?"
ACCIONES_SENSIBLES = [
    (re.compile(_INI + r"hyprctl\s+dispatch\s+.*(?:window\.close|killactive|closewindow)", re.I),
     "cierro la ventana", "close the window"),
    (re.compile(_INI + r"(?:(?:shutdown|poweroff|halt)(?!\w)|systemctl\s+(?:-\S+\s+)*(?:poweroff|halt)|loginctl\s+poweroff)", re.I),
     "apago la compu", "shut down the computer"),
    (re.compile(_INI + r"(?:reboot(?!\w)|systemctl\s+(?:-\S+\s+)*(?:reboot|kexec)|loginctl\s+reboot)", re.I),
     "reinicio la compu", "restart the computer"),
    (re.compile(_INI + r"(?:systemctl\s+(?:-\S+\s+)*(?:suspend|hibernate|hybrid-sleep)|loginctl\s+(?:suspend|hibernate))", re.I),
     "suspendo la compu", "suspend the computer"),
    (re.compile(_INI + r"(?:(?:rm|rmdir|trash|trash-put|shred)(?!\w)|gio\s+trash)", re.I),
     "borro eso", "delete that"),
    (re.compile(_INI + r"(?:sendmail|msmtp|mailx?|mutt)(?!\w)", re.I), "mando el mail", "send the email"),
]
# Palabras que no cuentan para decidir si el match local cubre la frase.
_STOP = {
    "y", "e", "de", "del", "en", "a", "al", "el", "la", "los", "las", "un", "una", "mi", "mis", "me",
    "que", "por", "favor", "para", "con", "ok", "dale", "che", "gracias", "quiero", "podes", "podrias",
    "despues", "tambien", "luego", "aparte", "pagina", "the", "a", "to", "and", "then", "also", "on",
    "please", "my", "of", "in",
    "abri", "abre", "abras", "abrime", "abrir", "entra", "entres", "entrar", "pone", "pon", "poner",
    "open", "go", "into", "busca", "busques", "buscar", "search",
}
ultima_fuente = "local"  # "local" o "ia": quién eligió los comandos en la última llamada a procesar()
ultimo_ia = "-"  # qué pasó con la IA: "-" (no se llamó), ok, vacio, frenada, error, tope, +fonetico-ok/vacio
ia_tope = False  # la última pregunta a la IA no se hizo: presupuesto mensual (voz_llm/lexa_bot.gasto)


def cargar_lineas(path):
    """[(frases, comando)] en el orden de comandos.txt; el índice es el id para la IA."""
    lineas = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and "=" in line:
                frase, comando = line.split("=", 1)
                lineas.append((frase, comando))
    return lineas


def palabras_cubiertas(texto, resueltos):
    """(cubiertas, total): palabras de la frase (sin relleno) que aparecen en las frases resueltas."""
    usadas = [w for f, _ in resueltos for w in f.split()]
    palabras = [w for w in texto.split() if w not in _STOP]
    con_numero = any(ch.isdigit() for f, _ in resueltos for ch in f)
    cubiertas = sum(
        1 for w in palabras
        if ((w in NUMEROS or w in PALABRAS_VOLUMEN) and con_numero) or difflib.get_close_matches(w, usadas, n=1, cutoff=0.75))
    return cubiertas, len(palabras)


def cobertura(texto, resueltos):
    """Fracción de palabras de la frase (sin relleno) que aparecen en las frases resueltas."""
    cubiertas, total = palabras_cubiertas(texto, resueltos)
    return cubiertas / total if total else 1.0


def preguntar_ia(frase, comandos_path):
    """Devuelve [(frase, comando), ...] validados contra comandos.txt, [] si nada sirve, None si falló la API."""
    return _preguntar_ia(frase, comandos_path)


def preguntar_ia_fonetico(frase, comandos_path):
    """Segundo y último intento cuando el primero no eligió nada: le pide leer la frase por cómo suena en español."""
    return _preguntar_ia(frase, comandos_path, fonetico=True)


def _preguntar_ia(frase, comandos_path, fonetico=False):
    global ia_tope
    key = voz_llm.leer_key(avisar_falta=True)
    if not key:
        return None
    # Presupuesto mensual: no se llama a la API (voz_llm avisa) y la orden sigue como si no respondiera.
    ia_tope = not voz_llm.permitir("orden")
    if ia_tope:
        return None
    # Tampoco ve los comandos con {v} (volumen exacto): ese número solo lo resuelve el match local.
    lineas = [(f, c) if not _RE_PELIGROSO.search(c) and "{v}" not in c else (None, None)
              for f, c in cargar_lineas(comandos_path)]
    lista = "\n".join(f"{i}: {frases}" for i, (frases, _) in enumerate(lineas) if frases)
    id_buscar = next((i for i, (_, c) in enumerate(lineas) if c and c.startswith("voz-buscar ")), None)
    regla_buscar = "" if id_buscar is None else (
        f'Si es una pregunta o pide informacion (cuanto, donde, a que hora, cual, quien, how many, what, where...) y no corresponde a otro comando, '
        f'o sigue una busqueda anterior ("ese", "el primero", "y cuantas resenas tiene"), elegi el id {id_buscar} y pone en "q" la pregunta completa tal como la dijo.\n')
    id_leer = next((i for i, (_, c) in enumerate(lineas) if c and c.startswith("voz-leer seleccion")), None)
    regla_leer = "" if id_leer is None else (
        f'Si pide leer en voz alta o pregunta que dice un texto que tiene adelante ("leeme esto", "que dice aca", "read me this", '
        f'"what does it say here", aunque venga mal transcripto), elegi SIEMPRE el id {id_leer}, NUNCA el de buscar: leer nunca es buscar.\n')
    id_editar = next((i for i, (_, c) in enumerate(lineas) if c and c.startswith("voz-editar ")), None)
    regla_editar = "" if id_editar is None else (
        f'Si pide transformar el texto seleccionado (hacelo, cambialo, traducilo, resumilo, corregilo, mejoralo, '
        f'reescribilo, pasalo, ponelo, "hace que sea", "pone esto en ingles/formal"), elegi SIEMPRE el id {id_editar} '
        f'y pone en "q" la instruccion completa, NUNCA el de buscar. Formato visual (color, negrita, cursiva, subrayado) '
        f'tambien va a ese id, nunca a buscar.\n')
    regla_fonetica = "" if not fonetico else (
        'SEGUNDO INTENTO: antes no encontraste ninguna orden. Lee la frase en voz alta, foneticamente, en espanol rioplatense '
        '(como suena, aunque este escrita en ingles o con palabras inventadas) y elegi el id cuya frase suene mas parecida.\n')
    previas = leer_contexto()
    regla_contexto = "" if not previas else (
        "Ordenes anteriores de " + (os.environ.get("LEXA_USER_NAME") or "Usuario") + " (las mas recientes al final), para entender referencias como \"otro\", \"eso\", "
        "\"mas\", \"lo mismo en Spotify\" o \"el siguiente\" (no las repitas si no las vuelve a pedir):\n"
        + "\n".join(f'- dijo "{o.get("dijo", "")}" -> hizo: {", ".join(o.get("hizo") or [])}' for o in previas) + "\n")
    _quien = os.environ.get("LEXA_USER_NAME") or os.environ.get("VOZ_USER_NAME") or "Usuario"
    reglas = f"""Sos el interprete de Lexa, el asistente de voz de {_quien}. {_quien} habla espanol argentino (primero) e ingles (segundo), mezclados, con acento y sin modular; el dictado transcribe mal.
{_quien} SOLO habla espanol e ingles. Si la frase viene en otro alfabeto o idioma, es un error de transcripcion: interpretala por como suena en espanol.
Interpreta la frase primero en espanol y despues en ingles, tambien por como SUENA (por ejemplo: "Gulcrone" = Google Chrome, "Shmail" = Gmail, "Espero que..." al pedir algo = "Quiero que...", "Rein me dis" = "Read me this", "Deme esto" = "Leeme esto"), ignora muletillas y la palabra clave (Lexa, Alexa y parecidas), y elegi el id mas probable de la lista.
Elegi, en el orden en que la persona los pidio (pueden ser hasta 8), los comandos de esta lista que correspondan (id: frases de ejemplo separadas por |):
{lista}
Si el comando tiene {{q}}, pone en "q" el texto a buscar. Si tiene {{n}}, pone en "n" un numero del 1 al 10.
Si tiene {{contacto}}: en "contacto" el nombre de la persona tal como lo dijo, en "asunto" un asunto corto y en "cuerpo" el mensaje bien redactado, en el idioma en que lo dijo (sin traducir, respetando la mezcla), sin inventar contenido ni firma.
Si tiene {{texto}}: en "texto" el texto EXACTO, sin inventar. Documento nuevo: limpio (sin muletillas, con puntuacion y tildes), parrafos separados por una linea en blanco. Escribir en la ventana: tal cual hay que tipear.
Manos: pedido de varios pasos en un documento = en orden doc nuevo o abrir doc, despues teclas/escribir, y dictar al final si dice "empeza a escribir" o "dictation" sin un texto. "pone de titulo X" es escribir X (negrita antes y despues si lo pidio). No elijas teclas que no pidio. "pone X en youtube/spotify" no es escribir.
Ojos: si pregunta por lo que se ve en la pantalla ("que es este error en la pantalla", "mira la pantalla y decime...") elegi mirar la pantalla con "q" = la pregunta tal cual. "hace clic en X" / "toca el boton X" = clic con "q" = X (lo que hay que tocar, sin "el boton"). "leeme esto" / "que dice aca" sin "pantalla" es leer lo seleccionado.
{regla_contexto}{regla_buscar}{regla_leer}{regla_editar}{regla_fonetica}Usa solo ids de la lista. Devolve una lista vacia SOLO si ninguna orden se parece.
Respondé solo JSON: {{"comandos": [{{"id": 0, "q": "", "n": 0, "contacto": "", "asunto": "", "cuerpo": "", "texto": ""}}]}}"""
    try:
        resp = voz_llm.consultar_texto(
            reglas, frase, modelo=voz_llm.modelo_rapido(), max_tokens=2000,
            temperature=0, timeout=IA_TIMEOUT, nivel=1, key=key, sin_pensar=True)
        texto = resp.get("texto") or ""
        # A veces el modelo envuelve el JSON en ```…
        texto = texto.strip()
        if texto.startswith("```"):
            texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto, flags=re.I | re.S).strip()
        pedidos = json.loads(texto)["comandos"]
    except Exception as e:
        print(f"[ia error] {type(e).__name__}: {e}", file=sys.stderr)
        return None

    resueltos = []
    for p in pedidos if isinstance(pedidos, list) else []:
        if not isinstance(p, dict):
            continue
        i = p.get("id")
        if not isinstance(i, int) or not 0 <= i < len(lineas):
            continue
        frases, comando = lineas[i]
        if not frases:
            continue
        plantilla = frases.split("|")[0]
        if "{q}" in comando:
            q = p.get("q")
            if not isinstance(q, str) or not q.strip():
                continue
            q = " ".join(q.split())
            # La IA a veces deja la palabra clave ("...de Denver Lexa"): se saca al principio o al final.
            q = re.sub(r"^\W*a?lexa\b\W*|\W*\ba?lexa\W*$", "", q, flags=re.I).strip() or q
            plantilla, comando = plantilla.replace("{q}", q), comando.replace("{q}", quote_plus(q))
        if "{n}" in comando:
            n = p.get("n")
            if isinstance(n, str) and n.isdigit():
                n = int(n)
            if not isinstance(n, int) or not 1 <= n <= 10:
                continue
            plantilla, comando = plantilla.replace("{n}", str(n)), comando.replace("{n}", str(n))
        campos = [c for c in CAMPOS_LIBRES if "{" + c + "}" in comando]
        if campos:
            valores = {c: p.get(c) for c in campos}
            if not all(isinstance(v, str) and v.strip() for v in valores.values()):
                continue
            for c, v in valores.items():
                comando = comando.replace("{" + c + "}", codificar(v.strip()))
                plantilla = plantilla.replace("{" + c + "}", " ".join(v.split()) if c == "contacto" else "")
            plantilla = " ".join(plantilla.split())
        resueltos.append((plantilla, comando))
    return resueltos[:MAX_COMANDOS]


# Frases que ya resolvió la IA, para no volver a preguntarle (0 tokens). Formato por línea:
#   frase => etiqueta = comando ;; etiqueta = comando
APRENDIDAS = os.path.expanduser("~/.config/voz/aprendidas.txt")
UMBRAL_APRENDIDA = 0.9


def comando_permitido(comando, comandos_path):
    """Solo comandos de comandos.txt ({q}/{n}/campos libres como comodín) y nunca los peligrosos."""
    if _RE_PELIGROSO.search(comando):
        return False
    for _, plantilla in cargar_lineas(comandos_path):
        patron = re.escape(plantilla).replace(r"\{q\}", r"[\w%+.~\-]+").replace(r"\{n\}", r"(?:10|[1-9])").replace(r"\{v\}", r"(?:100|[1-9]?\d)")
        for c in CAMPOS_LIBRES:
            patron = patron.replace(r"\{" + c + r"\}", r"[A-Za-z0-9_\-=]+")
        if re.fullmatch(patron, comando):
            return True
    return False


def cargar_aprendidas(path=APRENDIDAS):
    """[(frase, [(etiqueta, comando), ...])] en el orden del archivo (la última es la más nueva)."""
    aprendidas = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if "=>" not in line:
                    continue
                frase, resto = line.split("=>", 1)
                partes = [p.split(" = ", 1) for p in resto.strip().split(" ;; ")]
                if all(len(p) == 2 for p in partes):
                    aprendidas.append((frase.strip(), [(e.strip(), c.strip()) for e, c in partes]))
    except FileNotFoundError:
        pass
    return aprendidas


def guardar_aprendidas(aprendidas, path=APRENDIDAS):
    texto = "".join(f"{frase} => " + " ;; ".join(f"{e} = {c}" for e, c in pares) + "\n" for frase, pares in aprendidas)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lk = _lock()

    def hacer():
        if lk is not None:
            lk.escribir_unico(path, texto, 0o600)
        else:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(texto)

    if lk is None:
        hacer()
    else:
        with lk.bloqueo(path):
            hacer()


def buscar_aprendida(texto, comandos_path, path=APRENDIDAS):
    """(frase, [(etiqueta, comando), ...]) de la aprendida más parecida (similitud >= 0,9), o None."""
    mejor, puntaje = None, 0.0
    for frase, pares in cargar_aprendidas(path):
        r = difflib.SequenceMatcher(None, texto, frase).ratio()
        if r > puntaje:
            mejor, puntaje = (frase, pares), r
    if mejor is None or puntaje < UMBRAL_APRENDIDA:
        return None
    if not all(comando_permitido(c, comandos_path) for _, c in mejor[1]):
        print(f"[aprendida bloqueada] {mejor[0]!r}", file=sys.stderr)
        return None
    return mejor


def aprender(texto, resueltos, comandos_path, path=APRENDIDAS):
    """Guarda lo que eligió la IA para `texto`. No guarda nada si algún comando es peligroso o ajeno a comandos.txt,
    ni mails, documentos o búsquedas en internet (su texto cambia cada vez)."""
    texto = normalizar(texto)
    if not texto or not resueltos or any(c.startswith(("voz-accion ", "voz-buscar ", "voz-manos escribir ", "voz-editar ")) or "voz-ojos " in c for _, c in resueltos):
        return False
    if not all(comando_permitido(c, comandos_path) for _, c in resueltos):
        return False
    aprendidas = [a for a in cargar_aprendidas(path) if a[0] != texto]
    aprendidas.append((texto, [(normalizar(e), c) for e, c in resueltos]))
    guardar_aprendidas(aprendidas, path)
    return True


# Diccionario que aprende: cada frase que el match local no entendió y resolvió la IA (o una aprendida) queda acá,
# solo en esta compu. voz-aprender muestra los pares repetidos y, con confirmación, los suma a correcciones.txt.
APRENDER_LOG = os.path.expanduser("~/.cache/voz/aprender.log")

# Últimas órdenes (frase y lo que se hizo), para que la IA entienda "poné otro", "subilo más", "lo mismo en Spotify".
# Solo local; a la IA van las frases de las órdenes de los últimos CONTEXTO_S segundos, nunca los comandos.
CONTEXTO_S = 120
CONTEXTO_MAX = 3


def _contexto_path():
    return os.environ.get("VOZ_CONTEXTO") or os.path.expanduser("~/.cache/voz/ultimas-ordenes.json")


def recordar_orden(texto, resueltos, ahora=None):
    """Guarda la orden ejecutada (frase dicha y frases de los comandos) para la próxima."""
    import time
    ahora = time.time() if ahora is None else ahora
    previas = [o for o in leer_contexto(ahora)]
    previas.append({"t": ahora, "dijo": texto, "hizo": [f for f, _ in resueltos]})
    try:
        os.makedirs(os.path.dirname(_contexto_path()), exist_ok=True)
        with open(_contexto_path(), "w", encoding="utf-8") as f:
            json.dump(previas[-CONTEXTO_MAX:], f, ensure_ascii=False)
    except OSError:
        pass


def leer_contexto(ahora=None):
    import time
    ahora = time.time() if ahora is None else ahora
    try:
        with open(_contexto_path(), encoding="utf-8") as f:
            ordenes = json.load(f)
    except (OSError, ValueError):
        return []
    return [o for o in ordenes if isinstance(o, dict) and ahora - o.get("t", 0) <= CONTEXTO_S][-CONTEXTO_MAX:]


def registrar_par(texto, resueltos, comandos_path, path=None):
    """Anota fecha, frase transcripta, frase del comando y comando (separados por tab). Solo un comando fijo de
    comandos.txt: nada de búsquedas, mails, documentos ni comandos con número (su texto cambia cada vez)."""
    import time
    texto = normalizar(texto)
    if not texto or len(resueltos) != 1:
        return False
    frase, comando = normalizar(resueltos[0][0]), resueltos[0][1]
    fijos, _ = cargar_comandos(comandos_path)
    if not frase or frase == texto or fijos.get(frase) != comando or not comando_permitido(comando, comandos_path):
        return False
    path = path or os.environ.get("VOZ_APRENDER_LOG") or APRENDER_LOG
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%F %T')}\t{texto}\t{frase}\t{comando}\n")
    return True


# Edición del texto seleccionado (F12 → voz-comando, sin grabar de nuevo). Local, antes de la IA/búsqueda.
MSG_SIN_SELECCION = "No hay texto seleccionado"
MSG_FORMATO = "Todavía no sé cambiar el formato (color, negrita…), solo el texto"
MSG_NO_ENTENDI = "No entendí qué querías hacer"
# hacelo/cambialo/traducilo… (clítico pegado o suelto), "hace que sea…", "pone esto en…" (no youtube/spotify).
_RE_EDICION = re.compile(
    r"^(?:"
    r"hace(?:lo|la|los|las|me|le)\b|"
    r"hace\s+(?:lo|la|los|las|me|le|este|esto|esta)\b|"
    r"hace\s+que\s+sea\b|"
    r"cambia(?:lo|la|los|las)\b|"
    r"cambia\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"pasa(?:lo|la|los|las)\b|"
    r"pasa\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"pone(?:lo|la|los|las)\b|"
    r"pone\s+(?:lo|la|los|las)\b|"
    r"pone\s+esto\s+en\b|"
    r"traduci(?:lo|la|los|las)\b|"
    r"traduci\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"resumi(?:lo|la|los|las)\b|"
    r"resumi\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"corregi(?:lo|la|los|las)\b|"
    r"corregi\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"mejora(?:lo|la|los|las)\b|"
    r"mejora\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"reescribi(?:lo|la|los|las)\b|"
    r"reescribi\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"acorta(?:lo|la|los|las)\b|"
    r"acorta\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"alarga(?:lo|la|los|las)\b|"
    r"alarga\s+(?:lo|la|los|las|este|esto|esta)\b"
    r")"
)
_RE_EDICION_NO = re.compile(
    r"\b(?:clic|click|boton)\b|\b(?:silencio|mute)\b|"
    r"\b(?:youtube|spotify|github|twitter|netflix|terminal)\b|"
    r"\b(?:calendario|calendar|agenda|evento|cita|reunion)\b"
)
_RE_FORMATO = re.compile(
    r"\b(?:"
    r"color(?:es)?|rojo|roja|azul|verde|amarillo|negro|blanco|naranja|violeta|rosa|gris|marron|"
    r"negrita|bold|cursiva|italica|italic|subrayad\w*|underline|"
    r"tamano|fuente|font|tipografia|"
    r"letra\s+(?:mas\s+)?(?:grande|chica|pequena)|"
    r"resaltar|resaltad\w*|highlight|marcador|"
    r"alinear|alinead\w*|centrar|centrad\w*|justificar|"
    r"titulo|heading"
    r")\b"
)
_CMD_PRIORIDAD_EDICION = (
    "voz-media ", "voz-ojos ", "voz-youtube ", "voz-spotify ", "voz-leer ",
    "voz-agenda ", "voz-flow ",
    "setsid -f voz-youtube ", "setsid -f voz-spotify ", "setsid -f voz-ojos ",
)


def es_pedido_edicion(texto):
    """True si la frase (ya limpia, sin Lexa) pide transformar el texto seleccionado."""
    if not texto or _RE_EDICION_NO.search(texto):
        return False
    return bool(_RE_EDICION.match(texto))


def es_formato_visual(texto):
    """True si pide formato visual (color, negrita, cursiva…): voz-comando solo pega texto plano."""
    return bool(texto and _RE_FORMATO.search(texto))


def comando_editar(texto):
    return f'voz-editar "{quote_plus(texto)}"'


def _comando_prioriza_sobre_edicion(resueltos):
    if not resueltos:
        return False
    c = resueltos[0][1]
    return c.startswith(_CMD_PRIORIDAD_EDICION)


# Freno local: lo que no matchea solo puede terminar en búsqueda (voz-buscar) si tiene 5 palabras o más
# o es claramente una pregunta. Así una frase corta mal escuchada no gasta una búsqueda ni se lee en voz alta.
MIN_PALABRAS_BUSQUEDA = 5
_RE_PREGUNTA_RAW = re.compile(
    r"[¿?]|^\W*(?:\w*lex\w*\W+)?(?:qué|cuál(?:es)?|cómo|cuándo|dónde|quién(?:es)?|cuánt[oa]s?|por\s+qué)\b", re.I)
_RE_PREGUNTA_LIMPIA = re.compile(r"^(?:cual(?:es)?|como|cuando|donde|quien(?:es)?|cuant[oa]s?|por que)\b")


def puede_buscar(texto_raw, texto):
    """True si la frase (texto = ya limpia, sin Lexa ni muletillas) puede ir a búsqueda sin haberla pedido con "buscame"."""
    if es_pedido_edicion(texto):
        return False
    return (len(texto.split()) >= MIN_PALABRAS_BUSQUEDA or bool(_RE_PREGUNTA_RAW.search(texto_raw))
            or bool(_RE_PREGUNTA_LIMPIA.match(texto)))


def frenar_busquedas(resueltos, texto_raw, texto):
    if puede_buscar(texto_raw, texto):
        return resueltos
    return [(f, c) for f, c in resueltos if not c.startswith("voz-buscar ")]


# Órdenes de una sola palabra que se disparan fácil por error: solas valen únicamente con la palabra clave
# ("Play, Lexa"). La forma larga ("dale play", "poné silencio") vale siempre.
SOLO_CON_LEXA = {"play", "silencio", "mute"}


# Orden corta: con hasta 7 palabras que ya son un comando de medios completo (voz-media: pausa, play, siguiente,
# anterior, adelantar, retroceder, volumen (también "volumen cincuenta"), silencio), voz corta la grabación con un silencio breve y ejecuta directo.
# Cualquier otra orden ("abrir youtube") espera el silencio normal, para poder seguir con "y buscá...".
MAX_PALABRAS_CORTA = 7
# Desde estas palabras la frase va directo a la IA (con la lista de comandos): las órdenes largas y encadenadas
# las entiende mejor que el match local, que puede agarrar un pedazo. Si la IA falla, queda el match local.
MIN_PALABRAS_IA = 8
MAX_PALABRAS_VOLUMEN = 10  # "poné el volumen al setenta y cinco por ciento" = 9
COMANDOS_CORTOS = ("voz-media ",)


def orden_corta_comando(texto_raw, comandos_path, correcciones_path):
    """(frase, comando) si la frase (sin Lexa ni muletillas) tiene hasta 7 palabras y el match local, sin IA, la
    resuelve entera a un solo comando de medios (COMANDOS_CORTOS); si no, None."""
    _, _, status, resueltos, texto = procesar(texto_raw, comandos_path, correcciones_path, usar_ia=False)
    if (status == "MATCH" and len(resueltos) == 1 and resueltos[0][1].startswith(COMANDOS_CORTOS)
            and 1 <= len(texto.split()) <= MAX_PALABRAS_CORTA and cobertura(texto, resueltos) > 0.5):
        return resueltos[0]
    return None


def orden_corta(texto_raw, comandos_path, correcciones_path):
    return orden_corta_comando(texto_raw, comandos_path, correcciones_path) is not None


def es_error_dictado(texto_raw):
    """El dictado devolvió un mensaje de error ("Error: The daemon is already processing audio"), no una frase."""
    return texto_raw.strip().lower().startswith("error:")


# Entrada al modo charla tolerante al dictado: "modo" (o "modos", "mudo") seguido de algo parecido a "charla"
# ("modo charlas", "mudo chala", "modo char la", "modo charla axa"). Siempre local, nunca la IA. "modo avión",
# "modo oscuro", "modo clase" o una "charla" suelta no entran. "modo Lexa" (con la palabra clave) también entra.
MODO_CHARLA = "modo charla"
_MODOS = {"modo", "modos", "mudo", "mudos"}
UMBRAL_CHARLA = 0.75
MAX_PALABRAS_MODO_CHARLA = 6


def es_modo_charla(texto):
    """True si la frase (normalizada, hasta 6 palabras) pide el modo charla."""
    palabras = texto.split()
    if len(palabras) > MAX_PALABRAS_MODO_CHARLA:
        return False
    for i, w in enumerate(palabras[:-1]):
        if w in _MODOS and any(difflib.SequenceMatcher(None, c, "charla").ratio() >= UMBRAL_CHARLA
                               for c in (palabras[i + 1], "".join(palabras[i + 1:i + 3]))):
            return True
    # Frase corta donde "modo" salió mal pero "charla" se entiende ("¿Qué es el chagla?", "mudo chala"): solo si el
    # resto son palabritas que Whisper pone en lugar de "modo".
    if 2 <= len(palabras) <= 4 and difflib.SequenceMatcher(None, palabras[-1], "charla").ratio() >= UMBRAL_CHARLA:
        if all(w in _MODOS or w in _EN_LUGAR_DE_MODO for w in palabras[:-1]):
            return True
    return False


_EN_LUGAR_DE_MODO = {"que", "es", "el", "la", "en", "a", "al", "como", "todo", "mudo", "moda", "modos", "un", "una"}

# --- Calendario por voz (voz-agenda / flow-lexa cal). Local, 0 tokens, nunca la IA. ---
# Se resuelve ANTES del match flojo y de la IA, y ANTES de "deshacer"/"cancelar"/"abrir calendario",
# para que "borrá la cita" no se confunda con borrar archivos ni con Escape.
_RE_ABRIR_CALENDARIO = re.compile(
    r"^(?:abri\w*|open)\s+(?:el\s+|google\s+|mi\s+)?(?:calendario|calendar)\b")
_RE_CTX_CAL = re.compile(
    r"\b(?:calendario|calendar|agenda|evento|eventos|reunion|reuniones|cita|citas)\b")
_RE_ARCHIVO = re.compile(
    r"\b(?:archivo|archivos|carpeta|carpetas|documento|documentos|pdf|foto|fotos)\b")
_RE_AGENDAR_FIN = re.compile(
    r"(?:\s+y)?\s+(?:agendalo|agendala|agendame|anotalo|anotala|agregalo|agregala)$")
_RE_AGENDAR_VERBO = re.compile(
    r"\b(?:agend\w+|anot\w+|agreg\w+)\b")
_RE_PONE_CAL = re.compile(
    r"\b(?:pone|pon|poner|poneme|ponme)\b.*\b(?:calendario|agenda)\b|"
    r"\b(?:calendario|agenda)\b.*\b(?:pone|pon|poner|poneme)\b")
_RE_HOY = re.compile(
    r"\b(?:que|cual(?:es)?)\s+(?:tengo|hay|tienes|tenes|viene)\b.*\bhoy\b|"
    r"\b(?:agenda|calendario)\s+de\s+hoy\b|"
    r"\bwhat do i have today\b|\bwhat have i got today\b")
_RE_MANANA = re.compile(
    r"\b(?:que|cual(?:es)?)\s+(?:tengo|hay|tienes|tenes|viene)\b.*\bmanana\b|"
    r"\b(?:agenda|calendario)\s+de\s+manana\b|"
    r"\bwhat do i have tomorrow\b")
_RE_SEMANA = re.compile(
    r"\b(?:que|cual(?:es)?)\s+(?:tengo|hay|tienes|tenes|viene)\b.*\b(?:esta|la)\s+semana\b|"
    r"\b(?:agenda|calendario)\s+de\s+(?:esta\s+|la\s+)?semana\b|"
    r"\bwhat do i have this week\b")
_RE_PROXIMO = re.compile(
    r"\bproximo\s+(?:evento|cita|reunion)\b|"
    r"\b(?:evento|cita|reunion)\s+proximo\b|"
    r"\bcual(?: es)?(?: mi)?(?: el)? proximo\b|"
    r"\bwhats? my next event\b|\bwhat is my next event\b")
_RE_CONSULTA = re.compile(
    r"\b(?:a que hora|que hora|que dia|cuando)\s+(?:tengo|me toca|voy(?:\s+a|\s+al)?)\s+"
    r"(?:(?:el|la|los|las|mi|mis|al|a la)\s+)?(.+)$")
_RE_CONSULTA_FIN = re.compile(r"\s+(?:a que hora|que hora|que dia|cuando)\b.*$")
# "lo agendaste" o "no quiero que agendes" hablan de agendar, no lo piden.
_RE_NO_AGENDAR = re.compile(
    r"\b(?:agendaste|anotaste|agregaste|agendes|anotes|agregues)\b|\bno\b.{0,25}\b(?:agend|anot|agreg)")
_RE_MOVER = re.compile(
    r"\b(?:move|mover|moveme|pasa|pasar|pasame)\b")
_RE_HORA_CAL = re.compile(
    r"\bcambia\w*\s+(?:la\s+)?hora\b")
_RE_BORRAR_CAL = re.compile(
    r"\b(?:borra|borrar|borrame|cancela|cancelar|cancelalo|cancelala)\b")
_RE_DESHACER_CAL = re.compile(
    r"\b(?:deshace|deshacer|deshacelo|undo)\b")
_RE_ORDENAR_CAL = re.compile(
    r"\b(?:ordena|ordenar|ordename)\b")
_RE_NO_BORRAR = re.compile(r"\b(?:eso|esto|esta|aquel|lo ultimo|la ultima)\b")
_SI_AGENDA = {"si", "yes", "ok", "dale", "confirmo"}
_NO_AGENDA = {"no", "nop", "nope"}
_RE_HORA_SUELTA = re.compile(
    r"^(?:a\s+las?|a\s+la)?\s*\d{1,2}(?:[:h]\d{2})?\s*(?:hs|horas?)?$|"
    r"^(?:una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|mediodia)$")
_RE_CUAL = re.compile(
    r"^(?:el\s+)?(?:primero|segundo|tercero|uno|dos|tres|\d+)$")


def comando_agenda(accion, q=""):
    if q:
        return f'voz-agenda {accion} "{quote_plus(q)}"'
    return f"voz-agenda {accion}"


def _pendiente_agenda_path():
    env = os.environ.get("VOZ_AGENDA_PENDIENTE")
    if env:
        return env
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(run, "voz", "agenda-pendiente.json")


def _pendiente_tarea_path():
    env = os.environ.get("VOZ_TAREA_PENDIENTE")
    if env:
        return env
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(run, "voz", "tarea-pendiente.json")


# --- App Flow Lexa por voz (voz-flow): grabación, panel, tareas, listas. Local, 0 tokens. ---
# Se resuelve ANTES del match flojo y de la IA. No pisa dictado, corte de texto ni el modo charla.
_RE_DICTADO_AUDIO = re.compile(
    r"\b(?:dictar|dictado|escribir|transcribi|start dictation|start writing)\b")
_RE_CTX_GRAB = re.compile(
    r"\b(?:llamada|llamadas|reunion|reuniones|call|meeting|grabacion|grabaciones|recording)\b")
_RE_INICIAR_GRAB = re.compile(
    r"\b(?:graba|grabar|grabame|grabemos|record)\b|"
    r"\b(?:empeza|empezar|start)\s+(?:a\s+)?(?:grabar|recording|la\s+grabacion)\b|"
    r"\bpone(?:te)?\s+a\s+grabar\b")
_RE_DETENER_GRAB = re.compile(
    r"^(?:para|parar|parame)\s+(?:la\s+|de\s+|el\s+)?(?:grabacion|grabar|recording)\b|"
    r"^(?:corta|cortar|cortame)\s+(?:la\s+|el\s+)?(?:grabacion|recording)\b|"
    r"^(?:termina|terminar)\s+(?:la\s+|esta\s+|el\s+)?(?:llamada|grabacion|reunion|call|recording|meeting)\b|"
    r"^(?:deja de grabar|stop recording|stop the (?:call|recording)|hang up)\b|"
    r"^(?:para de grabar)\b")
_RE_ABRIR_APP = re.compile(
    r"^(?:abri|abrir|abrime|open)\s+(?:(?:el|la|mi|the|a)\s+)?(?:lexa|panel|dashboard|app|aplicacion)(?:\s+de\s+lexa)?\b|"
    r"^(?:abri|abrir|abrime|open)\s+flow(?:\s+lexa)?\b|"
    r"^(?:mostra|mostrame|muestrame|show(?:\s+me)?)\s+(?:el\s+|la\s+|mi\s+|the\s+)?(?:dashboard|panel|lexa|app)(?:\s+de\s+lexa)?\b")
_RE_LISTAR_TAREAS = re.compile(
    r"^(?:(?:mis|las)\s+)?tareas(?:\s+(?:de\s+)?(?P<c1>hoy|manana|proximas?))?$|"
    r"^(?:que|cuales)\s+tareas\s+(?:tengo|hay|tenes)(?:\s+(?:para\s+|de\s+)?(?P<c2>hoy|manana|proximas?))?$|"
    r"^(?:mostra|mostrame|muestrame|lista|listame|decime|lee|leeme|leer)\s+"
    r"(?:las\s+|mis\s+|de\s+)?tareas(?:\s+(?:de\s+|para\s+)?(?P<c3>hoy|manana|proximas?))?$|"
    r"^lista de tareas$|"
    r"^(?:que|cuales)\s+(?:tengo|hay)\s+para\s+(?P<c4>hoy|manana)$|"
    r"^(?:what(?:s| is| are)?(?: my)? tasks|my tasks|show(?: me)? my tasks)$")
_RE_VERBO_ALTA = (
    r"(?:agrega\w*|anota\w*|suma\w*|pone\w*|ponme|pon|crea\w*|apunta\w*|arma\w*|hace\w*)")
_RE_TAREA_VARIAS = re.compile(
    r"^(?:" + _RE_VERBO_ALTA + r")\s+(?:(?:me|le)\s+)?"
    r"(?P<n>\d+|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\s+"
    r"tareas\b[\s:,]*(?P<resto>.+)$")
_RE_TAREA = re.compile(
    r"^(?:" + _RE_VERBO_ALTA + r")\s+(?:(?:me|le)\s+)?"
    r"(?:una\s+|la\s+|nueva\s+)*tarea\b[\s:,]*(?:(?:de|para|que)\s+)?(.*)$|"
    r"^nueva\s+tarea\b[\s:,]*(.*)$|"
    r"^(?:(?:hare|hago|voy a(?:cer)?|quiero)\s+)?(?:una\s+|la\s+|nueva\s+)?tarea\s+"
    r"(?:de\s+|para\s+|que\s+)(?P<de>.+)$")
_RE_RECORDAME = re.compile(
    r"^(?:recordame|recuerdame|acordame|remind me)\s+(.+)$|"
    r"^(?:anota|anotame|agrega|crea|pone)\s+(?:un\s+|una\s+)?recordatorio\s+(?:de\s+|para\s+)?(.+)$")
_RE_TAREA_A_CAL = re.compile(
    r"\b(?:al|en el|en la|en mi)\s+(?:calendario|agenda|calendar)\b")
_RE_CTX_CAL_TAREA = re.compile(
    r"\b(?:calendario|calendar|agenda|evento|eventos|cita|citas|reunion|reuniones)\b")
_RE_CREAR_LISTA = re.compile(
    r"^(?:" + _RE_VERBO_ALTA + r"|nueva)\s+"
    r"(?:me\s+)?(?:una\s+|la\s+|nueva\s+)?lista\s+(?:de\s+)?(?P<q>.+)$|"
    r"^lista\s+(?:de\s+)?(?P<q2>\S+[,:]\s*.+)$")
_RE_AGREGAR_LISTA = re.compile(
    r"^(?:" + _RE_VERBO_ALTA + r")\s+"
    r"(?P<item>.+?)\s+(?:a|en)\s+(?:la\s+)?lista\s+(?:de\s+)?(?P<nombre>.+)$")
_RE_EN_TAREAS = re.compile(
    r"\b(?:en|a)\s+(?:las\s+|mis\s+|la\s+)?tareas\b")
_RE_TENGO_QUE = re.compile(
    r"(?:que\s+)?tengo que\s+(?P<q>.+)$")
_RE_HARE_TAREA = re.compile(
    r"^(?:hare|hago|voy a(?:cer)?|quiero)\s+")
_RE_PARTIR_FLOW = re.compile(
    r"\s+(?:y\s+)?(?:despues|luego)(?!\s+de\b)\s+")
_RE_RELLENO_FLOW = re.compile(
    r"^(?:eh+|eu+|euh+|este|bueno|dale|che|mmm+|hmm+|mm+|a ver|ahora|"
    r"ok|okay|mira|pues|entonces|bien|y bueno|"
    r"(?:y\s+)?(?:despues|luego)(?!\s+de\b))(?:\s*,)?\s+")
# Verbos de alta (tarea/lista) y errores típicos del dictado. No incluye agendar/posponer/grabar.
_VERBOS_ALTA = (
    "agrega", "agregame", "agregar", "agrego",
    "anota", "anotame", "anotar",
    "apunta", "apuntame", "apuntar",
    "pone", "poneme", "ponme", "pon", "poner",
    "arma", "armame", "armar",
    "crea", "creame", "crear",
    "suma", "sumame", "sumar",
    "hace", "haceme", "hacer",
)
_VERBOS_ALTA_ERR = {
    "aguame", "agredame", "agreame", "agreme", "agueame", "agregame",
    "agueme", "agrege", "agregue", "agremeh",
}
_NO_VERBO_ALTA = (
    "agend", "pospon", "record", "recuerd", "grab", "marc", "tach", "borr",
    "mostr", "lee", "busc", "abr", "paus", "cancel", "orden", "deshac",
    "complet", "pasa", "muev", "mov",
)
_RE_LEER_LISTA = re.compile(
    r"^(?:lee|leeme|leer|mostra|mostrame|decime)\s+(?:la\s+)?lista\s+(?:de\s+)?(?P<nom>.+)$|"
    r"^(?:la\s+)?lista\s+(?:de\s+)?(?P<nom2>(?!tareas\b)[^:]+)$")
_RE_HECHA = re.compile(
    r"^(?:marca\w*|tacha\w*|completa\w*)\s+(?:como\s+)?(?:hecha|hecho|listo)\s+(?P<q>.+)$|"
    r"^(?:marca\w*|tacha\w*)\s+(?:la\s+)?(?:tarea\s+)?(?P<q2>.+?)\s+(?:como\s+)?(?:hecha|hecho|listo)$|"
    r"^(?:ya\s+(?:hice|termine|esta)\s+)(?:la\s+)?(?:tarea\s+)?(?:de\s+|del\s+)?(?P<q3>.+)$|"
    r"^(?:tacha\w*)\s+(?P<q4>.+)$")
_RE_BORRAR_TAREA = re.compile(
    r"^(?:borra\w*|elimina\w*|saca\w*)\s+(?:la\s+)?tarea\s+(?P<q>.+)$")
_RE_POSPONER = re.compile(
    r"^(?:pospone\w*)\s+(?P<q>.+)$|"
    r"^(?:pasa\w*|pasame)\s+(?:la\s+)?tarea\s+(?P<q2>.+)$|"
    r"^(?:pasa\w*|pasame)\s+(?P<q3>.+?)\s+para\s+(?P<cuando>.+)$")
_RE_POSPONER_NO = re.compile(
    r"\b(?:terminal|siguiente|video|cancion|tema|pantalla)\b")
_RE_HORA_POSP = re.compile(r"^(?:las?\s+)?\d{1,2}(?:[:h]\d{2})?\s*(?:hs|horas?)?$")
_RE_PANTALLA = re.compile(r"\b(?:pantalla|screen|esto|eso|aca|aqui|selected|seleccion)\b")


def comando_flow(accion, q="", extra=""):
    bits = [f"voz-flow {accion}"]
    if q:
        bits.append(f'"{quote_plus(q)}"')
    if extra:
        bits.append(f'"{quote_plus(extra)}"')
    return " ".join(bits)


def frase_para_flow(texto_raw):
    """Match de tareas/listas: sin tildes, con coma y dos puntos (el parser de flow-lexa los usa)."""
    s = unicodedata.normalize("NFKD", texto_raw or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^\w\s:,]", " ", s)
    s = re.sub(r"\s*:\s*", ": ", s)
    s = re.sub(r"\s*,\s*", ", ", s)
    s = " ".join(s.split())
    s = re.sub(r"([:,])", r" \1 ", s)
    s = " ".join(s.split())
    s = quitar_palabra_clave_todas(s)[0]
    s = re.sub(r"\s*,\s*", ", ", s)
    s = re.sub(r"\s*:\s*", ": ", s)
    s = _RE_Y_BORDE.sub("", s).strip()
    return " ".join(s.split())


def _strip_relleno_flow(texto):
    """Saca muletillas al principio de una orden (eh, euu, este, bueno, a ver…)."""
    t = (texto or "").strip()
    t = t.lstrip(", ").strip()
    anterior = None
    while t and t != anterior:
        anterior = t
        t = _RE_RELLENO_FLOW.sub("", t).strip()
        t = t.lstrip(", ").strip()
    return t


def _es_verbo_alta(palabra):
    w = (palabra or "").lower().rstrip(",")
    if not w or any(w.startswith(p) for p in _NO_VERBO_ALTA):
        return False
    if w in _VERBOS_ALTA or w in _VERBOS_ALTA_ERR:
        return True
    if len(w) < 5:
        return False
    mejor, ratio = "", 0.0
    for v in _VERBOS_ALTA:
        r = difflib.SequenceMatcher(None, w, v).ratio()
        if r > ratio:
            mejor, ratio = v, r
    return ratio >= 0.70 and abs(len(w) - len(mejor)) <= 3


def _canon_verbo_alta(texto):
    """Si el primer verbo suena a agregame/anotá/poneme (con error de dictado), lo deja canónico."""
    pal = (texto or "").split()
    if not pal:
        return texto
    w = pal[0].rstrip(",")
    if not _es_verbo_alta(w):
        return texto
    if w in _VERBOS_ALTA_ERR or w not in _VERBOS_ALTA:
        pal[0] = "agregame"
    return " ".join(pal)


def _normalizar_q_lista(q):
    """'compras, leche, pan y huevos' (sin dos puntos: así sale del dictado) → 'compras: leche…'."""
    q = (q or "").strip().strip(",").strip()
    if not q or ":" in q:
        return q
    m = re.match(r"^(\S+?),?\s+(.+)$", q)
    if m and re.search(r",|\sy\s", m.group(2)):
        return f"{m.group(1).rstrip(',')}: {m.group(2).strip()}"
    return q


def _extraer_tengo_que(texto):
    m = _RE_TENGO_QUE.search(texto or "")
    if not m:
        return ""
    q = (m.group("q") or "").strip()
    q = re.sub(r"^(?:que\s+)+", "", q).strip()
    return q


def _parece_tarea_lista(texto):
    """True si suena a alta de tarea/lista (para preguntar en vez de mandar a la IA)."""
    t = (texto or "").strip()
    if not t or _RE_ARCHIVO.search(t) or _RE_DICTADO_AUDIO.search(t) or _RE_TAREA_A_CAL.search(t):
        return False
    if _RE_CTX_CAL_TAREA.search(t) and not re.search(r"\btareas?\b", t):
        return False
    pal = t.split()
    verbo = bool(pal) and _es_verbo_alta(pal[0].rstrip(","))
    hay_tarea = bool(re.search(r"\btareas?\b", t))
    hay_lista = bool(re.search(r"\blista\b", t))
    hay_tengo = bool(_RE_TENGO_QUE.search(t))
    hay_en = bool(_RE_EN_TAREAS.search(t))
    if hay_lista and "reproduccion" not in t:
        return True
    if hay_en or (verbo and (hay_tarea or hay_tengo)):
        return True
    if hay_tarea and (verbo or hay_tengo or _RE_HARE_TAREA.match(t)):
        return True
    return False


def _inicio_orden_flow(texto):
    t = (texto or "").strip()
    if not t:
        return False
    pal = t.split()
    if _es_verbo_alta(pal[0].rstrip(",")):
        return True
    if re.match(r"^(?:(?:hare|hago|voy a(?:cer)?|quiero)\s+)?(?:una\s+|la\s+|nueva\s+)?(?:tarea|lista)\b", t):
        return True
    if _RE_EN_TAREAS.search(t) or _RE_TENGO_QUE.search(t):
        return True
    return False


def _filtro_tareas_voz(m):
    gd = m.groupdict() if m else {}
    for k in ("c1", "c2", "c3", "c4"):
        v = (gd.get(k) or "").strip()
        if v:
            if v.startswith("prox") or v == "manana":
                return "proximas"
            return ""
    return ""


def _g(m, *nombres):
    gd = m.groupdict()
    for n in nombres:
        v = (gd.get(n) or "").strip()
        if v:
            return v
    for v in m.groups():
        if v:
            return str(v).strip()
    return ""


def _clasificar_flow_uno(t):
    """Un intento sobre texto ya limpio (sin muletillas, verbo canónico o original)."""
    if not t or _RE_ARCHIVO.search(t) or _RE_DICTADO_AUDIO.search(t):
        return None
    if _RE_INICIAR_GRAB.search(t) and _RE_CTX_GRAB.search(t):
        return "grabacion", "", ""
    if _RE_DETENER_GRAB.match(t):
        return "detener", "", ""
    if _RE_ABRIR_APP.match(t):
        return "abrir", "", ""
    m = _RE_CREAR_LISTA.match(t)
    if m:
        q = _normalizar_q_lista(_g(m, "q", "q2"))
        if q and not re.match(r"tareas?\b", q):
            return "lista", q, ""
        if re.search(r"\blista\b", t) and not re.search(r"\btareas?\b", t):
            return "lista", "", ""
    m = _RE_AGREGAR_LISTA.match(t)
    if m and "tarea" not in t.split("lista")[0]:
        item = (m.group("item") or "").strip()
        nombre = (m.group("nombre") or "").strip()
        nombre = re.sub(r"^(la\s+)?lista\s+(de\s+)?", "", nombre).strip()
        if item and nombre and "tarea" not in item.split():
            return "agregar-lista", item, nombre
    m = _RE_LEER_LISTA.match(t)
    if m:
        nom = _g(m, "nom", "nom2")
        nom = re.sub(r"^(la\s+)?lista\s+(de\s+)?", "", nom).strip()
        if nom and nom not in ("tareas", "tarea") and not _RE_PANTALLA.search(nom):
            return "leer-lista", nom, ""
    m = _RE_HECHA.match(t)
    if m:
        q = _g(m, "q", "q2", "q3", "q4")
        if q:
            return "hecha", q, ""
    m = _RE_BORRAR_TAREA.match(t)
    if m and not _RE_CTX_CAL_TAREA.search(t):
        q = (m.group("q") or "").strip()
        if q:
            return "borrar", q, ""
    m = _RE_POSPONER.match(t)
    if m and not _RE_CTX_CAL_TAREA.search(t) and not _RE_POSPONER_NO.search(t):
        cuando = (m.groupdict().get("cuando") or "").strip()
        if cuando and _RE_HORA_POSP.match(cuando):
            pass
        else:
            q = _g(m, "q", "q2")
            q3 = (m.groupdict().get("q3") or "").strip()
            if q3 and cuando:
                q = f"{q3} para {cuando}"
            if q:
                return "posponer", q, ""
    m = _RE_LISTAR_TAREAS.match(t)
    if m:
        filtro = _filtro_tareas_voz(m)
        return "tareas", filtro, ""
    if not _RE_TAREA_A_CAL.search(t) and "lista" not in t.split():
        m = _RE_TAREA_VARIAS.match(t)
        if m:
            n = (m.group("n") or "").strip()
            resto = (m.group("resto") or "").strip()
            if resto:
                return "tarea", f"{n} tareas: {resto}", ""
        m = _RE_TAREA.match(t)
        if m:
            q = _g(m, "de") or (m.group(1) or m.group(2) or "").strip()
            return "tarea", q, ""
        ctx_tareas = bool(_RE_EN_TAREAS.search(t) or re.search(r"\btareas?\b", t))
        pal0 = t.split()[0].rstrip(",") if t.split() else ""
        if ctx_tareas or _es_verbo_alta(pal0):
            q = _extraer_tengo_que(t)
            if q:
                return "tarea", q, ""
        t2 = _RE_HARE_TAREA.sub("", t).strip()
        if t2 != t:
            m = _RE_TAREA.match(t2) or _RE_TAREA.match("agregame " + t2)
            if m:
                q = _g(m, "de") or (m.group(1) or m.group(2) or "").strip()
                if q:
                    return "tarea", q, ""
    m = _RE_RECORDAME.match(t)
    if m:
        q = (m.group(1) or m.group(2) or "").strip()
        if q:
            return "recordar", q, ""
    return None


def _clasificar_flow(texto):
    """(accion, q, extra) o None. texto puede traer comas/dos puntos (frase_para_flow)."""
    t = _strip_relleno_flow(texto)
    if not t:
        return None
    for cand in (t, _canon_verbo_alta(t)):
        acc = _clasificar_flow_uno(cand)
        if acc:
            return acc
    return None


def _partir_flow(texto):
    """Corta 'después/luego haré una tarea de X' en órdenes; no corta 'después de las 10'."""
    t = _strip_relleno_flow(texto)
    if not t:
        return []
    bits = _RE_PARTIR_FLOW.split(t)
    if len(bits) == 1:
        return [t]
    partes, acc = [], bits[0]
    for b in bits[1:]:
        b = _strip_relleno_flow(b)
        b = _RE_HARE_TAREA.sub("", b).strip()
        b = _strip_relleno_flow(b)
        if acc.strip() and (_inicio_orden_flow(b) or _clasificar_flow(b) or _parece_tarea_lista(b)):
            partes.append(_strip_relleno_flow(acc))
            acc = b
        else:
            acc = (acc + " despues " + b).strip()
    if acc.strip():
        partes.append(_strip_relleno_flow(acc))
    return [p for p in partes if p]


def _preguntar_flow(texto):
    """Si suena a tarea/lista pero no se entiende el contenido: preguntar, no la IA."""
    t = _strip_relleno_flow(texto)
    if not _parece_tarea_lista(t):
        return None
    if re.search(r"\blista\b", t) and not re.search(r"\btareas?\b", t):
        return "lista", "", ""
    return "tarea", "", ""


def pedidos_flow(texto):
    """[(frase, comando voz-flow), ...] si hay una o más órdenes de la app; si no, None."""
    t = _strip_relleno_flow(texto)
    if not t:
        return None
    partes = _partir_flow(t)
    if not partes:
        return None
    out = []
    for p in partes:
        acc = _clasificar_flow(p)
        if acc is None:
            acc = _preguntar_flow(p)
        if acc is None:
            if out:
                return None
            return None
        out.append((p, comando_flow(acc[0], acc[1], acc[2])))
    if not out:
        acc = _preguntar_flow(t)
        if not acc:
            return None
        out = [(t, comando_flow(acc[0], acc[1], acc[2]))]
    if len(out) >= 2:
        n = len(out)
        out = [(f, f"VOZ_FLOW_CADENA={n} {c}") for f, c in out]
    return out


def es_pedido_flow(texto):
    return pedidos_flow(texto) is not None


def hay_pendiente_agenda():
    """True si hay un Sí/No, hora o 'cuál' de calendario pendiente (menos de 2 min)."""
    try:
        with open(_pendiente_agenda_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(d, dict) or not d.get("tipo"):
        return False
    try:
        return time.time() - float(d.get("t") or 0) <= 120
    except (TypeError, ValueError):
        return False


def hay_pendiente_tarea():
    """True si Lexa está esperando día/hora de una tarea (menos de 2 min)."""
    try:
        with open(_pendiente_tarea_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(d, dict) or not d.get("tipo"):
        return False
    try:
        return time.time() - float(d.get("t") or 0) <= 120
    except (TypeError, ValueError):
        return False


_RE_DIA_TAREA = re.compile(
    r"\b(?:pasado\s+manana|(?:el\s+)?(?:lunes|martes|miercoles|jueves|"
    r"viernes|sabado|domingo)|hoy|manana)\b")
_RE_HORA_TAREA = re.compile(
    r"\b(?:a\s+las?\s+(?:\d{1,2}(?::\d{2})?|una|dos|tres|cuatro|cinco|seis|"
    r"siete|ocho|nueve|diez|once|doce)(?:\s+de\s+la\s+(?:manana|tarde|noche))?|"
    r"a\s+la\s+(?:manana|tarde|noche)|"
    r"\d{1,2}(?::\d{2})?\s*(?:hs|horas?|am|pm)\b|"
    r"al\s+mediodia|mediodia|esta\s+(?:manana|tarde|noche))\b")
_RE_CANCEL_TAREA = re.compile(
    r"^(?:deja(?:lo|me|melo)?|cancel[ae]\w*|olvidalo|olvidate|olvid[ae]|basta)$")
_RE_SKIP_TAREA = re.compile(
    r"^(?:sin\s+fecha|sin\s+hora|no\s+hace\s+falta|cualquier\s+dia|"
    r"da\s+igual|cuando\s+pueda|algun\s+dia)$")
# Relleno típico al contestar "¿Para qué día?": "para mañana", "para a las 11".
_RE_RESTO_CUANDO = re.compile(
    r"\b(?:para|que|dia|hora|el|la|los|las|a|al|de|del|en|y|un|una|"
    r"cuando|por|con|me|te|lo|se|le|mi|tu|su|este|esta|eso|asi|"
    r"entonces|bueno|che|eh|pues|nomas|dale|ahi|aca|aqui)\b")


def es_respuesta_cuando(texto):
    """True si la frase entera es día, hora, saltear o cancelar (no un sí/no ni una orden nueva)."""
    t = (texto or "").strip()
    if not t or t in _SI_AGENDA or t in _NO_AGENDA:
        return False
    if _RE_CANCEL_TAREA.match(t) or _RE_SKIP_TAREA.match(t):
        return True
    resto = _RE_DIA_TAREA.sub(" ", t)
    resto = _RE_HORA_TAREA.sub(" ", resto)
    resto = _RE_RESTO_CUANDO.sub(" ", resto)
    resto = " ".join(resto.split())
    return resto == "" and bool(_RE_DIA_TAREA.search(t) or _RE_HORA_TAREA.search(t))


def resolver_pendiente_tarea(texto):
    """Día/hora/saltear/cancelar si hay una tarea a medias. Nunca consume sí/no.
    Se resuelve ANTES del pendiente de agenda, del match de agenda y de la IA."""
    if not hay_pendiente_tarea():
        return None
    t = (texto or "").strip()
    if not t or t in _SI_AGENDA or t in _NO_AGENDA:
        return None
    if es_respuesta_cuando(t):
        return t, comando_flow("responder", t)
    # Frase corta con día/hora y sin orden nueva: es la respuesta a ¿para qué día?
    if (len(t.split()) <= 8
            and (_RE_DIA_TAREA.search(t) or _RE_HORA_TAREA.search(t))
            and not es_pedido_flow(t)
            and _clasificar_agenda(t) is None):
        return t, comando_flow("responder", t)
    return None


def _texto_agenda(texto):
    """Saca relleno típico del dictado ('mira', 'agendalo' al final, 'y' de las comas)."""
    t = texto.strip()
    t = re.sub(r"^(?:(?:mira|bueno|ok|okay|este|entonces|a ver)(?:\s+y)?\s+)+", "", t)
    t = _RE_AGENDAR_FIN.sub("", t)
    t = re.sub(r"^(?:y\s+)+|(?:\s+y)+$", "", t)
    return t.strip()


def _clasificar_agenda(texto):
    """(accion, q) o None. texto ya normalizado, sin Lexa."""
    t = (texto or "").strip()
    if not t or _RE_ABRIR_CALENDARIO.match(t) or _RE_ARCHIVO.search(t):
        return None
    ctx = bool(_RE_CTX_CAL.search(t))
    # Preguntas de lectura primero (patrones estrictos). "mañana tengo X, agendalo" no entra acá.
    if _RE_PROXIMO.search(t):
        return "proximo", ""
    if _RE_HOY.search(t) and not _RE_MANANA.search(t) and not _RE_SEMANA.search(t):
        return "hoy", ""
    if _RE_MANANA.search(t) and "semana" not in t:
        return "manana", ""
    if _RE_SEMANA.search(t):
        return "semana", ""
    if _RE_ORDENAR_CAL.search(t) and ctx:
        return "ordenar", ""
    if _RE_DESHACER_CAL.search(t) and ctx:
        return "deshacer", ""
    m = _RE_CONSULTA.search(t)
    if m:
        q = _RE_CONSULTA_FIN.sub("", m.group(1)).strip()
        if q and q not in ("hoy", "manana", "ahora"):
            return "buscar", q
    if _RE_NO_AGENDAR.search(t):
        return None
    cuerpo = _texto_agenda(t)
    if (_RE_AGENDAR_VERBO.search(t) or _RE_PONE_CAL.search(t) or _RE_AGENDAR_FIN.search(t)):
        q = re.sub(
            r"^(?:agend\w+|anot\w+|agreg\w+|pone(?:me|le)?|pon)\s+",
            "", cuerpo)
        q = re.sub(
            r"^(?:(?:en|al|a)\s+(?:(?:el|mi|la)\s+)?)?(?:calendario|agenda)\s+",
            "", q)
        q = _texto_agenda(q).strip() or cuerpo or t
        return "agregar", q
    if _RE_HORA_CAL.search(t) and (ctx or "hora" in t):
        q = re.sub(r"^cambia\w*\s+(?:la\s+)?hora\s+(?:de\s+)?", "", t).strip() or t
        return "hora", q
    if _RE_MOVER.search(t) and (ctx or re.search(r"\bpara\b|\ba las\b", t)):
        q = re.sub(r"^(?:move|mover|moveme|pasa|pasar|pasame)\s+", "", t).strip() or t
        return "mover", q
    if _RE_BORRAR_CAL.search(t) and (ctx or (not _RE_NO_BORRAR.search(t) and len(t.split()) >= 3)):
        q = re.sub(r"^(?:borra|borrar|borrame|cancela|cancelar|cancelalo|cancelala)\s+", "", t)
        q = re.sub(r"\s+(?:del|de el|en el)\s+(?:calendario|agenda)$", "", q).strip() or t
        return "borrar", q
    return None


def pedido_agenda(texto):
    """(frase, comando voz-agenda) si la frase pide el calendario; si no, None."""
    acc = _clasificar_agenda(texto)
    if not acc:
        return None
    return texto, comando_agenda(acc[0], acc[1])


def es_pedido_agenda(texto):
    return _clasificar_agenda(texto) is not None


def resolver_pendiente_agenda(texto):
    """Sí/No, hora o 'cuál' si hay un pedido de calendario a medias."""
    if not hay_pendiente_agenda():
        return None
    t = (texto or "").strip()
    if t in _SI_AGENDA:
        return t, comando_agenda("confirmar", "si")
    if t in _NO_AGENDA:
        return t, comando_agenda("confirmar", "no")
    if _RE_HORA_SUELTA.match(t) or _RE_CUAL.match(t):
        return t, comando_agenda("responder", t)
    try:
        with open(_pendiente_agenda_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if (d.get("tipo") == "hora" and len(t.split()) <= 6) or d.get("tipo") == "ambiguo":
        return t, comando_agenda("responder", t)
    return None


_RE_CONTESTAR = re.compile(
    r"\b(?:(?:contest|respond|respont)(?:a|e|ar|er|as|es)(?:\s+a)?\s+(?:esto|eso|(?:este|ese|el|al)\s+(?:mail|email|gmail|correo|mensaje|chat|comentario))"
    r"|(?P<le>contestale|respondele)|reply to this)\b")
_RE_EXPLICAR = re.compile(r"\b(?:que es (?:esto|eso|lo que)|explic\w*|de que (?:se )?trata|que dice|que significa|que me llego|what is this|explain)\b")
_RE_NO_CONTESTAR = re.compile(r"\b(?:busc\w*|como|record\w*|acorda\w*|anota\w*|agenda\w*|tengo que|no)\b.*\b(?:contest|respond)")


def pedido_contestar(texto):
    """(frase, comando) si pide contestar lo que tiene en pantalla, dicho como sea; si además pide que le expliquen, --explicar."""
    m = _RE_CONTESTAR.search(texto or "")
    if not m or _RE_NO_CONTESTAR.search(texto):
        return None
    cola = re.sub(r"^(?:por mi|por favor)\b", "", texto[m.end():].strip()).strip()
    if cola.startswith("y ") or _RE_EXPLICAR.search(cola):
        cola = ""
    if cola and m.group("le") and cola.startswith("que "):
        cola = "Decile " + cola
    comando = "setsid -f voz-ojos contestar" + (" --explicar" if _RE_EXPLICAR.search(texto) else "")
    return texto, comando + (f' "{quote_plus(cola)}"' if cola else "")


_RE_RESALTADO = re.compile(r"\b(?:resaltad[oa]|resaltando|subrayad[oa]|subrayando|highlight(?:ed|ing))\b")
_RE_RESALTADO_VER = re.compile(r"\b(?:pantalla|screen|mouse|raton|estoy|esto|i am|im)\b")   # "esto": correcciones.txt cambia "estoy"
_RE_RESALTADO_PREGUNTA = re.compile(r"\b(?:que|cual|cuanto|mira\w*|resultado|what|look)\b")
_RE_RESALTADO_NO = re.compile(r"\b(?:borr\w*|copi\w*|pega\w*|traduc\w*|cambi\w*|hace\w*|pone\w*|escrib\w*|negrita|lee\w*|read)\b")


def pedido_resaltado(texto):
    """(frase, comando) si pregunta por lo que tiene resaltado: la frase ENTERA va a voz-ojos mirar (partida en
    ordenes, "y decime el resultado de esa suma" terminaba en una busqueda web)."""
    t = texto or ""
    plano = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))
    if not (_RE_RESALTADO.search(plano) and _RE_RESALTADO_VER.search(plano) and _RE_RESALTADO_PREGUNTA.search(plano)):
        return None
    if _RE_RESALTADO_NO.search(plano):
        return None
    return t, f'setsid -f voz-ojos mirar "{quote_plus(t)}"'


def _procesar(texto_raw, comandos_path, correcciones_path, usar_ia=None):
    """Devuelve (antes, despues, status, [(frase, comando), ...], texto_limpio).
    status: MATCH o NOMATCH; ultima_fuente dice si eligió el match local, una frase aprendida o la IA.
    Aprendidas y la IA solo con usar_ia o VOZ_IA=1, cuando el match local falla o cubre la mitad o menos de la frase.
    Pedidos de mail o documento van siempre a la IA (arma destinatario, asunto y texto)."""
    global ultima_fuente, ultimo_ia
    ultima_fuente, ultimo_ia = "local", "-"
    if usar_ia is None:
        usar_ia = os.environ.get("VOZ_IA") == "1"
    antes = normalizar(puntuacion_a_conector(texto_raw))
    despues = corregir(antes, correcciones_path)
    if es_error_dictado(texto_raw):
        # Un error del dictado nunca se interpreta ni va a la IA: voz reintenta con Whisper.
        return antes, despues, "NOMATCH", [], ""
    sin_clave, clave = quitar_palabra_clave_todas(despues)
    sin_clave = _RE_Y_BORDE.sub("", sin_clave).strip()
    enseniada = frases_enseniadas(texto_raw, sin_clave, comandos_path, correcciones_path)
    if enseniada:
        ultima_fuente = "local"
        return antes, despues, enseniada[0], enseniada[1], enseniada[2]
    if es_modo_charla(sin_clave) or (clave and sin_clave in _MODOS):  # "modo Lexa" también entra
        comando = cargar_comandos(comandos_path)[0].get(MODO_CHARLA)
        if comando:
            return antes, despues, "MATCH", [(MODO_CHARLA, comando)], MODO_CHARLA
    if sin_clave in SOLO_CON_LEXA and not clave:
        return antes, despues, "NOMATCH", [], sin_clave
    # App / grabación / tareas / listas / calendario: local, antes de interpretar/IA.
    # texto_norm conserva "abri lexa" (la palabra clave, acá es el nombre de la app).
    # texto_flow conserva comas y dos puntos para el parser de flow-lexa (varias tareas, listas).
    texto_norm = limpiar_bordes(corregir(normalizar(texto_raw), correcciones_path))
    texto_cal = limpiar_bordes(quitar_palabra_clave_todas(texto_norm)[0])
    texto_flow = frase_para_flow(texto_raw)
    # Tarea a medias PRIMERO: "mañana a las 11" / "para mañana a las 11" no puede
    # caer en el match de agenda ni en la IA (creaba "Agendo Para a…").
    # El sí/no sigue yendo a la agenda (resolver_pendiente_tarea no lo consume).
    for candidato in (texto_cal, sin_clave, texto_norm, antes):
        if not candidato:
            continue
        pend_t = resolver_pendiente_tarea(candidato)
        if pend_t:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pend_t], candidato
        pend = resolver_pendiente_agenda(candidato)
        if pend:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pend], candidato
    # Tareas/listas: primero el texto con coma y dos puntos (varias tareas, listas).
    for candidato in (texto_flow, texto_cal, sin_clave, texto_norm):
        if not candidato:
            continue
        pedidos = pedidos_flow(candidato)
        if pedidos:
            ultima_fuente = "local"
            return antes, despues, "MATCH", pedidos, candidato
    for candidato in (texto_cal, sin_clave, texto_norm):
        if not candidato:
            continue
        pedido = pedido_agenda(candidato)
        if pedido:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pedido], candidato
    for candidato in (texto_cal, sin_clave):
        pedido = pedido_resaltado(candidato)
        if pedido:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pedido], candidato
    for candidato in (sin_clave, texto_norm):
        pedido = pedido_ciudad(candidato)
        if pedido:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pedido], candidato
    status, resueltos, texto = interpretar(despues, comandos_path)
    if not (status == "MATCH" and cobertura(texto, resueltos) > 0.5):  # las reglas del usuario ganan siempre
        for candidato in (texto_cal, sin_clave, texto_norm):
            pedido = pedido_abrir_app(candidato, comandos_path)
            if pedido:
                ultima_fuente = "local"
                return antes, despues, "MATCH", pedido, candidato
    if status != "MATCH" or all("voz-ojos " in c for _, c in resueltos):  # con otras órdenes en la frase, sigue como siempre
        for candidato in (texto_cal, sin_clave, texto_norm):
            pedido = pedido_contestar(candidato)
            if pedido:
                ultima_fuente = "local"
                return antes, despues, "MATCH", [pedido], candidato
    solo_ia = bool(_RE_SOLO_IA.search(despues))
    if _RE_VOLUMEN.search(texto) and len(texto.split()) <= MAX_PALABRAS_VOLUMEN:
        # Volumen: orden de medios, solo local. Si no se entiende entera, no se ejecuta nada.
        # "volumen" a secas no es una orden (si no, el match aproximado la tomaba como "bajá volumen").
        # Subir/bajar solo si la frase lo dice: "volumen spotify" o "volumen 150 spotify" no son "subí el volumen".
        sin_direccion = (any(_RE_SUBIR_BAJAR.fullmatch(c) for _, c in resueltos)
                         and not _RE_VOLUMEN_DIRECCION.search(texto))
        if (not (status == "MATCH" and cobertura(texto, resueltos) > 0.5) or texto in ("volumen", "volume")
                or sin_direccion):
            status, resueltos = "NOMATCH", []
        return antes, despues, status, resueltos[:MAX_COMANDOS], texto
    # Edición del texto seleccionado: local, ANTES de la IA y de la búsqueda (caso tipico:
    # "Hacelo de color rojo…" no puede ir a voz-buscar). No pisa mute, youtube, clic, leer.
    if es_pedido_edicion(texto) and not solo_ia:
        ok_local = status == "MATCH" and cobertura(texto, resueltos) > 0.5
        if not (ok_local and _comando_prioriza_sobre_edicion(resueltos)):
            ultima_fuente = "local"
            return antes, despues, "MATCH", [(texto, comando_editar(texto))], texto
    larga = len(texto.split()) >= MIN_PALABRAS_IA and not (status == "MATCH" and cobertura(texto, resueltos) >= 0.99)
    local = (status, resueltos) if status == "MATCH" and cobertura(texto, resueltos) > 0.5 else None
    if usar_ia and texto and (solo_ia or larga or status == "NOMATCH" or cobertura(texto, resueltos) <= 0.5):
        aprendida = None if solo_ia else buscar_aprendida(texto, comandos_path)
        if aprendida:
            status, resueltos, ultima_fuente = "MATCH", aprendida[1], "aprendida"
            return antes, despues, status, resueltos, texto
        primera = preguntar_ia(texto_raw, comandos_path)
        # Al modo charla se entra solo por el match local: la IA no lo puede elegir.
        primera = primera if primera is None else [r for r in primera if "voz-modo-charla" not in r[1]]
        ia = frenar_busquedas(primera or [], texto_raw, texto)
        ultimo_ia = "tope" if ia_tope else "error" if primera is None else "ok" if ia else "vacio" if not primera else "frenada"
        if not ia and primera is not None and not local:
            # la IA contestó pero no quedó nada: un único reintento leyendo la frase por cómo suena en español.
            ia = frenar_busquedas([r for r in preguntar_ia_fonetico(texto_raw, comandos_path) or []
                                   if "voz-modo-charla" not in r[1]], texto_raw, texto)
            ultimo_ia += "+fonetico-ok" if ia else "+fonetico-vacio"
        if ia:
            status, resueltos, ultima_fuente = "MATCH", ia, "ia"
        elif local and not solo_ia:
            # Frase larga que el match local ya cubría: si la IA no sirvió, se hace lo que entendió el local.
            status, resueltos = local
        else:
            # Nada válido (o la IA no respondió): no ejecutar un match local parcial.
            status, resueltos = "NOMATCH", []
    return antes, despues, status, resueltos[:MAX_COMANDOS], texto


# --- "mi ciudad es Córdoba" / "my city is Austin": la guarda voz-clima (LEXA_CIUDAD en config.txt), 0 tokens ---
_RE_MI_CIUDAD = re.compile(r"^(?P<pre>mi ciudad es|vivo en|my city is|i live in)\s+(?P<c>[a-z][a-z .'-]{1,40})$")
_NO_CIUDAD = {"un", "una", "a", "an", "mi", "my", "casa", "house", "otra", "otro"}


def pedido_ciudad(texto):
    """(frase, voz-clima 'mi ciudad es X') si la frase es solo eso, o None."""
    m = _RE_MI_CIUDAD.match((texto or "").strip().rstrip("."))
    if not m:
        return None
    c = m.group("c").strip()
    if len(c.split()) > 4 or c.split()[0] in _NO_CIUDAD:
        return None
    c = " ".join(w if w in ("de", "del", "la", "las", "los", "el") and i else w.capitalize() for i, w in enumerate(c.split()))
    return texto.strip(), "voz-clima " + shlex.quote(f"{m.group('pre')} {c}")


# --- Abrir cualquier app instalada: "abrí Firefox", "abrime el navegador", "open Obsidian" ---
# Va después de comandos.txt: una regla del usuario que cubra la frase siempre gana. voz-app busca en los .desktop.
_RE_ABRIR_PROG = re.compile(
    r"^(?:(?:abri|abre|abrime|abrir|abrirme|abrilo|lanza|lanzame|lanzar|inicia|iniciar|ejecuta|ejecutar|arranca|"
    r"open|launch|start|run)\s+)(?P<x>[a-z0-9][a-z0-9 .+_-]*)$")
_RE_ABRIR_INGLES = re.compile(r"^(?:open|launch|start|run)\b")
_RE_ABRIR_REMATE = re.compile(r"\s+(?:por favor|please|ahora|now|nomas|ya)$")
_RE_PARTIR_PEDIDOS = re.compile(r"\s*,\s*|\s+(?:y|e|and|then|despues|luego)\s+")
MAX_PALABRAS_APP = 5


def _abrir_una(parte):
    """(frase, comando) si la parte es "abrí X" (X una app), o None."""
    t = _RE_ABRIR_REMATE.sub("", parte.strip())
    m = _RE_ABRIR_PROG.match(t)
    if not m:
        return None
    x = re.sub(r"^(?:(?:el|la|los|las|un|una|mi|the|my|a|an)\s+)+", "", m.group("x").strip())
    if not x or len(x.split()) > MAX_PALABRAS_APP:
        return None
    if not _app_instalada(x):
        return None  # no es una app de esta compu: "abrí la ventana que hace calor" va a la IA/charla
    en = " --en" if _RE_ABRIR_INGLES.match(t) else ""
    return parte.strip(), f"setsid -f voz-app abrir{en} {shlex.quote(x)}"


_TERMINAL = {"terminal", "una terminal", "la terminal", "consola", "una consola"}
_indice_apps = None


def _app_instalada(x):
    """True si voz-app podría abrir x: el navegador, una terminal o un .desktop instalado (índice leído una vez)."""
    global _indice_apps
    try:
        import voz_apps
    except ImportError:
        return False
    if x in _TERMINAL or voz_apps.es_navegador(x):
        return True
    if _indice_apps is None:
        _indice_apps = voz_apps.indice()
    return voz_apps.buscar(x, _indice_apps) is not None


def pedido_abrir_app(texto, comandos_path):
    """[(frase, comando)] si TODA la frase son pedidos de abrir apps (o reglas de comandos.txt); si no, None."""
    t = (texto or "").strip()
    if not t or not _RE_ABRIR_PROG.match(_RE_PARTIR_PEDIDOS.split(t)[0]):
        return None
    out = []
    for parte in (p for p in _RE_PARTIR_PEDIDOS.split(t) if p.strip()):
        u = _abrir_una(parte)
        if u:
            out.append(u)
            continue
        st, res, tx = interpretar(parte, comandos_path)
        if st != "MATCH" or cobertura(tx, res) <= 0.5:
            return None
        out += res
    return out[:MAX_COMANDOS] or None


# --- Autorización: el nivel "confirmar" (ver ACCIONES_SENSIBLES) ---
_SI_CONFIRMAR = {"si", "yes", "yep", "yeah", "ok", "okay", "dale", "confirmo", "confirmado", "hacelo", "do it",
                 "go ahead", "claro", "obvio", "si dale", "si hacelo", "yes do it", "yes please", "si por favor"}
_NO_CONFIRMAR = {"no", "nop", "nope", "cancela", "cancelalo", "cancelar", "deja", "dejalo", "no gracias",
                 "mejor no", "cancel", "never mind", "no thanks", "dont", "stop", "olvidalo"}
_RE_FRASE_EN = re.compile(r"^(?:close|shut|power|turn|restart|reboot|suspend|sleep|delete|remove|send|trash|kill)\b")


def _sensibles(comando):
    """[(es, en)] de lo sensible que hace un comando (vacío si es libre)."""
    return [(es, en) for rx, es, en in ACCIONES_SENSIBLES if rx.search(comando.strip())]


def _autorizacion_path():
    env = os.environ.get("VOZ_AUTORIZACION_PENDIENTE")
    if env:
        return env
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(run, "voz", "autorizacion-pendiente.json")


def _leer_autorizacion(borrar=True):
    """Pendiente vigente ({'resueltos': [[frase, comando]...]}) o None; lo borra salvo borrar=False."""
    path = _autorizacion_path()
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if borrar:
        try:
            os.remove(path)
        except OSError:
            pass
    try:
        vigente = isinstance(d, dict) and time.time() - float(d.get("t") or 0) <= AUTORIZACION_VENCE
    except (TypeError, ValueError):
        vigente = False
    return d if vigente and d.get("resueltos") else None


def hay_autorizacion_pendiente():
    return _leer_autorizacion(borrar=False) is not None


def _guardar_autorizacion(resueltos):
    path = _autorizacion_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"t": time.time(), "resueltos": [list(r) for r in resueltos]}, f)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def pedir_autorizacion(resueltos):
    """Si algo de resueltos es sensible: guarda todo como pendiente y devuelve [(frase, voz-hablar pregunta)]; si no, None."""
    sens, en = [], False
    for frase, comando in resueltos:
        for es_, en_ in _sensibles(comando):
            sens.append((es_, en_))
            en = en or bool(_RE_FRASE_EN.match(normalizar(frase)))
    if not sens:
        return None
    if not _guardar_autorizacion(resueltos):
        return [("no se pudo pedir confirmación", "voz-hablar " + shlex.quote("No pude pedir confirmación, no lo hago."))]
    if en:
        q = "Should I " + _unir_en([x[1] for x in sens]) + "? Say «yes»"
    else:
        q = "¿" + _unir([x[0] for x in sens]).capitalize() + "? Decí «sí»"
    return [(resueltos[0][0], "voz-hablar " + shlex.quote(q))]


def _unir_en(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def resolver_autorizacion(texto_raw, comandos_path, correcciones_path):
    """(antes, despues, status, resueltos, texto) si hay una confirmación esperando y la frase la contesta; si no, None.
    "sí" ejecuta lo pendiente; "no" lo descarta; cualquier otra orden lo descarta y sigue normal."""
    if not hay_autorizacion_pendiente():
        return None
    pend = _leer_autorizacion()  # se consume: una sola oportunidad
    antes = normalizar(puntuacion_a_conector(texto_raw))
    despues = corregir(antes, correcciones_path)
    t = _RE_Y_BORDE.sub("", quitar_palabra_clave_todas(despues)[0]).strip()
    if pend and t in _SI_CONFIRMAR:
        return antes, despues, "MATCH", [tuple(r) for r in pend["resueltos"]], t
    if pend and t in _NO_CONFIRMAR:
        en = t in ("cancel", "never mind", "no thanks", "dont", "stop")
        m = "Okay, I won't." if en else "Listo, no lo hago."
        return antes, despues, "MATCH", [(t, "voz-hablar " + shlex.quote(m))], t
    return None


def procesar(texto_raw, comandos_path, correcciones_path, usar_ia=None, sin_peligro=False):
    """Como _procesar, más la autorización: contesta una confirmación pendiente y frena lo sensible (confirmar).
    sin_peligro=True (modo charla, burbuja): lo de _RE_PELIGROSO no se pregunta, vuelve tal cual para que el que
    llama lo bloquee y lo anuncie ("nunca" gana sobre "confirmar")."""
    global ultima_fuente, ultimo_ia
    r = resolver_autorizacion(texto_raw, comandos_path, correcciones_path)
    if r:
        ultima_fuente, ultimo_ia = "local", "-"
        return r
    antes, despues, status, resueltos, texto = _procesar(texto_raw, comandos_path, correcciones_path, usar_ia)
    if status == "MATCH":
        if sin_peligro and any(_RE_PELIGROSO.search(c) for _, c in resueltos):
            return antes, despues, status, resueltos, texto
        pregunta = pedir_autorizacion(resueltos)
        if pregunta:
            return antes, despues, status, pregunta, texto
    return antes, despues, status, resueltos, texto


# --- Frases que enseña el usuario: "cuando digo café, abrí Spotify" (0 tokens, sin IA) ---
# Quedan en ~/.config/voz/frases.txt, una por línea:  x=y  (x lo que se dice, y otra orden que Lexa ya entiende).
# Es un archivo legible y editable; se escribe con lock y de forma atómica (voz_lock). "olvidá café" la borra.
MAX_FRASES = 200
UMBRAL_FRASE = 0.9
_sin_frases = False  # True mientras se valida/resuelve la Y: una frase enseñada no se apoya en otra


def frases_path():
    return os.environ.get("VOZ_FRASES") or os.path.join(os.path.expanduser("~"), ".config", "voz", "frases.txt")


def _lock():
    for d in (None, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dictation", "bin"),
              os.path.expanduser("~/.local/bin")):
        if d and os.path.isfile(os.path.join(d, "voz_lock.py")):
            sys.path.append(d)
        try:
            import voz_lock
            return voz_lock
        except ImportError:
            continue
    return None


def cargar_frases(path=None):
    """[(x, y)] de frases.txt (ya normalizadas). Las líneas con # o sin = se ignoran."""
    frases = []
    try:
        with open(path or frases_path(), encoding="utf-8") as f:
            for line in f:
                if "=" not in line or line.lstrip().startswith("#"):
                    continue
                x, y = line.split("=", 1)
                x, y = normalizar(x), normalizar(y)
                if x and y:
                    frases.append((x, y))
    except FileNotFoundError:
        pass
    return frases


def _modificar_frases(cambiar, path=None):
    """Lee, aplica cambiar(lineas) -> lineas y escribe de forma atómica, todo bajo el lock del archivo."""
    path = path or frases_path()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lk = _lock()

    def hacer():
        try:
            with open(path, encoding="utf-8") as f:
                lineas = f.read().splitlines()
            modo = os.stat(path).st_mode & 0o777
        except FileNotFoundError:
            lineas, modo = ["# Frases que le enseñaste a Lexa: lo que decís=lo que hace. Una por línea; podés editarlo."], 0o600
        texto = "\n".join(cambiar(lineas)) + "\n"
        if lk is None:
            with open(path, "w", encoding="utf-8") as f:
                f.write(texto)
        else:
            lk.escribir_unico(path, texto, modo)

    if lk is None:
        hacer()
    else:
        with lk.bloqueo(path):
            hacer()


def _es_regla_de(linea, x):
    return "=" in linea and not linea.lstrip().startswith("#") and normalizar(linea.split("=", 1)[0]) == x


def guardar_frase(x, y, path=None):
    """Guarda (o reemplaza) x=y. False si ya hay MAX_FRASES."""
    x, y = normalizar(x), normalizar(y)
    actuales = [a for a, _ in cargar_frases(path)]
    if not x or not y or (len(actuales) >= MAX_FRASES and x not in actuales):
        return False
    _modificar_frases(lambda ls: [l for l in ls if not _es_regla_de(l, x)] + [f"{x}={y}"], path)
    return True


def _buscar_frase(texto, frases):
    """(x, y) de la frase enseñada que coincide con `texto` (exacta, o parecida >= 0,9 si tiene 4+ letras), o None."""
    texto = normalizar(texto)
    mejor, puntaje = None, 0.0
    for x, y in frases:
        r = 1.0 if x == texto else (difflib.SequenceMatcher(None, texto, x).ratio() if len(x) >= 4 else 0.0)
        if r > puntaje:
            mejor, puntaje = (x, y), r
    return mejor if puntaje >= UMBRAL_FRASE else None


def olvidar_frase(texto, path=None):
    """Borra la frase enseñada que coincide con `texto`; devuelve su x, o None si no había."""
    hallada = _buscar_frase(texto, cargar_frases(path))
    if not hallada:
        return None
    _modificar_frases(lambda ls: [l for l in ls if not _es_regla_de(l, hallada[0])], path)
    return hallada[0]


_RE_ENSENAR_ES = re.compile(r"(?:cuando|si|cada vez que)(?: yo)? (?:digo|diga|dije|dijera|te digo)")
_RE_ENSENAR_EN = re.compile(r"(?:when|whenever|if)(?: i)? (?:say|said)")
_RE_OLVIDAR = re.compile(r"(?:olvida|olvidate|olvidar|olvide|borra|borrar|elimina|forget|delete|remove)"
                         r"(?: (?:la|esa|the))?(?: (?:frase|regla|phrase|rule))?(?: (?:cuando digo|when i say))?")
_RELLENO_Y = ("entonces", "then", "hace", "haz", "hacer", "do", "please", "por favor", "quiero que", "que", "to")
_PRESENTE = {"abri": "abro", "busque": "busco", "prepare": "preparo", "fui": "voy"}


def _tokens(texto_raw):
    """[(palabra normalizada, palabra original, termina_en_coma)] sin la palabra clave."""
    out = []
    for crudo in texto_raw.split():
        n = normalizar(crudo)
        coma = crudo.endswith((",", ";"))
        if not n:
            if coma and out:
                out[-1] = (*out[-1][:2], True)
            continue
        if n in LEXA_MEDIO or n in LEXA:
            continue
        out.append((n, crudo.strip(".,;:!?¿¡\"'«»()"), coma))
    return out


def _y_resuelve(y, comandos_path, correcciones_path):
    """Resolución local (sin IA ni frases enseñadas) de y: [(frase, comando)] o None."""
    global _sin_frases, ultima_fuente, ultimo_ia
    previo, _sin_frases = _sin_frases, True
    fuente = (ultima_fuente, ultimo_ia)
    try:
        _, _, status, res, texto = _procesar(y, comandos_path, correcciones_path, usar_ia=False)
    finally:
        _sin_frases = previo
        ultima_fuente, ultimo_ia = fuente
    if status != "MATCH" or not res or cobertura(texto, res) <= 0.5:
        return None
    # Lo sensible (confirmar) se puede enseñar: pregunta igual que la orden original. Lo "nunca", no.
    if any((_RE_PELIGROSO.search(c) and not _sensibles(c)) or "voz-modo-charla" in c for _, c in res):
        return None
    return res


def _presente(res, y_crudo):
    """Lo que hace la orden, en primera persona ("abro Spotify"), con las mayúsculas que dijo el usuario."""
    h = frase_hablada(res)
    if not h:
        return f"hago «{y_crudo}»"
    crudas = {normalizar(w): w.strip(".,;:!?¿¡\"'«»()") for w in y_crudo.split()}
    return " ".join(_PRESENTE.get(normalizar(w)) or crudas.get(normalizar(w), w) for w in h[len("Listo, "):].rstrip(".").split())


def _ensenar(texto_raw, comandos_path, correcciones_path):
    """(mensaje, guardada) si texto_raw enseña una frase ("cuando digo X, Y"); None si no es de este tipo."""
    toks = _tokens(texto_raw)
    palabras = " ".join(t[0] for t in toks)
    en = False
    m = _RE_ENSENAR_ES.match(palabras)
    if not m:
        m, en = _RE_ENSENAR_EN.match(palabras), True
    if not m:
        return None
    resto = toks[len(m.group(0).split()):]
    if len(resto) < 2:
        return None
    coma = next((i for i, t in enumerate(resto[:-1]) if t[2]), None)
    cortes = [coma + 1] if coma is not None else range(1, len(resto))
    primera = None
    for k in cortes:
        y_toks = resto[k:]
        sacado = True
        while sacado:  # saca "hacé", "entonces", "then"... del principio de Y
            sacado = False
            for r in sorted(_RELLENO_Y, key=len, reverse=True):
                n = len(r.split())
                if [t[0] for t in y_toks[:n]] == r.split() and len(y_toks) > n:
                    y_toks, sacado = y_toks[n:], True
                    break
        x, y = (" ".join(t[0] for t in ts) for ts in (resto[:k], y_toks))
        x_crudo, y_crudo = (" ".join(t[1] for t in ts) for ts in (resto[:k], y_toks))
        primera = primera or y_crudo
        res = _y_resuelve(y, comandos_path, correcciones_path)
        if res and x != y:
            if not guardar_frase(x, y):
                return (f"I can't keep more than {MAX_FRASES} phrases." if en
                        else f"No puedo guardar más de {MAX_FRASES} frases."), False
            if en:
                return f"Done, when you say «{x_crudo}» I'll do «{y_crudo}».", True
            return f"Listo, cuando digas «{x_crudo}» {_presente(res, y_crudo)}.", True
    if en:
        return f"I don't know how to do «{primera}» yet, so I didn't save it.", False
    return f"No sé hacer «{primera}» todavía, así que no la guardé.", False


def _olvidar(texto_raw):
    """(mensaje, borrada) si texto_raw pide olvidar una frase enseñada; None si no es de este tipo o no hay tal frase."""
    toks = _tokens(texto_raw)
    palabras = " ".join(t[0] for t in toks)
    m = _RE_OLVIDAR.match(palabras)
    n = len(m.group(0).split()) if m else 0
    if not m or len(toks) <= n:
        return None
    x_crudo = " ".join(t[1] for t in toks[n:])
    en = bool(re.match(r"(?:forget|delete|remove)", palabras))
    explicita = bool(re.search(r"\b(?:frase|regla|phrase|rule)\b", m.group(0)))
    if olvidar_frase(" ".join(t[0] for t in toks[n:])):
        return (f"Done, I forgot «{x_crudo}»." if en else f"Listo, me olvidé de «{x_crudo}»."), True
    if explicita:
        return (f"I don't have «{x_crudo}» saved." if en else f"No tengo guardada «{x_crudo}»."), False
    return None


def frases_enseniadas(texto_raw, sin_clave, comandos_path, correcciones_path):
    """Local, antes de todo lo demás: enseñar, olvidar o usar una frase enseñada.
    Devuelve (status, resueltos, texto) o None si la frase no tiene que ver."""
    if _sin_frases:
        return None
    r = _ensenar(texto_raw, comandos_path, correcciones_path) or _olvidar(texto_raw)
    if r:
        return "MATCH", [(r[0], "voz-hablar " + shlex.quote(r[0]))], r[0]
    hallada = _buscar_frase(sin_clave, cargar_frases())
    if hallada:
        res = _y_resuelve(hallada[1], comandos_path, correcciones_path)
        if res:
            return "MATCH", res, hallada[1]
    return None


# --- Lo que Lexa dice en voz alta después de ejecutar (voz-hablar) ---
NO_ENTENDI = "No entendí."
_VERBOS_ABRIR = ("abrir ", "abri ", "abre ", "abra ", "open ", "entra a ", "entrar a ", "anda a ", "ir a ", "go to ")
_RE_WS_NUM = re.compile(r"workspace = (\d+)")


def _accion(frase, comando):
    """(verbo, objeto) de una orden ya resuelta, o None si no se confirma (la búsqueda en internet habla sola)."""
    if comando.startswith(("voz-hablar ", "voz-buscar ", "voz-modo-clase ", "voz-leer ", "voz-media ", "voz-editar ", "voz-agenda ", "voz-flow ")):
        return None
    if comando.startswith("voz-accion mail "):
        return "preparé", "el borrador del mail"
    if comando.startswith("voz-accion documento"):
        return "abrí", "un documento nuevo"
    if _RE_FOCO_WS.search(comando):
        m = _RE_WS_NUM.search(comando)
        return "fui", "al escritorio " + (m.group(1) if m else "")
    for url in re.findall(r"https?://[^\s\"']+", comando):
        q = parse_qs(urlparse(url).query)
        consulta = (q.get("search_query") or q.get("q") or [""])[0]
        if consulta:
            sitio = "youtube" if "youtube" in url else "google"
            return "busqué", f"{consulta} en {sitio}"
    objeto = frase
    for v in _VERBOS_ABRIR:
        if objeto.startswith(v):
            objeto = objeto[len(v):]
            break
    return "abrí", objeto.strip()


def _unir(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


def frase_hablada(resueltos):
    """Una sola oración para todas las órdenes ("Listo, abrí gmail y youtube."); "" si no hay nada que confirmar."""
    grupos = []  # [(verbo, [objetos])], juntando verbos seguidos iguales
    for frase, comando in resueltos:
        a = _accion(frase, comando)
        if not a or not a[1]:
            continue
        if grupos and grupos[-1][0] == a[0]:
            grupos[-1][1].append(a[1])
        else:
            grupos.append((a[0], [a[1]]))
    if not grupos:
        return ""
    return "Listo, " + _unir([f"{v} {_unir(objs)}" for v, objs in grupos]) + "."


# --- Varias ventanas en una frase: workspace vacío y pestañas juntas ---
# Workspaces libres para "abrí varias cosas": 1-5 y 8-10 tienen aplicación fija (Super+número, APPS_WS en
# ~/.config/hypr/config/variables.lua), así que se busca el primer vacío entre 6 y 7.
WS_VACIO = (6, 7)
NAVEGADORES = ("librewolf", "google-chrome-stable")
_RE_FOCO_WS = re.compile(r"hyprctl dispatch .*focus\(\{ workspace")


def abre_ventana(comando):
    # voz-manos doc-nuevo/abrir-doc cuentan para el 2+ (workspace), pero no se envuelven: no empiezan con setsid -f.
    if comando.startswith("setsid -f voz-ojos "):  # mira lo que hay en pantalla: no abre nada ni cambia de workspace
        return False
    return (comando.startswith(("setsid -f ", "voz-accion "))
            or comando.startswith(("voz-manos doc-nuevo", "voz-manos abrir-doc")))


# Pegar en una terminal ejecuta lo copiado: si la cadena abrió kitty (u otra) antes, hay que confirmar
# aunque el foco todavía no haya cambiado. El portapapeles no se lee ni va a la IA.
_RE_ABRE_TERMINAL = re.compile(
    r"(?<!\w)(?:kitty|alacritty|foot|konsole|ghostty|wezterm|xterm)(?!\w)|voz-app\s+terminal", re.I)
_CMD_PEGAR = "voz-manos tecla pegar"


def abre_terminal(comando):
    """True si el comando abre una terminal (pegar ahí podría ejecutar lo copiado)."""
    if _CMD_PEGAR in comando:
        return False
    return bool(_RE_ABRE_TERMINAL.search(comando))


def marcar_pegar_en_terminal(comandos):
    """Si pegar viene después de abrir una terminal, marca el pegado para que pida confirmación."""
    visto = False
    out = []
    for c in comandos:
        if abre_terminal(c):
            visto = True
        if c == _CMD_PEGAR or c.endswith(" " + _CMD_PEGAR):
            if visto and "VOZ_MANOS_EN_TERMINAL=" not in c:
                c = "VOZ_MANOS_EN_TERMINAL=1 " + c
        out.append(c)
    return out


def _navegador(comando):
    """(navegador, perfil, [urls]) si el comando solo abre URLs en un navegador; si no, None."""
    import shlex
    try:
        t = shlex.split(comando)
    except ValueError:
        return None
    if t[:2] != ["setsid", "-f"] or len(t) < 3 or t[2] not in NAVEGADORES:
        return None
    perfil, urls = "", []
    for x in t[3:]:
        if x.startswith("--profile-directory="):
            perfil = x
        elif x.startswith(("http://", "https://")):
            urls.append(x)
        else:
            return None
    return t[2], perfil, urls


def _juntar(nav, perfil, urls, ws, librewolf_abierto):
    """Comandos que abren todas las URLs de un navegador y perfil como pestañas de una sola ventana."""
    import shlex
    q = [shlex.quote(u) for u in dict.fromkeys(urls)]
    if nav == "google-chrome-stable":
        base = ["setsid -f google-chrome-stable"] + ([perfil.replace("=", '="', 1) + '"'] if perfil else [])
        return [" ".join(base + (["--new-window"] if ws and q else []) + q)]
    if ws and librewolf_abierto and q:
        # Ya abierto: la 1.ª en ventana nueva (acá) y el resto como pestañas de esa ventana.
        return ["setsid -f librewolf --new-window " + q[0]] + (["sleep 1; setsid -f librewolf " + " ".join(q[1:])] if q[1:] else [])
    return [" ".join(["setsid -f librewolf"] + q)]  # cerrado: arranca con una ventana y todas las pestañas


def _en_workspace(comando, ws):
    """setsid -f X -> hyprctl exec con regla [workspace N], así la ventana cae ahí aunque cambies de escritorio."""
    if comando.startswith("voz-manos "):
        return comando
    import shlex
    pre, sep, resto = comando.partition("setsid -f ")
    if not sep or "]==]" in resto:
        return comando
    # Hyprland no busca en ~/.local/bin: los scripts voz-* van con la ruta entera.
    prog, esp, args = resto.partition(" ")
    if prog.startswith("voz-"):
        for carpeta in (os.environ.get("VOZ_DIR"), os.path.dirname(os.path.abspath(__file__))):
            if carpeta and os.access(os.path.join(carpeta, prog), os.X_OK):
                resto = os.path.join(carpeta, prog) + esp + args
                break
    return pre + "hyprctl dispatch " + shlex.quote(f"hl.dsp.exec_cmd([==[{resto}]==], {{ workspace = {ws} }})")


_RE_YT_DIRECTO = re.compile(r"voz-youtube (poner|ultimo|canal) (.+)$")


def sin_redundantes(comandos):
    """Con YouTube directo (voz-youtube) sobran "abrir YouTube" y el canal si además pidió un video de ese canal."""
    directos = [m.groups() for m in (_RE_YT_DIRECTO.search(c) for c in comandos) if m]
    if not directos:
        return list(comandos)
    con_video = {q for accion, q in directos if accion in ("poner", "ultimo")}
    fuera = []
    for c in comandos:
        m = _RE_YT_DIRECTO.search(c)
        if m and m.group(1) == "canal" and m.group(2) in con_video:
            fuera.append(c)
        elif not m and c.rstrip().endswith("librewolf https://www.youtube.com"):
            fuera.append(c)
    return [c for c in comandos if c not in fuera]


def unir_ojos(comandos):
    """"Explicame y contestá": mirar + contestar en la misma frase son un solo pedido (un panel, una voz)."""
    mirar, resp = "setsid -f voz-ojos mirar", "setsid -f voz-ojos contestar"
    if not (any(c.startswith(mirar) for c in comandos) and any(c.startswith(resp) for c in comandos)):
        return list(comandos)
    pregunta = next(c for c in comandos if c.startswith(mirar))[len(mirar):]
    out = []
    for c in comandos:
        if c.startswith(resp):
            cola = c[len(resp):].replace(" --explicar", "", 1)
            c = resp + " --explicar" + (cola or pregunta)
        if not c.startswith(mirar):
            out.append(c)
    return out


def planificar(comandos, workspaces, librewolf_abierto=True):
    """Devuelve (comandos, ws, aviso). Con 2+ comandos que abren ventanas: junta las URLs del mismo navegador y
    perfil en una ventana y, si hay un workspace vacío entre 6 y 7, va ahí y abre todo en él. Con uno solo, igual que antes."""
    comandos = marcar_pegar_en_terminal(unir_ojos(sin_redundantes(comandos)))
    if sum(abre_ventana(c) for c in comandos) < 2 or not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return list(comandos), None, None  # fuera de Hyprland no hay workspaces ni hyprctl dispatch
    ws = aviso = None
    if not any(_RE_FOCO_WS.search(c) for c in comandos):  # si pidió un workspace, se respeta
        ocupados = {w.get("id") for w in workspaces if w.get("windows", 0) > 0}
        ws = next((n for n in WS_VACIO if n not in ocupados), None)
        if ws is None:
            aviso = "No hay workspace vacío (6-7): abro todo en el actual"

    grupos = {}
    for c in comandos:
        p = _navegador(c)
        if p:
            grupos.setdefault(p[:2], []).append(p[2])
    plan, hechos = [], set()
    for c in comandos:
        p = _navegador(c)
        if p and (len(grupos[p[:2]]) > 1 or ws is not None):  # en workspace nuevo: ventana nueva, no pestaña en la vieja
            if p[:2] not in hechos:
                hechos.add(p[:2])
                plan += _juntar(*p[:2], [u for us in grupos[p[:2]] for u in us], ws, librewolf_abierto)
        else:
            plan.append(c)

    if ws is not None:
        plan = [_en_workspace(c, ws) for c in plan]
        plan[0] = f"hyprctl dispatch 'hl.dsp.focus({{ workspace = {ws} }})' && " + plan[0]
    return plan, ws, aviso
