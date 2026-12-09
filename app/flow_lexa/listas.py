"""Listas con nombre (compras, etc.). SQLite. Migración sin borrar datos."""
import datetime
import os

from flow_lexa.store import conectar
from flow_lexa.tarea_parse import (
    _norm,
    frase_lista as _frase_una,
    frase_listas as _frase_todas,
)
from flow_lexa import textos as tx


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
    return datetime.datetime.now().astimezone()


def _iso(dt):
    if dt is None:
        return ""
    if hasattr(dt, "isoformat"):
        return dt.isoformat()
    return str(dt)


def _nom(nombre):
    return _norm(nombre).strip(" .,'\"")


def asegurar(nombre, path=None, ahora=None):
    nom = _nom(nombre)
    if not nom:
        raise ValueError("nombre vacío")
    with conectar(path) as conn:
        row = conn.execute(
            "SELECT id FROM listas WHERE nombre = ? COLLATE NOCASE", (nom,)
        ).fetchone()
        if row:
            return int(row["id"])
        n = conn.execute("SELECT COUNT(*) AS n FROM listas").fetchone()["n"]
        cur = conn.execute(
            "INSERT INTO listas (nombre, creada, orden) VALUES (?, ?, ?)",
            (nom, _iso(_ahora(ahora)), int(n)),
        )
        conn.commit()
        return int(cur.lastrowid)


def obtener(lid=None, nombre=None, path=None):
    with conectar(path) as conn:
        row = None
        if lid is not None:
            row = conn.execute(
                "SELECT * FROM listas WHERE id = ?", (int(lid),)
            ).fetchone()
        elif nombre:
            row = conn.execute(
                "SELECT * FROM listas WHERE nombre = ? COLLATE NOCASE",
                (_nom(nombre),),
            ).fetchone()
        if row is None:
            return None
        d = dict(row)
        items = conn.execute(
            "SELECT * FROM lista_items WHERE lista_id = ? ORDER BY orden, id",
            (d["id"],),
        ).fetchall()
        d["items"] = [dict(it) for it in items]
        d["n"] = len(d["items"])
        d["n_pend"] = sum(1 for it in d["items"] if not it.get("hecha"))
        return d


def listar(path=None):
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT * FROM listas ORDER BY orden, nombre COLLATE NOCASE"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            items = conn.execute(
                "SELECT * FROM lista_items WHERE lista_id = ? ORDER BY orden, id",
                (d["id"],),
            ).fetchall()
            d["items"] = [dict(it) for it in items]
            d["n"] = len(d["items"])
            d["n_pend"] = sum(1 for it in d["items"] if not it.get("hecha"))
            out.append(d)
        return out


def agregar_items(nombre, items, path=None, ahora=None):
    """Crea la lista si no existe y suma ítems. No duplica (sin distinción de mayúsculas)."""
    nom = _nom(nombre)
    if not nom:
        raise ValueError("nombre vacío")
    limpios = []
    vistos = set()
    for it in items or []:
        t = _norm(it)
        k = t.lower()
        if not t or k in vistos:
            continue
        vistos.add(k)
        limpios.append(t)
    lid = asegurar(nom, path=path, ahora=ahora)
    ahora = _ahora(ahora)
    agregados = []
    with conectar(path) as conn:
        existentes = {
            (r["texto"] or "").strip().lower()
            for r in conn.execute(
                "SELECT texto FROM lista_items WHERE lista_id = ?", (lid,)
            ).fetchall()
        }
        orden = conn.execute(
            "SELECT COALESCE(MAX(orden), -1) AS o FROM lista_items WHERE lista_id = ?",
            (lid,),
        ).fetchone()["o"]
        for t in limpios:
            if t.lower() in existentes:
                continue
            orden += 1
            cur = conn.execute(
                "INSERT INTO lista_items (lista_id, texto, hecha, orden, creada) "
                "VALUES (?, ?, 0, ?, ?)",
                (lid, t, int(orden), _iso(ahora)),
            )
            existentes.add(t.lower())
            agregados.append({"id": int(cur.lastrowid), "texto": t, "hecha": 0})
        conn.commit()
    d = obtener(lid=lid, path=path)
    d["agregados"] = agregados
    return d


def crear_con_items(nombre, items, path=None, ahora=None):
    """Crea o reusa la lista y pone los ítems (suma, no borra los viejos)."""
    return agregar_items(nombre, items, path=path, ahora=ahora)


def frase_hablar(nombre=None, path=None):
    if nombre:
        d = obtener(nombre=nombre, path=path)
        if d is None:
            return tx.NO_ENCONTRE_LISTA.format(nombre=_nom(nombre))
        textos = [it.get("texto") or "" for it in d.get("items") or [] if not it.get("hecha")]
        return _frase_una(d.get("nombre") or nombre, textos)
    todas = listar(path=path)
    if len(todas) == 1:
        return frase_hablar(nombre=todas[0].get("nombre"), path=path)
    return _frase_todas([x.get("nombre") for x in todas])


def como_json(d):
    if not d:
        return None
    return {
        "id": d.get("id"),
        "nombre": d.get("nombre") or "",
        "creada": d.get("creada") or "",
        "n": d.get("n") or 0,
        "items": [
            {
                "id": it.get("id"),
                "texto": it.get("texto") or "",
                "hecha": int(bool(it.get("hecha"))),
                "orden": it.get("orden") or 0,
            }
            for it in (d.get("items") or [])
        ],
    }
