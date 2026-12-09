"""Qué es cada frase de la charla, sin lanzar procesos. Misma lógica que voz-modo-charla."""
import os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import voz_clave
from voz_clave import (normalizar, quitar_palabra_clave_todas, quitar_muletillas,
                       es_error_dictado, es_pedido_agenda, resolver_pendiente_agenda,
                       hay_pendiente_tarea, es_pedido_flow)

DESPEDIDAS = {"chau", "chao", "ciao", "chau chau", "chao chao", "bye", "bye bye", "goodbye", "good bye", "adios",
              "hasta luego", "nos vemos", "hasta manana", "see you"}
# "Bueno, listo, gracias, chao": despedida al final y antes solo palabras de cierre.
CIERRE = {"listo", "gracias", "muchas", "ok", "okay", "dale", "perfecto", "genial", "buenisimo", "bien", "eso", "es",
          "todo", "nada", "mas", "por", "hoy", "y", "entonces", "bueno", "thanks", "thank", "you"}


AJENA = {"le", "les", "dijo", "dijeron", "dice", "dicen", "digo"}  # "le dije chau a..." no es despedirse


def es_cierre(palabras):
    for n in (2, 1):
        if len(palabras) > n and " ".join(palabras[-n:]) in DESPEDIDAS and len(palabras) <= 8:
            # "Bueno, listo, gracias, chao" o "Y te voy a decir, chao": termina despidiéndose.
            return all(w in CIERRE for w in palabras[:-n]) or not AJENA & set(palabras)
    return False


RUIDO = {"eh", "em", "mm", "mmm", "hmm", "ah", "uh", "um", "este", "pues", "bueno"}
# Lo que puede venir antes de la orden ("ok, ahora buscame...").
ANTES = {"ok", "okay", "ahora", "entonces", "y", "bien", "listo", "perfecto", "genial", "despues", "tambien"}
ORDENES = {"busca", "buscar", "buscame", "buscalo", "googlea", "googleame", "search", "abri", "abre", "abrir", "abrime",
           "abra", "open", "pone", "poner", "poneme", "pon", "ponme", "cerra", "cierra", "cerrar", "cerrame", "close",
           "pausa", "pausar", "pausame", "pause", "play", "reproduci", "reproducir", "subi", "sube", "subir", "subile",
           "baja", "bajar", "bajale", "volumen", "volume", "siguiente", "anterior", "adelanta", "adelantar",
           "retrocede", "retroceder", "workspace", "escritorio", "leeme", "escribime",
           "agenda", "agendar", "agendame", "agendalo", "agrega", "agregar", "anota", "anotar",
           "borra", "borrar", "cancela", "cancelar", "move", "mover", "ordena", "ordenar",
           "deshace", "deshacer", "graba", "grabar", "grabame", "recordame", "recuerdame",
           "acordame"}
ORDENES_2 = {"anda a", "anda al", "entra a", "ir a", "ir al", "go to", "dale play", "dale pausa", "look up"}
_BUSCAR = re.compile(r"^(?:busca|buscar|buscame|buscalo|googlea|googleame|search for|search|look up)\s+(.+)$")
_EN_GOOGLE = r"(?:en|on|in|por)\s+(?:el\s+|la\s+)?(?:google|internet|librewolf|firefox|chrome|chromium|brave|web|navegador|browser)"
_SITIO = r"(?:youtube|spotify|github|twitter|x|netflix|proton mail|proton|mis mails|mi mail|el mail|mis correos|my mail|my email)"


def orden(texto):
    """La frase lista para voz_clave.procesar si empieza con una orden; si no, None."""
    palabras = texto.split()
    while palabras and palabras[0] in ANTES | RUIDO:
        palabras = palabras[1:]
    if not palabras or not (palabras[0] in ORDENES or " ".join(palabras[:2]) in ORDENES_2):
        return None
    frase = " ".join(palabras)
    m = _BUSCAR.match(frase)
    if not m or "album" in frase:
        return frase
    q = re.sub(rf"^{_EN_GOOGLE}\s+|\s+{_EN_GOOGLE}$", "", m.group(1)).strip()
    if re.search(rf"\s(?:en|on|in)\s+{_SITIO}$", q):
        return frase  # "buscá X en YouTube": ya tiene su línea en comandos.txt
    sitio = re.match(rf"^(?:en|on|in)\s+({_SITIO})\s+(.+)$", q)
    if sitio:  # "buscame en YouTube X"
        return f"busca {sitio.group(2)} en {sitio.group(1)}"
    return f"busca {q} en google" if q and not re.fullmatch(_EN_GOOGLE, q) else frase


COMANDOS = os.environ.get("VOZ_CHARLA_COMANDOS") or os.path.expanduser("~/.config/voz/comandos.txt")
CORRECCIONES = os.environ.get("VOZ_CHARLA_CORRECCIONES") or os.path.expanduser("~/.config/voz/correcciones.txt")


def claro(frase, minimo=0.5):
    """¿Orden clara del match local aunque no empiece con un verbo? La hora la contesta la charla."""
    r = voz_clave.procesar(frase, COMANDOS, CORRECCIONES, usar_ia=False, sin_peligro=True)
    return (r[2] == "MATCH" and r[3] and voz_clave.ultima_fuente == "local"
            and voz_clave.cobertura(r[4], r[3]) >= max(minimo, 0.51) and not any(c.startswith("voz-hora") for _, c in r[3]))


_CONECTORES_MEZCLA = re.compile(r"(?:\s+(?:y|e|pero|aunque|ademas|tambien|despues|aparte|igual))+\s+")
_NO_EN_MEZCLA = ("voz-buscar", "voz-flow", "voz-agenda", "voz-modo-charla", "voz-leer")


def orden_suelta(tramo):
    """Un tramo que es una orden completa y sin texto libre ("subi el volumen", "abri youtube"), o None."""
    pal = tramo.split()
    if not pal or pal[0] not in ORDENES:
        return None
    t = voz_clave.corregir(tramo, CORRECCIONES)
    fijos, param = voz_clave.cargar_comandos(COMANDOS)
    if any((m := pat.match(t)) and "q" in m.groupdict() for pat, _, _ in param):
        return None
    st, res, lim = voz_clave.interpretar(t, COMANDOS)
    if st != "MATCH" or len(res) != 1 or res[0][1].startswith(_NO_EN_MEZCLA) or voz_clave.cobertura(lim, res) <= 0.7:
        return None
    return t


def mezcla(crudo):
    """(órdenes, resto) si la frase mezcla charla con una orden: "una comedia, pero subi el volumen"."""
    tramos = _CONECTORES_MEZCLA.split(" " + normalizar(voz_clave.puntuacion_a_conector(crudo)) + " ")
    tramos = [" ".join(t.split()) for t in tramos if t.strip()]
    if len(tramos) < 2:
        return None
    ordenes, resto = [], []
    for t in tramos:
        limpio_t = quitar_palabra_clave_todas(t)[0]
        o = orden_suelta(limpio_t)
        (ordenes if o else resto).append(o or limpio_t)
    resto = [t for t in resto if t and not set(t.split()) <= CIERRE | RUIDO]
    return (" y ".join(ordenes), ", ".join(resto)) if ordenes else None



def clasificar(crudo):
    """(tipo, datos): SALIR, VACIO, LLAMADA, ILEGIBLE, CHARLA, ORDEN (frase) o MEZCLA (ordenes, resto)."""
    if es_error_dictado(crudo) or "no text" in crudo.lower() \
            or any(c.isalpha() and "LATIN" not in unicodedata.name(c, "") for c in crudo):
        return "ILEGIBLE", None
    texto, palabra = quitar_palabra_clave_todas(normalizar(crudo))
    texto = quitar_muletillas(texto)
    palabras = [w for w in texto.split() if w not in RUIDO]
    limpio = " ".join(palabras)
    if not palabras:
        return ("LLAMADA" if palabra else "VACIO"), None
    if limpio in DESPEDIDAS or es_cierre(palabras) or (palabra and len(palabras) <= 4 and any(
            d in DESPEDIDAS for d in palabras + [" ".join(p) for p in zip(palabras, palabras[1:])])):
        return "SALIR", None
    if es_pedido_agenda(limpio) or es_pedido_flow(limpio) or resolver_pendiente_agenda(limpio) or hay_pendiente_tarea():
        return "ORDEN", orden(limpio) or limpio
    if claro(crudo, 0.99):
        return "ORDEN", orden(limpio) or crudo
    m = mezcla(crudo)
    if m and m[1]:
        return "MEZCLA", m
    if m:
        return "ORDEN", m[0]
    if orden(limpio):
        return "ORDEN", orden(limpio)
    if claro(crudo):
        return "ORDEN", crudo
    return "CHARLA", None


def resolver(frase, ia=True):
    """(estado, lo que dice, frases, comandos). Estado: MATCH, NOMATCH o BLOQUEADO. Sin IA de comandos en FAKE ni con ia=False."""
    usar_ia = ia and os.environ.get("VOZ_CHARLA_FAKE") != "1"
    _a, _d, status, res, texto = voz_clave.procesar(frase, COMANDOS, CORRECCIONES, usar_ia=usar_ia, sin_peligro=True)
    if status != "MATCH" or not res or (voz_clave.ultima_fuente == "local" and voz_clave.cobertura(texto, res) <= 0.5):
        return "NOMATCH", "", "", []
    if any(voz_clave._RE_PELIGROSO.search(c) for _, c in res):
        return "BLOQUEADO", "", "", []
    if voz_clave.ultima_fuente in ("ia", "aprendida"):
        voz_clave.registrar_par(texto, res, COMANDOS)
    if voz_clave.ultima_fuente == "ia":
        voz_clave.aprender(texto, res, COMANDOS)
    return "MATCH", voz_clave.frase_hablada(res), " · ".join(f for f, _ in res), [c for _, c in res]


def plan(comandos):
    import json, subprocess
    try:
        ws = json.loads(subprocess.run(["hyprctl", "workspaces", "-j"], capture_output=True, text=True, timeout=2).stdout)
    except Exception:
        ws = []
    # ¿hay un navegador abierto? el de las reglas viejas (librewolf) o el predeterminado del sistema.
    import voz_apps
    abierto = any(n and subprocess.run(["pgrep", "-x", n], capture_output=True).returncode == 0
                  for n in ("librewolf", voz_apps.navegador_exe()))
    try:
        return voz_clave.planificar(comandos, ws, abierto)[0] or comandos
    except Exception:
        return comandos
