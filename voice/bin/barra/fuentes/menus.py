"""Datos de los menús (tanda 3): parsers puros + cargadores que llaman a los scripts locales por `correr` (se anota
en barra.log). Se cargan SOLO al abrir un menú (nada en segundo plano). Caché en archivo con TTL (Hoy/Calendario
5 min, Correo 15 min). Si una fuente falta o falla, el cargador devuelve None y el menú usa el fixture y lo dice.
Sin GTK."""
import calendar
import datetime
import json
import os
import re
import shutil
import time

from . import correr, existe
from .red import partir_terse
from .. import estado as E

BIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TTL = {"hoy": 300, "calendario": 300, "correo": 900}


def script(nombre):
    """Ruta de un script local: el de bin/ si existe, si no el del PATH, si no None."""
    p = os.path.join(BIN, nombre)
    if os.path.isfile(p) and os.access(p, os.X_OK):
        return p
    return shutil.which(nombre)


def ruta_cache(nombre, env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "voz", f"barra-{nombre}.json")


class Cache:
    """Caché en archivo {ts, datos}. `reloj` inyectable para pruebas."""

    def __init__(self, nombre, ttl=None, reloj=time.time, ruta=None):
        self.ruta, self.ttl, self.reloj = ruta or ruta_cache(nombre), ttl if ttl is not None else TTL.get(nombre, 300), reloj

    def leer(self, ignorar_ttl=False):
        try:
            with open(self.ruta, encoding="utf-8") as f:
                d = json.load(f)
            if ignorar_ttl or self.reloj() - float(d["ts"]) < self.ttl:
                return d["datos"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def guardar(self, datos):
        try:
            os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
            tmp = self.ruta + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"ts": self.reloj(), "datos": datos}, f, ensure_ascii=False)
            os.replace(tmp, self.ruta)
        except OSError:
            pass


# ------------------------------------------------------------------ fechas
def a_naive(iso):
    """ISO -> datetime sin zona en hora local (None si no se entiende)."""
    try:
        d = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.astimezone().replace(tzinfo=None) if d.tzinfo else d


def ahora_prueba():
    a, m, d, h, mi, _ = E.RELOJ_PRUEBA
    return datetime.datetime(a, m, d, h, mi)


def semanas(anio, mes):
    """Cuadrícula del mes, lunes primero: lista de semanas de 7 (día del mes o 0)."""
    return calendar.Calendar(0).monthdayscalendar(anio, mes)


def nombre_mes(mes):
    return ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
            "noviembre", "diciembre"][mes - 1]


def mes_mas(anio, mes, d):
    n = anio * 12 + (mes - 1) + d
    return n // 12, n % 12 + 1


def en_cuanto(inicio, ahora):
    """'en 36 min' / 'en 2 h 5 min' / 'ahora' / None si ya pasó."""
    mins = int((inicio - ahora).total_seconds() // 60)
    if mins < -1:
        return None
    if mins < 1:
        return "ahora"
    if mins < 60:
        return f"en {mins} min"
    h, r = divmod(mins, 60)
    return f"en {h} h" + (f" {r} min" if r else "") if h < 24 else f"en {h // 24} d"


def duracion_larga(horas):
    """3.2 -> '3 h 12 min'."""
    m = int(round(horas * 60))
    h, r = divmod(m, 60)
    return (f"{h} h" if h else "") + (" " if h and r else "") + (f"{r} min" if r or not h else "")


# ------------------------------------------------------------------ agenda / correo / clima / tareas
import re as _re
_EMOJI = _re.compile("[\U0001F000-\U0001FFFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]")


def sin_emoji(t):
    """El usuario no quiere emojis en la barra: se sacan de títulos de eventos, mails y textos."""
    return _re.sub(r"\s{2,}", " ", _EMOJI.sub("", str(t or ""))).strip()


def normalizar_eventos(data):
    """Lista o {'eventos': [...]} de `voz-agenda ... --json` -> [{titulo, ini (datetime), fin, hora, lugar, link}] por hora."""
    lst = data.get("eventos") if isinstance(data, dict) else data
    out = []
    for e in lst or []:
        if not isinstance(e, dict):
            continue
        ini = a_naive(e.get("inicio") or e.get("start") or "")
        fin = a_naive(e.get("fin") or e.get("end") or "")
        todo = bool(ini and ini.hour == 0 and ini.minute == 0 and (not fin or fin.hour == 0 and fin.minute == 0))
        out.append({"titulo": sin_emoji(e.get("titulo") or e.get("summary") or "evento"), "ini": ini, "fin": fin,
                    "hora": "" if (ini is None or todo) else f"{ini.hour:02d}:{ini.minute:02d}",
                    "lugar": e.get("lugar") or "", "link": e.get("link") or ""})
    out.sort(key=lambda e: e["ini"] or datetime.datetime.max)
    return out


def _json(salida):
    try:
        return json.loads(salida)
    except (ValueError, TypeError):
        return None


def _armar_hoy():
    """Clima, agenda y tareas EN PARALELO (antes uno tras otro: ~4 s). Cada pieza es None si su script falta o falla."""
    from concurrent.futures import ThreadPoolExecutor
    r = {"clima": None, "agenda": None, "tareas": None}
    pedidos = (("clima", "voz-clima", ["--json"]), ("agenda", "voz-agenda", ["hoy", "--json"]),
               ("tareas", "voz-tarea", ["lista", "--json"]))

    def uno(x):
        clave, nombre, args = x
        p = script(nombre)
        d = _json(correr([p] + args, timeout=40)) if p else None
        return clave, (d if isinstance(d, dict) and not d.get("error") else None)
    with ThreadPoolExecutor(max_workers=3) as ex:
        for clave, d in ex.map(uno, pedidos):
            r[clave] = d
    return r


def cargar_hoy(cache=None, ahora=None):
    """Hoy: clima + agenda + tareas. Con caché vencida se muestra lo último al instante y se refresca en segundo plano
    (solo tras abrir el menú; nunca de fondo sin que se pida)."""
    c = cache or Cache("hoy")
    hit = c.leer()
    if hit is not None:
        return hit
    viejo = c.leer(ignorar_ttl=True)
    if viejo is not None and any(viejo.values()):
        import threading

        def refrescar():
            r = _armar_hoy()
            if any(r.values()):
                c.guardar(r)
        threading.Thread(target=refrescar, daemon=True, name="hoy-refresco").start()
        return viejo
    r = _armar_hoy()
    if any(r.values()):
        c.guardar(r)
    return r


def cargar_mes(anio, mes, cache=None):
    c = cache or Cache(f"calendario-{anio}-{mes:02d}", TTL["calendario"])
    hit = c.leer()
    if hit is not None:
        return hit
    p = script("voz-agenda")
    d = _json(correr([p, "mes", f"{anio}-{mes:02d}", "--json"], timeout=40)) if p else None
    if isinstance(d, dict) and not d.get("error"):
        c.guardar(d)
        return d
    return None


def hay_correo():
    """Hay fuente de correo solo si la extensión local la aporta (voz_extension); sin ella el menú no consulta nada."""
    import voz_extension
    return voz_extension.gancho("consultar_lectura_externa") is not None


def cargar_correo(cache=None):
    """Correo: SOLO lanza voz-mails-dia si la caché tiene > 15 min (o no hay). Nunca en segundo plano."""
    if not hay_correo():
        return None
    c = cache or Cache("correo")
    hit = c.leer()
    if hit is not None:
        return hit
    p = script("voz-mails-dia")
    d = _json(correr([p, "--json"], timeout=150)) if p else None
    if isinstance(d, dict) and d.get("texto") is not None:
        if str(d["texto"]).lstrip().lower().startswith("no pude"):
            return d                         # es un error en prosa (ej. Gmail vencido): se muestra pero no se guarda en caché
        c.guardar(d)
        return d
    return c.leer(ignorar_ttl=True)          # sin red / cupo agotado: lo último que había


# ------------------------------------------------------------------ red
def parsear_wifi(salida):
    """`nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY dev wifi list` -> redes únicas (en uso primero, luego por señal)."""
    redes = {}
    for linea in (salida or "").splitlines():
        c = partir_terse(linea)
        if len(c) < 4 or not c[1].strip():
            continue
        try:
            sen = int(c[2])
        except ValueError:
            sen = 0
        r = {"ssid": c[1], "senal": sen, "seguridad": c[3].strip() not in ("", "--"), "en_uso": c[0].strip() == "*"}
        o = redes.get(c[1])
        if o is None or r["en_uso"] or (not o["en_uso"] and sen > o["senal"]):
            redes[c[1]] = r
    return sorted(redes.values(), key=lambda r: (not r["en_uso"], -r["senal"], r["ssid"].lower()))


def parsear_vpns(salida):
    """`nmcli -t -f NAME,TYPE,ACTIVE c show` -> [{nombre, activa}] solo de tipo vpn/wireguard."""
    out = []
    for linea in (salida or "").splitlines():
        c = partir_terse(linea)
        if len(c) >= 3 and c[1] in ("vpn", "wireguard"):
            out.append({"nombre": c[0], "activa": c[2] in ("yes", "sí", "si")})
    return out


def parsear_radio(salida):
    return (salida or "").strip() == "enabled"


def cargar_red():
    if not existe("nmcli"):
        return None
    from concurrent.futures import ThreadPoolExecutor
    cmds = (["nmcli", "radio", "wifi"],
            ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "no"],   # lista en caché: al instante
            ["nmcli", "-t", "-f", "NAME,TYPE,ACTIVE", "c", "show"])
    with ThreadPoolExecutor(max_workers=3) as ex:
        radio, redes, vpns = ex.map(lambda c: correr(c, timeout=12), cmds)
    return {"wifi_on": parsear_radio(radio), "redes": parsear_wifi(redes), "vpns": parsear_vpns(vpns)}


# ------------------------------------------------------------------ audio
_DISP = re.compile(r"^[\s│├└─]*(\*)?\s*(\d+)\.\s+(.+?)\s+\[vol:\s*([0-9.]+)(\s+MUTED)?\]\s*$")


def parsear_wpctl_status(salida):
    """`wpctl status` -> {'salidas': [...], 'entradas': [...]}, cada una {id, nombre, defecto, pct, mute}."""
    r, sec = {"salidas": [], "entradas": []}, None
    for linea in (salida or "").splitlines():
        t = linea.strip(" │├└─\t")
        if t in ("Sinks:", "Sources:"):
            sec = "salidas" if t == "Sinks:" else "entradas"
            continue
        if re.match(r"^[├└]─", linea.strip(" │\t")) and sec:
            sec = None
            continue
        m = _DISP.match(linea) if sec else None
        if m:
            r[sec].append({"id": int(m.group(2)), "nombre": m.group(3), "defecto": bool(m.group(1)),
                           "pct": int(round(float(m.group(4)) * 100)), "mute": bool(m.group(5))})
    return r


def cargar_audio():
    if not existe("wpctl"):
        return None
    d = parsear_wpctl_status(correr(["wpctl", "status"]))
    return d if d["salidas"] or d["entradas"] else None


# ------------------------------------------------------------------ batería
def parsear_upower(salida):
    """`upower -i .../DisplayDevice` -> {pct, estado, restante (texto), vatios}."""
    d = {}
    for linea in (salida or "").splitlines():
        if ":" in linea:
            k, v = linea.split(":", 1)
            d[k.strip()] = v.strip()
    try:
        pct = int(round(float(d.get("percentage", "").rstrip("%"))))
    except ValueError:
        return None
    est = d.get("state", "unknown")
    rest = ""
    for clave in ("time to empty", "time to full"):
        m = re.match(r"([0-9.,]+)\s*(hours?|minutes?|seconds?)", d.get(clave, ""))
        if m:
            n = float(m.group(1).replace(",", "."))
            rest = duracion_larga(n if m.group(2).startswith("hour") else n / 60 if m.group(2).startswith("min") else n / 3600)
    try:
        w = float(d.get("energy-rate", "0").split()[0].replace(",", "."))
    except (ValueError, IndexError):
        w = 0.0
    return {"pct": pct, "estado": est, "restante": rest, "vatios": w}


def ruta_hist_bateria(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "lexa", "bateria.jsonl")


def anotar_bateria(pct, cargando, ruta=None, ahora=None, tope=3000):
    """Historial propio: una línea {ts,pct,cargando} solo si cambió el porcentaje o el estado. Devuelve True si anotó."""
    ruta = ruta or ruta_hist_bateria()
    ahora = time.time() if ahora is None else ahora
    try:
        ult = leer_hist_bateria(ruta, 0, ahora=ahora + 1, solo_ultima=True)
        if ult and ult["pct"] == int(pct) and ult["cargando"] == bool(cargando):
            return False
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": int(ahora), "pct": int(pct), "cargando": bool(cargando)}) + "\n")
        os.chmod(ruta, 0o600)
        with open(ruta, encoding="utf-8") as f:
            lineas = f.readlines()
        if len(lineas) > tope:
            with open(ruta, "w", encoding="utf-8") as f:
                f.writelines(lineas[-tope // 2:])
        return True
    except OSError:
        return False


def leer_hist_bateria(ruta=None, horas=24, ahora=None, solo_ultima=False):
    ruta = ruta or ruta_hist_bateria()
    ahora = time.time() if ahora is None else ahora
    out = []
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                try:
                    d = json.loads(linea)
                    out.append({"ts": float(d["ts"]), "pct": int(d["pct"]), "cargando": bool(d.get("cargando"))})
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        return None if solo_ultima else []
    if solo_ultima:
        return out[-1] if out else None
    return [p for p in out if ahora - 3600 * horas <= p["ts"] <= ahora]


def parsear_hist_upower(salida):
    """`busctl ... GetHistory` -> [{ts, pct, cargando}] (estado 1 = cargando)."""
    t = (salida or "").split()
    if len(t) < 2 or not t[0].startswith("a("):
        return []
    out, v = [], t[2:]
    for i in range(0, len(v) - 2, 3):
        try:
            out.append({"ts": float(v[i]), "pct": int(round(float(v[i + 1]))), "cargando": v[i + 2] == "1"})
        except ValueError:
            continue
    return sorted(out, key=lambda p: p["ts"])


def leer_hist_upower(horas=24):
    """Historial de carga que UPower ya guarda (D-Bus, sin root): sirve desde el primer día, sin esperar al registro propio."""
    if not existe("busctl"):
        return []
    s = correr(["busctl", "--system", "call", "org.freedesktop.UPower", "/org/freedesktop/UPower/devices/battery_BAT0",
                "org.freedesktop.UPower.Device", "GetHistory", "suu", "charge", str(3600 * horas), "400"], timeout=4)
    return parsear_hist_upower(s)


NOMBRES_APP = (("zen", "Zen Browser"), ("firefox", "Navegador"), ("librewolf", "LibreWolf"), ("chromium", "Navegador"),
               ("chrome", "Navegador"), ("spotify", "Spotify"), ("hyprland", "Hyprland"),
               ("code", "Editor"), ("kitty", "Terminal"), ("foot", "Terminal"), ("alacritty", "Terminal"))


def top_apps(salida, n=3):
    """`ps -eo comm=,pcpu=` -> las n apps que más CPU usan, agrupadas por nombre legible: [{nombre, pct}] (pct = parte del
    total de las n mayores). Los scripts de Lexa se agrupan en 'Lexa (voz)'."""
    tot = {}
    for linea in (salida or "").splitlines():
        p = linea.rsplit(None, 1)
        if len(p) != 2:
            continue
        try:
            cpu = float(p[1].replace(",", "."))
        except ValueError:
            continue
        c = p[0].strip().lower()
        nombre = next((n_ for k, n_ in NOMBRES_APP if k in c), None)
        if nombre is None:
            nombre = "Lexa (voz)" if c.startswith(("voz", "python", "flow-lexa", "playerctl")) else None
        if nombre is None or c in ("ps", "kworker"):
            continue
        tot[nombre] = tot.get(nombre, 0.0) + cpu
    mayores = sorted(tot.items(), key=lambda kv: -kv[1])[:n]
    suma = sum(v for _, v in mayores) or 1.0
    return [{"nombre": k, "pct": max(1, int(round(100 * v / suma)))} for k, v in mayores if v > 0]


PERFILES = ("power-saver", "balanced", "performance")


def parsear_perfiles(salida):
    return [p for p in PERFILES if re.search(rf"^\s*\*?\s*{p}:", salida or "", re.M)]


def cargar_bateria():
    if not existe("upower"):
        return None
    d = parsear_upower(correr(["upower", "-i", "/org/freedesktop/UPower/devices/DisplayDevice"]))
    if not d:
        return None
    d["perfiles"] = parsear_perfiles(correr(["powerprofilesctl", "list"])) if existe("powerprofilesctl") else []
    d["perfil"] = correr(["powerprofilesctl", "get"]).strip() if d["perfiles"] else ""
    propio = leer_hist_bateria()
    d["historial"] = propio if len(propio) >= 12 else (leer_hist_upower() or propio)
    d["apps"] = top_apps(correr(["ps", "-eo", "comm=,pcpu=", "--sort=-pcpu"], timeout=3)) if existe("ps") else []
    return d


# ------------------------------------------------------------------ centro de control
def parsear_brillo(salida):
    """`brightnessctl -m` ('intel_backlight,backlight,12000,50%,24000') -> 50; None si no hay."""
    m = re.search(r",(\d+)%", salida or "")
    return int(m.group(1)) if m else None


def parsear_bt(salida):
    m = re.search(r"Powered:\s*(\w+)", salida or "")
    return None if not m else m.group(1) == "yes"


def parsear_ssid(salida):
    """`nmcli -t -f ACTIVE,SSID dev wifi` -> SSID de la red activa ('' si no hay)."""
    for linea in (salida or "").splitlines():
        c = partir_terse(linea)
        if len(c) >= 2 and c[0] in ("yes", "sí", "si") and c[1].strip():
            return c[1]
    return ""


def parsear_bt_conectado(salida):
    """`bluetoothctl devices Connected` ('Device AA:BB:CC:DD:EE:FF WH-1000XM4') -> nombre del primero ('' si ninguno)."""
    for linea in (salida or "").splitlines():
        m = re.match(r"^\s*Device\s+[0-9A-Fa-f:]{17}\s+(.+?)\s*$", linea)
        if m:
            return m.group(1)
    return ""


def parsear_ram_total(texto):
    """/proc/meminfo -> (usada, total) en GiB, o None."""
    v = {}
    for linea in (texto or "").splitlines():
        k, _, resto = linea.partition(":")
        if k in ("MemTotal", "MemAvailable"):
            try:
                v[k] = int(resto.split()[0])
            except (ValueError, IndexError):
                return None
    if len(v) < 2:
        return None
    return round((v["MemTotal"] - v["MemAvailable"]) / 1048576.0, 1), round(v["MemTotal"] / 1048576.0, 1)


def parsear_stat(texto):
    """Primera línea 'cpu ...' de /proc/stat -> (ocupado, total) en jiffies, o None."""
    for linea in (texto or "").splitlines():
        if linea.startswith("cpu "):
            n = [int(x) for x in linea.split()[1:] if x.isdigit()]
            if len(n) >= 4:
                ocioso = n[3] + (n[4] if len(n) > 4 else 0)
                return sum(n) - ocioso, sum(n)
    return None


def cpu_pct(a, b):
    """Dos lecturas de parsear_stat -> % de uso entre ambas (0..100) o None."""
    if not a or not b or b[1] <= a[1]:
        return None
    return int(round(100.0 * (b[0] - a[0]) / (b[1] - a[1])))


ZONAS_PREFERIDAS = ("x86_pkg_temp", "coretemp", "k10temp", "cpu", "soc", "acpitz")


def leer_temp(base="/sys/class/thermal"):
    """Temperatura de la CPU en °C (zona térmica preferida; si no, la más alta) o None. Solo lee archivos."""
    zonas = []
    try:
        nombres = sorted(os.listdir(base))
    except OSError:
        return None
    for z in nombres:
        if not z.startswith("thermal_zone"):
            continue
        try:
            with open(os.path.join(base, z, "type"), encoding="utf-8") as f:
                tipo = f.read().strip()
            with open(os.path.join(base, z, "temp"), encoding="utf-8") as f:
                t = int(f.read().strip()) / 1000.0
        except (OSError, ValueError):
            continue
        if 0 < t < 130:
            zonas.append((tipo, t))
    if not zonas:
        return None
    for pref in ZONAS_PREFERIDAS:
        for tipo, t in zonas:
            if tipo.lower().startswith(pref):
                return int(round(t))
    return int(round(max(t for _, t in zonas)))


def nombre_sistema(env=None, os_release="/etc/os-release"):
    """'Arch · Hyprland' (primera palabra de NAME + compositor)."""
    env = os.environ if env is None else env
    so = ""
    try:
        with open(os_release, encoding="utf-8") as f:
            for linea in f:
                if linea.startswith("NAME="):
                    so = linea.split("=", 1)[1].strip().strip('"').split()[0]
    except (OSError, IndexError):
        pass
    wm = "Hyprland" if env.get("HYPRLAND_INSTANCE_SIGNATURE") else (env.get("XDG_CURRENT_DESKTOP") or "").split(":")[0]
    return " · ".join(x for x in (so, wm) if x)


def leer_sistema(espera=0.25, dormir=time.sleep):
    """RAM usada/total, % de CPU (dos lecturas de /proc/stat) y temperatura. Sin subprocesos."""
    def leer(r):
        try:
            with open(r, encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""
    ram = parsear_ram_total(leer("/proc/meminfo"))
    a = parsear_stat(leer("/proc/stat"))
    dormir(espera)
    b = parsear_stat(leer("/proc/stat"))
    return {"ram_usada": ram[0] if ram else None, "ram_total": ram[1] if ram else None, "cpu": cpu_pct(a, b),
            "temp": leer_temp(), "nombre": nombre_sistema()}


def cargar_control(dnd=False):
    from .audio import leer as leer_vol
    br = parsear_brillo(correr(["brightnessctl", "-m"])) if existe("brightnessctl") else None
    bt = parsear_bt(correr(["bluetoothctl", "show"])) if existe("bluetoothctl") else None
    bt_disp = parsear_bt_conectado(correr(["bluetoothctl", "devices", "Connected"])) if bt else ""
    mc = script("voz-modo-clase")
    clase = (correr([mc, "estado"]).strip() == "on") if mc else None
    luz = (correr(["pgrep", "-x", "hyprsunset"]).strip() != "") if existe("hyprsunset") else None
    vol = leer_vol() or {"pct": 0, "mute": False}
    wifi = parsear_radio(correr(["nmcli", "radio", "wifi"])) if existe("nmcli") else None
    red = parsear_ssid(correr(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"])) if wifi else ""
    salida = ""
    if existe("wpctl"):
        sal = [s for s in parsear_wpctl_status(correr(["wpctl", "status"]))["salidas"] if s["defecto"]]
        salida = sal[0]["nombre"] if sal else ""
    return {"brillo": br, "bt": bt, "clase": clase, "luz": luz, "vol": vol, "wifi": wifi, "dnd": bool(dnd),
            "red": red, "bt_disp": bt_disp, "salida": salida, "sistema": leer_sistema()}


def anotar_fixture(menu, faltan):
    """Deja constancia en barra.log (línea 'fixture', NO 'lanza') de que un menú usó datos de ejemplo."""
    from . import ruta_log
    try:
        ruta = ruta_log()
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%F %T')} fixture {menu} {','.join(faltan) if not isinstance(faltan, str) else faltan}\n")
    except OSError:
        pass
