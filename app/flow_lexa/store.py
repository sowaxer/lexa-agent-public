"""Snippets y estilos en SQLite (~/.local/share/flow-lexa/)."""
import os
import sqlite3
from pathlib import Path

from flow_lexa.paths import db_path

ESTILOS_VALIDOS = ("mail", "chat", "terminal", "codigo", "normal")
ESTILOS_DEFAULT = (
    ("title:nvim|neovim|(^| )vim( |$)", "codigo"),
    ("class:code|cursor|codium|code-oss|vscodium", "codigo"),
    ("class:thunderbird|evolution|geary", "mail"),
    (r"title:proton\.me|mail\.google|gmail|outlook\.live|mail\.proton", "mail"),
    ("class:discord|telegram|slack|signal|element", "chat"),
    (r"title:whatsapp|web\.whatsapp", "chat"),
    ("class:kitty|alacritty|foot|konsole|ghostty|wezterm|terminal|xterm", "terminal"),
    ("*", "normal"),
)

_DDL = """
CREATE TABLE IF NOT EXISTS snippets (
    id INTEGER PRIMARY KEY,
    trigger TEXT NOT NULL UNIQUE,
    expansion TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS estilos (
    id INTEGER PRIMARY KEY,
    patron TEXT NOT NULL,
    estilo TEXT NOT NULL,
    orden INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS llamadas (
    id INTEGER PRIMARY KEY,
    titulo TEXT NOT NULL,
    fecha TEXT NOT NULL,
    duracion INTEGER NOT NULL DEFAULT 0,
    resumen TEXT NOT NULL DEFAULT '',
    decisiones TEXT NOT NULL DEFAULT '[]',
    transcripcion TEXT NOT NULL DEFAULT '[]',
    audio_yo TEXT,
    audio_otra TEXT,
    plantilla TEXT NOT NULL DEFAULT 'reunion',
    estado TEXT NOT NULL DEFAULT '',
    cerebro_path TEXT,
    cerebro_fecha TEXT,
    mis_notas TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS tareas_llamada (
    id INTEGER PRIMARY KEY,
    llamada_id INTEGER NOT NULL,
    texto TEXT NOT NULL,
    hecha INTEGER NOT NULL DEFAULT 0,
    orden INTEGER NOT NULL DEFAULT 0,
    responsable TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (llamada_id) REFERENCES llamadas(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS gasto_propio (
    fecha TEXT PRIMARY KEY,
    usd REAL NOT NULL DEFAULT 0,
    llamadas INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS gasto_snapshot (
    fecha TEXT PRIMARY KEY,
    usd REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ajustes (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS papelera (
    id INTEGER PRIMARY KEY,
    tipo TEXT NOT NULL,
    titulo TEXT NOT NULL DEFAULT '',
    borrado_en TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}',
    audio_dir TEXT,
    permanente INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS proyectos (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#5B8DEF',
    creada TEXT NOT NULL DEFAULT '',
    orden INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tareas (
    id INTEGER PRIMARY KEY,
    texto TEXT NOT NULL,
    hecha INTEGER NOT NULL DEFAULT 0,
    vencimiento TEXT,
    prioridad TEXT NOT NULL DEFAULT 'p2',
    responsable TEXT NOT NULL DEFAULT '',
    creada TEXT NOT NULL,
    orden INTEGER NOT NULL DEFAULT 0,
    calendar_event_id TEXT NOT NULL DEFAULT '',
    notas TEXT NOT NULL DEFAULT '',
    proyecto_id INTEGER,
    rrule TEXT NOT NULL DEFAULT '',
    rrule_texto TEXT NOT NULL DEFAULT '',
    recordar_en TEXT,
    recordar_min INTEGER
);
CREATE TABLE IF NOT EXISTS recordatorios (
    id INTEGER PRIMARY KEY,
    texto TEXT NOT NULL,
    cuando TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'pendiente',
    origen TEXT NOT NULL DEFAULT 'app',
    tarea_id INTEGER,
    disparado_en TEXT,
    visto_perdido INTEGER NOT NULL DEFAULT 0,
    creada TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS gcal_eventos (
    id TEXT NOT NULL,
    calendar_id TEXT NOT NULL,
    titulo TEXT NOT NULL DEFAULT '',
    inicio TEXT NOT NULL DEFAULT '',
    fin TEXT NOT NULL DEFAULT '',
    lugar TEXT NOT NULL DEFAULT '',
    descripcion TEXT NOT NULL DEFAULT '',
    enlace TEXT NOT NULL DEFAULT '',
    todo_el_dia INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT '',
    recordar_min INTEGER,
    raw TEXT NOT NULL DEFAULT '{}',
    actualizado TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (id, calendar_id)
);
CREATE TABLE IF NOT EXISTS gcal_undo (
    id INTEGER PRIMARY KEY,
    accion TEXT NOT NULL,
    event_id TEXT NOT NULL,
    calendar_id TEXT NOT NULL,
    previo TEXT NOT NULL DEFAULT '{}',
    creado_en TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS gcal_avisos (
    event_id TEXT NOT NULL,
    calendar_id TEXT NOT NULL,
    clave TEXT NOT NULL,
    PRIMARY KEY (event_id, calendar_id, clave)
);
CREATE TABLE IF NOT EXISTS listas (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    creada TEXT NOT NULL DEFAULT '',
    orden INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS lista_items (
    id INTEGER PRIMARY KEY,
    lista_id INTEGER NOT NULL,
    texto TEXT NOT NULL,
    hecha INTEGER NOT NULL DEFAULT 0,
    orden INTEGER NOT NULL DEFAULT 0,
    creada TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (lista_id) REFERENCES listas(id) ON DELETE CASCADE
);
"""


def _columnas(conn, tabla):
    return {r[1] for r in conn.execute(f"PRAGMA table_info({tabla})")}


def _migrar(conn):
    """Suma columnas nuevas sin tocar filas viejas."""
    cols_l = _columnas(conn, "llamadas")
    if "plantilla" not in cols_l:
        conn.execute(
            "ALTER TABLE llamadas ADD COLUMN plantilla TEXT NOT NULL DEFAULT 'reunion'"
        )
    cols_t = _columnas(conn, "tareas_llamada")
    if "responsable" not in cols_t:
        conn.execute(
            "ALTER TABLE tareas_llamada ADD COLUMN responsable TEXT NOT NULL DEFAULT ''"
        )
    if "hecha_en" not in cols_t:
        conn.execute(
            "ALTER TABLE tareas_llamada ADD COLUMN hecha_en TEXT NOT NULL DEFAULT ''"
        )
    if "estado" not in cols_l:
        conn.execute(
            "ALTER TABLE llamadas ADD COLUMN estado TEXT NOT NULL DEFAULT ''"
        )
    if "cerebro_path" not in cols_l:
        conn.execute("ALTER TABLE llamadas ADD COLUMN cerebro_path TEXT")
    if "cerebro_fecha" not in cols_l:
        conn.execute("ALTER TABLE llamadas ADD COLUMN cerebro_fecha TEXT")
    if "mis_notas" not in cols_l:
        conn.execute(
            "ALTER TABLE llamadas ADD COLUMN mis_notas TEXT NOT NULL DEFAULT ''"
        )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS ajustes ("
        "clave TEXT PRIMARY KEY, valor TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS papelera ("
        "id INTEGER PRIMARY KEY, "
        "tipo TEXT NOT NULL, "
        "titulo TEXT NOT NULL DEFAULT '', "
        "borrado_en TEXT NOT NULL, "
        "payload TEXT NOT NULL DEFAULT '{}', "
        "audio_dir TEXT, "
        "permanente INTEGER NOT NULL DEFAULT 0)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS gasto_snapshot ("
        "fecha TEXT PRIMARY KEY, usd REAL NOT NULL DEFAULT 0)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS proyectos ("
        "id INTEGER PRIMARY KEY, "
        "nombre TEXT NOT NULL, "
        "color TEXT NOT NULL DEFAULT '#5B8DEF', "
        "creada TEXT NOT NULL DEFAULT '', "
        "orden INTEGER NOT NULL DEFAULT 0)"
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_proyectos_nombre "
        "ON proyectos(nombre COLLATE NOCASE)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS tareas ("
        "id INTEGER PRIMARY KEY, "
        "texto TEXT NOT NULL, "
        "hecha INTEGER NOT NULL DEFAULT 0, "
        "vencimiento TEXT, "
        "prioridad TEXT NOT NULL DEFAULT 'p2', "
        "responsable TEXT NOT NULL DEFAULT '', "
        "creada TEXT NOT NULL, "
        "orden INTEGER NOT NULL DEFAULT 0)"
    )
    cols_tp = _columnas(conn, "tareas")
    if "calendar_event_id" not in cols_tp:
        conn.execute(
            "ALTER TABLE tareas ADD COLUMN calendar_event_id TEXT NOT NULL DEFAULT ''"
        )
    for col, spec in (
        ("notas", "TEXT NOT NULL DEFAULT ''"),
        ("proyecto_id", "INTEGER"),
        ("rrule", "TEXT NOT NULL DEFAULT ''"),
        ("rrule_texto", "TEXT NOT NULL DEFAULT ''"),
        ("recordar_en", "TEXT"),
        ("recordar_min", "INTEGER"),
        ("hecha_en", "TEXT NOT NULL DEFAULT ''"),
    ):
        if col not in cols_tp:
            conn.execute(f"ALTER TABLE tareas ADD COLUMN {col} {spec}")
            cols_tp.add(col)
    conn.execute(
        "UPDATE tareas SET prioridad = 'p1' WHERE lower(prioridad) IN "
        "('alta', 'high', 'urgente', '1', 'a')"
    )
    conn.execute(
        "UPDATE tareas SET prioridad = 'p3' WHERE lower(prioridad) IN "
        "('baja', 'low', '3', 'b')"
    )
    conn.execute(
        "UPDATE tareas SET prioridad = 'p2' WHERE lower(prioridad) IN "
        "('normal', 'media', 'medium', 'm', '2', '') OR prioridad IS NULL"
    )
    _fusionar_recordatorios(conn)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS recordatorios ("
        "id INTEGER PRIMARY KEY, "
        "texto TEXT NOT NULL, "
        "cuando TEXT NOT NULL, "
        "estado TEXT NOT NULL DEFAULT 'pendiente', "
        "origen TEXT NOT NULL DEFAULT 'app', "
        "tarea_id INTEGER, "
        "disparado_en TEXT, "
        "visto_perdido INTEGER NOT NULL DEFAULT 0, "
        "creada TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS gcal_eventos ("
        "id TEXT NOT NULL, "
        "calendar_id TEXT NOT NULL, "
        "titulo TEXT NOT NULL DEFAULT '', "
        "inicio TEXT NOT NULL DEFAULT '', "
        "fin TEXT NOT NULL DEFAULT '', "
        "lugar TEXT NOT NULL DEFAULT '', "
        "descripcion TEXT NOT NULL DEFAULT '', "
        "enlace TEXT NOT NULL DEFAULT '', "
        "todo_el_dia INTEGER NOT NULL DEFAULT 0, "
        "source TEXT NOT NULL DEFAULT '', "
        "recordar_min INTEGER, "
        "raw TEXT NOT NULL DEFAULT '{}', "
        "actualizado TEXT NOT NULL DEFAULT '', "
        "PRIMARY KEY (id, calendar_id))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS gcal_undo ("
        "id INTEGER PRIMARY KEY, "
        "accion TEXT NOT NULL, "
        "event_id TEXT NOT NULL, "
        "calendar_id TEXT NOT NULL, "
        "previo TEXT NOT NULL DEFAULT '{}', "
        "creado_en TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS gcal_avisos ("
        "event_id TEXT NOT NULL, "
        "calendar_id TEXT NOT NULL, "
        "clave TEXT NOT NULL, "
        "PRIMARY KEY (event_id, calendar_id, clave))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS listas ("
        "id INTEGER PRIMARY KEY, "
        "nombre TEXT NOT NULL, "
        "creada TEXT NOT NULL DEFAULT '', "
        "orden INTEGER NOT NULL DEFAULT 0)"
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_listas_nombre "
        "ON listas(nombre COLLATE NOCASE)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS lista_items ("
        "id INTEGER PRIMARY KEY, "
        "lista_id INTEGER NOT NULL, "
        "texto TEXT NOT NULL, "
        "hecha INTEGER NOT NULL DEFAULT 0, "
        "orden INTEGER NOT NULL DEFAULT 0, "
        "creada TEXT NOT NULL DEFAULT '', "
        "FOREIGN KEY (lista_id) REFERENCES listas(id) ON DELETE CASCADE)"
    )
    conn.commit()


def _fusionar_recordatorios(conn):
    """Cada recordatorio suelto pasa a ser una tarea con aviso. No borra filas."""
    row = conn.execute(
        "SELECT valor FROM ajustes WHERE clave = 'j7_rec_fusionados'"
    ).fetchone()
    if row is not None and str(row["valor"] or "") == "1":
        return
    cols_tp = _columnas(conn, "tareas")
    if "recordar_en" not in cols_tp:
        return
    try:
        recs = conn.execute("SELECT * FROM recordatorios").fetchall()
    except sqlite3.OperationalError:
        recs = []
    for r in recs:
        d = dict(r)
        tid = d.get("tarea_id")
        cuando = d.get("cuando") or ""
        if tid:
            conn.execute(
                "UPDATE tareas SET recordar_en = COALESCE(NULLIF(recordar_en, ''), ?) "
                "WHERE id = ? AND (recordar_en IS NULL OR recordar_en = '')",
                (cuando, int(tid)),
            )
            continue
        hecha = 1 if (d.get("estado") or "") == "listo" else 0
        cur = conn.execute(
            "INSERT INTO tareas (texto, hecha, vencimiento, prioridad, responsable, "
            "creada, orden, recordar_en) VALUES (?, ?, ?, 'p2', '', ?, 0, ?)",
            (
                d.get("texto") or "Recordatorio",
                hecha,
                cuando or None,
                d.get("creada") or cuando or "",
                cuando or None,
            ),
        )
        conn.execute(
            "UPDATE recordatorios SET tarea_id = ? WHERE id = ?",
            (int(cur.lastrowid), int(d["id"])),
        )
    conn.execute(
        "INSERT INTO ajustes (clave, valor) VALUES ('j7_rec_fusionados', '1') "
        "ON CONFLICT(clave) DO UPDATE SET valor = '1'"
    )


def conectar(path=None):
    from flow_lexa.paths import exigir_escritura_ok
    ruta = Path(path or db_path())
    exigir_escritura_ok(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(ruta.parent, 0o700)
    except OSError:
        pass
    conn = sqlite3.connect(str(ruta))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(_DDL)
    _migrar(conn)
    n = conn.execute("SELECT COUNT(*) AS n FROM estilos").fetchone()["n"]
    if n == 0:
        for i, (patron, estilo) in enumerate(ESTILOS_DEFAULT):
            conn.execute(
                "INSERT INTO estilos (patron, estilo, orden) VALUES (?, ?, ?)",
                (patron, estilo, i),
            )
        conn.commit()
    try:
        os.chmod(ruta, 0o600)
    except OSError:
        pass
    return conn


def _avisar_export(path=None):
    try:
        from flow_lexa.export_dictado import exportar_si_puede
        exportar_si_puede(path)
    except Exception:
        pass


def listar_snippets(path=None):
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT id, trigger, expansion FROM snippets ORDER BY trigger COLLATE NOCASE"
        ).fetchall()
        return [dict(r) for r in rows]


def agregar_snippet(trigger, expansion, path=None):
    trigger = (trigger or "").strip()
    expansion = expansion if expansion is not None else ""
    if not trigger:
        raise ValueError("trigger vacío")
    with conectar(path) as conn:
        conn.execute(
            "INSERT INTO snippets (trigger, expansion) VALUES (?, ?)",
            (trigger, expansion),
        )
        conn.commit()
        sid = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    _avisar_export(path)
    return sid


def borrar_snippet(sid, path=None):
    with conectar(path) as conn:
        cur = conn.execute("DELETE FROM snippets WHERE id = ?", (int(sid),))
        conn.commit()
        ok = cur.rowcount > 0
    if ok:
        _avisar_export(path)
    return ok


def listar_estilos(path=None):
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT id, patron, estilo, orden FROM estilos ORDER BY orden, id"
        ).fetchall()
        return [dict(r) for r in rows]


def agregar_estilo(patron, estilo, path=None):
    patron = (patron or "").strip()
    estilo = (estilo or "").strip().lower()
    if not patron:
        raise ValueError("patrón vacío")
    if estilo not in ESTILOS_VALIDOS:
        raise ValueError("estilo inválido")
    with conectar(path) as conn:
        orden = conn.execute("SELECT COALESCE(MAX(orden), -1) AS o FROM estilos").fetchone()["o"] + 1
        conn.execute(
            "INSERT INTO estilos (patron, estilo, orden) VALUES (?, ?, ?)",
            (patron, estilo, orden),
        )
        conn.commit()
        eid = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    _avisar_export(path)
    return eid


def borrar_estilo(eid, path=None):
    with conectar(path) as conn:
        cur = conn.execute("DELETE FROM estilos WHERE id = ?", (int(eid),))
        conn.commit()
        ok = cur.rowcount > 0
    if ok:
        _avisar_export(path)
    return ok


def actualizar_estilo(eid, patron, estilo, path=None):
    patron = (patron or "").strip()
    estilo = (estilo or "").strip().lower()
    if not patron:
        raise ValueError("patrón vacío")
    if estilo not in ESTILOS_VALIDOS:
        raise ValueError("estilo inválido")
    with conectar(path) as conn:
        cur = conn.execute(
            "UPDATE estilos SET patron = ?, estilo = ? WHERE id = ?",
            (patron, estilo, int(eid)),
        )
        conn.commit()
        ok = cur.rowcount > 0
    if ok:
        _avisar_export(path)
    return ok
