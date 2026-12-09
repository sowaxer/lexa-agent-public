"""Paleta Ctrl+K: ir a secciones/pestañas, acciones y búsqueda.

Sin GTK. Ctrl+F dentro de Dictado sigue buscando solo en dictados (UI).
"""
from flow_lexa import cerebro, historial, llamadas, nav, store, tareas
from flow_lexa import textos as tx
from flow_lexa.util import normalizar, truncar

MAX_POR_TIPO = 8
MAX_TOTAL = 24


def _acciones():
    """Acciones fijas de la paleta."""
    return (
        {
            "tipo": "accion",
            "accion": "nueva_tarea",
            "pagina": "agenda",
            "pestana": "tareas",
            "id": "nueva_tarea",
            "titulo": tx.ACCION_NUEVA_TAREA,
            "sub": tx.BUSCAR_SUB_TAREAS,
        },
        {
            "tipo": "accion",
            "accion": "grabar",
            "pagina": "grabaciones",
            "id": "grabar",
            "titulo": tx.ACCION_GRABAR,
            "sub": "Grabaciones",
        },
        {
            "tipo": "accion",
            "accion": "detener",
            "pagina": "grabaciones",
            "id": "detener",
            "titulo": tx.ACCION_DETENER,
            "sub": "Grabaciones",
        },
        {
            "tipo": "accion",
            "accion": "captura",
            "pagina": "inicio",
            "id": "captura",
            "titulo": tx.ACCION_CAPTURA,
            "sub": "Inbox",
        },
    )


def _destinos_nav():
    out = []
    for clave, titulo, _icono in tx.NAV + tx.NAV_PIE:
        out.append({
            "tipo": "ir",
            "pagina": clave,
            "pestana": None,
            "id": f"ir:{clave}",
            "titulo": tx.ACCION_IR.format(nombre=titulo),
            "sub": titulo,
        })
    for seccion, pestanas in nav.PESTANAS.items():
        for pclave, plab in pestanas:
            out.append({
                "tipo": "ir",
                "pagina": seccion,
                "pestana": pclave,
                "id": f"ir:{seccion}:{pclave}",
                "titulo": tx.ACCION_IR.format(nombre=plab),
                "sub": f"{tx.TITULO_PAGINA.get(seccion) or seccion} · {plab}",
            })
    # atajo a papelera (sección en Ajustes)
    out.append({
        "tipo": "ir",
        "pagina": "ajustes",
        "pestana": "papelera",
        "id": "ir:ajustes:papelera",
        "titulo": tx.ACCION_IR.format(nombre=tx.TITULO_PAGINA["papelera"]),
        "sub": tx.BUSCAR_SUB_PAPELERA,
    })
    return out


def _match(q, *textos):
    qn = normalizar(q)
    if not qn:
        return True
    blob = normalizar(" ".join(str(t or "") for t in textos))
    # todas las palabras de q tienen que aparecer (más preciso que substring único)
    partes = [p for p in qn.split() if p]
    if not partes:
        return True
    return all(p in blob for p in partes)


def buscar(q, n=MAX_TOTAL):
    """Lista de hits. q vacío → destinos + acciones. Con texto → filtro + datos."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = MAX_TOTAL
    n = max(1, min(n, 50))
    q = q if q is not None else ""
    qn = normalizar(q)
    out = []

    # Acciones primero (voice-first), después destinos de nav.
    for h in list(_acciones()) + list(_destinos_nav()):
        if _match(q, h.get("titulo"), h.get("sub"), h.get("accion"), h.get("pestana")):
            out.append(h)
        if len(out) >= n:
            return out[:n]

    if not qn:
        return out[:n]

    # Grabaciones (llamadas / clases / resumen / título)
    try:
        calls = llamadas.listar()
    except Exception:
        calls = []
    nc = 0
    for c in calls:
        if nc >= MAX_POR_TIPO or len(out) >= n:
            break
        blob = " ".join([
            c.get("titulo") or "",
            c.get("resumen") or "",
            c.get("fecha") or "",
            " ".join(
                f"{t.get('texto') or ''} {t.get('responsable') or ''}"
                for t in (c.get("tareas") or [])
            ),
        ])
        if not _match(q, blob):
            continue
        out.append({
            "tipo": "llamada",
            "pagina": "grabaciones",
            "id": c["id"],
            "titulo": c.get("titulo") or tx.GRABACION,
            "sub": truncar(c.get("resumen") or c.get("subtitulo") or "", 80),
        })
        nc += 1

    # Dictados
    try:
        dictados = historial.buscar(q)
    except Exception:
        dictados = []
    nd = 0
    for e in dictados:
        if nd >= MAX_POR_TIPO or len(out) >= n:
            break
        out.append({
            "tipo": "dictado",
            "pagina": "dictado",
            "pestana": "historial",
            "id": e.get("_i"),
            "titulo": truncar(e.get("texto") or "", 80),
            "sub": e.get("app") or "—",
        })
        nd += 1

    # Tareas
    items = []
    vistos = set()
    for f in ("hoy", "proximas"):
        try:
            for it in tareas.listar(filtro=f, q=q) or []:
                uid = it.get("uid") or it.get("id")
                if uid in vistos:
                    continue
                vistos.add(uid)
                items.append(it)
        except Exception:
            pass
    nt = 0
    for it in items:
        if nt >= MAX_POR_TIPO or len(out) >= n:
            break
        if not _match(q, it.get("texto"), it.get("notas"), it.get("proyecto")):
            continue
        uid = it.get("uid") or it.get("id")
        out.append({
            "tipo": "tarea",
            "pagina": "agenda",
            "pestana": "tareas",
            "id": uid,
            "titulo": truncar(it.get("texto") or "", 80),
            "sub": it.get("vencimiento") or it.get("proyecto") or "Tarea",
        })
        nt += 1

    # Snippets (atajos de texto)
    try:
        snips = store.listar_snippets()
    except Exception:
        snips = []
    ns = 0
    for s in snips:
        if ns >= MAX_POR_TIPO or len(out) >= n:
            break
        if not _match(q, s.get("trigger"), s.get("expansion")):
            continue
        out.append({
            "tipo": "snippet",
            "pagina": "dictado",
            "pestana": "snippets",
            "id": s["id"],
            "titulo": s.get("trigger") or "",
            "sub": truncar((s.get("expansion") or "").replace("\n", " "), 80),
        })
        ns += 1

    # Cerebro
    try:
        notas = cerebro.buscar(q, n=MAX_POR_TIPO)
    except Exception:
        notas = []
    for h in notas:
        if len(out) >= n:
            break
        out.append(h)

    return out[:n]
