"""La VOZ de Lexa en la barra: lógica pura (sin GTK, sin Cairo). Lee el MISMO contrato que la burbuja vieja
(bin/voz-isla): voz_estado.estado_efectivo() (pildora.json si es reciente; si no esfera.estado), parcial.txt, nivel de
micrófono, esfera.aviso (avisos de Lexa) y charla real (modo-charla.pid + charla.pausa). Decide qué escena mostrar,
qué dice el ticker fijo del centro y cómo se ve el Nudo / el botón Charla.

Se reutiliza de voz-isla (script, cargado por ruta; NO se modifica): Avisos, charla_real, completar_estado,
estado_boton, accion_boton, escribir_resp. De voz_isla.py: resorte, escenas, tabla de aviso, Nudo, fila."""
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import time
from importlib.machinery import SourceFileLoader

from . import BIN, estado as E, medidas as M

import voz_estado

# escenas que acepta `voz-barra-ctl escena <nombre>` ("ninguna" borra la forzada)
PANEL = ("escuchando", "pensando", "hablando", "respuesta", "orden", "agenda", "reuniones", "aviso",
         "charla", "clima", "recordatorios", "notas", "musica", "capacidades",
         "resumen", "ruta", "buscar", "clase", "juego", "correo", "tira", "cinta", "mirar")
SIN_PANEL = ("pausa", "apagada", "listo")
ESCENAS_CTL = PANEL + SIN_PANEL + ("ninguna",)
DE_PILDORA = ("respuesta", "orden", "agenda", "reuniones", "buscar", "charla")      # `escena` que puede publicar pildora.json con su `datos`
SEG_FORZADA = 8.0
SEG_INTERACTIVA = 30.0                                           # ruta, juego, resumen: quedan abiertas mientras las tocás
CADA_CHARLA = 1.0                                                # s entre lecturas de modo-charla.pid (/proc)

_ISLA = []
_MUESTRAS = []


def isla():
    """El script bin/voz-isla como módulo (solo sus funciones puras; no abre nada al importarlo)."""
    if not _ISLA:
        ruta = os.path.join(BIN, "voz-isla")
        spec = importlib.util.spec_from_file_location("voz_isla_script", ruta, loader=SourceFileLoader("voz_isla_script", ruta))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _ISLA.append(mod)
    return _ISLA[0]


def muestras():
    """Datos de ejemplo de cada escena (fixtures/voz.json): escena forzada con `voz-barra-ctl escena` y PNG de prueba."""
    if not _MUESTRAS:
        _MUESTRAS.append(E.cargar_fixture("voz"))
    return _MUESTRAS[0]


def _cache_barra(nombre):
    """Último dato real que guardó la barra (~/.cache/voz/barra-<nombre>.json): lectura rápida, sin subprocesos."""
    import json as _j
    try:
        with open(os.path.expanduser(f"~/.cache/voz/barra-{nombre}.json"), encoding="utf-8") as f:
            return (_j.load(f) or {}).get("datos") or {}
    except Exception:
        return {}


def _sin_emoji(t):
    from .fuentes.menus import sin_emoji
    return sin_emoji(t)


DIA_ELEGIDO = None          # "AAAA-MM-DD" tocado en la tira de la semana; None = hoy
_SEMANA_PEDIDA = [None]     # reloj monotónico del último refresco lanzado
SEMANA_TTL = 120


def elegir_dia(iso):
    global DIA_ELEGIDO
    DIA_ELEGIDO = iso or None


def _refrescar_semana():
    """Baja la semana en segundo plano (como mucho un pedido cada 30 s). Solo se llama con el panel abierto."""
    import threading
    from .fuentes import menus as F
    c = F.Cache("semana", SEMANA_TTL)
    if c.leer() is not None or (_SEMANA_PEDIDA[0] is not None and time.monotonic() - _SEMANA_PEDIDA[0] < 30):
        return
    _SEMANA_PEDIDA[0] = time.monotonic()

    def trabajo():
        p = F.script("voz-agenda")
        d = F._json(F.correr([p, "tira", "--json"], timeout=40)) if p else None
        if isinstance(d, dict) and not d.get("error"):
            c.guardar(d)
    threading.Thread(target=trabajo, daemon=True, name="semana-refresco").start()


def _datos_agenda():
    import datetime as _d
    from .fuentes import menus as F
    _refrescar_semana()
    cache = F.Cache("semana", SEMANA_TTL).leer(ignorar_ttl=True)
    ahora = _d.datetime.now()
    hoy = ahora.date()
    lun = hoy - _d.timedelta(days=hoy.weekday())
    semana = [lun + _d.timedelta(days=k) for k in range(7)]
    sel = next((x for x in semana if x.isoformat() == DIA_ELEGIDO), hoy)
    por_dia = {}
    for e in (cache or {}).get("eventos") or []:
        try:
            i = _d.datetime.fromisoformat(e["inicio"]).replace(tzinfo=None)
        except Exception:
            continue
        todo = len(str(e["inicio"])) <= 10
        por_dia.setdefault(i.date(), []).append({"hora": "" if todo else i.strftime("%H:%M"), "titulo": _sin_emoji(e.get("titulo")),
                                                 "donde": str(e.get("lugar") or ""), "_i": i})
    filas = sorted(por_dia.get(sel, []), key=lambda f: f["_i"])
    if sel == hoy:
        sig = next((f for f in filas if f["_i"] > ahora), None)
        if sig:
            m = int((sig["_i"] - ahora).total_seconds() // 60)
            sig["estado"] = "prox"
            sig["donde"] = f"en {m} min" if m < 60 else f"en {m // 60} h"
    else:
        for f in filas:
            f["estado"] = "pas" if sel < hoy else "fut"
    for f in filas:
        f.pop("_i", None)
    dias = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    nombres = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    d = {"titulo": f"{nombres[sel.weekday()].capitalize()} {sel.day}", "ahora": ahora.strftime("%H:%M") if sel == hoy else "",
         "semana": [{"d": dias[k], "n": x.day, "iso": x.isoformat(), "hoy": x == hoy, "sel": x == sel,
                     "pts": min(3, len(por_dia.get(x, [])))} for k, x in enumerate(semana)],
         "eventos": filas,
         "resumen": (f"{len(filas)} cosas" if len(filas) != 1 else "1 cosa") if filas else ""}
    d["vacio"] = "Cargando tu agenda…" if cache is None else ("Nada en la agenda de hoy" if sel == hoy else "Nada agendado ese día")
    return d


def datos_reales(n):
    """Datos de una escena pedida a mano (pestañas, clic en Lexa): SIEMPRE reales o vacíos, nunca los de ejemplo del
    diseño (Repaso de derivadas, Prof. Ramírez, biblioteca…)."""
    import datetime as _d
    if n == "agenda":
        return _datos_agenda()
    if n == "correo":
        c = _cache_barra("correo")
        mails = [m for m in (c.get("mails") or []) if isinstance(m, dict)]
        imp = [m for m in mails if m.get("importante")]
        foco = (imp or mails or [None])[0]
        def f(m):
            return {"de": _sin_emoji(m.get("de", "")), "hora": m.get("hora", ""), "texto": _sin_emoji(m.get("resumen") or m.get("asunto", ""))}
        otros = [f(m) for m in mails if m is not foco][:3]
        return {"resumen": f"{len(mails)} nuevos, {len(imp)} importan" if mails else "Sin correo nuevo",
                "foco": f(foco) if foco else None, "otros": otros, "resto": ""}
    if n == "musica":
        try:
            from .fuentes import musica as F
            m = F.leer_una_vez()
            if not m or not m.get("titulo"):
                return {}
            tapa = (F.tapa_en_cache(m["art"]) or (F.bajar_tapa(m["art"]) if m.get("art") else "")) if m.get("art") else ""
            pos, dur = float(F.posicion(m) or 0), float(m.get("dur") or 0)
            mm = lambda x: f"{int(x) // 60}:{int(x) % 60:02d}"
            return {"titulo": m["titulo"], "artista": m.get("artista") or "", "tapa_img": tapa, "pos": mm(pos), "dur": "-" + mm(max(0, dur - pos)) if dur else "",
                    "frac": (pos / dur) if dur else 0, "fuente": m.get("fuente") or "", "sonando": bool(m.get("sonando"))}
        except Exception:
            return {}
    if n in ("capacidades", "juego"):
        return muestras().get(n, {})       # lista fija / tablero del juego: no es información personal
    return {}


# ---------------------------------------------------------------- decisión (pura)
def deshacer_valido(d, ahora):
    """El deshacer publicado sirve si trae cmd (lista de textos, no vacía), texto y no venció."""
    if not isinstance(d, dict):
        return False
    cmd = d.get("cmd")
    if not (isinstance(cmd, list) and cmd and all(isinstance(c, str) and c for c in cmd)):
        return False
    vence = d.get("vence")
    return isinstance(vence, (int, float)) and vence > ahora


def _datos_de(ef):
    d = dict(ef.get("datos") or {})
    for k in ("parcial", "palabras", "pasos", "paso", "nivel_mic", "subtitulo", "modelo", "modo"):
        if k in ef:
            d.setdefault(k, ef[k])
    return d


def _como_busqueda(escena, datos):
    """voz-buscar publica escena='respuesta' con pregunta, texto y fuentes: eso se dibuja como 'Busqué en internet'."""
    if escena == "respuesta" and datos.get("fuentes") and not datos.get("parrafos"):
        return "buscar", dict(datos, respuesta=datos.get("respuesta") or datos.get("texto") or "")
    return escena, datos


def _ticker(nombre, ef, datos, charla):
    """Texto fijo del centro de la barra (el `tk` de cada escena del v4). None = el ticker normal rota solo."""
    f12 = ef.get("modo") == "f12"
    if nombre == "escuchando":
        return "Orden por voz" if f12 else "Te escucho"
    if nombre == "pensando":
        return "Pensando, sin voz" if f12 else "Pensando"
    if nombre == "hablando":
        return "Hablando"
    if nombre == "respuesta":
        return "Respuesta en pantalla" if f12 else "Hablando"
    if nombre == "orden":
        return "Orden hecha, sin voz"
    if nombre == "agenda":
        return "Tu día"
    if nombre == "reuniones":
        return "Tu próxima reunión"
    if nombre == "mirar":
        return "Miré" if datos.get("fase") in ("fin", "error") else "Mirando"
    tk = {"charla": "Charlando", "clima": "Clima", "recordatorios": "Anotado", "notas": "Me lo acuerdo",
          "musica": "Sonando en Spotify", "capacidades": "Qué puedo hacer", "resumen": "Resumen",
          "ruta": "Cómo llegar", "buscar": "Busqué en internet", "clase": "Modo clase, sin voz", "juego": "Jugando",
          "correo": "Tu correo", "tira": "Te escucho", "cinta": "Oído activo"}
    if nombre in tk:
        return tk[nombre]
    if nombre == "aviso":
        return str(datos.get("titulo") or "Aviso de Lexa")
    if nombre == "listo":
        t = str(datos.get("titulo") or "").strip()
        return "Te dejé una respuesta" + (": " + t if t else "")
    if charla == "pausa":
        return "Charla en pausa · tocá Seguir"
    return None


# ---------------------------------------------------------------- cinta (Opción A: oído abierto, docs/diseno-cinta/maqueta.html)
VISUALES = ("oido", "escuchando", "pensando", "hablando")     # lo que la cinta sabe mostrar en su espacio central


def _min_a_texto(m):
    m = int(max(0, m))
    return f"en {m} min" if m < 60 else f"en {m // 60} h {m % 60} min" if m % 60 else f"en {m // 60} h"


def _hm(s):
    try:
        h, m = str(s).strip().split(":")[:2]
        return int(h) * 60 + int(m)
    except (ValueError, TypeError):
        return None


def tabla_de_escena(escena, datos):
    """Tabla para la tarjeta aparte de la cinta, {"titulo", "filas": [{"hora","titulo","en"}]}, o None. Salen de
    datos["tabla"] (con filas {hora,titulo,en} o listas), de la agenda (eventos) y de las reuniones."""
    tab = datos.get("tabla")
    if isinstance(tab, dict) and tab.get("filas"):
        filas = []
        for f in tab["filas"][:6]:
            if isinstance(f, dict):
                filas.append({"hora": str(f.get("hora", "")), "titulo": str(f.get("titulo", "")), "en": str(f.get("en", ""))})
            elif isinstance(f, (list, tuple)) and f:
                c = (list(f) + ["", "", ""])[:3]
                filas.append({"hora": str(c[0]), "titulo": str(c[1]), "en": str(c[2])})
        return {"titulo": str(tab.get("titulo") or "Tabla"), "filas": filas} if filas else None
    if escena == "agenda" and datos.get("eventos"):
        ahora, filas = _hm(datos.get("ahora")), []
        for e in datos["eventos"]:
            if not isinstance(e, dict) or not e.get("hora") or e.get("estado") == "ahora":
                continue
            h, en = _hm(e["hora"]), ""
            if ahora is not None and h is not None and h > ahora:
                en = _min_a_texto(h - ahora)
            elif str(e.get("donde") or "").startswith("en "):
                en = str(e["donde"])
            filas.append({"hora": str(e["hora"]), "titulo": str(e.get("titulo", "")), "en": en})
        return {"titulo": "Agenda de hoy", "filas": filas[:6]} if filas else None
    if escena == "reuniones":
        filas = []
        p = datos.get("proxima") or {}
        if p.get("titulo"):
            f = p.get("falta_seg")
            filas.append({"hora": str(p.get("desde", "")), "titulo": str(p["titulo"]),
                          "en": _min_a_texto(float(f) / 60) if isinstance(f, (int, float)) and f > 0 else ""})
        for e in (datos.get("despues") or [])[:5]:
            if isinstance(e, dict) and e.get("titulo"):
                filas.append({"hora": str(e.get("hora") or e.get("desde") or ""), "titulo": str(e["titulo"]), "en": str(e.get("donde") or "")})
        return {"titulo": "Reuniones", "filas": filas[:6]} if filas else None
    return None


def _subtitulo_de(datos):
    sub = datos.get("subtitulo")
    if isinstance(sub, dict) and sub.get("texto"):
        return {"texto": str(sub["texto"]), "palabra": sub.get("palabra")}
    t = str(datos.get("dijo") or datos.get("texto") or "").strip()
    return {"texto": t, "palabra": datos.get("palabra")} if t else None


def datos_cinta(visual, datos, tabla=None):
    """Datos de la escena `cinta`: estado visual (Nudo y espacio central), subtítulo, tabla y lo que ya traían."""
    d = {k: v for k, v in datos.items() if k not in ("dijo", "palabra", "vos", "parcial", "historial", "nivel_mic")}
    d["estado_visual"] = visual if visual in VISUALES else "oido"
    sub = _subtitulo_de(datos)
    if sub and visual == "hablando":
        d["subtitulo"] = sub
    else:
        d.pop("subtitulo", None)
    if tabla:
        d["tabla"] = tabla
    else:
        d.pop("tabla", None)
    return d



def decidir(ef, charla, aviso=None, forzada=None, ahora=None, isla_mod=None, fija=True, voz_activa=True, chat=False):
    """ef: dict de estado_efectivo (ya con nivel y parcial); charla: "on"|"off"|"pausa" (la real); aviso: datos de un
    aviso de Lexa abierto o None; forzada: (nombre, datos) o None. Devuelve un dict:
    escena (nombre con panel | None), datos, estado_lexa (para el Nudo), charla (para el botón), ticker_fijo, nivel_mic,
    animar (True si hace falta dibujar a 60 cuadros).
    `charla` es el OÍDO ("on" si voz-escucha está prendido, el botón de arriba); `chat` = el modo charla real (voz-modo-charla
    corriendo): ese sí abre el panel Charla grande, con burbujas. Nunca sale la tira ancha de ondas: todo lo demás es la cinta."""
    I = isla_mod or isla()
    ahora = time.time() if ahora is None else ahora
    ef = dict(ef or {})
    escena, datos = None, {}
    if forzada:
        nombre, datos = forzada
        datos = copy.deepcopy(datos or {})
        if nombre in ("escuchando", "pensando", "hablando"):
            ef["estado"] = nombre
        if nombre == "pausa":
            charla = "pausa"
        elif nombre == "apagada":
            charla = "off"
        elif nombre == "listo":
            ef["estado"] = "listo"
        if nombre in PANEL:
            escena = nombre
        for k in ("parcial", "palabras", "pasos", "paso", "nivel_mic", "subtitulo"):
            if k in datos:
                ef.setdefault(k, datos[k])
        d = datos.get("deshacer")
        if isinstance(d, dict) and "vence_en" in d:
            d["vence"] = ahora + float(d.pop("vence_en"))
    elif aviso is not None and str(aviso.get("titulo") or "").strip() != "Lexa":   # sin tarjetas de "Lexa"
        escena, datos = "aviso", dict(aviso)
    else:
        e = ef.get("estado")
        if e in ("escuchando", "pensando"):
            escena, datos = e, _datos_de(ef)
        elif ef.get("escena") in DE_PILDORA:
            escena, datos = _como_busqueda(ef["escena"], _datos_de(ef))
            if ef.get("deshacer"):
                datos["deshacer"] = ef["deshacer"]
            if ef.get("ts") and escena in ("charla", "hablando"):
                datos["ts"] = float(ef["ts"])
            if ef.get("ts") and "hace_s" not in datos:
                datos["hace_s"] = max(0, int(ahora - float(ef["ts"])))
        elif ef.get("escena") == "aviso" and (ef.get("datos") or {}).get("texto"):
            escena, datos = "aviso", dict(ef["datos"])
        elif e == "hablando":
            escena, datos = "hablando", _datos_de(ef)
        elif e == "listo":
            datos = _datos_de(ef)
        if escena is None and charla == "on" and fija:      # modo charla encendido: el panel Charla queda fijo para saber que hablás con Lexa
            escena, datos = "charla", {k: v for k, v in _datos_de(ef).items() if k != "nivel_mic"}
    if escena == "hablando":             # tampoco tiene panel propio: lo que dice Lexa va en el panel Charla, con karaoke
        sub = datos.get("subtitulo") or {}
        datos = {"dijo": str(sub.get("texto") or datos.get("texto") or "").strip(), "palabra": sub.get("palabra"),
                 "modelo": datos.get("modelo")}
        if ef.get("ts"):
            datos["ts"] = float(ef["ts"])
        datos = {k: v for k, v in datos.items() if v is not None}
        escena = "charla"
    escuchaba = escena == "escuchando"
    if escuchaba:                        # sin panel de escucha propio: sale directo el panel Charla (lo que decís, en "Vos")
        datos = {k: v for k, v in datos.items() if k != "nivel_mic"}
        escena = "charla"
    if not fija and charla != "pausa" and not forzada and not chat and escena in (None, "charla"):
        # modo oído: sin panel fijo. La tira sale solo cuando hay voz tuya o responde Lexa
        if escena is None:
            datos = {k: v for k, v in _datos_de(ef).items() if k != "nivel_mic"}
        if datos.get("dijo") or ef.get("estado") == "hablando" or ((datos.get("parcial") or voz_activa) and ef.get("estado") == "escuchando"):
            escena = "tira"
        else:
            escena = None
    esc_orig = escena
    visual, tabla = None, None
    est_ef = ef.get("estado") if ef.get("estado") in VISUALES else "oido"
    oido_on = charla == "on"
    activa = est_ef in ("escuchando", "pensando", "hablando")
    if escena != "aviso":
        if forzada:
            if forzada[0] in ("escuchando", "pensando", "hablando"):
                visual = forzada[0]
            elif forzada[0] == "cinta":
                visual, tabla = datos.get("estado_visual") or "oido", datos.get("tabla")
        elif chat and escena == "charla":
            pass                                  # modo charla real: panel Charla grande, con burbujas
        elif not fija:
            # oído abierto (o una orden por F12): reposo, escuchando, pensando y hablando comparten la misma cinta
            if escena in (None, "tira", "charla", "escuchando", "hablando", "pensando"):
                if oido_on or activa:
                    visual = est_ef
            elif escena == "respuesta" and not tabla_de_escena(escena, datos):
                visual = est_ef if activa else "hablando"      # la tarjeta "Lexa" ya no existe: la respuesta va en los subtítulos de la cinta, con el oído prendido o no
            elif escena in ("agenda", "reuniones", "respuesta") and tabla_de_escena(escena, datos) and (oido_on or activa):
                visual = est_ef if est_ef != "oido" else "hablando"
        elif escena == "pensando" and ef.get("modo") != "f12":      # panel Charla fijo: piensa con los tres puntitos
            escena, datos = "charla", dict(datos, pensando=True)
    if visual:
        if not (forzada and forzada[0] == "cinta"):
            tabla = tabla_de_escena(esc_orig, datos)
        datos = datos_cinta(visual, datos, tabla)
        datos["oido_on"] = oido_on
        escena = "cinta"
    if escena == "orden" and not deshacer_valido(datos.get("deshacer"), ahora):
        datos.pop("deshacer", None)
    estado_lexa = I.estado_boton(ef, charla)
    if esc_orig == "charla" and escena in ("charla", "cinta") and ef.get("estado") == "listo" and charla != "pausa":
        nombre_t = "listo"
    elif esc_orig:
        nombre_t = esc_orig
    elif (forzada and forzada[0] == "listo") or (not forzada and ef.get("estado") == "listo" and charla != "pausa"):
        nombre_t = "listo"
    else:
        nombre_t = None
    if escuchaba:
        nombre_t = "escuchando"
    fijo = _ticker(nombre_t, ef, datos, charla)
    animar = bool(escena) or ef.get("estado") in ("escuchando", "pensando", "hablando")
    return {"oido": oido_prendido(), "escena": escena, "datos": datos, "estado_lexa": estado_lexa, "charla": charla, "ticker_fijo": fijo,
            "nivel_mic": float(ef.get("nivel_mic") or 0.0), "animar": animar, "origen": ef.get("origen", ""), "chat": bool(chat),
            "estado": ef.get("estado", "oido"), "modo": ef.get("modo", "charla")}


def para_barra(dec):
    """Las claves del estado de dibujo de la barra que salen de la decisión (Nudo, botón Charla, ticker fijo, nivel)."""
    d = {k: dec[k] for k in ("estado_lexa", "charla", "ticker_fijo", "nivel_mic", "oido")}
    d["oido_desde"] = dec.get("oido_desde")
    return d


def clave(dec):
    """Lo que, si cambia, obliga a rearmar la escena (sin el nivel del micrófono, que cambia a cada rato)."""
    d = {k: v for k, v in dec.items() if k not in ("nivel_mic", "origen")}
    return json.dumps(d, sort_keys=True, ensure_ascii=False, default=str)


# ---------------------------------------------------------------- modo oído
UMBRAL_VOZ = 0.12          # nivel del micrófono (0..1) desde el que se considera que hay voz
RETARDO_TIRA = 1.5         # s que la tira sigue abierta después de la última voz
ARCHIVO_FIJA = os.path.expanduser("~/.config/voz/charla-fija")


def oido_prendido():
    """¿Está corriendo voz-escucha (el oído que obedece "Lexa, ...")? Mira su pid en /proc."""
    try:
        with open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz", "escucha.pid"), encoding="utf-8") as f:
            pid = int(f.read().strip())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"voz-escucha" in f.read()
    except (OSError, ValueError):
        return False


def oido_real():
    """"on" si el oído (voz-escucha) está prendido, "off" si no: es lo que muestra y maneja el botón Oído de la barra."""
    return "on" if oido_prendido() else "off"


def charla_fija():
    """El panel Charla fijo está encendido si existe ~/.config/voz/charla-fija. Por defecto: modo oído (solo la tira)."""
    return os.path.exists(ARCHIVO_FIJA)


# ---------------------------------------------------------------- pantalla ocupada
CADA_OCULTA = 2.0     # segundos entre lecturas (hyprctl y pipewire no se consultan a cada cuadro)


def pantalla_ocupada(correr=None):
    """¿Hay pantalla compartida (portal de PipeWire) o una ventana a pantalla completa en el escritorio activo?"""
    correr = correr or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, timeout=1.5).stdout)
    try:
        v = json.loads(correr(["hyprctl", "activewindow", "-j"]) or "{}")
        if v.get("fullscreen") and int(v.get("fullscreen")) >= 2:
            return True
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
    try:
        for o in json.loads(correr(["pw-dump"]) or "[]"):
            info = o.get("info") or {}
            props = info.get("props") or {}
            if props.get("media.class") == "Stream/Output/Video" and info.get("state") == "running":
                return True
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
    return False


# ---------------------------------------------------------------- el sondeo (lee archivos cada ~100 ms)
class Voz:
    """Junta las fuentes (pildora.json / esfera.estado, parcial, nivel, avisos de Lexa, charla real, escena forzada).
    Todo lo que toca disco se puede reemplazar al crearla (pruebas)."""

    def __init__(self, isla_mod=None, reloj=time.time, mono=time.monotonic, efectivo=None, charla_real=None, nivel=None,
                 oculta=None, fija=None, chat_real=None, ojos=None):
        self.I = isla_mod or isla()
        from . import ojos as OJ
        self.ojos = ojos if ojos is not None else OJ.Panel()   # el panel de `voz-ojos mirar` (ojos-panel.json)
        self._oculta_fn = oculta or pantalla_ocupada
        self._oculta = (False, None)   # (valor, mono de la lectura)
        self._fija_fn = fija or charla_fija
        self._fija = (False, None)
        self._voz_hasta = 0.0
        self.nivel = nivel or self.I.leer_nivel_mic
        self.reloj, self.mono = reloj, mono
        self.efectivo = efectivo or voz_estado.estado_efectivo
        self._charla_real = charla_real or oido_real       # "charla" de la barra = el OÍDO (botón de arriba)
        self._chat_real = chat_real or self.I.charla_real  # el modo charla de verdad (voz-modo-charla)
        self._chat = ("off", None)
        self.avisos = self.I.Avisos()
        self.forzada = None            # (nombre, hasta_mono)
        self.usados = set()            # ids de Deshacer ya tocados: el botón no vuelve
        self._charla = ("off", None)   # (valor, mono de la lectura)
        self._oido_desde = None        # epoch desde que el oído está prendido (el h:mm:ss de la cinta)
        self._turnos = []              # últimos turnos del modo charla: [{"quien": "vos"|"lexa", "texto"}]

    # ---- escena forzada (voz-barra-ctl escena <nombre> [seg])
    def forzar(self, nombre, seg=SEG_FORZADA):
        if nombre == "ninguna":
            self.forzada = None
        else:
            self.forzada = (nombre, self.mono() + max(0.5, float(seg)))

    def deshecho(self, id_):
        self.usados.add(id_)

    def olvidar_charla(self):
        self._charla = (self._charla[0], None)

    def olvidar_chat(self):
        self._chat = (self._chat[0], None)

    def charla(self):
        v, t = self._charla
        ahora = self.mono()
        if t is None or ahora - t >= CADA_CHARLA:
            try:
                v = self._charla_real()
            except Exception:
                v = "off"
            self._charla = (v, ahora)
        return v

    def chat(self):
        """True si el modo charla (chat hablado) está corriendo."""
        v, t = self._chat
        ahora = self.mono()
        if t is None or ahora - t >= CADA_CHARLA:
            try:
                v = self._chat_real() != "off"
            except Exception:
                v = False
            self._chat = (v, ahora)
        return v

    def fija(self):
        """True si el panel Charla queda fijo (se prende con `voz-barra-ctl fija on`); False = modo oído: solo la tira."""
        v, t = self._fija
        ahora = self.mono()
        if t is None or ahora - t >= CADA_OCULTA:
            try:
                v = bool(self._fija_fn())
            except Exception:
                v = False
            self._fija = (v, ahora)
        return v

    def _seguir_oido(self, dec, ahora):
        """Tiempo del oído (corre mientras la charla no esté apagada; en pausa sigue) y turnos del modo charla."""
        if dec["charla"] == "off":
            self._oido_desde, self._turnos = None, []
        elif self._oido_desde is None:
            self._oido_desde = ahora
        dec["oido_desde"] = self._oido_desde
        d = dec["datos"]
        if dec["escena"] == "cinta":
            d["oido_desde"] = self._oido_desde or ahora
        elif dec["escena"] == "charla":
            d["oido_desde"] = self._oido_desde or ahora
            if "historial" not in d:
                for quien, t in (("vos", d.get("vos")), ("lexa", d.get("dijo"))):
                    t = str(t or "").strip()
                    if t and not any(x["quien"] == quien and x["texto"] == t for x in self._turnos[-4:]):
                        self._turnos.append({"quien": quien, "texto": t})
                self._turnos = self._turnos[-8:]
                d["turnos"] = [dict(x) for x in self._turnos]

    def oculta(self):
        """True con pantalla compartida o ventana a pantalla completa: la barra no abre paneles (solo el Nudo)."""
        v, t = self._oculta
        ahora = self.mono()
        if t is None or ahora - t >= CADA_OCULTA:
            try:
                v = bool(self._oculta_fn())
            except Exception:
                v = False
            self._oculta = (v, ahora)
        return v

    def sondear(self):
        """Un vistazo a todo. Devuelve el dict de decidir()."""
        ahora, mono = self.reloj(), self.mono()
        try:
            self.avisos.revisar(ahora=mono)
            self.avisos.paso(mono)
        except Exception:
            pass
        ef0 = self.efectivo(ahora)
        ef = self.I.completar_estado(ef0)
        if ef0.get("nivel_mic") is not None:       # el nivel que publica la charla (voz_oir) manda sobre el del dictado
            ef["nivel_mic"] = ef0["nivel_mic"]
        if "nivel_mic" not in ef and ef.get("estado") != "pensando":      # Charlando: la onda también sigue al micrófono
            try:
                ef["nivel_mic"] = self.nivel()
            except Exception:
                pass
        if isinstance(ef.get("deshacer"), dict) and ef["deshacer"].get("id") in self.usados:
            ef.pop("deshacer")
        if self.forzada and mono >= self.forzada[1]:
            self.forzada = None
        forz = None
        mirar = None
        try:
            mirar = self.ojos.datos(ahora)
        except Exception:
            mirar = None
        if mirar and not self.oculta():      # lo que Lexa mira manda sobre cualquier otro panel (sin pantalla compartida)
            self.forzada = None
            forz = ("mirar", mirar)
        elif self.forzada:
            n = self.forzada[0]
            forz = (n, datos_reales(n))
        niv = float(ef.get("nivel_mic") or 0.0)
        if niv >= UMBRAL_VOZ or ef.get("parcial"):
            self._voz_hasta = mono + RETARDO_TIRA
        dec = decidir(ef, self.charla(), self.avisos.datos(), forz, ahora, self.I,
                      fija=self.fija(), voz_activa=mono < self._voz_hasta, chat=self.chat())
        self._seguir_oido(dec, ahora)
        if forz is None and dec["escena"] and self.oculta():      # sin paneles mientras compartís o mirás a pantalla completa
            dec["escena"], dec["animar"], dec["oculta"] = None, dec["estado"] in ("escuchando", "pensando", "hablando"), True
        return dec

    # ---- clics sobre lo que muestra
    def clic_aviso(self, i):
        return self.avisos.clic_boton(i)

    def cerrar_aviso_sin_botones(self):
        self.avisos.cerrar_si_sin_botones()


# ---------------------------------------------------------------- acciones (las únicas que tocan el sistema)
def lanzar(cmd, **kw):
    """Proceso suelto, sin esperar, anotado en barra.log. Nunca lanza excepción. Devuelve el Popen o None."""
    try:
        from .fuentes import registrar_lanza
        registrar_lanza(cmd)
    except Exception:
        pass
    try:
        return subprocess.Popen(cmd, stdin=kw.pop("stdin", subprocess.DEVNULL), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True, **kw)
    except OSError:
        return None


def accion_charla(charla, clic="izq"):
    """Qué hace el botón Charla (los mismos nombres que bin/voz-isla): clic izquierdo -> pausa: "seguir"; encendida:
    "apagar"; apagada: "encender". Clic derecho (la barra no tiene otro modo de pausar): "pausar" si está encendida."""
    I = isla()
    if clic == "der":
        return "pausar" if charla == "on" else I.accion_boton(charla) if charla == "pausa" else None
    return I.accion_boton(charla)


def comando_charla(nombre):
    """Comando externo de cada acción (None si es solo un archivo): encender = voz-modo-charla; apagar = voz-cancelar-lexa."""
    if nombre == "encender":
        return [os.path.join(BIN, "voz-modo-charla")]
    if nombre == "apagar":
        return [os.path.join(BIN, "voz-cancelar-lexa")]
    return None


def ejecutar_charla(nombre, lanzador=None, seco=False):
    """Hace la acción. seguir/pausar tocan charla.pausa (voz_estado); encender/apagar lanzan el script. Devuelve lo hecho.
    seco=True (modo --prueba): no toca nada, solo dice qué haría."""
    lanzador = lanzador or lanzar
    if seco:
        return nombre if nombre in ("seguir", "pausar", "encender", "apagar") else None
    if nombre == "seguir":
        voz_estado.seguir()
    elif nombre == "pausar":
        voz_estado.pausar()
    elif comando_charla(nombre):
        lanzador(comando_charla(nombre))
    else:
        return None
    return nombre


def cmd_entrar(link):
    """Cómo entrar a una reunión: abrir-aqui url <link> si existe; si no, xdg-open. Solo https:// o zoommtg://."""
    if not isinstance(link, str) or not link.startswith(("https://", "zoommtg://")) or any(c in link for c in " \n\r\t"):
        return None
    if link.startswith("https://") and shutil.which("abrir-aqui"):
        return ["abrir-aqui", "url", link]
    return ["xdg-open", link]


def cmd_deshacer(datos, ahora=None):
    """El comando que deshace la orden (lista de textos) o None si no hay o ya venció."""
    ahora = time.time() if ahora is None else ahora
    d = (datos or {}).get("deshacer")
    return list(d["cmd"]) if deshacer_valido(d, ahora) else None


def copiar(texto, correr=None):
    """Copia al portapapeles con wl-copy (texto por stdin). False si no está instalado o falla."""
    if not (shutil.which("wl-copy") and texto):
        return False
    try:
        (correr or subprocess.run)(["wl-copy"], input=texto.encode("utf-8"), timeout=2, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


# ---------------------------------------------------------------- el botón Charla en la barra
def rect_boton(modo, cr=None):
    """(x, y, w, h) del botón Charla en pantalla: es el mismo cálculo que voz_isla.dibujar_fila con la fila de la barra."""
    import voz_isla as VI
    from .avisos.vista import _scratch
    cr = cr or _scratch()
    w, h = VI.ancho_boton(cr, modo), VI.BOTON_H
    from .dibujo import fin_fila, _ULT
    g = VI.geom_grupo(cr, _ULT[0] or {"hay_texto": False}, M.FILA_X, fin_fila() - M.FILA_X, (_ULT[0] or {}).get("chip_w", 0))
    return (VI.boton_x(cr, g["ox"]), M.Y0 + M.BARRA_H / 2 - h / 2, w, h)


def en_boton(x, y, modo, margen=0):
    bx, by, bw, bh = rect_boton(modo)
    return bx - margen <= x < bx + bw + margen and by - margen <= y < by + bh + margen


def alternar_no_molestar():
    """Prende o apaga el modo no molestar (bandera del modo clase). Al prender corta lo que Lexa esté diciendo."""
    import voz_isla as VI
    ruta = VI.NM_BANDERA
    try:
        if os.path.exists(ruta):
            os.remove(ruta)
            return False
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        open(ruta, "w").close()
        try:
            subprocess.Popen(["voz-hablar", "--parar"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
        return True
    except OSError:
        return os.path.exists(ruta)
