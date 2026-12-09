"""Recordatorios: SQLite, CLI, avisos (voz-tarjeta o notify-send), modo background."""
import datetime
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from flow_lexa.paths import data_dir, es_test, exigir_escritura_ok, runtime_dir
from flow_lexa.store import conectar

INTERVALO_S = 20
POSPONER_MIN = 10
_reloj = None
_avisar = None


def set_reloj(fn):
    global _reloj
    _reloj = fn


def set_avisar(fn):
    global _avisar
    _avisar = fn


def ahora(ahora_dt=None):
    if ahora_dt is not None:
        dt = ahora_dt
    elif _reloj is not None:
        dt = _reloj()
    else:
        env = os.environ.get("FLOW_LEXA_AHORA")
        if env:
            try:
                dt = datetime.datetime.fromisoformat(env)
            except ValueError:
                dt = datetime.datetime.now().astimezone()
        else:
            dt = datetime.datetime.now().astimezone()
    if isinstance(dt, datetime.datetime) and dt.tzinfo is None:
        dt = dt.astimezone()
    return dt


def _iso(dt):
    return ahora(dt).isoformat()


def voz_tarjeta_cmd():
    env = os.environ.get("FLOW_LEXA_VOZ_TARJETA")
    if env:
        return Path(env)
    return Path.home() / ".local" / "bin" / "voz-tarjeta"


def voz_hablar_cmd():
    env = os.environ.get("FLOW_LEXA_VOZ_HABLAR")
    if env:
        return Path(env)
    return Path.home() / ".local" / "bin" / "voz-hablar"


def pid_path():
    env = os.environ.get("FLOW_LEXA_BG_PID")
    if env:
        return Path(env)
    return runtime_dir() / "background.pid"


def sonido_activo(path=None):
    env = os.environ.get("FLOW_LEXA_SONIDO")
    if env is not None and str(env).strip() != "":
        return str(env).strip().lower() in ("1", "true", "si", "sí", "yes", "on")
    from flow_lexa import ajustes
    if ajustes.modo_silencio(path=path):
        return False
    v = ajustes.leer("recordatorio_sonido", path=path) or "1"
    return str(v).strip().lower() not in ("0", "false", "no", "off")


def crear(texto, cuando, origen="app", tarea_id=None, path=None, ahora_dt=None):
    texto = " ".join(str(texto or "").split())
    if not texto:
        raise ValueError("texto vacío")
    dt = ahora(cuando) if not isinstance(cuando, str) else None
    if dt is None:
        try:
            dt = datetime.datetime.fromisoformat(str(cuando).strip())
        except ValueError:
            raise ValueError("fecha inválida")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ahora(ahora_dt).tzinfo)
    with conectar(path) as conn:
        cur = conn.execute(
            "INSERT INTO recordatorios "
            "(texto, cuando, estado, origen, tarea_id, disparado_en, visto_perdido, creada) "
            "VALUES (?, ?, 'pendiente', ?, ?, NULL, 0, ?)",
            (texto, dt.isoformat(), str(origen or "app"),
             int(tarea_id) if tarea_id is not None else None, _iso(ahora_dt)),
        )
        rid = int(cur.lastrowid)
        conn.commit()
    return rid


def obtener(rid, path=None):
    with conectar(path) as conn:
        row = conn.execute(
            "SELECT * FROM recordatorios WHERE id = ?", (int(rid),)
        ).fetchone()
        return dict(row) if row else None


def listar(estados=None, path=None):
    with conectar(path) as conn:
        if estados:
            q = ",".join("?" * len(estados))
            rows = conn.execute(
                f"SELECT * FROM recordatorios WHERE estado IN ({q}) ORDER BY cuando, id",
                tuple(estados),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM recordatorios ORDER BY cuando, id"
            ).fetchall()
        return [dict(r) for r in rows]


def _set_estado(rid, estado, extra=None, path=None):
    extra = extra or {}
    campos = ["estado = ?"]
    vals = [estado]
    for k, v in extra.items():
        campos.append(f"{k} = ?")
        vals.append(v)
    vals.append(int(rid))
    with conectar(path) as conn:
        cur = conn.execute(
            f"UPDATE recordatorios SET {', '.join(campos)} WHERE id = ?",
            tuple(vals),
        )
        conn.commit()
        return cur.rowcount > 0


def completar(rid, path=None):
    return _set_estado(rid, "listo", path=path)


def posponer(rid, minutos=POSPONER_MIN, path=None, ahora_dt=None):
    d = obtener(rid, path=path)
    if d is None:
        return False
    t = ahora(ahora_dt) + datetime.timedelta(minutes=int(minutos))
    return _set_estado(rid, "pospuesto", {"cuando": t.isoformat(), "disparado_en": None}, path=path)


def completar_de_tarea(tid, path=None, ahora_dt=None):
    with conectar(path) as conn:
        conn.execute(
            "UPDATE recordatorios SET estado = 'listo' "
            "WHERE tarea_id = ? AND estado IN ('pendiente', 'pospuesto', 'disparado', 'perdido')",
            (int(tid),),
        )
        conn.commit()


def perdidos(path=None, ahora_dt=None, marcar=True):
    """Pendientes vencidos que no se dispararon (app cerrada)."""
    t = ahora(ahora_dt)
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT * FROM recordatorios "
            "WHERE estado IN ('pendiente', 'pospuesto') AND cuando < ? AND visto_perdido = 0 "
            "ORDER BY cuando, id",
            (t.isoformat(),),
        ).fetchall()
        items = [dict(r) for r in rows]
        if marcar and items:
            ids = [it["id"] for it in items]
            q = ",".join("?" * len(ids))
            conn.execute(
                f"UPDATE recordatorios SET estado = 'perdido', visto_perdido = 1 "
                f"WHERE id IN ({q})",
                ids,
            )
            conn.commit()
    return items


def frase_perdidos(n):
    n = int(n or 0)
    if n <= 0:
        return ""
    if n == 1:
        return "perdiste 1 recordatorio"
    return f"perdiste {n} recordatorios"


def tomar_vencidos(path=None, ahora_dt=None):
    """Marca disparado de forma atómica. Evita doble aviso entre GUI y background."""
    t = ahora(ahora_dt)
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT * FROM recordatorios "
            "WHERE estado IN ('pendiente', 'pospuesto') AND cuando <= ? "
            "ORDER BY cuando, id",
            (t.isoformat(),),
        ).fetchall()
        out = []
        for r in rows:
            cur = conn.execute(
                "UPDATE recordatorios SET estado = 'disparado', disparado_en = ? "
                "WHERE id = ? AND estado IN ('pendiente', 'pospuesto')",
                (t.isoformat(), r["id"]),
            )
            if cur.rowcount:
                d = dict(r)
                d["estado"] = "disparado"
                out.append(d)
        conn.commit()
        return out


def _run(cmd, timeout=60):
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def _hablar(texto):
    binario = voz_hablar_cmd()
    if not binario.is_file() or not os.access(binario, os.X_OK):
        return False
    r = _run([str(binario), texto[:400]], timeout=30)
    return r is not None and r.returncode == 0


def _notify_send(titulo, cuerpo):
    exe = shutil.which("notify-send")
    if not exe:
        return False
    r = _run([exe, "-a", "Lexa", str(titulo or "Lexa"), str(cuerpo or "")], timeout=10)
    return r is not None and r.returncode == 0


def argv_tarjeta(modo, titulo, cuerpo="", *, si=None, no=None, id_tarjeta="lexa", segundos=None):
    """Comando de voz-tarjeta. Un canal, textos en filas, sin truncar."""
    from flow_lexa import textos as tx
    tar = str(voz_tarjeta_cmd())
    titulo = str(titulo or "").strip() or tx.APP
    cuerpo = str(cuerpo or "").strip()
    modo = (modo or "aviso").strip().lower()
    ident = str(id_tarjeta or "lexa")
    if modo == "confirmar":
        cmd = [
            tar, "confirmar", titulo, cuerpo,
            "--si", si or tx.AVISO_LISTO,
            "--no", no or tx.AVISO_POSPONER,
            "--id", ident,
        ]
        if segundos is not None:
            cmd += ["--segundos", str(int(segundos))]
        return cmd
    if modo == "respuesta":
        cmd = [tar, "respuesta", cuerpo or titulo, "--titulo", titulo, "--id", ident]
        if segundos is not None:
            cmd += ["--segundos", str(int(segundos))]
        return cmd
    cmd = [tar, "aviso", titulo]
    if cuerpo:
        cmd.append(cuerpo)
    cmd += ["--id", ident]
    if segundos is not None:
        cmd += ["--segundos", str(int(segundos))]
    else:
        cmd += ["--segundos", "12"]
    return cmd


def lanzar_tarjeta(cmd, timeout=60):
    """Corre voz-tarjeta. None si no está o falló al arrancar."""
    if not cmd:
        return None
    tar = Path(cmd[0])
    if not (tar.is_file() and os.access(tar, os.X_OK)):
        return None
    return _run(list(cmd), timeout=timeout)


def mostrar_resumen_diario(texto, voz=False):
    """Tarjeta de vidrio con la agenda. notify-send solo si la tarjeta falla."""
    from flow_lexa import textos as tx
    if _avisar is not None:
        _avisar(texto, "resumen-hoy")
        return True
    if es_test() and not os.environ.get("FLOW_LEXA_AVISO_REAL"):
        if voz:
            try:
                from flow_lexa import hoy as hoy_mod
                hoy_mod.leer_en_voz(texto)
            except Exception:
                pass
        return True
    cmd = argv_tarjeta(
        "aviso", tx.HOY_AVISO_TITULO, texto,
        id_tarjeta="hoy-resumen", segundos=20,
    )
    r = lanzar_tarjeta(cmd, timeout=60)
    if r is None:
        _notify_send(tx.HOY_AVISO_TITULO, texto or "")
    from flow_lexa import ajustes
    if voz and not ajustes.modo_silencio():
        try:
            from flow_lexa import hoy as hoy_mod
            hoy_mod.leer_en_voz(texto)
        except Exception:
            _hablar(texto or "")
    return True


def avisar(texto, rid=None, path=None, ahora_dt=None):
    """Muestra el aviso. Devuelve 'listo', 'posponer' o 'ok'."""
    from flow_lexa import textos as tx
    from flow_lexa import hoy as _hoy
    texto = _hoy.sin_emoji(texto)
    if _avisar is not None:
        return _avisar(texto, rid)
    if es_test() and not os.environ.get("FLOW_LEXA_AVISO_REAL"):
        return "ok"
    if sonido_activo(path=path):
        try:
            _hablar(texto)
        except Exception:
            pass
    cmd = argv_tarjeta(
        "confirmar", tx.REC_AVISO_TITULO, texto,
        si=tx.AVISO_LISTO, no=tx.AVISO_POSPONER,
        id_tarjeta=f"rec-{rid or 0}", segundos=0,
    )
    r = lanzar_tarjeta(cmd, timeout=3600)
    if r is not None:
        if r.returncode == 0:
            return "listo"
        if r.returncode == 1:
            return "posponer"
        return "ok"
    if _notify_send(tx.REC_AVISO_TITULO, texto):
        return "ok"
    return "ok"


def tick(path=None, ahora_dt=None):
    """Dispara vencidos. Devuelve la lista procesada."""
    hechos = []
    from flow_lexa import ajustes
    auto = ajustes.avisos_automaticos(path=path)     # apagado: nada sale solo, ni recordatorios ni avisos de eventos ni resumen
    for it in (tomar_vencidos(path=path, ahora_dt=ahora_dt) if auto else []):
        acc = avisar(it.get("texto") or "Recordatorio", rid=it["id"], path=path, ahora_dt=ahora_dt)
        if acc == "listo":
            completar(it["id"], path=path)
        elif acc == "posponer":
            posponer(it["id"], path=path, ahora_dt=ahora_dt)
        hechos.append({"id": it["id"], "accion": acc, "texto": it.get("texto")})
    try:
        from flow_lexa import diario
        diario.cierre_si_toca(ahora_dt)
    except Exception:
        pass
    if not auto:
        return hechos
    try:
        from flow_lexa import gcal, hoy
        for ev in gcal.disparar_avisos(ahora=ahora_dt):
            tit = ev.get("titulo") or "Evento"
            acc = avisar(tit, rid=f"gcal-{ev.get('id')}", path=path, ahora_dt=ahora_dt)
            hechos.append({"id": ev.get("id"), "accion": acc, "texto": tit})
        r = gcal.resumen_manana_si_toca(ahora_dt)
        if r:
            mostrar_resumen_diario(r.get("texto") or "", voz=r.get("voz"))
            hechos.append({"id": "resumen-hoy", "accion": "ok", "texto": "resumen"})
    except Exception:
        pass
    return hechos


def _pid_vivo(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def _escribir_pid():
    p = pid_path()
    exigir_escritura_ok(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(str(os.getpid()) + "\n", encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def _ya_corre():
    p = pid_path()
    try:
        pid = int((p.read_text(encoding="utf-8") or "0").strip() or 0)
    except (OSError, ValueError):
        return False
    if pid and pid != os.getpid() and _pid_vivo(pid):
        return True
    return False


def correr_background(intervalo=INTERVALO_S, una_vez=False):
    """Sin ventana. Revisa recordatorios cada `intervalo` s."""
    if _ya_corre() and not una_vez:
        from flow_lexa import textos as tx
        print(tx.CLI_BG_YA, file=sys.stderr)
        return 0
    try:
        _escribir_pid()
    except (OSError, RuntimeError):
        pass
    try:
        if una_vez:
            tick()
            return 0
        while True:
            try:
                tick()
            except Exception:
                pass
            time.sleep(max(1, int(intervalo)))
    except KeyboardInterrupt:
        return 130
    finally:
        try:
            p = pid_path()
            if p.is_file():
                yo = str(os.getpid())
                if (p.read_text(encoding="utf-8") or "").strip() == yo:
                    p.unlink()
        except OSError:
            pass


_EN_RE = re.compile(
    r"^(?:(\d+)\s*d(?:ias|ías|i)?\s*)?(?:(\d+)\s*h(?:oras?)?\s*)?(?:(\d+)\s*m(?:in(?:utos?)?)?\s*)?(?:(\d+)\s*s(?:eg(?:undos?)?)?\s*)?$",
    re.I,
)


def parsear_en(bruto, ahora_dt=None):
    s = str(bruto or "").strip().lower().replace(" ", "")
    if not s:
        raise ValueError("duración vacía")
    t = ahora(ahora_dt)
    m = re.match(r"^(\d+)(s|m|h|d|min|hora|horas|seg|dia|días|dias)?$", s)
    if m:
        n = int(m.group(1))
        u = (m.group(2) or "m").lower()
        if u in ("s", "seg"):
            return t + datetime.timedelta(seconds=n)
        if u in ("h", "hora", "horas"):
            return t + datetime.timedelta(hours=n)
        if u in ("d", "dia", "dias", "días"):
            return t + datetime.timedelta(days=n)
        return t + datetime.timedelta(minutes=n)
    mm = _EN_RE.match(str(bruto or "").strip())
    if mm and any(mm.groups()):
        d = int(mm.group(1) or 0)
        h = int(mm.group(2) or 0)
        mi = int(mm.group(3) or 0)
        se = int(mm.group(4) or 0)
        return t + datetime.timedelta(days=d, hours=h, minutes=mi, seconds=se)
    raise ValueError("duración inválida")


def parsear_a(bruto, ahora_dt=None):
    s = str(bruto or "").strip()
    t = ahora(ahora_dt)
    hm = s.replace(".", ":")
    partes = hm.split(":")
    try:
        h = int(partes[0])
        mi = int(partes[1]) if len(partes) > 1 else 0
    except (TypeError, ValueError):
        raise ValueError("hora inválida")
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        raise ValueError("hora inválida")
    cand = t.replace(hour=h, minute=mi, second=0, microsecond=0)
    if cand <= t:
        cand = cand + datetime.timedelta(days=1)
    return cand


def parsear_el(bruto, ahora_dt=None):
    s = " ".join(str(bruto or "").split())
    tz = ahora(ahora_dt).tzinfo
    if "T" in s:
        try:
            dt = datetime.datetime.fromisoformat(s)
        except ValueError:
            raise ValueError("fecha inválida")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=tz)
        return dt
    partes = s.split(" ", 1)
    try:
        d = datetime.date.fromisoformat(partes[0])
    except ValueError:
        raise ValueError("fecha inválida")
    h, mi = 9, 0
    if len(partes) > 1 and partes[1].strip():
        hora = partes[1].strip().replace(".", ":")
        hp = hora.split(":")
        h = int(hp[0])
        mi = int(hp[1]) if len(hp) > 1 else 0
    return datetime.datetime(d.year, d.month, d.day, h, mi, tzinfo=tz)


def parsear_cli(argv, ahora_dt=None):
    """(['texto', '--en', '30m']) → (texto, datetime)."""
    args = list(argv or [])
    flags = {"--en": None, "--a": None, "--el": None}
    texto_partes = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in flags:
            if i + 1 >= len(args):
                raise ValueError(f"falta valor de {a}")
            val = args[i + 1]
            if a == "--el" and i + 2 < len(args) and not str(args[i + 2]).startswith("--"):
                nxt = args[i + 2]
                if re.match(r"^\d{1,2}:\d{2}$", nxt) or re.match(r"^\d{1,2}\.\d{2}$", nxt):
                    val = val + " " + nxt
                    i += 1
            flags[a] = val
            i += 2
            continue
        if a.startswith("--"):
            raise ValueError(f"opción desconocida: {a}")
        texto_partes.append(a)
        i += 1
    texto = " ".join(texto_partes).strip().strip('"').strip("'")
    if not texto:
        raise ValueError("falta el texto")
    usados = [k for k, v in flags.items() if v]
    if len(usados) != 1:
        raise ValueError("usá una de --en / --a / --el")
    if flags["--en"]:
        cuando = parsear_en(flags["--en"], ahora_dt=ahora_dt)
    elif flags["--a"]:
        cuando = parsear_a(flags["--a"], ahora_dt=ahora_dt)
    else:
        cuando = parsear_el(flags["--el"], ahora_dt=ahora_dt)
    return texto, cuando


def cmd_recordar(argv):
    from flow_lexa import textos as tx
    try:
        texto, cuando = parsear_cli(argv)
    except ValueError as e:
        print(tx.CLI_RECORDAR_USO, file=sys.stderr)
        print(str(e), file=sys.stderr)
        return 2
    from flow_lexa import tareas
    tid = tareas.crear(
        texto, vencimiento=cuando, recordar_en=cuando, recordar=True,
    )
    hora = cuando.strftime("%Y-%m-%d %H:%M")
    print(tx.CLI_RECORDAR_OK.format(hora=hora, rid=f"t:{tid}"))
    return 0
