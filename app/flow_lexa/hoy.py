"""Resumen de la mañana: eventos, tareas, inbox (solo lectura), gasto de ayer."""
import datetime
import json
import os
import re
import subprocess
import time
import urllib.request
from pathlib import Path
from xml.etree import ElementTree

from flow_lexa import agenda, gasto, tareas
from flow_lexa.paths import cerebro_dir, data_dir, es_test, hoy as fecha_hoy
from flow_lexa.util import fecha_larga, formatear_hora, formatear_usd, saludo, truncar
from flow_lexa import textos as tx

MAX_VOZ = 1800
MAILS_VIGENCIA_S = 2 * 3600
NOTICIAS_URL = "https://news.google.com/rss?hl=es-419&gl=US&ceid=US:es-419"

_hablar = None


def _ahora(ahora=None):
    if ahora is not None:
        return ahora
    env = os.environ.get("FLOW_LEXA_AHORA")
    if env:
        try:
            dt = datetime.datetime.fromisoformat(env)
            if dt.tzinfo is None:
                dt = dt.astimezone()
            return dt
        except ValueError:
            pass
    dia = os.environ.get("FLOW_LEXA_HOY") or os.environ.get("VOZ_HOY")
    if dia:
        try:
            d = datetime.date.fromisoformat(dia)
            return datetime.datetime(d.year, d.month, d.day, 9, 0).astimezone()
        except ValueError:
            pass
    return datetime.datetime.now().astimezone()


def notas_inbox(directorio=None, dia=None, n=8):
    """Títulos de notas nuevas del Inbox. Solo lectura. Nunca escribe."""
    carpeta = Path(directorio) if directorio else cerebro_dir()
    if carpeta is None:
        return []
    dia = dia or fecha_hoy()
    out = []
    try:
        if not carpeta.is_dir():
            return []
        hijos = sorted(carpeta.iterdir(), key=lambda p: p.stat().st_mtime if p.is_file() else 0, reverse=True)
    except OSError:
        return []
    pref = dia.isoformat()
    for p in hijos:
        if not p.is_file():
            continue
        if p.suffix.lower() not in (".md", ".txt", ""):
            continue
        if p.name.startswith("."):
            continue
        try:
            st = p.stat()
            mday = datetime.date.fromtimestamp(st.st_mtime)
        except OSError:
            continue
        nueva = mday == dia or p.name.startswith(pref)
        if not nueva:
            continue
        titulo = _titulo_nota(p)
        if titulo:
            out.append({"titulo": titulo, "archivo": p.name})
        if len(out) >= int(n):
            break
    return out


def _titulo_nota(path):
    """Primera línea # título, o el nombre del archivo. No lee el cuerpo entero."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for _i in range(12):
                line = f.readline()
                if not line:
                    break
                s = line.strip()
                if s.startswith("#"):
                    t = s.lstrip("#").strip()
                    if t:
                        return truncar(t, 80)
                if s:
                    return truncar(s, 80)
    except OSError:
        pass
    stem = Path(path).stem.replace("-", " ").strip()
    return truncar(stem, 80) if stem else ""


def gasto_ayer(dia=None, path=None, log_path=None, db_path=None):
    dia = dia or fecha_hoy()
    ayer = (dia - datetime.timedelta(days=1)).isoformat()
    serie = gasto.serie_dias(n=3, path=path, log_path=log_path, db_path=db_path, dia=dia)
    usd = 0.0
    for f, u in serie.get("serie") or []:
        if f == ayer:
            usd = float(u or 0)
            break
    return {"fecha": ayer, "usd": usd}


def armar(ahora=None, refrescar=False, cerebro=None):
    """Dict con saludo, eventos de hoy, tareas, inbox, gasto de ayer."""
    t = _ahora(ahora)
    dia = t.date()
    evs = []
    try:
        evs = agenda.eventos_hoy(ahora=t, refrescar=refrescar)
    except Exception:
        evs = []
    pend = []
    try:
        pend = tareas.pendientes_hoy(ahora=t)
    except Exception:
        pend = []
    hechas = 0
    try:
        hechas = tareas.hechas_hoy(ahora=t)
    except Exception:
        hechas = 0
    inbox = []
    try:
        inbox = notas_inbox(directorio=cerebro, dia=dia)
    except Exception:
        inbox = []
    ayer = gasto_ayer(dia=dia)
    eventos = []
    for e in evs:
        start = e.get("start")
        todo = bool(e.get("todo_el_dia"))
        hora = tx.CAL_TODO_EL_DIA if todo else formatear_hora(
            start.isoformat() if hasattr(start, "isoformat") else str(start or "")
        )
        eventos.append({
            "titulo": e.get("titulo") or tx.EVENTO,
            "hora": hora,
            "lugar": e.get("lugar") or "",
            "enlace": e.get("enlace") or "",
            "cuando": agenda.en_cuanto(start, ahora=t, end=e.get("end")) if not todo else tx.TODO_EL_DIA_MIN,
            "todo_el_dia": todo,
            "start": start,
            "end": e.get("end"),
        })
    tareas_out = []
    for it in pend:
        tareas_out.append({
            "uid": it.get("uid"),
            "texto": it.get("texto") or "",
            "responsable": it.get("responsable") or "",
            "vencimiento": tareas.etiqueta_vencimiento(it.get("vencimiento"), hoy=dia),
            "origen": it.get("origen") or "",
            "hecha": 0,
        })
    return {
        "saludo": saludo(t),
        "fecha": fecha_larga(dia),
        "dia": dia.isoformat(),
        "eventos": eventos,
        "tareas": tareas_out,
        "tareas_hechas": hechas,
        "inbox": inbox,
        "gasto_ayer": ayer,
    }


def _local(dt, t):
    try:
        return dt.astimezone(t.tzinfo)
    except Exception:
        return dt


def evento_vivo(eventos, ahora=None):
    """Evento en curso o el próximo con hora: {titulo, estado, restante_s, frac}."""
    t = _ahora(ahora)
    prox = None
    for e in eventos or []:
        if e.get("todo_el_dia"):
            continue
        s, fin = e.get("start"), e.get("end")
        if s is None or not hasattr(s, "isoformat"):
            continue
        s = _local(s, t)
        if fin is not None and hasattr(fin, "isoformat"):
            fin = _local(fin, t)
            if s <= t < fin:
                total = max(1.0, (fin - s).total_seconds())
                return {
                    "titulo": e.get("titulo") or tx.EVENTO, "estado": "en_curso",
                    "restante_s": (fin - t).total_seconds(),
                    "frac": min(1.0, max(0.0, (t - s).total_seconds() / total)),
                }
        if s > t and (prox is None or s < prox[0]):
            prox = (s, e)
    if prox is None:
        return None
    s, e = prox
    return {
        "titulo": e.get("titulo") or tx.EVENTO, "estado": "proximo",
        "restante_s": (s - t).total_seconds(), "frac": 0.0,
    }


def texto_restante(seg):
    """'1 h 54 min', '42 min', 'menos de 1 min'."""
    mins = int(seg // 60)
    if mins <= 0:
        return tx.MENOS_DE_1_MIN
    h, m = divmod(mins, 60)
    if h and m:
        return f"{h} h {m} min"
    return f"{h} h" if h else f"{m} min"


_EMOJI = re.compile("[\U0001F000-\U0001FFFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]")


def sin_emoji(t):
    """Sin emojis en nada de Lexa (títulos de eventos y tareas incluidos)."""
    return re.sub(r"[ \t]{2,}", " ", _EMOJI.sub("", str(t or ""))).strip()


def como_texto_corto(d=None, ahora=None, max_tareas=3):
    """Versión para la tarjeta: solo la fecha y lo que hay; sin saludo, vacíos, inbox vacío ni gasto."""
    d = d if d is not None else armar(ahora=ahora)
    lineas = [d["fecha"]]
    if d["eventos"]:
        lineas.append("")
        for e in d["eventos"]:
            ped = f"{e['hora']}  {sin_emoji(e['titulo'])}"
            if e.get("cuando"):
                ped += f"  ·  {e['cuando']}"
            lineas.append(ped)
    if d["tareas"]:
        lineas.append("")
        for t in d["tareas"][:max_tareas]:
            lineas.append(f"- {sin_emoji(t['texto'])}")
        resto = len(d["tareas"]) - max_tareas
        if resto > 0:
            lineas.append(tx.Y_N_MAS.format(n=resto))
    if d["inbox"]:
        lineas.append("")
        lineas.append(tx.inbox_nuevas(len(d["inbox"])))
    return "\n".join(lineas).rstrip() + "\n"


def como_texto(d=None, ahora=None):
    from flow_lexa import textos as tx
    d = d if d is not None else armar(ahora=ahora)
    lineas = [f"{d['saludo']} · {d['fecha']}", ""]
    lineas.append(tx.HOY_AGENDA)
    if d["eventos"]:
        for e in d["eventos"]:
            ped = f"{e['hora']}  {sin_emoji(e['titulo'])}"
            if e.get("lugar"):
                ped += f" · {e['lugar']}"
            if e.get("cuando"):
                ped += f"  ({e['cuando']})"
            lineas.append(ped)
    else:
        lineas.append(tx.HOY_VACIO_AGENDA)
    lineas.append("")
    lineas.append(tx.HOY_TAREAS)
    if d["tareas"]:
        for t in d["tareas"]:
            extra = []
            if t.get("vencimiento"):
                extra.append(t["vencimiento"])
            if t.get("responsable"):
                extra.append(t["responsable"])
            suf = (" · " + " · ".join(extra)) if extra else ""
            lineas.append(f"- {sin_emoji(t['texto'])}{suf}")
    else:
        lineas.append(f"- {tx.HOY_VACIO_TAREAS}")
    lineas.append("")
    lineas.append(tx.HOY_INBOX)
    if d["inbox"]:
        for n in d["inbox"]:
            lineas.append(f"- {n['titulo']}")
    else:
        lineas.append(f"- {tx.HOY_VACIO_INBOX}")
    lineas.append("")
    usd = formatear_usd(d["gasto_ayer"]["usd"])
    lineas.append(tx.HOY_GASTO_AYER.format(usd=usd))
    return "\n".join(lineas).rstrip() + "\n"


def voz_hablar_cmd():
    env = os.environ.get("FLOW_LEXA_VOZ_HABLAR")
    if env:
        return Path(env)
    return Path.home() / ".local" / "bin" / "voz-hablar"


def _mails_cache():
    return data_dir() / "mails-dia.json"


def mails_del_dia(refrescar=False):
    """Resumen de los mails o None si no se pudo. Solo se llama cuando la persona pide leer el día.
    Lento (15 s) y gasta del plan: fuera del hilo de la interfaz, y se reutiliza por 2 horas."""
    ruta = _mails_cache()
    if not refrescar:
        try:
            d = json.loads(ruta.read_text(encoding="utf-8"))
            if 0 <= time.time() - float(d["ts"]) < MAILS_VIGENCIA_S and d["texto"]:
                return d["texto"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    binario = Path(os.environ.get("FLOW_LEXA_VOZ_MAILS") or Path.home() / ".local" / "bin" / "voz-mails-dia")
    try:
        r = subprocess.run([str(binario)], capture_output=True, text=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    texto = (r.stdout or "").strip()
    if r.returncode != 0 or not texto:
        return None
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"ts": time.time(), "texto": texto}, f, ensure_ascii=False)
    return texto


def noticias_del_dia(refrescar=False):
    """Hasta 3 titulares, sin IA y sin datos personales. Lista vacía si no hay red."""
    ruta = data_dir() / "noticias-dia.json"
    if not refrescar:
        try:
            d = json.loads(ruta.read_text(encoding="utf-8"))
            if 0 <= time.time() - float(d["ts"]) < MAILS_VIGENCIA_S and d["titulos"]:
                return d["titulos"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    try:
        with urllib.request.urlopen(os.environ.get("FLOW_LEXA_NOTICIAS_URL") or NOTICIAS_URL, timeout=8) as r:
            raiz = ElementTree.fromstring(r.read())
    except (OSError, ValueError, ElementTree.ParseError):
        return []
    # Google News termina cada título con " - Medio": se saca para leerlo en voz alta.
    titulos = [t.text.rsplit(" - ", 1)[0].strip() for t in raiz.findall("./channel/item/title") if t.text][:3]
    if titulos:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps({"ts": time.time(), "titulos": titulos}, ensure_ascii=False), encoding="utf-8")
    return titulos


def texto_completo(ahora=None):
    """Lo que se lee cuando la persona lo pide: el día, sus mails y las noticias."""
    from flow_lexa import textos as tx
    partes = [como_texto(ahora=ahora).rstrip(), f"{tx.HOY_MAILS}\n{mails_del_dia() or tx.HOY_MAILS_ERROR}"]
    noticias = noticias_del_dia()
    if noticias:
        partes.append(tx.HOY_NOTICIAS + "\n" + "\n".join(f"{t}." for t in noticias))
    return "\n\n".join(partes) + "\n"


def leer_en_voz(texto=None, ahora=None):
    """Usa ~/.local/bin/voz-hablar si existe. False si no."""
    texto = texto if texto is not None else como_texto(ahora=ahora)
    if _hablar is not None:
        return bool(_hablar(texto))
    if es_test() and not os.environ.get("FLOW_LEXA_HABLAR_REAL"):
        return False
    binario = voz_hablar_cmd()
    if not binario.is_file() or not os.access(binario, os.X_OK):
        return False
    try:
        r = subprocess.run(
            [str(binario), texto[:MAX_VOZ]],
            capture_output=True, text=True, timeout=240, check=False,
            env={**os.environ, "VOZ_HABLAR_MAX": str(MAX_VOZ)},
        )
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def cmd_hoy(argv=None):
    print(como_texto(), end="")
    return 0
