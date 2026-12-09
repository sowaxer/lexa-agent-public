"""Llamadas en SQLite + nota corta a la carpeta Obsidian (Inbox)."""
import datetime
import json
import os
import re
import shutil
from pathlib import Path

from flow_lexa.paths import cerebro_dir, exigir_escritura_ok
from flow_lexa.store import conectar
from flow_lexa.util import formatear_duracion, preview_plano, truncar
from flow_lexa import textos as tx


def _json_lista(v):
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except (ValueError, TypeError):
            return []
    if not isinstance(v, list):
        return []
    return v


def tipo_de(plantilla):
    """'clase' si la plantilla es Clase; si no, 'llamada' (filtro Grabaciones)."""
    from flow_lexa.resumen import clave_plantilla
    return "clase" if clave_plantilla(plantilla) == "clase" else "llamada"


def _fila(row, tareas=None):
    d = dict(row)
    d["decisiones"] = _json_lista(d.get("decisiones"))
    d["transcripcion"] = _json_lista(d.get("transcripcion"))
    d["tareas"] = tareas if tareas is not None else []
    d["plantilla"] = d.get("plantilla") or "reunion"
    d["estado"] = d.get("estado") or ""
    d["cerebro_path"] = d.get("cerebro_path") or ""
    d["cerebro_fecha"] = d.get("cerebro_fecha") or ""
    d["mis_notas"] = d.get("mis_notas") or ""
    d["tipo"] = tipo_de(d["plantilla"])
    d["bytes"] = _tamano_audio(d)
    if d["estado"] == "transcribiendo":
        d["subtitulo"] = tx.TRANSCRIBIENDO
    elif d["estado"] == "resumiendo":
        d["subtitulo"] = tx.LEXA_RESUMIENDO
    elif d["estado"] == "interrumpida":
        d["subtitulo"] = tx.INTERRUMPIDA
    else:
        preview = (d.get("mis_notas") or "").strip() or (d.get("resumen") or "")
        d["subtitulo"] = preview_plano(preview, 72) or truncar(preview, 72)
    return d


def _tamano_audio(d):
    n = 0
    for clave in ("audio_yo", "audio_otra"):
        p = d.get(clave)
        if not p:
            continue
        try:
            n += Path(p).stat().st_size
        except OSError:
            pass
    return n


def _tareas_de(conn, lid):
    rows = conn.execute(
        "SELECT id, texto, hecha, orden, responsable FROM tareas_llamada "
        "WHERE llamada_id = ? ORDER BY orden, id",
        (int(lid),),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["responsable"] = d.get("responsable") or ""
        out.append(d)
    return out


def listar(q="", path=None, tipo=None):
    q = (q or "").strip().lower()
    tipo = (tipo or "").strip().lower()
    if tipo in ("todas", "all", "*"):
        tipo = ""
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT * FROM llamadas ORDER BY fecha DESC, id DESC"
        ).fetchall()
        out = []
        for r in rows:
            d = _fila(r, _tareas_de(conn, r["id"]))
            if tipo in ("clase", "clases") and d.get("tipo") != "clase":
                continue
            # Llamadas = todo lo que no es Clase
            if tipo in ("llamada", "llamadas") and d.get("tipo") == "clase":
                continue
            if q:
                blob = " ".join([
                    d.get("titulo") or "",
                    d.get("resumen") or "",
                    d.get("mis_notas") or "",
                    d.get("fecha") or "",
                    json.dumps(d.get("transcripcion"), ensure_ascii=False),
                    " ".join(
                        f"{t.get('texto') or ''} {t.get('responsable') or ''}"
                        for t in d["tareas"]
                    ),
                ]).lower()
                if q not in blob:
                    continue
            out.append(d)
        return out


def obtener(lid, path=None):
    with conectar(path) as conn:
        row = conn.execute("SELECT * FROM llamadas WHERE id = ?", (int(lid),)).fetchone()
        if row is None:
            return None
        return _fila(row, _tareas_de(conn, lid))


def _parte_tarea(t):
    from flow_lexa.resumen import normalizar_responsable
    if isinstance(t, dict):
        texto = t.get("texto") or ""
        hecha = int(bool(t.get("hecha")))
        resp = normalizar_responsable(t.get("responsable") or "")
    else:
        texto, hecha, resp = str(t), 0, ""
    texto = str(texto).strip()
    return texto, hecha, resp


def guardar(titulo, fecha, duracion, resumen="", tareas=None, decisiones=None,
            transcripcion=None, audio_yo=None, audio_otra=None, plantilla=None,
            estado="", path=None):
    from flow_lexa.resumen import clave_plantilla
    titulo = (titulo or "").strip() or "Llamada"
    resumen = resumen if resumen is not None else ""
    plantilla = clave_plantilla(plantilla)
    estado = str(estado or "")
    dec = json.dumps(list(decisiones or []), ensure_ascii=False)
    trans = json.dumps(list(transcripcion or []), ensure_ascii=False)
    with conectar(path) as conn:
        cur = conn.execute(
            "INSERT INTO llamadas (titulo, fecha, duracion, resumen, decisiones, "
            "transcripcion, audio_yo, audio_otra, plantilla, estado) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (titulo, fecha, int(duracion or 0), resumen, dec, trans,
             str(audio_yo) if audio_yo else None,
             str(audio_otra) if audio_otra else None,
             plantilla, estado),
        )
        lid = cur.lastrowid
        for i, t in enumerate(tareas or []):
            texto, hecha, resp = _parte_tarea(t)
            if not texto:
                continue
            conn.execute(
                "INSERT INTO tareas_llamada "
                "(llamada_id, texto, hecha, orden, responsable) "
                "VALUES (?, ?, ?, ?, ?)",
                (lid, texto, hecha, i, resp),
            )
        conn.commit()
        return lid


def en_proceso(path=None):
    """Llamadas con estado transcribiendo/resumiendo, más reciente primero."""
    out = []
    for d in listar(path=path):
        if d.get("estado") in ("transcribiendo", "resumiendo"):
            out.append(d)
    return out


def en_proceso_ligero(path=None):
    """[(id, estado)] de llamadas transcribiendo/resumiendo, más reciente primero.

    Misma respuesta que `en_proceso` pero sin leer transcripciones ni tareas:
    la usa el tick de 400 ms de la ventana.
    """
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT id, estado FROM llamadas "
            "WHERE estado IN ('transcribiendo', 'resumiendo') "
            "ORDER BY fecha DESC, id DESC"
        ).fetchall()
    return [(r["id"], r["estado"] or "") for r in rows]


def firma_lista(path=None):
    """(cantidad, id máximo) de llamadas, sin cargar filas."""
    with conectar(path) as conn:
        r = conn.execute("SELECT COUNT(*), COALESCE(MAX(id), 0) FROM llamadas").fetchone()
    return (int(r[0]), int(r[1]))


def resumen_mes(hoy=None, path=None):
    """Conteo y minutos de llamadas del mes de `hoy`."""
    from flow_lexa.paths import hoy as fecha_hoy
    hoy = hoy or fecha_hoy()
    pref = hoy.isoformat()[:7]
    n = 0
    segs = 0
    for c in listar(path=path):
        if str(c.get("fecha") or "").startswith(pref):
            n += 1
            try:
                segs += int(c.get("duracion") or 0)
            except (TypeError, ValueError):
                pass
    return {
        "n": n,
        "segundos": segs,
        "minutos": int(round(segs / 60.0)) if segs else 0,
    }


def tareas_pendientes(n=12, path=None):
    """Tareas sin tildar de las llamadas más recientes, con responsable."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = 12
    n = max(1, min(n, 50))
    out = []
    for c in listar(path=path):
        for t in c.get("tareas") or []:
            if t.get("hecha"):
                continue
            out.append({
                "id": t["id"],
                "texto": t.get("texto") or "",
                "responsable": t.get("responsable") or "",
                "llamada_id": c["id"],
                "llamada": c.get("titulo") or "",
                "fecha": c.get("fecha") or "",
            })
            if len(out) >= n:
                return out
    return out


def marcar_tarea(tid, hecha, path=None):
    with conectar(path) as conn:
        cur = conn.execute(
            "UPDATE tareas_llamada SET hecha = ?, hecha_en = ? WHERE id = ?",
            (1 if hecha else 0,
             datetime.datetime.now().isoformat(timespec="seconds") if hecha else "",
             int(tid)),
        )
        conn.commit()
        return cur.rowcount > 0


def actualizar_tarea(tid, texto, path=None):
    texto = " ".join(str(texto or "").split())
    if not texto:
        return False
    with conectar(path) as conn:
        cur = conn.execute(
            "UPDATE tareas_llamada SET texto = ? WHERE id = ?", (texto, int(tid)),
        )
        conn.commit()
        return cur.rowcount > 0


def guardar_mis_notas(lid, texto, path=None):
    """Guarda las notas del usuario (autosave). No toca resumen ni audio."""
    d = obtener(lid, path=path)
    if d is None:
        return False
    with conectar(path) as conn:
        conn.execute(
            "UPDATE llamadas SET mis_notas = ? WHERE id = ?",
            (str(texto if texto is not None else ""), int(lid)),
        )
        conn.commit()
    return True


def actualizar_titulo(lid, titulo, path=None):
    """Renombra la nota. Conserva el resto."""
    d = obtener(lid, path=path)
    if d is None:
        return False
    titulo = (titulo or "").strip() or "Llamada"
    with conectar(path) as conn:
        conn.execute(
            "UPDATE llamadas SET titulo = ? WHERE id = ?",
            (titulo, int(lid)),
        )
        conn.commit()
    return True


def actualizar_resumen(lid, titulo=None, resumen=None, tareas=None,
                       decisiones=None, plantilla=None, transcripcion=None,
                       estado=None, path=None):
    """Reemplaza resumen/tareas/decisiones. Conserva audio y transcripción."""
    from flow_lexa.resumen import clave_plantilla
    d = obtener(lid, path=path)
    if d is None:
        return False
    titulo = (titulo if titulo is not None else d.get("titulo") or "").strip() or "Llamada"
    resumen = d.get("resumen") or "" if resumen is None else resumen
    plantilla = clave_plantilla(plantilla if plantilla is not None else d.get("plantilla"))
    dec = json.dumps(list(decisiones if decisiones is not None else d.get("decisiones") or []),
                     ensure_ascii=False)
    estado_v = d.get("estado") or "" if estado is None else str(estado or "")
    campos = "titulo = ?, resumen = ?, decisiones = ?, plantilla = ?, estado = ?"
    vals = [titulo, resumen, dec, plantilla, estado_v]
    if transcripcion is not None:
        campos += ", transcripcion = ?"
        vals.append(json.dumps(list(transcripcion), ensure_ascii=False))
    vals.append(int(lid))
    with conectar(path) as conn:
        conn.execute(
            f"UPDATE llamadas SET {campos} WHERE id = ?",
            tuple(vals),
        )
        if tareas is not None:
            conn.execute("DELETE FROM tareas_llamada WHERE llamada_id = ?", (int(lid),))
            for i, t in enumerate(tareas or []):
                texto, hecha, resp = _parte_tarea(t)
                if not texto:
                    continue
                conn.execute(
                    "INSERT INTO tareas_llamada "
                    "(llamada_id, texto, hecha, orden, responsable) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (int(lid), texto, hecha, i, resp),
                )
        conn.commit()
    return True


def re_resumir(lid, plantilla=None, path=None, confirmar_usd=None, **_ignorar):
    """Vuelve a mandar SOLO el texto. No pisa el resumen si Anthropic falla.

    Lexa clasifica clase/llamada en el mismo llamado (plantilla se ignora).
    """
    from flow_lexa import calendario, resumen, transcribir
    d = obtener(lid, path=path)
    if d is None:
        return {"ok": False, "motivo": tx.NO_ENCONTRE_LLAMADA, "llamada": None}
    _ = plantilla  # compat; el tipo lo detecta resumen.resumir
    texto = transcribir.como_texto(d.get("transcripcion"))
    datos = resumen.resumir(
        texto,
        confirmar_usd=confirmar_usd,
        mis_notas=d.get("mis_notas") or "",
    )
    if not datos.get("ok"):
        return {"ok": False, "motivo": datos.get("resumen") or "", "llamada": d}
    cal = calendario.titulo_para(d.get("fecha"))
    titulo = cal or datos.get("titulo") or d.get("titulo") or "Llamada"
    plantilla_ok = datos.get("plantilla") or resumen.plantilla_de_tipo(
        datos.get("tipo")
    )
    actualizar_resumen(
        lid,
        titulo=titulo,
        resumen=datos.get("resumen") or "",
        tareas=datos.get("tareas") or [],
        decisiones=datos.get("decisiones") or [],
        plantilla=plantilla_ok,
        path=path,
    )
    return {"ok": True, "motivo": "", "llamada": obtener(lid, path=path)}


def borrar(lid, path=None):
    """Borrado suave: mueve audio a la papelera y saca la fila. True si existía."""
    from flow_lexa.papelera import tirar_llamada
    return tirar_llamada(lid, path=path) is not None


def _slug(titulo):
    s = re.sub(r"[^\w\s-]", "", (titulo or "").lower(), flags=re.UNICODE)
    s = re.sub(r"[-\s]+", "-", s).strip("-")
    return (s[:60] or "llamada")


def _linea_tarea(t):
    marca = "x" if t.get("hecha") else " "
    texto = t.get("texto") or ""
    resp = (t.get("responsable") or "").strip()
    if resp:
        return f"- [{marca}] {texto} · {resp}"
    return f"- [{marca}] {texto}"


def _nota(d, con_transcripcion=False):
    lineas = [f"# {d['titulo']}", ""]
    meta = d.get("fecha") or ""
    if d.get("duracion"):
        meta = f"{meta} · {formatear_duracion(d['duracion'])}".strip(" ·")
    plantilla = d.get("plantilla") or ""
    if plantilla:
        from flow_lexa.resumen import etiqueta_plantilla
        meta = f"{meta} · {etiqueta_plantilla(plantilla)}".strip(" ·")
    if meta:
        lineas += [meta, ""]
    mis = (d.get("mis_notas") or "").strip()
    if mis:
        lineas += ["## Mis notas", mis, ""]
    lineas += ["## Resumen", d.get("resumen") or "(sin resumen)", ""]
    lineas.append("## Tareas")
    if d["tareas"]:
        for t in d["tareas"]:
            lineas.append(_linea_tarea(t))
    else:
        lineas.append("- (ninguna)")
    lineas.append("")
    if d.get("decisiones"):
        lineas.append("## Decisiones")
        for x in d["decisiones"]:
            lineas.append(f"- {x}")
        lineas.append("")
    if con_transcripcion:
        from flow_lexa.hablantes import transcripcion_md
        lineas.append("## Transcripción")
        segs = d.get("transcripcion") or []
        md = transcripcion_md(segs).rstrip()
        lineas.append(md)
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def nota_cerebro(lid, path=None):
    """Markdown corto: título, resumen, tareas, decisiones. SIN transcripción."""
    d = obtener(lid, path=path)
    if d is None:
        return None
    return _nota(d, con_transcripcion=False)


def nota_completa(lid, path=None):
    """Resumen arriba, transcripción abajo. Para nota.md junto al audio."""
    d = obtener(lid, path=path)
    if d is None:
        return None
    return _nota(d, con_transcripcion=True)


def _dir_audio(d):
    for clave in ("audio_yo", "audio_otra"):
        p = d.get(clave)
        if p:
            return Path(p).parent
    return None


def _escribir_md(destino, texto):
    exigir_escritura_ok(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, destino)
    try:
        os.chmod(destino, 0o600)
    except OSError:
        pass
    return destino


def guardar_nota_local(lid, path=None):
    """Escribe nota.md al lado de los WAV. None si no hay carpeta de audio."""
    d = obtener(lid, path=path)
    if d is None:
        return None
    carpeta = _dir_audio(d)
    if carpeta is None:
        return None
    texto = nota_completa(lid, path=path)
    return _escribir_md(carpeta / "nota.md", texto)


def _en_inbox(p, inbox=None):
    try:
        dest = Path(p).resolve()
        raiz = Path(inbox) if inbox else cerebro_dir()
        if raiz is None:
            return False
        raiz = raiz.resolve()
    except OSError:
        return False
    try:
        dest.relative_to(raiz)
    except ValueError:
        return False
    return dest.suffix.lower() == ".md" and dest.parent == raiz


def marcar_cerebro(lid, archivo, fecha=None, path=None):
    with conectar(path) as conn:
        conn.execute(
            "UPDATE llamadas SET cerebro_path = ?, cerebro_fecha = ? WHERE id = ?",
            (
                str(archivo) if archivo else None,
                str(fecha) if fecha else None,
                int(lid),
            ),
        )
        conn.commit()
    return True


def estado_cerebro(lid, path=None):
    """Si el .md sigue en Inbox: enviado. Si el archivo ya no existe: estado limpio."""
    d = obtener(lid, path=path)
    if d is None:
        return {"enviado": False, "path": None, "fecha": "", "llamada": None}
    bruto = (d.get("cerebro_path") or "").strip()
    if not bruto:
        return {"enviado": False, "path": None, "fecha": "", "llamada": d}
    p = Path(bruto)
    inbox = cerebro_dir()
    if inbox is None:
        return {"enviado": False, "path": None, "fecha": "", "llamada": d}
    if (not p.is_file()) or p.is_symlink() or (not _en_inbox(p, inbox)):
        marcar_cerebro(lid, None, None, path=path)
        d = obtener(lid, path=path)
        return {"enviado": False, "path": None, "fecha": "", "llamada": d}
    return {
        "enviado": True,
        "path": p,
        "fecha": d.get("cerebro_fecha") or "",
        "llamada": d,
    }


def enviar_cerebro(lid, dest=None, path=None, actualizar=False):
    """Escribe .md SOLO en Inbox (sin transcripción). Reusa el mismo archivo."""
    d = obtener(lid, path=path)
    if d is None:
        return None
    texto = nota_cerebro(lid, path=path)
    carpeta = Path(dest) if dest else cerebro_dir()
    if carpeta is None:
        return None
    if carpeta.name != "Inbox":
        carpeta = cerebro_dir()
    exigir_escritura_ok(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(carpeta, 0o700)
    except OSError:
        pass
    est = estado_cerebro(lid, path=path)
    destino = est.get("path") if (actualizar or est.get("enviado")) else None
    if destino is not None:
        destino = Path(destino)
        if not _en_inbox(destino, carpeta):
            destino = None
    if destino is None:
        fecha = str(d.get("fecha") or "")[:10] or "llamada"
        nombre = f"{fecha}-{_slug(d['titulo'])}.md"
        destino = carpeta / nombre
        n = 2
        while destino.exists():
            destino = carpeta / f"{fecha}-{_slug(d['titulo'])}-{n}.md"
            n += 1
    _escribir_md(destino, texto)
    from flow_lexa.cerebro import ahora as cerebro_ahora
    marcar_cerebro(lid, destino, cerebro_ahora().strftime("%Y-%m-%d %H:%M"), path=path)
    try:
        guardar_nota_local(lid, path=path)
    except (OSError, RuntimeError):
        pass
    return destino


def quitar_cerebro(lid, path=None, ahora=None):
    """Mueve la nota a la papelera de flow-lexa. No borra definitivo."""
    est = estado_cerebro(lid, path=path)
    if not est.get("enviado") or est.get("path") is None:
        return None
    from flow_lexa.papelera import tirar_nota
    pid = tirar_nota(est["path"], ahora=ahora, db_path=path)
    marcar_cerebro(lid, None, None, path=path)
    return pid


