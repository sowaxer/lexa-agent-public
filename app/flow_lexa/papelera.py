"""Papelera de reciclaje: borrado suave, deshacer, retención 7 días.

Nunca escribe en historial.jsonl (hypr-dicta). El diccionario sigue
guardando word_overrides con backup, como hoy. El borrado definitivo
solo toca archivos bajo data_dir/papelera, sin seguir symlinks.
"""
import datetime
import json
import os
import shutil
from pathlib import Path

from flow_lexa.paths import data_dir, exigir_escritura_ok, papelera_dir
from flow_lexa.store import _avisar_export, conectar
from flow_lexa.util import truncar
from flow_lexa import textos as tx

PAPELERA_DIAS = 7
UNDO_MS = 8000

TIPOS = ("llamada", "snippet", "estilo", "diccionario", "historial", "tarea", "nota", "tarea_llamada")
ETIQUETAS = {
    "llamada": tx.NOTAS_TIPO_LLAMADA,
    "snippet": tx.TIPO_SNIPPET,
    "estilo": tx.TIPO_ESTILO,
    "diccionario": tx.DICCIONARIO,
    "historial": tx.DICTADO_TIPO,
    "tarea": tx.TIPO_TAREA,
    "tarea_llamada": tx.TIPO_TAREA,
    "nota": tx.HOY_NOTA,
}


def dias_retencion(path=None):
    bruto = os.environ.get("FLOW_LEXA_PAPELERA_DIAS")
    if bruto is None or str(bruto).strip() == "":
        from flow_lexa import ajustes
        bruto = ajustes.leer("papelera_dias", path=path)
    try:
        n = int(str(bruto).strip())
    except (TypeError, ValueError):
        n = PAPELERA_DIAS
    if n < 1:
        return PAPELERA_DIAS
    return n


def _ahora(ahora=None):
    if ahora is None:
        ahora = datetime.datetime.now(datetime.timezone.utc)
    if ahora.tzinfo is None:
        ahora = ahora.replace(tzinfo=datetime.timezone.utc)
    return ahora.astimezone(datetime.timezone.utc)


def _iso(ahora=None):
    return _ahora(ahora).isoformat()


def _parse(iso):
    s = str(iso or "").strip()
    if not s:
        return _ahora()
    try:
        dt = datetime.datetime.fromisoformat(s)
    except ValueError:
        return _ahora()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(datetime.timezone.utc)


def _json(v):
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except (ValueError, TypeError):
            return {}
    return v if isinstance(v, dict) else {}


def _norm(p):
    return os.path.normpath(os.path.abspath(str(p)))


def _es_dentro_sin_seguir(path, raiz):
    """True si path está bajo raiz. Rechaza si algún componente es symlink."""
    try:
        path_n = _norm(path)
        raiz_n = _norm(raiz)
    except (TypeError, ValueError, OSError):
        return False
    if path_n != raiz_n and not path_n.startswith(raiz_n + os.sep):
        return False
    rel = os.path.relpath(path_n, raiz_n)
    if rel.startswith(".."):
        return False
    cur = raiz_n
    if os.path.islink(cur):
        return False
    if rel in (".", ""):
        return True
    for part in rel.split(os.sep):
        cur = os.path.join(cur, part)
        if os.path.islink(cur):
            return False
    return True


def _rmtree_sin_seguir(path):
    path = Path(path)
    if path.is_symlink() or path.is_file():
        path.unlink()
        return
    try:
        if not path.exists():
            return
    except OSError:
        return
    for child in path.iterdir():
        if child.is_symlink() or child.is_file():
            child.unlink()
        elif child.is_dir():
            _rmtree_sin_seguir(child)
    path.rmdir()


def _asegurar_raiz():
    raiz = papelera_dir()
    exigir_escritura_ok(raiz)
    raiz.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(raiz, 0o700)
    except OSError:
        pass
    return raiz


def _eliminar_arbol_seguro(path):
    """Borra path solo si está bajo papelera/ y no hay symlinks en la cadena."""
    raiz = _asegurar_raiz()
    if not path:
        return False
    p = Path(path)
    if not _es_dentro_sin_seguir(p, raiz):
        return False
    if _norm(p) == _norm(raiz):
        return False
    exigir_escritura_ok(p)
    try:
        _rmtree_sin_seguir(p)
    except OSError:
        return False
    return True


def se_elimina_en_dias(borrado_en, ahora=None, dias=None):
    """Días enteros que faltan (6 d 23 h → 6). 0 = se elimina hoy / ya venció."""
    if dias is None:
        dias = dias_retencion()
    limite = _parse(borrado_en) + datetime.timedelta(days=int(dias))
    resto = limite - _ahora(ahora)
    if resto.total_seconds() <= 0:
        return 0
    return int(resto.days)


def etiqueta_plazo(n):
    return tx.se_elimina(n)


def _fila_publica(row, ahora=None, dias=None):
    d = dict(row)
    d["payload"] = _json(d.get("payload"))
    d["etiqueta_tipo"] = ETIQUETAS.get(d.get("tipo") or "", d.get("tipo") or "")
    n = se_elimina_en_dias(d.get("borrado_en"), ahora=ahora, dias=dias)
    d["dias_restantes"] = n
    d["plazo"] = etiqueta_plazo(n)
    return d


def listar(path=None, ahora=None):
    dias = dias_retencion(path=path)
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT id, tipo, titulo, borrado_en, payload, audio_dir, permanente "
            "FROM papelera WHERE permanente = 0 "
            "ORDER BY borrado_en DESC, id DESC"
        ).fetchall()
        return [_fila_publica(r, ahora=ahora, dias=dias) for r in rows]


def obtener(pid, path=None, ahora=None, incluir_permanente=False):
    dias = dias_retencion(path=path)
    with conectar(path) as conn:
        if incluir_permanente:
            row = conn.execute(
                "SELECT * FROM papelera WHERE id = ?", (int(pid),)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM papelera WHERE id = ? AND permanente = 0",
                (int(pid),),
            ).fetchone()
        if row is None:
            return None
        return _fila_publica(row, ahora=ahora, dias=dias)


def _insertar(tipo, titulo, payload, path=None, ahora=None, audio_dir=None):
    if tipo not in TIPOS:
        raise ValueError("tipo inválido")
    titulo = truncar((titulo or "").strip() or tipo, 80)
    blob = json.dumps(payload or {}, ensure_ascii=False)
    audio = str(audio_dir) if audio_dir else None
    with conectar(path) as conn:
        cur = conn.execute(
            "INSERT INTO papelera (tipo, titulo, borrado_en, payload, audio_dir, permanente) "
            "VALUES (?, ?, ?, ?, ?, 0)",
            (tipo, titulo, _iso(ahora), blob, audio),
        )
        conn.commit()
        return int(cur.lastrowid)


def _actualizar_audio(pid, audio_dir, path=None):
    with conectar(path) as conn:
        conn.execute(
            "UPDATE papelera SET audio_dir = ? WHERE id = ?",
            (str(audio_dir) if audio_dir else None, int(pid)),
        )
        conn.commit()


def _marcar_permanente(pid, path=None):
    with conectar(path) as conn:
        cur = conn.execute(
            "UPDATE papelera SET permanente = 1 WHERE id = ? AND permanente = 0",
            (int(pid),),
        )
        conn.commit()
        return cur.rowcount > 0


def _borrar_fila(pid, path=None):
    with conectar(path) as conn:
        cur = conn.execute("DELETE FROM papelera WHERE id = ?", (int(pid),))
        conn.commit()
        return cur.rowcount > 0


def huellas_historial(path=None):
    """Ocultos de historial (en papelera o ya permanentes). No toca el jsonl."""
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT payload FROM papelera WHERE tipo = 'historial'"
        ).fetchall()
    out = []
    for r in rows:
        p = _json(r["payload"])
        out.append({
            "fecha": str(p.get("fecha") or ""),
            "texto": str(p.get("texto") or ""),
            "app": str(p.get("app") or ""),
            "_i": p.get("_i"),
        })
    return out


def esta_oculto(entrada, huellas=None, path=None):
    if huellas is None:
        huellas = huellas_historial(path=path)
    fecha = str((entrada or {}).get("fecha") or "")
    texto = str((entrada or {}).get("texto") or "")
    app = str((entrada or {}).get("app") or "")
    idx = (entrada or {}).get("_i")
    for h in huellas:
        if h.get("_i") is not None and idx is not None:
            try:
                if int(h["_i"]) == int(idx) and h.get("texto") == texto:
                    return True
            except (TypeError, ValueError):
                pass
        if h.get("fecha") == fecha and h.get("texto") == texto and h.get("app") == app:
            return True
    return False


def _carpeta_audio(row):
    padres = []
    for clave in ("audio_yo", "audio_otra"):
        p = row.get(clave)
        if p:
            padres.append(Path(p).parent)
    if not padres:
        return None
    return padres[0]


def _mover_carpeta(origen, destino):
    origen = Path(origen)
    destino = Path(destino)
    if origen.is_symlink():
        return False
    if not origen.is_dir():
        return False
    exigir_escritura_ok(origen)
    exigir_escritura_ok(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(destino.parent, 0o700)
    except OSError:
        pass
    if destino.exists():
        return False
    shutil.move(str(origen), str(destino))
    try:
        os.chmod(destino, 0o700)
    except OSError:
        pass
    return True


def tirar_llamada(lid, path=None, ahora=None):
    lid = int(lid)
    with conectar(path) as conn:
        row = conn.execute("SELECT * FROM llamadas WHERE id = ?", (lid,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        tareas = [dict(t) for t in conn.execute(
            "SELECT id, texto, hecha, orden, responsable FROM tareas_llamada "
            "WHERE llamada_id = ? ORDER BY orden, id",
            (lid,),
        ).fetchall()]
    padre = _carpeta_audio(d)
    payload = {
        "fila": {k: d.get(k) for k in d},
        "tareas": tareas,
        "audio_dir_orig": str(padre) if padre else None,
        "audio_yo_name": Path(d["audio_yo"]).name if d.get("audio_yo") else None,
        "audio_otra_name": Path(d["audio_otra"]).name if d.get("audio_otra") else None,
    }
    pid = _insertar("llamada", d.get("titulo") or "Llamada", payload, path=path, ahora=ahora)
    dest = None
    if padre is not None:
        dest = _asegurar_raiz() / str(pid)
        movio = False
        try:
            movio = _mover_carpeta(padre, dest)
        except (OSError, RuntimeError):
            movio = False
        if movio:
            _actualizar_audio(pid, dest, path=path)
        else:
            dest = None
    with conectar(path) as conn:
        conn.execute("DELETE FROM tareas_llamada WHERE llamada_id = ?", (lid,))
        conn.execute("DELETE FROM llamadas WHERE id = ?", (lid,))
        conn.commit()
    return pid


def tirar_snippet(sid, path=None, ahora=None):
    sid = int(sid)
    with conectar(path) as conn:
        row = conn.execute(
            "SELECT id, trigger, expansion FROM snippets WHERE id = ?", (sid,)
        ).fetchone()
        if row is None:
            return None
        d = dict(row)
        conn.execute("DELETE FROM snippets WHERE id = ?", (sid,))
        conn.commit()
    pid = _insertar(
        "snippet", d.get("trigger") or "snippet",
        {"id": d["id"], "trigger": d["trigger"], "expansion": d["expansion"]},
        path=path, ahora=ahora,
    )
    _avisar_export(path)
    return pid


def tirar_estilo(eid, path=None, ahora=None):
    eid = int(eid)
    with conectar(path) as conn:
        row = conn.execute(
            "SELECT id, patron, estilo, orden FROM estilos WHERE id = ?", (eid,)
        ).fetchone()
        if row is None:
            return None
        d = dict(row)
        conn.execute("DELETE FROM estilos WHERE id = ?", (eid,))
        conn.commit()
    pid = _insertar(
        "estilo", d.get("patron") or "estilo",
        {"id": d["id"], "patron": d["patron"], "estilo": d["estilo"], "orden": d["orden"]},
        path=path, ahora=ahora,
    )
    _avisar_export(path)
    return pid


def tirar_diccionario(mal, path=None, ahora=None, config_path=None):
    from flow_lexa import diccionario
    mal = str(mal or "").strip()
    if not mal:
        return None
    pares = diccionario.leer(path=config_path)
    bien = None
    nuevos = []
    for a, b in pares:
        if a == mal and bien is None:
            bien = b
            continue
        nuevos.append((a, b))
    if bien is None:
        return None
    diccionario.guardar(nuevos, path=config_path)
    return _insertar(
        "diccionario", f"{mal} → {bien}",
        {"mal": mal, "bien": bien},
        path=path, ahora=ahora,
    )


def tirar_tarea(tid, path=None, ahora=None):
    tid = int(tid)
    with conectar(path) as conn:
        row = conn.execute("SELECT * FROM tareas WHERE id = ?", (tid,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        conn.execute("DELETE FROM tareas WHERE id = ?", (tid,))
        conn.commit()
    return _insertar(
        "tarea", d.get("texto") or tx.TIPO_TAREA,
        {
            "id": d["id"],
            "texto": d.get("texto") or "",
            "hecha": int(bool(d.get("hecha"))),
            "vencimiento": d.get("vencimiento") or "",
            "prioridad": d.get("prioridad") or "p2",
            "responsable": d.get("responsable") or "",
            "creada": d.get("creada") or "",
            "orden": int(d.get("orden") or 0),
            "calendar_event_id": d.get("calendar_event_id") or "",
            "notas": d.get("notas") or "",
            "proyecto_id": d.get("proyecto_id"),
            "rrule": d.get("rrule") or "",
            "rrule_texto": d.get("rrule_texto") or "",
            "recordar_en": d.get("recordar_en") or "",
            "recordar_min": d.get("recordar_min"),
        },
        path=path, ahora=ahora,
    )


def tirar_tarea_llamada(tid, path=None, ahora=None):
    tid = int(tid)
    with conectar(path) as conn:
        row = conn.execute("SELECT * FROM tareas_llamada WHERE id = ?", (tid,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        conn.execute("DELETE FROM tareas_llamada WHERE id = ?", (tid,))
        conn.commit()
    return _insertar("tarea_llamada", d.get("texto") or tx.TIPO_TAREA, d, path=path, ahora=ahora)


def _restaurar_tarea_llamada(item, path):
    p = item.get("payload") or {}
    if not (p.get("texto") or "").strip():
        return False
    with conectar(path) as conn:
        # Si la grabación ya no está, la tarea no tiene dónde volver.
        if conn.execute("SELECT 1 FROM llamadas WHERE id = ?", (p.get("llamada_id"),)).fetchone() is None:
            return False
        conn.execute(
            "INSERT OR REPLACE INTO tareas_llamada "
            "(id, llamada_id, texto, hecha, orden, responsable, hecha_en) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (p.get("id"), p.get("llamada_id"), p["texto"], int(bool(p.get("hecha"))),
             int(p.get("orden") or 0), p.get("responsable") or "", p.get("hecha_en") or ""),
        )
        conn.commit()
    _borrar_fila(item["id"], path=path)
    return True


def _restaurar_tarea(item, path):
    p = item.get("payload") or {}
    texto = (p.get("texto") or "").strip()
    if not texto:
        return False
    tid = p.get("id")
    cols = (
        "texto", "hecha", "vencimiento", "prioridad", "responsable", "creada",
        "orden", "calendar_event_id", "notas", "proyecto_id", "rrule",
        "rrule_texto", "recordar_en", "recordar_min",
    )
    vals = (
        texto, int(bool(p.get("hecha"))), p.get("vencimiento") or None,
        p.get("prioridad") or "p2", p.get("responsable") or "",
        p.get("creada") or _iso(), int(p.get("orden") or 0),
        p.get("calendar_event_id") or "", p.get("notas") or "",
        p.get("proyecto_id"), p.get("rrule") or "", p.get("rrule_texto") or "",
        p.get("recordar_en") or None, p.get("recordar_min"),
    )
    with conectar(path) as conn:
        try:
            if tid is not None:
                ph = ",".join("?" * (len(cols) + 1))
                conn.execute(
                    "INSERT INTO tareas (id, " + ", ".join(cols) + ") VALUES (" + ph + ")",
                    (int(tid),) + vals,
                )
            else:
                raise ValueError("sin id")
        except Exception:
            ph = ",".join("?" * len(cols))
            conn.execute(
                "INSERT INTO tareas (" + ", ".join(cols) + ") VALUES (" + ph + ")",
                vals,
            )
        conn.commit()
    _borrar_fila(item["id"], path=path)
    return True


def tirar_historial(entrada, path=None, ahora=None):
    """Marca oculta en SQLite. No escribe el jsonl de hypr-dicta."""
    if not isinstance(entrada, dict):
        return None
    texto = str(entrada.get("texto") or "")
    if not texto:
        return None
    payload = {
        "fecha": str(entrada.get("fecha") or ""),
        "texto": texto,
        "app": str(entrada.get("app") or ""),
        "_i": entrada.get("_i"),
    }
    titulo = truncar(texto, 60)
    return _insertar("historial", titulo, payload, path=path, ahora=ahora)


def _restaurar_llamada(item, path):
    payload = item.get("payload") or {}
    fila = payload.get("fila") or {}
    if not fila:
        return False
    lid = fila.get("id")
    audio_dir = item.get("audio_dir")
    orig = payload.get("audio_dir_orig")
    yo_name = payload.get("audio_yo_name")
    otra_name = payload.get("audio_otra_name")
    yo = fila.get("audio_yo")
    otra = fila.get("audio_otra")
    if audio_dir and orig:
        src = Path(audio_dir)
        dest = Path(orig)
        if dest.exists():
            dest = papelera_dir().parent / "llamadas" / "restauradas" / str(item["id"])
        try:
            if src.is_dir() and not src.is_symlink() and _es_dentro_sin_seguir(src, papelera_dir()):
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                if yo_name:
                    yo = str(dest / yo_name)
                if otra_name:
                    otra = str(dest / otra_name)
        except (OSError, RuntimeError):
            pass
    cols = (
        "id, titulo, fecha, duracion, resumen, decisiones, transcripcion, "
        "audio_yo, audio_otra, plantilla, estado, cerebro_path, cerebro_fecha"
    )
    vals = (
        lid, fila.get("titulo") or "Llamada", fila.get("fecha") or "",
        int(fila.get("duracion") or 0), fila.get("resumen") or "",
        fila.get("decisiones") if isinstance(fila.get("decisiones"), str)
        else json.dumps(fila.get("decisiones") or [], ensure_ascii=False),
        fila.get("transcripcion") if isinstance(fila.get("transcripcion"), str)
        else json.dumps(fila.get("transcripcion") or [], ensure_ascii=False),
        yo, otra, fila.get("plantilla") or "reunion", fila.get("estado") or "",
        fila.get("cerebro_path") or None, fila.get("cerebro_fecha") or None,
    )
    with conectar(path) as conn:
        try:
            conn.execute(
                f"INSERT INTO llamadas ({cols}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                vals,
            )
            nuevo_id = lid
        except Exception:
            conn.execute(
                "INSERT INTO llamadas (titulo, fecha, duracion, resumen, decisiones, "
                "transcripcion, audio_yo, audio_otra, plantilla, estado, "
                "cerebro_path, cerebro_fecha) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                vals[1:],
            )
            nuevo_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        for t in payload.get("tareas") or []:
            texto = (t.get("texto") or "").strip()
            if not texto:
                continue
            tid = t.get("id")
            campos = (nuevo_id, texto, int(bool(t.get("hecha"))), int(t.get("orden") or 0),
                      t.get("responsable") or "")
            if tid is not None:
                try:
                    conn.execute(
                        "INSERT INTO tareas_llamada "
                        "(id, llamada_id, texto, hecha, orden, responsable) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (int(tid),) + campos,
                    )
                    continue
                except Exception:
                    pass
            conn.execute(
                "INSERT INTO tareas_llamada "
                "(llamada_id, texto, hecha, orden, responsable) "
                "VALUES (?, ?, ?, ?, ?)",
                campos,
            )
        conn.commit()
    _borrar_fila(item["id"], path=path)
    return True


def _restaurar_snippet(item, path):
    p = item.get("payload") or {}
    trigger = (p.get("trigger") or "").strip()
    expansion = p.get("expansion") if p.get("expansion") is not None else ""
    if not trigger:
        return False
    sid = p.get("id")
    with conectar(path) as conn:
        try:
            if sid is not None:
                conn.execute(
                    "INSERT INTO snippets (id, trigger, expansion) VALUES (?, ?, ?)",
                    (int(sid), trigger, expansion),
                )
            else:
                raise ValueError("sin id")
        except Exception:
            conn.execute(
                "INSERT INTO snippets (trigger, expansion) VALUES (?, ?)",
                (trigger, expansion),
            )
        conn.commit()
    _borrar_fila(item["id"], path=path)
    _avisar_export(path)
    return True


def _restaurar_estilo(item, path):
    p = item.get("payload") or {}
    patron = (p.get("patron") or "").strip()
    estilo = (p.get("estilo") or "").strip().lower()
    if not patron or not estilo:
        return False
    eid = p.get("id")
    orden = int(p.get("orden") or 0)
    with conectar(path) as conn:
        try:
            if eid is not None:
                conn.execute(
                    "INSERT INTO estilos (id, patron, estilo, orden) VALUES (?, ?, ?, ?)",
                    (int(eid), patron, estilo, orden),
                )
            else:
                raise ValueError("sin id")
        except Exception:
            conn.execute(
                "INSERT INTO estilos (patron, estilo, orden) VALUES (?, ?, ?)",
                (patron, estilo, orden),
            )
        conn.commit()
    _borrar_fila(item["id"], path=path)
    _avisar_export(path)
    return True


def _restaurar_diccionario(item, path, config_path=None):
    from flow_lexa import diccionario
    p = item.get("payload") or {}
    mal, bien = str(p.get("mal") or "").strip(), str(p.get("bien") or "").strip()
    if not mal:
        return False
    pares = [(a, b) for a, b in diccionario.leer(path=config_path) if a != mal]
    pares.append((mal, bien))
    diccionario.guardar(pares, path=config_path)
    _borrar_fila(item["id"], path=path)
    return True


def tirar_nota(path_nota, ahora=None, db_path=None):
    """Mueve una nota del cerebro a la papelera (contenido en SQLite)."""
    p = Path(path_nota)
    exigir_escritura_ok(p)
    try:
        if not p.is_file() or p.is_symlink():
            return None
        texto = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    payload = {"path": str(p), "texto": texto, "nombre": p.name}
    pid = _insertar("nota", p.stem, payload, path=db_path, ahora=ahora)
    try:
        p.unlink()
    except OSError:
        pass
    return pid


def _restaurar_nota(item, path):
    p = item.get("payload") or {}
    dest = Path(p.get("path") or "")
    texto = p.get("texto")
    if not dest.name or texto is None:
        return False
    exigir_escritura_ok(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest = dest.with_name(dest.stem + "-rest" + dest.suffix)
    dest.write_text(texto, encoding="utf-8")
    try:
        os.chmod(dest, 0o600)
    except OSError:
        pass
    _borrar_fila(item["id"], path=path)
    return True


def _restaurar_historial(item, path):
    """Saca la marca de oculto. El jsonl no se toca."""
    return _borrar_fila(item["id"], path=path)


def restaurar(pid, path=None, config_path=None):
    item = obtener(pid, path=path)
    if item is None:
        return False
    tipo = item.get("tipo")
    if tipo == "llamada":
        return _restaurar_llamada(item, path)
    if tipo == "snippet":
        return _restaurar_snippet(item, path)
    if tipo == "estilo":
        return _restaurar_estilo(item, path)
    if tipo == "diccionario":
        return _restaurar_diccionario(item, path, config_path=config_path)
    if tipo == "historial":
        return _restaurar_historial(item, path)
    if tipo == "tarea":
        return _restaurar_tarea(item, path)
    if tipo == "tarea_llamada":
        return _restaurar_tarea_llamada(item, path)
    if tipo == "nota":
        return _restaurar_nota(item, path)
    return False


def ultimo(path=None):
    items = listar(path=path)
    return items[0] if items else None


def eliminar_para_siempre(pid, path=None):
    item = obtener(pid, path=path, incluir_permanente=False)
    if item is None:
        return False
    if item.get("tipo") == "historial":
        return _marcar_permanente(pid, path=path)
    audio = item.get("audio_dir")
    if audio:
        _eliminar_arbol_seguro(audio)
    return _borrar_fila(pid, path=path)


def purgar(path=None, ahora=None):
    """Elimina (o fija ocultos de historial) con más de N días. Reloj inyectable."""
    ahora = _ahora(ahora)
    dias = dias_retencion(path=path)
    n = 0
    for item in listar(path=path, ahora=ahora):
        limite = _parse(item.get("borrado_en")) + datetime.timedelta(days=dias)
        if ahora < limite:
            continue
        if eliminar_para_siempre(item["id"], path=path):
            n += 1
    return n


def vaciar(path=None):
    n = 0
    for item in listar(path=path):
        if eliminar_para_siempre(item["id"], path=path):
            n += 1
    return n
