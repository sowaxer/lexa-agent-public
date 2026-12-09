"""Lexa: estado barato (sin grabar), log de órdenes, modo charla. Solo lectura."""
import signal
import json
import os
import re
import unicodedata
import shutil
import subprocess
import time
from collections import Counter
from datetime import timedelta
from pathlib import Path

from flow_lexa.paths import (
    aprendidas_path,
    busquedas_count_path,
    charla_historial_path,
    es_test,
    home_login,
    hoy as fecha_hoy,
    modo_charla_lock,
    modo_charla_pid_path,
    recording_status_path,
    voz_config,
    voz_log,
    voz_pid_path,
)
from flow_lexa.util import truncar
from flow_lexa import textos as tx

N_ORDENES = 12
TOPE_BUSQUEDAS = 300
AVISO_BUSQUEDAS = 240
# Resultado que es una orden (no "workspace 2").
_TIPO = re.compile(
    r"^(OK(?:-IA|-APR|-CHARLA)?|NOMATCH|CHARLA|WHISPER-ES|NOLATINO|"
    r"NOESCUCHE|BLOQUEADO-CHARLA|CORTESIA|SIN-ORDEN)(?:\s*\([^)]+\))?(?::\s*(.*))?$"
)
_MAIL = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.IGNORECASE)
_OK = ("OK", "OK-IA", "OK-APR", "OK-CHARLA")
_IA = ("OK-IA",)
_LOCAL = ("OK", "OK-APR")
_VERBOS = {
    "abrir": tx.VERBO_ABRIR, "abri": tx.VERBO_ABRIR, "abre": tx.VERBO_ABRIR, "abri youtube": tx.VERBO_ABRIR,
    "poner": tx.VERBO_PONER, "pone": tx.VERBO_PONER, "poné": tx.VERBO_PONER,
    "buscar": tx.VERBO_BUSCAR, "busca": tx.VERBO_BUSCAR, "buscá": tx.VERBO_BUSCAR,
    "cerrar": tx.VERBO_CERRAR, "cierra": tx.VERBO_CERRAR, "cerrá": tx.VERBO_CERRAR,
    "mandar": tx.VERBO_MANDAR, "manda": tx.VERBO_MANDAR,
}
_PROPIOS = {
    "youtube": "YouTube", "gmail": "Gmail", "spotify": "Spotify",
    "chrome": "Chrome", "discord": "Discord",
}

ATAJOS = (
    ("Copilot", tx.DICTADO_TIPO),
    (tx.AT_DOBLE_TOQUE, tx.MANOS_LIBRES),
    ("Esc", tx.BTN_CANCELAR),
    ("F12", tx.VENTANA),
    ("SUPER+SHIFT+C", tx.AT_MODO_COMANDO),
    ("SUPER+SHIFT+H", tx.AT_HISTORIAL_CORTO),
)

FILTROS = (
    ("todas", tx.NOTAS_FILTRO_TODAS),
    ("OK", "OK"),
    ("OK-IA", tx.IA),
    ("OK-APR", tx.FILTRO_APRENDIDO),
    ("NOMATCH", tx.NO_ENTENDI),
    ("CHARLA", tx.CHARLA),
)


def _pid_vivo(path):
    try:
        bruto = Path(path).read_text(encoding="utf-8", errors="replace").strip()
        pid = int(bruto.split()[0])
    except (OSError, ValueError, IndexError):
        return False
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def dictado_escuchando():
    """True si hyprwhspr marca grabando. No graba ni toca el micrófono."""
    try:
        t = recording_status_path().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return t.strip().lower() in ("true", "1", "yes", "grabando")


_HYPR_CACHE = [-100.0, False]


def hyprwhspr_activo():
    """True si el servicio de dictado está activo. No graba. En tests, env."""
    env = os.environ.get("FLOW_LEXA_HYPRWHSPR_ACTIVO")
    if env is not None and str(env).strip() != "":
        return str(env).strip().lower() in ("1", "true", "yes", "on", "active")
    if es_test():
        return False
    # Se consulta cada 400 ms desde la UI: un subprocess por tick traba GTK. Caché 5 s.
    ahora = time.monotonic()
    c = _HYPR_CACHE
    if ahora - c[0] < 5.0:
        return c[1]
    try:
        r = subprocess.run(
            ["systemctl", "--user", "is-active", "hyprwhspr"],
            capture_output=True, text=True, timeout=1, check=False,
        )
        val = (r.stdout or "").strip() == "active"
    except (OSError, subprocess.SubprocessError):
        val = False
    c[0], c[1] = ahora, val
    return val


def microfono_disponible():
    """Hay placa de sonido. No abre el micrófono."""
    env = os.environ.get("FLOW_LEXA_MIC_OK")
    if env is not None and str(env).strip() != "":
        return str(env).strip().lower() in ("1", "true", "yes", "on")
    if es_test():
        return False
    try:
        t = Path("/proc/asound/cards").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return Path("/dev/snd").exists()
    return bool(t.strip()) and "no such" not in t.lower()


def modo_charla_corriendo():
    """Lee el lock/pid de modo charla. No arranca nada."""
    return _pid_vivo(modo_charla_lock()) or _pid_vivo(modo_charla_pid_path())


def parar_modo_charla():
    """Le pide a voz-modo-charla que termine (el mismo TERM que le manda F12)."""
    try:
        os.kill(int(modo_charla_pid_path().read_text().strip()), signal.SIGTERM)
        return True
    except (OSError, ValueError):
        return False


def modo_charla_cmd():
    """Ejecutable de modo charla, o None. En tests nunca el binario real."""
    env = (os.environ.get("FLOW_LEXA_MODO_CHARLA") or "").strip()
    if env:
        p = Path(env)
        if p.is_file() and os.access(p, os.X_OK):
            return p
        return None
    if es_test():
        return None
    candidatos = [
        Path.home() / ".local" / "bin" / "voz-modo-charla",
        home_login() / ".local" / "bin" / "voz-modo-charla",
    ]
    root = (os.environ.get("LEXA_AGENT_ROOT") or "").strip()
    if root:
        candidatos.append(Path(root) / "voice" / "bin" / "voz-modo-charla")
    # Monorepo: app/flow_lexa → ../../voice/bin
    candidatos.append(Path(__file__).resolve().parents[2] / "voice" / "bin" / "voz-modo-charla")
    candidatos = tuple(candidatos)
    vistos = set()
    for c in candidatos:
        try:
            r = c.resolve()
        except OSError:
            r = c
        if r in vistos:
            continue
        vistos.add(r)
        if c.is_file() and os.access(c, os.X_OK):
            return c
    return None


def modo_charla_motivo():
    """Por qué el botón está apagado, o ''."""
    if modo_charla_cmd() is not None:
        return ""
    return (
        tx.CHARLA_NO_INSTALADA_DET
    )


def voz_cmd():
    """Ejecutable `voz` (F12). En tests nunca el binario real."""
    env = (os.environ.get("FLOW_LEXA_VOZ") or "").strip()
    if env:
        p = Path(env)
        if p.is_file() and os.access(p, os.X_OK):
            return p
        return None
    if es_test():
        return None
    import shutil
    which = shutil.which("voz")
    candidatos = []
    if which:
        candidatos.append(Path(which))
    candidatos.extend([
        Path.home() / ".local" / "bin" / "voz",
        home_login() / ".local" / "bin" / "voz",
    ])
    root = (os.environ.get("LEXA_AGENT_ROOT") or "").strip()
    if root:
        candidatos.append(Path(root) / "voice" / "bin" / "voz")
    candidatos.append(Path(__file__).resolve().parents[2] / "voice" / "bin" / "voz")
    vistos = set()
    for c in candidatos:
        try:
            r = c.resolve()
        except OSError:
            r = c
        if r in vistos:
            continue
        vistos.add(r)
        if c.is_file() and os.access(c, os.X_OK):
            return c
    return None


def iniciar_escucha():
    """Mismo mecanismo que el atajo F12: `voz --f12`. No bloquea."""
    cmd = voz_cmd()
    if cmd is None:
        return False, tx.VOZ_NO_INSTALADA
    try:
        subprocess.Popen(
            [str(cmd), "--f12"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return True, ""


def iniciar_dictado():
    """Prende/apaga el dictado (mismo mecanismo que Super+Alt+D: `voz-indicador`). No bloquea."""
    cmd = _buscar_cmd("voz-indicador", "FLOW_LEXA_INDICADOR")
    if cmd is None:
        return False, tx.VOZ_NO_INSTALADA
    try:
        subprocess.Popen([str(cmd)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return True, ""


def _buscar_cmd(nombre, env_var):
    """Ejecutable de un script de voz, o None. En tests nunca el binario real."""
    env = (os.environ.get(env_var) or "").strip()
    if env:
        p = Path(env)
        if p.is_file() and os.access(p, os.X_OK):
            return p
        return None
    if es_test():
        return None
    which = shutil.which(nombre)
    candidatos = []
    if which:
        candidatos.append(Path(which))
    candidatos.extend((
        Path.home() / ".local" / "bin" / nombre,
        home_login() / ".local" / "bin" / nombre,
    ))
    root = (os.environ.get("LEXA_AGENT_ROOT") or "").strip()
    if root:
        candidatos.append(Path(root) / "voice" / "bin" / nombre)
    candidatos.append(Path(__file__).resolve().parents[2] / "voice" / "bin" / nombre)
    vistos = set()
    for c in candidatos:
        try:
            r = c.resolve()
        except OSError:
            r = c
        if r in vistos:
            continue
        vistos.add(r)
        if c.is_file() and os.access(c, os.X_OK):
            return c
    return None


def voz_olvidar_cmd():
    """Ejecutable de voz-olvidar, o None."""
    return _buscar_cmd("voz-olvidar", "FLOW_LEXA_VOZ_OLVIDAR")


def voz_aprender_cmd():
    """Ejecutable de voz-aprender, o None."""
    return _buscar_cmd("voz-aprender", "FLOW_LEXA_VOZ_APRENDER")


def estado():
    """Estado real y barato: Lexa, hyprwhspr, mic, modo charla. No graba.

    Misma fuente que la píldora: flow_lexa.modo_audio (tras sync de PIDs externos).
    """
    hw = hyprwhspr_activo()
    mic = microfono_disponible()
    charla = modo_charla_corriendo()
    escuchando_d = dictado_escuchando()
    escuchando_l = _pid_vivo(voz_pid_path())
    try:
        from flow_lexa import modo_audio
        modo_audio.sync_desde_externos()
        uni = modo_audio.resumen_ui()
    except Exception:
        uni = {"clave": "inactivo", "texto": "", "partes": []}
    partes = list(uni.get("partes") or [])
    if partes:
        texto = uni.get("texto") or " · ".join(partes)
        if any("pensando" in (p or "").lower() for p in partes):
            clave = "pensando"
        else:
            clave = "escuchando"
    elif escuchando_d:
        clave, texto = "escuchando", tx.ESTADO_DICTANDO
    elif escuchando_l:
        clave, texto = "escuchando", tx.ESTADO_ESCUCHANDO
    elif charla:
        clave, texto = "escuchando", tx.EN_MODO_CHARLA
    else:
        local = Path.home() / ".local" / "bin" / "voz"
        real = home_login() / ".local" / "bin" / "voz"
        if modo_charla_cmd() is not None or (
            (not es_test()) and (local.is_file() or real.is_file())
        ):
            clave, texto = "activo", tx.LEXA_LISTA
        else:
            clave, texto = "inactivo", tx.LEXA_NO_INSTALADA
    dictado_txt = tx.HW_ACTIVO if hw else tx.HW_APAGADO
    mic_txt = tx.MIC_LISTO if mic else tx.MIC_NO_DETECTADO
    charla_txt = tx.CHARLA_CORRIENDO if charla else tx.CHARLA_APAGADO
    return {
        "clave": clave,
        "texto": texto,
        "hyprwhspr": hw,
        "microfono": mic,
        "charla": charla,
        "dictado_txt": dictado_txt,
        "mic_txt": mic_txt,
        "charla_txt": charla_txt,
        "modos": partes,
        "lineas": (
            texto,
            f"Dictado: {dictado_txt} · {mic_txt}",
            f"Modo charla: {charla_txt}",
        ),
    }


def _es_mail_redactado(frase, resultado):
    f, r = (frase or "").lower(), (resultado or "").lower()
    if "mailto:" in r or "voz-accion mail" in r:
        return True
    if _MAIL.search(resultado or ""):
        return True
    if "diciendo" in f and any(w in f for w in ("mail", "correo", "e-mail", "email")):
        return True
    if "mandale un mail" in f or "manda un mail" in f or "enviar un mail" in f:
        return True
    return False


def _es_documento(frase, resultado):
    f, r = (frase or "").lower(), (resultado or "").lower()
    if "voz-accion documento" in r or "voz-accion doc" in r:
        return True
    if "documento" in f or "odt" in f:
        return True
    return False


def _humanizar(dato):
    s = " ".join((dato or "").split())
    if not s:
        return ""
    partes = s.split()
    v0 = partes[0].lower().replace("í", "i").replace("á", "a").replace("é", "e")
    verbo = _VERBOS.get(partes[0].lower()) or _VERBOS.get(v0)
    rest = partes[1:] if verbo else partes
    out = [verbo] if verbo else []
    for p in rest:
        key = p.lower()
        out.append(_PROPIOS.get(key, p[:1].upper() + p[1:] if not out else p))
    if not verbo and out:
        out[0] = out[0][:1].upper() + out[0][1:]
    return " ".join(out)


def _etiqueta_tipo(tipo):
    return {
        "OK-IA": tx.IA,
        "OK-APR": tx.APRENDIDO_MIN,
        "OK-CHARLA": tx.CHARLA_MIN,
        "OK": "",
        "NOMATCH": tx.NO_ENTENDI,
        "CHARLA": tx.CHARLA,
        "CORTESIA": tx.ETQ_CORTESIA,
        "SIN-ORDEN": tx.ETQ_SIN_ORDEN,
        "NOESCUCHE": tx.ETQ_NO_ESCUCHE,
        "NOLATINO": tx.ETQ_NO_LATINO,
        "WHISPER-ES": "Whisper",
        "BLOQUEADO-CHARLA": tx.ETQ_BLOQUEADO,
    }.get(tipo or "", tipo or "—")


def resultado_legible(frase, resultado, tipo=None, dato=None):
    """OK-IA: abrir youtube → 'Abrí YouTube · IA'. Mail/doc sin cuerpo."""
    resultado = (resultado or "").strip()
    frase = frase or ""
    if tipo is None or dato is None:
        m = _TIPO.match(resultado)
        tipo = m.group(1) if m else (resultado.split(":", 1)[0].strip() or "—")
        dato = (m.group(2) or "").strip() if m else ""
    if _es_mail_redactado(frase, resultado):
        return tx.MAIL_REDACTADO
    if _es_documento(frase, resultado):
        return tx.DOC_NUEVO
    sufijo = _etiqueta_tipo(tipo)
    if tipo in ("NOMATCH", "NOESCUCHE", "NOLATINO", "CHARLA",
                "WHISPER-ES", "BLOQUEADO-CHARLA", "CORTESIA", "SIN-ORDEN"):
        return sufijo or tipo
    accion = _humanizar(dato) or _humanizar(frase)
    if not accion:
        return sufijo or tipo or "—"
    if sufijo and tipo != "OK":
        return f"{accion} · {sufijo}"
    return accion


def _parsear_linea(line, dia):
    line = (line or "").strip()
    if not line or " | " not in line:
        return None
    campos = line.split(" | ")
    if len(campos) < 3:
        return None
    fecha = campos[0].strip()
    m = _TIPO.match(campos[-1].strip())
    if not m:
        return None
    frase = " | ".join(campos[1:-1]).strip()
    resultado = campos[-1].strip()
    tipo = m.group(1)
    dato = (m.group(2) or "").strip()
    return {
        "fecha": fecha,
        "frase": frase,
        "resultado": resultado_legible(frase, resultado, tipo, dato),
        "resultado_crudo": resultado,
        "tipo": tipo,
        "dato": dato,
        "hoy": fecha.startswith(dia),
        "sensible": _es_mail_redactado(frase, resultado) or _es_documento(frase, resultado),
    }


def _dia_iso(dia):
    if dia is None:
        return fecha_hoy().isoformat()
    if hasattr(dia, "isoformat"):
        return dia.isoformat()
    return str(dia)[:10]


_CACHE_TODAS = {}


def _leer_todas(path=None, dia=None):
    """El log se relee solo si cambió: la página lo pide unas 12 veces al armarse."""
    ruta = Path(path or voz_log())
    dia = _dia_iso(dia)
    try:
        st = ruta.stat()
    except OSError:
        return []
    clave = (str(ruta), st.st_mtime_ns, st.st_size, dia)
    if _CACHE_TODAS.get("clave") == clave:
        return [dict(o) for o in _CACHE_TODAS["filas"]]
    try:
        lineas = ruta.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lineas:
        o = _parsear_linea(line, dia)
        if o:
            out.append(o)
    out.sort(key=lambda o: o.get("fecha") or "", reverse=True)
    _CACHE_TODAS.update(clave=clave, filas=out)
    return [dict(o) for o in out]


def leer_ordenes(path=None, n=N_ORDENES, dia=None, filtro=None):
    """Últimas n órdenes. filtro=tipo o 'todas'/None."""
    out = _leer_todas(path=path, dia=dia)
    if filtro and filtro not in ("todas", "", "*"):
        out = [o for o in out if o.get("tipo") == filtro]
    return out[: max(1, int(n or N_ORDENES))]


def ordenes_hoy(path=None, dia=None):
    """Órdenes que Lexa ejecutó hoy: no cuenta las que no entendió ni la charla."""
    dia = _dia_iso(dia)
    return sum(1 for o in _leer_todas(path=path, dia=dia) if o.get("hoy") and o["tipo"] in _OK)


def kpis(path=None, dia=None):
    """Órdenes hoy/mes, % resueltas, % local vs IA."""
    dia = _dia_iso(dia)
    mes = dia[:7]
    todas = _leer_todas(path=path, dia=dia)
    hoy_l = [o for o in todas if (o.get("fecha") or "").startswith(dia)]
    mes_l = [o for o in todas if (o.get("fecha") or "").startswith(mes)]

    def _pct(grupo):
        grupo = [o for o in grupo if o["tipo"] not in ("CORTESIA", "SIN-ORDEN")]
        if not grupo:
            return 0, 0, 0
        ok = sum(1 for o in grupo if o["tipo"] in _OK)
        local = sum(1 for o in grupo if o["tipo"] in _LOCAL)
        ia = sum(1 for o in grupo if o["tipo"] in _IA)
        n = len(grupo)
        return (
            int(round(100.0 * ok / n)),
            int(round(100.0 * local / n)),
            int(round(100.0 * ia / n)),
        )

    res_h, loc_h, ia_h = _pct(hoy_l)
    res_m, loc_m, ia_m = _pct(mes_l)
    return {
        "hoy": sum(1 for o in hoy_l if o["tipo"] in _OK),
        "mes": sum(1 for o in mes_l if o["tipo"] in _OK),
        "resueltas_hoy": res_h,
        "local_hoy": loc_h,
        "ia_hoy": ia_h,
        "resueltas_mes": res_m,
        "local_mes": loc_m,
        "ia_mes": ia_m,
    }


def ordenes_por_dia(path=None, n=14, dia=None):
    """[[iso, count], ...] viejo → nuevo, últimos n días."""
    dia_d = dia or fecha_hoy()
    if hasattr(dia_d, "isoformat"):
        d0 = dia_d
    else:
        import datetime
        d0 = datetime.date.fromisoformat(str(dia_d)[:10])
    todas = _leer_todas(path=path, dia=d0.isoformat())
    conteo = Counter((o.get("fecha") or "")[:10] for o in todas if o["tipo"] in _OK)
    out = []
    for i in range(n - 1, -1, -1):
        iso = (d0 - timedelta(days=i)).isoformat()
        out.append([iso, int(conteo.get(iso, 0))])
    return out


def datetime_date(iso):
    import datetime
    return datetime.date.fromisoformat(iso)


def acierto_por_semana(n=8, min_n=5, path=None, dia=None):
    """[{'lunes': iso, 'pct': int, 'n': int}, ...] viejo → nuevo; solo semanas con al menos min_n órdenes."""
    dia_d = dia or fecha_hoy()
    if not hasattr(dia_d, "isoformat"):
        import datetime
        dia_d = datetime.date.fromisoformat(str(dia_d)[:10])
    lunes0 = dia_d - timedelta(days=dia_d.weekday())
    grupos = {}
    for o in _leer_todas(path=path, dia=dia_d.isoformat()):
        f = (o.get("fecha") or "")[:10]
        try:
            d = datetime_date(f)
        except ValueError:
            continue
        lun = d - timedelta(days=d.weekday())
        if lun > lunes0 or (lunes0 - lun).days >= 7 * int(n):
            continue
        g = grupos.setdefault(lun, [0, 0])
        g[1] += 1
        if o["tipo"] in _OK:
            g[0] += 1
    return [
        {"lunes": lun.isoformat(), "pct": int(round(100.0 * ok / tot)), "n": tot}
        for lun, (ok, tot) in sorted(grupos.items())
        if tot >= int(min_n)
    ]


def resolucion_mes(path=None, dia=None):
    """Cuántas órdenes del mes: local, ia, charla, fallo (cuentas)."""
    dia_s = _dia_iso(dia)
    mes = dia_s[:7]
    cuenta = {"local": 0, "ia": 0, "charla": 0, "fallo": 0}
    for o in _leer_todas(path=path, dia=dia_s):
        if not (o.get("fecha") or "").startswith(mes):
            continue
        t = o["tipo"]
        if t in _IA:
            cuenta["ia"] += 1
        elif t in _LOCAL:
            cuenta["local"] += 1
        elif t in ("OK-CHARLA", "CHARLA"):
            cuenta["charla"] += 1
        else:
            cuenta["fallo"] += 1
    return cuenta


def top_pedidos(path=None, n=8, dia=None):
    """Lo que más pedís: top n frases/comandos agrupados (este mes)."""
    dia_s = (dia or fecha_hoy()).isoformat()
    mes = dia_s[:7]
    conteo = Counter()
    for o in _leer_todas(path=path, dia=dia_s):
        if not (o.get("fecha") or "").startswith(mes):
            continue
        if o["tipo"] not in _OK:
            continue
        if o.get("sensible"):
            continue
        clave = " ".join((o.get("dato") or o.get("frase") or "").lower().split())
        if not clave:
            continue
        for parte in re.split(r"\s*,\s*|\s+y\s+|\s+después\s+", clave):
            parte = parte.strip()
            if parte:
                conteo[parte] += 1
    out = []
    for frase, c in conteo.most_common(max(1, int(n or 8))):
        out.append({"frase": _humanizar(frase) or frase, "n": c, "clave": frase})
    return out


def por_hora_mes(path=None, dia=None):
    """24 enteros: órdenes de este mes por hora del día."""
    mes = _dia_iso(dia)[:7]
    horas = [0] * 24
    for o in _leer_todas(path=path, dia=dia):
        f = o.get("fecha") or ""
        if f.startswith(mes) and len(f) >= 13 and f[11:13].isdigit():
            horas[int(f[11:13]) % 24] += 1
    return horas


_CORTESIA = re.compile(
    r"^(?:(?:lexa|alexa)\s+)?(?:(?:muchas |mil )?gracias|chau|chao|adios|hola|buenas|hasta luego|"
    r"nos vemos|buen dia|buenos dias|buenas tardes|buenas noches|perdon|disculpa|thanks|thank you|bye)"
    r"(?:\s+(?:lexa|alexa))?$"
)


def _sin_acentos(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def _repaso_cmd():
    return _buscar_cmd("voz-repaso", "FLOW_LEXA_VOZ_REPASO")


def repaso_cambios(n=5):
    """Últimos cambios que hizo el repaso nocturno y siguen vigentes."""
    cmd = _repaso_cmd()
    if cmd is None:
        return []
    try:
        r = subprocess.run([str(cmd), "lista"], capture_output=True, text=True, timeout=20, check=False)
        filas = json.loads(r.stdout or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    return [f for f in reversed(filas) if not f.get("deshecho")][:n]


def repaso_deshacer(cid):
    cmd = _repaso_cmd()
    if cmd is None:
        return False
    try:
        return subprocess.run([str(cmd), "deshacer", str(cid)], capture_output=True,
                              timeout=60, check=False).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def no_entendidas(n=5, path=None, dia=None):
    """Frases que Lexa no entendió este mes, las más repetidas primero."""
    mes = _dia_iso(dia)[:7]
    cuenta = Counter()
    original = {}
    for o in _leer_todas(path=path, dia=dia):
        if o["tipo"] != "NOMATCH" or o.get("sensible"):
            continue
        if not (o.get("fecha") or "").startswith(mes):
            continue
        frase = " ".join((o.get("frase") or "").split())
        clave = re.sub(r"[^\w\s]", "", frase.lower()).strip()
        if len(clave) < 3 or frase.startswith("[") or frase.lower().startswith("error"):
            continue
        if _CORTESIA.match(_sin_acentos(clave)):
            continue
        cuenta[clave] += 1
        original.setdefault(clave, frase)
    return [{"frase": original[k], "n": c} for k, c in cuenta.most_common(max(1, int(n)))]


def ensenar(mala, buena):
    """Suma 'mala' = 'buena' al diccionario vía voz-aprender. (ok, mensaje)."""
    cmd = voz_aprender_cmd()
    if cmd is None:
        return False, tx.APRENDER_NO_INSTALADO
    mala = " ".join((mala or "").split())
    buena = " ".join((buena or "").split())
    if not mala or not buena:
        return False, tx.ESCRIBI_QUE_QUERIAS2
    try:
        r = subprocess.run(
            [str(cmd), mala, buena], input="s\n", capture_output=True,
            text=True, timeout=120, check=False,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e) or tx.NO_PUDE_ENSENAR
    salida = (r.stdout or "").strip()
    if r.returncode != 0 or "No se suma" in salida:
        motivo = salida.splitlines()[-1] if salida else tx.NO_SE_PUDO_SUMAR
        if "rompe" in motivo:
            motivo = tx.NO_LA_SUME
        return False, motivo
    return True, tx.MSG_LEXA_APRENDIO


def mapa_calor(semanas=4, path=None, dia=None):
    """grid[7][24] de órdenes por día de la semana (lun=0) y hora, últimas `semanas`."""
    import datetime
    hoy = datetime.date.fromisoformat(_dia_iso(dia))
    desde = hoy - timedelta(days=7 * int(semanas) - 1)
    grid = [[0] * 24 for _ in range(7)]
    for o in _leer_todas(path=path, dia=dia):
        f = o.get("fecha") or ""
        if len(f) < 13 or not f[11:13].isdigit():
            continue
        try:
            d = datetime.date.fromisoformat(f[:10])
        except ValueError:
            continue
        if desde <= d <= hoy:
            grid[d.weekday()][int(f[11:13]) % 24] += 1
    return grid


def leer_aprendidas(path=None):
    """[{frase, etiquetas}] de aprendidas.txt. Solo lectura."""
    ruta = Path(path or aprendidas_path())
    try:
        lineas = ruta.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lineas:
        if "=>" not in line:
            continue
        frase, resto = line.split("=>", 1)
        etiquetas = []
        for p in resto.strip().split(" ;; "):
            if " = " in p:
                etiquetas.append(p.split(" = ", 1)[0].strip())
        out.append({"frase": frase.strip(), "etiquetas": etiquetas})
    return out


def olvidar(frase):
    """Borra UNA aprendida vía voz-olvidar. En tests solo el stub de env."""
    cmd = voz_olvidar_cmd()
    if cmd is None:
        return False, tx.OLVIDAR_NO_INSTALADO
    frase = " ".join((frase or "").split())
    if not frase:
        return False, tx.ELEGI_FRASE
    try:
        r = subprocess.run(
            [str(cmd), frase],
            timeout=8, check=False,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e) or tx.NO_PUDE_OLVIDAR_FRASE
    if r.returncode != 0:
        return False, tx.NO_ENCONTRE_FRASE
    return True, ""


def abrir_log():
    """Abre log.txt con xdg-open. En tests no abre nada."""
    ruta = voz_log()
    if es_test():
        return str(ruta)
    try:
        subprocess.Popen(
            ["xdg-open", str(ruta)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return None
    return str(ruta)


def leer_busquedas(path=None, uso_path=None, cfg_path=None, dia=None):
    """Búsquedas del mes contra el tope (300) y aviso (240)."""
    dia_s = (dia or fecha_hoy()).isoformat()
    mes = dia_s[:7]
    tope, aviso = TOPE_BUSQUEDAS, AVISO_BUSQUEDAS
    try:
        with open(cfg_path or voz_config(), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip()
                if k == "MAX_BUSQUEDAS":
                    try:
                        tope = int(v)
                    except ValueError:
                        pass
                elif k == "AVISO_BUSQUEDAS":
                    try:
                        aviso = int(v)
                    except ValueError:
                        pass
    except OSError:
        pass
    n = 0
    ruta = Path(path) if path else busquedas_count_path(dia or fecha_hoy())
    try:
        bruto = ruta.read_text(encoding="utf-8", errors="replace").strip()
        n = int(bruto.split()[0])
        if n < 0:
            n = 0
    except (OSError, ValueError, IndexError):
        n = 0
    return {
        "n": n,
        "tope": tope,
        "aviso": aviso,
        "mes": mes,
        "alerta": n >= aviso,
        "tope_lleno": n >= tope,
        "pct": int(round(100.0 * n / tope)) if tope else 0,
    }


