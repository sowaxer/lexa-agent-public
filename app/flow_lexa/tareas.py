"""Tareas unificadas: propias + de llamadas. SQLite + papelera + recurrencia."""
import datetime
import os

from flow_lexa.paths import hoy as fecha_hoy
from flow_lexa.store import conectar
from flow_lexa import textos as tx
from flow_lexa.util import con_zona

PRIORIDADES = ("p1", "p2", "p3")
PRIO_ALIAS = {
    "p1": "p1", "alta": "p1", "high": "p1", "urgente": "p1", "1": "p1", "a": "p1",
    "p2": "p2", "normal": "p2", "media": "p2", "medium": "p2", "m": "p2", "2": "p2",
    "p3": "p3", "baja": "p3", "low": "p3", "3": "p3", "b": "p3",
}
PRIO_ORDEN = {"p1": 0, "alta": 0, "p2": 1, "normal": 1, "media": 1, "p3": 2, "baja": 2}
COLORES_PROYECTO = (
    "#5B8DEF", "#34C759", "#FF9F0A", "#FF375F", "#AF52DE", "#64D2FF", "#8E8E93",
)
FILTROS = (("hoy", tx.FILTRO_HOY), ("proximas", tx.FILTRO_PROXIMAS), ("proyectos", tx.FILTRO_PROYECTOS), ("hechas", tx.FILTRO_HECHAS))
DIAS_NOM = tuple(d.capitalize() for d in tx.DIAS_LARGO)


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


def _iso(dt):
    if dt is None:
        return None
    if isinstance(dt, datetime.date) and not isinstance(dt, datetime.datetime):
        return dt.isoformat()
    if isinstance(dt, datetime.datetime):
        return dt.isoformat()
    s = str(dt).strip()
    return s or None


def tiene_hora(vencimiento):
    """True si el vencimiento trae hora (no solo AAAA-MM-DD)."""
    s = str(vencimiento or "").strip()
    if len(s) <= 10:
        return False
    return "T" in s or ":" in s[10:]


def hora_corta(iso):
    """'18:00' o vacío."""
    s = str(iso or "").strip()
    if not s:
        return ""
    try:
        dt = datetime.datetime.fromisoformat(s.replace(" ", "T"))
        return dt.strftime("%H:%M")
    except ValueError:
        return ""


def minutos_antes(vencimiento="", recordar_en="", recordar_min=None):
    """None = sin aviso, 0 = a la hora, N = N minutos antes."""
    if recordar_min is not None and str(recordar_min).strip() != "":
        try:
            return max(0, int(recordar_min))
        except (TypeError, ValueError):
            pass
    if not recordar_en:
        return None
    if not vencimiento or not tiene_hora(vencimiento):
        return 0
    try:
        v = datetime.datetime.fromisoformat(str(vencimiento).replace(" ", "T"))
        r = datetime.datetime.fromisoformat(str(recordar_en).replace(" ", "T"))
        if v.tzinfo is None and r.tzinfo is not None:
            v = v.replace(tzinfo=r.tzinfo)
        elif r.tzinfo is None and v.tzinfo is not None:
            r = r.replace(tzinfo=v.tzinfo)
        delta = int(round((v - r).total_seconds() / 60.0))
        return max(0, delta)
    except (TypeError, ValueError):
        return 0


def etiqueta_aviso(recordar_en="", recordar_min=None, vencimiento=""):
    """'a la hora' / 'N min antes' / 'sin aviso'."""
    from flow_lexa import textos as tx
    n = minutos_antes(vencimiento, recordar_en, recordar_min)
    if n is None:
        return tx.CHIP_SIN_AVISO
    if n <= 0:
        return tx.CHIP_A_LA_HORA
    if n % 60 == 0 and n >= 60:
        h = n // 60
        return tx.CHIP_H_ANTES.format(n=h)
    return tx.CHIP_MIN_ANTES.format(n=n)


AVISO_CLAVES = (
    ("sin", None),
    ("hora", 0),
    ("5", 5),
    ("10", 10),
    ("15", 15),
    ("30", 30),
    ("60", 60),
)


def clave_aviso(recordar_en="", recordar_min=None, vencimiento=""):
    n = minutos_antes(vencimiento, recordar_en, recordar_min)
    if n is None:
        return "sin"
    if n <= 0:
        return "hora"
    return str(int(n))


def etiquetas_aviso_combo(extra_min=None):
    from flow_lexa import textos as tx
    out = [
        ("sin", tx.CHIP_SIN_AVISO),
        ("hora", tx.CHIP_A_LA_HORA),
        ("5", tx.CHIP_MIN_ANTES.format(n=5)),
        ("10", tx.CHIP_MIN_ANTES.format(n=10)),
        ("15", tx.CHIP_MIN_ANTES.format(n=15)),
        ("30", tx.CHIP_MIN_ANTES.format(n=30)),
        ("60", tx.CHIP_H_ANTES.format(n=1)),
    ]
    if extra_min is not None:
        try:
            n = int(extra_min)
        except (TypeError, ValueError):
            n = None
        if n is not None and n > 0 and str(n) not in {k for k, _ in out}:
            lab = (tx.CHIP_H_ANTES.format(n=n // 60)
                   if n % 60 == 0 and n >= 60 else tx.CHIP_MIN_ANTES.format(n=n))
            out.insert(2, (str(n), lab))
    return out


def _dia(v):
    if v is None or v == "":
        return None
    if isinstance(v, datetime.datetime):
        return v.date()
    if isinstance(v, datetime.date):
        return v
    s = str(v).strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        try:
            return datetime.date.fromisoformat(s[:10])
        except ValueError:
            return None
    return None


def _prio(v):
    s = str(v or "p2").strip().lower()
    return PRIO_ALIAS.get(s, "p2")


def _uid_propia(tid):
    return f"t:{int(tid)}"


def _uid_llamada(tid):
    return f"l:{int(tid)}"


def partir_uid(uid):
    s = str(uid or "")
    if s.startswith("t:"):
        return "propia", int(s[2:])
    if s.startswith("l:"):
        return "llamada", int(s[2:])
    try:
        return "propia", int(s)
    except (TypeError, ValueError):
        return None, None


def asegurar_proyecto(nombre, path=None, ahora=None, color=None):
    nom = " ".join(str(nombre or "").split()).lstrip("#")
    if not nom:
        return None
    with conectar(path) as conn:
        row = conn.execute(
            "SELECT id FROM proyectos WHERE nombre = ? COLLATE NOCASE", (nom,)
        ).fetchone()
        if row:
            return int(row["id"])
        n = conn.execute("SELECT COUNT(*) AS n FROM proyectos").fetchone()["n"]
        col = color or COLORES_PROYECTO[int(n) % len(COLORES_PROYECTO)]
        cur = conn.execute(
            "INSERT INTO proyectos (nombre, color, creada, orden) VALUES (?, ?, ?, ?)",
            (nom, col, _iso(_ahora(ahora)) or "", int(n)),
        )
        conn.commit()
        return int(cur.lastrowid)


def listar_proyectos(path=None, ahora=None):
    ahora = _ahora(ahora)
    dia = ahora.date()
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT * FROM proyectos ORDER BY orden, nombre COLLATE NOCASE"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            n = conn.execute(
                "SELECT COUNT(*) AS n FROM tareas WHERE proyecto_id = ? AND hecha = 0",
                (d["id"],),
            ).fetchone()["n"]
            d["n"] = int(n)
            d["n_hoy"] = int(conn.execute(
                "SELECT COUNT(*) AS n FROM tareas WHERE proyecto_id = ? AND hecha = 0 "
                "AND (vencimiento IS NULL OR vencimiento = '' OR substr(vencimiento,1,10) <= ?)",
                (d["id"], dia.isoformat()),
            ).fetchone()["n"])
            out.append(d)
        return out


def _sync_aviso(tid, texto, recordar_en, path=None, ahora=None):
    if not recordar_en:
        return None
    from flow_lexa import recordatorios
    with conectar(path) as conn:
        row = conn.execute(
            "SELECT id FROM recordatorios WHERE tarea_id = ? AND estado IN "
            "('pendiente', 'pospuesto') ORDER BY id DESC LIMIT 1",
            (int(tid),),
        ).fetchone()
    if row:
        recordatorios._set_estado(
            row["id"], "pendiente",
            {"cuando": str(recordar_en), "disparado_en": None},
            path=path,
        )
        return int(row["id"])
    return recordatorios.crear(
        texto, recordar_en, origen="tarea", tarea_id=tid, path=path, ahora_dt=ahora,
    )


def crear(texto, vencimiento=None, prioridad="p2", responsable="", path=None,
          ahora=None, recordar=True, calendar_event_id="", notas="",
          proyecto_id=None, proyecto=None, rrule="", rrule_texto="",
          recordar_en=None, recordar_min=None):
    texto = " ".join(str(texto or "").split())
    if not texto:
        raise ValueError("texto vacío")
    prio = _prio(prioridad)
    venc = _iso(vencimiento)
    resp = str(responsable or "").strip()
    creada = _iso(_ahora(ahora))
    cal = str(calendar_event_id or "").strip()
    notas = str(notas or "")
    rrule = str(rrule or "").strip()
    rrule_texto = str(rrule_texto or "").strip()
    if proyecto and not proyecto_id:
        proyecto_id = asegurar_proyecto(proyecto, path=path, ahora=ahora)
    rec_en = _iso(recordar_en) if recordar_en else None
    rec_min = None
    if recordar_min is not None and str(recordar_min).strip() != "":
        try:
            rec_min = int(recordar_min)
        except (TypeError, ValueError):
            rec_min = None
    hora_ok = tiene_hora(venc)
    if rec_en is None and rec_min and hora_ok:
        rec_en = _recordar_desde_venc(venc, rec_min, ahora)
    if rec_en is None and recordar and hora_ok:
        rec_en = venc
        if rec_min is None:
            rec_min = 0
    if not hora_ok:
        rec_en = None
        rec_min = None
    with conectar(path) as conn:
        cur = conn.execute(
            "INSERT INTO tareas (texto, hecha, vencimiento, prioridad, responsable, "
            "creada, orden, calendar_event_id, notas, proyecto_id, rrule, rrule_texto, "
            "recordar_en, recordar_min) "
            "VALUES (?, 0, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?)",
            (texto, venc, prio, resp, creada, cal, notas, proyecto_id, rrule,
             rrule_texto, rec_en, rec_min),
        )
        tid = int(cur.lastrowid)
        conn.commit()
    if rec_en:
        try:
            _sync_aviso(tid, texto, rec_en, path=path, ahora=ahora)
        except Exception:
            pass
    return tid


def _recordar_desde_venc(venc, minutos, ahora=None):
    tz = _ahora(ahora).tzinfo
    s = str(venc or "").strip()
    if not s:
        return None
    try:
        dt = datetime.datetime.fromisoformat(s.replace(" ", "T"))
    except ValueError:
        if len(s) >= 10:
            try:
                d = datetime.date.fromisoformat(s[:10])
                dt = con_zona(datetime.datetime(d.year, d.month, d.day, 9, 0), tz)
            except ValueError:
                return None
        else:
            return None
    if dt.tzinfo is None:
        dt = con_zona(dt, tz)
    return (dt - datetime.timedelta(minutes=int(minutos))).isoformat()


def obtener(tid, path=None):
    with conectar(path) as conn:
        row = conn.execute("SELECT * FROM tareas WHERE id = ?", (int(tid),)).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["uid"] = _uid_propia(d["id"])
        d["origen"] = "propia"
        d["calendar_event_id"] = d.get("calendar_event_id") or ""
        d["notas"] = d.get("notas") or ""
        d["rrule"] = d.get("rrule") or ""
        d["rrule_texto"] = d.get("rrule_texto") or ""
        d["prioridad"] = _prio(d.get("prioridad"))
        pid = d.get("proyecto_id")
        d["proyecto"] = ""
        d["proyecto_color"] = ""
        if pid:
            pr = conn.execute(
                "SELECT nombre, color FROM proyectos WHERE id = ?", (int(pid),)
            ).fetchone()
            if pr:
                d["proyecto"] = pr["nombre"] or ""
                d["proyecto_color"] = pr["color"] or ""
        return d


def llamadas_mod():
    from flow_lexa import llamadas
    return llamadas


def fecha_para_mostrar(vencimiento):
    """'2026-12-25T18:30:00' -> ('25/12/2026', '18:30'). Sin dato: ('', '')."""
    v = str(vencimiento or "").strip()
    if len(v) < 10:
        return "", ""
    try:
        d = datetime.date.fromisoformat(v[:10])
    except ValueError:
        return "", ""
    return d.strftime("%d/%m/%Y"), (v[11:16] if tiene_hora(v) else "")


def fecha_de_usuario(fecha, hora=""):
    """dd/mm/aaaa (o aaaa-mm-dd) + HH:MM a ISO. '' si no hay fecha, None si no se entiende."""
    f = (fecha or "").strip()
    h = (hora or "").strip().replace(".", ":")
    if not f:
        return None if h else ""
    for formato in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            d = datetime.datetime.strptime(f, formato).date()
            break
        except ValueError:
            d = None
    if d is None:
        return None
    if not h:
        return d.isoformat()
    try:
        t = datetime.datetime.strptime(h, "%H:%M").time()
    except ValueError:
        return None
    return f"{d.isoformat()}T{t.strftime('%H:%M')}:00"


def actualizar(uid, texto=None, vencimiento=None, prioridad=None, responsable=None,
               calendar_event_id=None, notas=None, proyecto_id=None, proyecto=None,
               rrule=None, rrule_texto=None, recordar_en=None, recordar_min=None,
               path=None, ahora=None):
    origen, tid = partir_uid(uid)
    if origen == "llamada" and tid is not None:
        # Las de una grabación toman la fecha de la grabación: solo cambia el texto.
        return texto is not None and llamadas_mod().actualizar_tarea(tid, texto, path=path)
    if origen != "propia" or tid is None:
        return False
    d = obtener(tid, path=path)
    if d is None:
        return False
    texto = d.get("texto") if texto is None else " ".join(str(texto).split())
    if not texto:
        return False
    venc = d.get("vencimiento") if vencimiento is None else _iso(vencimiento)
    prio = d.get("prioridad") if prioridad is None else _prio(prioridad)
    resp = d.get("responsable") if responsable is None else str(responsable or "").strip()
    cal = d.get("calendar_event_id") if calendar_event_id is None else str(calendar_event_id or "").strip()
    notes = d.get("notas") if notas is None else str(notas or "")
    if proyecto is not None and proyecto_id is None:
        proyecto_id = asegurar_proyecto(proyecto, path=path, ahora=ahora) if str(proyecto).strip() else None
    pid = d.get("proyecto_id") if proyecto_id is None and proyecto is None else proyecto_id
    rr = d.get("rrule") if rrule is None else str(rrule or "").strip()
    rrt = d.get("rrule_texto") if rrule_texto is None else str(rrule_texto or "").strip()
    rec_en = d.get("recordar_en") if recordar_en is None else (_iso(recordar_en) if recordar_en else None)
    if recordar_min is None:
        rec_min = d.get("recordar_min")
    elif recordar_min == "" or recordar_min is False:
        rec_min = None
    else:
        try:
            rec_min = int(recordar_min)
        except (TypeError, ValueError):
            rec_min = None
    if not tiene_hora(venc):
        rec_en = None
        rec_min = None
    elif rec_en is None and rec_min:
        rec_en = _recordar_desde_venc(venc, rec_min, ahora)
    with conectar(path) as conn:
        cur = conn.execute(
            "UPDATE tareas SET texto = ?, vencimiento = ?, prioridad = ?, "
            "responsable = ?, calendar_event_id = ?, notas = ?, proyecto_id = ?, "
            "rrule = ?, rrule_texto = ?, recordar_en = ?, recordar_min = ? WHERE id = ?",
            (texto, venc, prio, resp, cal, notes, pid, rr, rrt, rec_en, rec_min, int(tid)),
        )
        conn.commit()
        ok = cur.rowcount > 0
    if ok and cal and calendar_event_id is None and (
        texto != d.get("texto") or venc != d.get("vencimiento")
    ):
        okc, msg = sincronizar_evento(f"t:{tid}", path=path)
        if msg and not okc:
            _aviso_cal(msg)
    if ok:
        try:
            if rec_en:
                _sync_aviso(tid, texto, rec_en, path=path, ahora=ahora)
            else:
                from flow_lexa import recordatorios
                recordatorios.completar_de_tarea(tid, path=path, ahora_dt=ahora)
        except Exception:
            pass
    return ok


def _clonar_siguiente(d, ahora, path):
    from flow_lexa import recurrencia
    nxt = recurrencia.siguiente(d.get("vencimiento"), d.get("rrule") or "", ahora=ahora)
    if nxt is None:
        return None
    # «cada mes» desde el 31: la copia guarda el día original para no quedarse en 28.
    regla_nueva = recurrencia.a_rrule(recurrencia.fijar_dia_mes(d.get("rrule") or "", d.get("vencimiento"))) or (d.get("rrule") or "")
    rec_en = None
    rec_min = d.get("recordar_min")
    venc = _iso(nxt)
    if rec_min:
        rec_en = _recordar_desde_venc(venc, rec_min, ahora)
    elif d.get("recordar_en") and d.get("vencimiento"):
        # mismo desfase que la original
        try:
            old_v = datetime.datetime.fromisoformat(str(d["vencimiento"]).replace(" ", "T"))
            old_r = datetime.datetime.fromisoformat(str(d["recordar_en"]).replace(" ", "T"))
            delta = old_v - old_r
            if isinstance(nxt, datetime.datetime):
                rec_en = (nxt - delta).isoformat()
        except (TypeError, ValueError):
            rec_en = None
    return crear(
        d.get("texto") or "",
        vencimiento=venc,
        prioridad=d.get("prioridad") or "p2",
        responsable=d.get("responsable") or "",
        path=path,
        ahora=ahora,
        recordar=bool(rec_en),
        notas=d.get("notas") or "",
        proyecto_id=d.get("proyecto_id"),
        rrule=regla_nueva,
        rrule_texto=d.get("rrule_texto") or "",
        recordar_en=rec_en,
        recordar_min=rec_min,
        calendar_event_id="",
    )


def marcar(uid, hecha, path=None, ahora=None, serie="esta"):
    """serie: 'esta' crea la siguiente si hay regla; 'detener' cierra la serie."""
    origen, tid = partir_uid(uid)
    if origen is None:
        return False
    hecha = 1 if hecha else 0
    if origen == "llamada":
        from flow_lexa import llamadas
        return llamadas.marcar_tarea(tid, hecha, path=path)
    d = obtener(tid, path=path)
    if d is None:
        return False
    with conectar(path) as conn:
        cur = conn.execute(
            "UPDATE tareas SET hecha = ?, hecha_en = ? WHERE id = ?",
            (hecha, _ahora(ahora).isoformat(timespec="seconds") if hecha else "", int(tid)),
        )
        conn.commit()
        ok = cur.rowcount > 0
    if ok and hecha:
        try:
            from flow_lexa import recordatorios
            recordatorios.completar_de_tarea(tid, path=path, ahora=ahora)
        except Exception:
            pass
        if (d.get("rrule") or "").strip() and (serie or "esta") != "detener":
            try:
                _clonar_siguiente(d, _ahora(ahora), path)
            except Exception:
                pass
    return ok


def borrar(uid, path=None, ahora=None):
    origen, tid = partir_uid(uid)
    if origen == "llamada":
        from flow_lexa.papelera import tirar_tarea_llamada
        return tirar_tarea_llamada(tid, path=path, ahora=ahora)
    if origen != "propia":
        return None
    from flow_lexa.papelera import tirar_tarea
    okc, msg = borrar_evento_de_tarea(tid, path=path)
    if msg and not okc:
        _aviso_cal(msg)
    return tirar_tarea(tid, path=path, ahora=ahora)


def _fila_propia(d, proyecto=None, color=None):
    return {
        "uid": _uid_propia(d["id"]),
        "id": d["id"],
        "origen": "propia",
        "texto": d.get("texto") or "",
        "hecha": int(bool(d.get("hecha"))),
        "vencimiento": d.get("vencimiento") or "",
        "prioridad": _prio(d.get("prioridad")),
        "responsable": d.get("responsable") or "",
        "llamada": "",
        "llamada_id": None,
        "creada": d.get("creada") or "",
        "calendar_event_id": d.get("calendar_event_id") or "",
        "notas": d.get("notas") or "",
        "proyecto_id": d.get("proyecto_id"),
        "proyecto": proyecto or "",
        "proyecto_color": color or "",
        "rrule": d.get("rrule") or "",
        "rrule_texto": d.get("rrule_texto") or "",
        "recordar_en": d.get("recordar_en") or "",
        "recordar_min": d.get("recordar_min"),
    }


def _fila_llamada(t, c):
    return {
        "uid": _uid_llamada(t["id"]),
        "id": t["id"],
        "origen": "llamada",
        "texto": t.get("texto") or "",
        "hecha": int(bool(t.get("hecha"))),
        "vencimiento": str(c.get("fecha") or "")[:10],
        "prioridad": "p2",
        "responsable": t.get("responsable") or "",
        "llamada": c.get("titulo") or "",
        "llamada_id": c.get("id"),
        "creada": c.get("fecha") or "",
        "calendar_event_id": "",
        "notas": "",
        "proyecto_id": None,
        "proyecto": "",
        "proyecto_color": "",
        "rrule": "",
        "rrule_texto": "",
        "recordar_en": "",
        "recordar_min": None,
    }


def _todas(path=None):
    propias = []
    with conectar(path) as conn:
        rows = conn.execute("SELECT * FROM tareas").fetchall()
        pros = {
            r["id"]: (r["nombre"], r["color"])
            for r in conn.execute("SELECT id, nombre, color FROM proyectos").fetchall()
        }
        for r in rows:
            d = dict(r)
            nom, col = ("", "")
            if d.get("proyecto_id") in pros:
                nom, col = pros[d["proyecto_id"]]
            propias.append(_fila_propia(d, nom, col))
    llamadas_t = []
    try:
        from flow_lexa import llamadas
        for c in llamadas.listar(path=path):
            for t in c.get("tareas") or []:
                llamadas_t.append(_fila_llamada(t, c))
    except Exception:
        pass
    return propias + llamadas_t


def _key_prio_fecha(it):
    venc = _dia(it.get("vencimiento")) or datetime.date.max
    prio = PRIO_ORDEN.get(it.get("prioridad") or "p2", 1)
    return (prio, venc, it.get("texto") or "")


def listar(filtro="hoy", path=None, ahora=None, n=80, proyecto_id=None, q=None):
    """filtro: hoy | proximas | hechas | pendientes | proyectos."""
    ahora = _ahora(ahora)
    dia = ahora.date() if hasattr(ahora, "date") else fecha_hoy()
    if n is not None:  # n=None: sin tope (exportar)
        try:
            n = max(1, min(int(n), 200))
        except (TypeError, ValueError):
            n = 80
    filtro = (filtro or "hoy").strip().lower()
    if filtro in ("próximas", "proxima", "próxima", "prox"):
        filtro = "proximas"
    if filtro in ("pendiente", "pendientes", "todas"):
        filtro = "pendientes"
    if filtro in ("proyecto", "proyectos"):
        filtro = "proyectos"
    todas = _todas(path=path)
    qn = " ".join(str(q or "").split()).lower()

    def _pasa(it):
        if qn:
            blob = " ".join([
                it.get("texto") or "", it.get("notas") or "",
                it.get("proyecto") or "", it.get("responsable") or "",
            ]).lower()
            if qn not in blob:
                return False
        if proyecto_id is not None and it.get("proyecto_id") != proyecto_id:
            return False
        hecha = bool(it.get("hecha"))
        venc = _dia(it.get("vencimiento"))
        if filtro == "hechas":
            return hecha
        if hecha:
            return False
        if filtro == "pendientes":
            return True
        if filtro == "proyectos":
            return it.get("proyecto_id") is not None
        if filtro == "proximas":
            return venc is not None and venc > dia
        # hoy: vencidas, de hoy, o sin fecha
        if venc is None:
            return True
        return venc <= dia

    out = [it for it in todas if _pasa(it)]
    if filtro == "hoy":
        def _key_hoy(it):
            venc = _dia(it.get("vencimiento"))
            if venc is not None and venc < dia:
                grupo = 0
            elif venc == dia:
                grupo = 1
            else:
                grupo = 2
            prio = PRIO_ORDEN.get(it.get("prioridad") or "p2", 1)
            return (grupo, venc or datetime.date.max, prio, it.get("texto") or "")
        out.sort(key=_key_hoy)
    else:
        out.sort(key=_key_prio_fecha)
    return out if n is None else out[:n]


def hechas_hoy(path=None, ahora=None):
    """Cuántas tareas (propias y de llamadas) se completaron hoy."""
    dia = _ahora(ahora).date().isoformat()
    total = 0
    with conectar(path) as conn:
        for tabla in ("tareas", "tareas_llamada"):
            total += conn.execute(
                f"SELECT COUNT(*) FROM {tabla} WHERE hecha = 1 AND substr(hecha_en, 1, 10) = ?",
                (dia,),
            ).fetchone()[0]
    return int(total)


def pendientes_hoy(path=None, ahora=None, n=12):
    return listar(filtro="hoy", path=path, ahora=ahora, n=n)


def vencidas_de(items, ahora=None):
    dia = _ahora(ahora).date()
    return [it for it in items if (_dia(it.get("vencimiento")) or dia) < dia]


def encabezado_dia(d, hoy=None):
    hoy = hoy or fecha_hoy()
    if d is None:
        return ""
    delta = (d - hoy).days
    if delta == 0:
        return tx.FILTRO_HOY
    if delta == 1:
        return tx.MANANA
    if delta == -1:
        return tx.AYER
    return f"{DIAS_NOM[d.weekday()]} {d.day}"


def vista_hoy(path=None, ahora=None, n=80, q=None):
    ahora = _ahora(ahora)
    dia = ahora.date()
    items = listar(filtro="hoy", path=path, ahora=ahora, n=n, q=q)
    vencidas, hoy_l, sin = [], [], []
    for it in items:
        v = _dia(it.get("vencimiento"))
        if v is not None and v < dia:
            vencidas.append(it)
        elif v == dia:
            hoy_l.append(it)
        else:
            sin.append(it)
    return {"vencidas": vencidas, "hoy": hoy_l, "sin_fecha": sin}


def vista_proximas(path=None, ahora=None, n=80, q=None):
    ahora = _ahora(ahora)
    dia = ahora.date()
    tope = dia + datetime.timedelta(days=7)
    items = listar(filtro="proximas", path=path, ahora=ahora, n=n, q=q)
    items = [it for it in items if (_dia(it.get("vencimiento")) or tope) <= tope]
    grupos = []
    por = {}
    for it in items:
        v = _dia(it.get("vencimiento"))
        if v is None:
            continue
        por.setdefault(v, []).append(it)
    for d in sorted(por):
        grupos.append({
            "fecha": d,
            "titulo": encabezado_dia(d, hoy=dia),
            "items": por[d],
        })
    return grupos


def es_vencida(it, ahora=None):
    dia = _ahora(ahora).date()
    v = _dia((it or {}).get("vencimiento"))
    return v is not None and v < dia


def etiqueta_vencimiento(iso, hoy=None):
    hoy = hoy or fecha_hoy()
    d = _dia(iso)
    if d is None:
        return ""
    delta = (d - hoy).days
    if delta < 0:
        n = -delta
        if n == 1:
            return tx.VENCIDA
        return tx.VENCIDA_HACE.format(dias=tx.n_dias(n))
    if delta == 0:
        return tx.HOY_MIN
    if delta == 1:
        return tx.MANANA_MIN
    return encabezado_dia(d, hoy=hoy)


DURACION_EVENTO_MIN = 30


def subir_a_calendario(uid, path=None):
    """Crea el evento de Google Calendar de una tarea con fecha.

    Con hora: evento de 30 min + alerta. Sin hora (solo fecha): todo el día.
    Devuelve (ok, mensaje). Nunca pierde la tarea: si falla, queda con su aviso local.
    No duplica: si la tarea ya tiene calendar_event_id, no crea otro.
    """
    origen, tid = partir_uid(uid)
    d = obtener(tid, path=path) if origen == "propia" and tid is not None else None
    if d is None:
        return False, tx.NO_ENCONTRE_TAREA
    venc = d.get("vencimiento") or ""
    if not str(venc).strip():
        return False, tx.TAREA_SIN_FECHA_CAL
    if str(d.get("calendar_event_id") or "").strip():
        return True, tx.TAREA_YA_CAL
    from flow_lexa import gcal
    if not gcal.logueado():
        return False, tx.TAREA_SIN_SESION1
    try:
        ini = gcal._parse_dt(venc)
        if ini is None:
            return False, tx.TAREA_FECHA_MAL
        con_hora = tiene_hora(venc)
        if con_hora:
            fin = ini + datetime.timedelta(minutes=DURACION_EVENTO_MIN)
            rec = d.get("recordar_min")
            ev = gcal.insertar(
                d["texto"], ini, fin=fin,
                recordar_min=int(rec) if rec is not None else 0,
                todo_el_dia=False,
            )
        else:
            # todo el día: inicio a medianoche local
            if hasattr(ini, "replace"):
                ini = ini.replace(hour=0, minute=0, second=0, microsecond=0)
            fin = ini + datetime.timedelta(days=1)
            ev = gcal.insertar(
                d["texto"], ini, fin=fin, todo_el_dia=True,
            )
    except Exception as exc:  # GcalError, red, permisos
        motivo = getattr(exc, "mensaje", None) or str(exc) or tx.ERROR_RED
        return False, tx.TAREA_NO_CREO.format(motivo=motivo)
    actualizar(uid, calendar_event_id=ev.get("id") or "", path=path)
    if con_hora:
        return True, tx.TAREA_CAL_ALERTA
    return True, tx.TAREA_CAL_TODO_DIA


def _aviso_cal(msg):
    import sys
    print(msg, file=sys.stderr)


def sincronizar_evento(uid, path=None):
    """Mueve/renombra el evento de Google Calendar de la tarea. (ok, mensaje); nunca lanza."""
    origen, tid = partir_uid(uid)
    d = obtener(tid, path=path) if origen == "propia" and tid is not None else None
    eid = str((d or {}).get("calendar_event_id") or "").strip()
    if not eid:
        return True, ""
    venc = (d or {}).get("vencimiento") or ""
    if not str(venc).strip():
        return True, ""
    from flow_lexa import gcal
    if not gcal.logueado():
        return False, tx.TAREA_SIN_SESION2
    try:
        ini = gcal._parse_dt(venc)
        if ini is None:
            return True, ""
        con_hora = tiene_hora(venc)
        rec = d.get("recordar_min")
        if con_hora:
            gcal.patch(
                eid, titulo=d["texto"], inicio=ini,
                recordar_min=int(rec) if rec is not None else None,
                todo_el_dia=False,
            )
        else:
            if hasattr(ini, "replace"):
                ini = ini.replace(hour=0, minute=0, second=0, microsecond=0)
            fin = ini + datetime.timedelta(days=1)
            gcal.patch(
                eid, titulo=d["texto"], inicio=ini, fin=fin, todo_el_dia=True,
            )
    except Exception as exc:
        motivo = getattr(exc, "mensaje", None) or str(exc) or tx.ERROR_RED
        return False, tx.TAREA_NO_MOVIO.format(motivo=motivo)
    return True, tx.TAREA_EVENTO_MOVIDO


def borrar_evento_de_tarea(tid, path=None):
    """Borra el evento de la tarea y deja la tarea sin id. (ok, mensaje); nunca lanza."""
    d = obtener(tid, path=path)
    eid = str((d or {}).get("calendar_event_id") or "").strip()
    if not eid:
        return True, ""
    from flow_lexa import gcal
    if not gcal.logueado():
        return False, tx.TAREA_SIN_SESION3
    try:
        gcal.borrar(eid, confirmar=False)
    except Exception as exc:
        motivo = getattr(exc, "mensaje", None) or str(exc) or tx.ERROR_RED
        return False, tx.TAREA_NO_BORRO.format(motivo=motivo)
    with conectar(path) as conn:
        conn.execute("UPDATE tareas SET calendar_event_id = '' WHERE id = ?", (int(tid),))
        conn.commit()
    return True, tx.TAREA_BORRO_EVENTO


def crear_desde_linea(p, path=None, ahora=None):
    """Crea una tarea (siempre) a partir de parse_linea. Nunca un recordatorio suelto."""
    if not p or not (p.get("texto") or "").strip():
        raise ValueError("texto vacío")
    tit = (p.get("texto") or "").strip()
    ini = p.get("inicio")
    venc = None
    if ini is not None:
        if p.get("falta_hora") or p.get("todo_el_dia"):
            venc = ini.date().isoformat() if hasattr(ini, "date") else str(ini)[:10]
        else:
            venc = ini.isoformat() if hasattr(ini, "isoformat") else str(ini)
    rec_en = None
    rec_min = p.get("recordar_min")
    if p.get("tipo") == "recordatorio" and ini is not None:
        rec_en = ini.isoformat() if hasattr(ini, "isoformat") else str(ini)
        if venc is None:
            venc = rec_en
    elif rec_min and venc and tiene_hora(venc):
        rec_en = _recordar_desde_venc(venc, rec_min, ahora)
    recordar = True
    if p.get("sin_aviso"):
        recordar = False
        rec_en = None
        rec_min = None
    return crear(
        tit,
        vencimiento=venc,
        prioridad=p.get("prioridad") or "p2",
        responsable=p.get("responsable") or "",
        path=path,
        ahora=ahora,
        recordar=recordar,
        notas=p.get("notas") or "",
        proyecto=p.get("proyecto") or "",
        rrule=p.get("rrule") or "",
        rrule_texto=p.get("rrule_texto") or "",
        recordar_en=rec_en,
        recordar_min=rec_min,
    )


def _es_uid(q):
    s = str(q or "").strip()
    if s.startswith(("t:", "l:")):
        return True
    if s.isdigit():
        return True
    return False


def buscar_texto(query, path=None, ahora=None, filtro="pendientes"):
    """Coincidencia parcial. Nunca actúa. Varias → lista de candidatas."""
    from flow_lexa.tarea_parse import coincide_texto

    q = " ".join(str(query or "").split())
    if not q:
        return []
    if _es_uid(q):
        origen, tid = partir_uid(q if ":" in q else f"t:{q}")
        if origen == "propia":
            d = obtener(tid, path=path)
            if d is None:
                return []
            return [_fila_propia(d, d.get("proyecto"), d.get("proyecto_color"))]
        if origen == "llamada":
            for it in _todas(path=path):
                if it.get("uid") == f"l:{tid}":
                    return [it]
            return []
        return []
    items = listar(filtro=filtro, path=path, ahora=ahora, n=200)
    return [it for it in items if coincide_texto(q, it.get("texto") or "")]


def resolver_texto(query, path=None, ahora=None, filtro="pendientes"):
    """Una sola coincidencia → item. Cero o varias → no actúa."""
    q = " ".join(str(query or "").split())
    if not q:
        return {
            "ok": False, "ambiguo": False, "item": None, "candidatas": [],
            "aviso": tx.CUAL_TAREA,
        }
    hits = buscar_texto(q, path=path, ahora=ahora, filtro=filtro)
    if len(hits) == 1:
        return {
            "ok": True, "ambiguo": False, "item": hits[0], "candidatas": hits,
            "aviso": "",
        }
    if len(hits) == 0:
        return {
            "ok": False, "ambiguo": False, "item": None, "candidatas": [],
            "aviso": tx.NO_TAREA_DICE.format(q=q),
        }
    nombres = ", ".join((h.get("texto") or "") for h in hits[:8])
    return {
        "ok": False, "ambiguo": True, "item": None, "candidatas": hits,
        "aviso": tx.VARIAS_COINCIDEN.format(n=len(hits), nombres=nombres),
    }


def _dt_venc(iso, ahora=None):
    s = str(iso or "").strip()
    if not s:
        return None, False
    tz = _ahora(ahora).tzinfo
    try:
        dt = datetime.datetime.fromisoformat(s.replace(" ", "T"))
        if dt.tzinfo is None:
            dt = con_zona(dt, tz)
        tiene_hora = "T" in s.replace(" ", "T")[10:] or len(s) > 10
        return dt, tiene_hora
    except ValueError:
        pass
    d = _dia(s)
    if d is None:
        return None, False
    return con_zona(datetime.datetime(d.year, d.month, d.day), tz), False


def _parse_hasta(hasta, ahora=None):
    ahora = _ahora(ahora)
    if hasta is None or str(hasta).strip() == "":
        return None
    if isinstance(hasta, datetime.datetime):
        return hasta
    if isinstance(hasta, datetime.date) and not isinstance(hasta, datetime.datetime):
        return datetime.datetime(hasta.year, hasta.month, hasta.day, tzinfo=ahora.tzinfo)
    s = str(hasta).strip()
    s = s.lower()
    for pref in ("para ", "hasta ", "al "):
        if s.startswith(pref):
            s = s[len(pref):].strip()
            break
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        dt, _ = _dt_venc(s, ahora)
        return dt
    from flow_lexa.cal_parse import parse_evento
    ev = parse_evento(s, ahora=ahora, usar_ia=False)
    if ev.get("inicio") is not None:
        return ev["inicio"]
    return None


def posponer(uid, hasta=None, path=None, ahora=None):
    """Pasa el vencimiento a mañana (o a `hasta`). Una sola tarea."""
    ahora = _ahora(ahora)
    origen, tid = partir_uid(uid)
    if origen != "propia" or tid is None:
        return False
    d = obtener(tid, path=path)
    if d is None:
        return False
    destino = _parse_hasta(hasta, ahora=ahora)
    old, tenia_hora = _dt_venc(d.get("vencimiento"), ahora)
    if destino is None:
        if old is not None:
            destino = old + datetime.timedelta(days=1)
        else:
            destino = datetime.datetime(
                ahora.year, ahora.month, ahora.day, tzinfo=ahora.tzinfo
            ) + datetime.timedelta(days=1)
            tenia_hora = False
    elif old is not None and tenia_hora and destino.hour == 0 and destino.minute == 0:
        destino = destino.replace(
            hour=old.hour, minute=old.minute, second=0, microsecond=0,
        )
        tenia_hora = True
    if tenia_hora or (destino.hour or destino.minute):
        venc = destino.isoformat()
    else:
        venc = destino.date().isoformat()
    return actualizar(f"t:{tid}", vencimiento=venc, path=path, ahora=ahora)


def frase_hablar(filtro="hoy", path=None, ahora=None, n=12):
    from flow_lexa.tarea_parse import frase_tareas_hoy
    items = listar(filtro=filtro, path=path, ahora=ahora, n=n)
    textos = [it.get("texto") or "" for it in items]
    return frase_tareas_hoy(textos, filtro=filtro)
