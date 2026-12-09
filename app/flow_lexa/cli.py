"""Subcomandos estables para scripts y agentes (JSON, sin ventana)."""
import datetime
import json
import os
import re
import sys
from pathlib import Path

AYUDA_CLAUDE = """# flow-lexa desde scripts y agentes

Subcomandos estables. Salida JSON. No abras la ventana. Tareas con vencimiento pueden llevar `calendar_event_id` (el id del evento que vos creaste en Google Calendar) para no duplicar.

```
flow-lexa --ayuda-cli
flow-lexa tareas --json
flow-lexa tareas --json --hoy
flow-lexa tareas --json --pendientes
flow-lexa tareas --json --hechas
flow-lexa tareas --hablar
flow-lexa tarea "Llamar al dentista" --vence 2026-10-28 --resp Yo --prioridad alta
flow-lexa tarea "Reunión" --vence "2026-10-28 15:30"
flow-lexa tarea --id t:12 --cal-event evt_abc123
flow-lexa tarea --hecha t:12
flow-lexa tarea --hecha "la de la leche"
flow-lexa tarea --posponer "la de la leche"
flow-lexa tarea --borrar t:12
flow-lexa lista "compras: leche, pan y huevos"
flow-lexa lista compras --hablar
flow-lexa agenda --json
flow-lexa agenda --importar /tmp/eventos.json
flow-lexa hoy --json
flow-lexa tareas --exportar-ics /tmp/tareas.ics
flow-lexa cal hoy --json
flow-lexa cal agregar "Teléfono con el dentista" --inicio 2026-10-25T10:00:00 --duracion 60m
```

`tarea "texto"` imprime el uid creado (`t:12`). `--vence` es `AAAA-MM-DD` o `AAAA-MM-DD HH:MM`. Prioridad: `alta|media|baja` (`media` = `normal`). `--borrar` va a la papelera (7 días). Coincidencia por texto: si hay varias, lista candidatas y no actúa. `tareas --hablar` y `lista --hablar` arman una frase corta para leer en voz alta.

`agenda --importar` valida y escribe `~/.local/share/flow-lexa/agenda.json`: lista de `{titulo,inicio,fin,lugar,enlace}` (ISO 8601). Ver `docs/agenda-json.md`.

`tareas --exportar-ics` exporta las tareas **con vencimiento** como VTODO y VEVENT.
"""


def texto_ayuda_claude():
    raiz = Path(__file__).resolve().parent.parent / "docs" / "claude-code.md"
    try:
        t = raiz.read_text(encoding="utf-8")
        if t.strip():
            return t if t.endswith("\n") else t + "\n"
    except OSError:
        pass
    return AYUDA_CLAUDE if AYUDA_CLAUDE.endswith("\n") else AYUDA_CLAUDE + "\n"


def cmd_ayuda_claude(argv=None):
    sys.stdout.write(texto_ayuda_claude())
    return 0


def _json_print(obj, compact=False):
    if compact:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False, default=_json_default) + "\n")
    else:
        sys.stdout.write(
            json.dumps(obj, ensure_ascii=False, indent=2, default=_json_default) + "\n"
        )


def _json_default(o):
    if hasattr(o, "isoformat"):
        return o.isoformat()
    return str(o)


def _filtro_tareas(argv):
    flags = {a for a in argv if a.startswith("-")}
    palabras = [a.lower() for a in argv if not str(a).startswith("-")]
    if "--hechas" in flags or "hechas" in palabras:
        return "hechas"
    if "--pendientes" in flags or "pendientes" in palabras:
        return "pendientes"
    if "--proximas" in flags or "--próximas" in flags or "prox" in palabras or "proximas" in palabras:
        return "proximas"
    if "--proyectos" in flags or "proyectos" in palabras:
        return "proyectos"
    if "--hoy" in flags or "hoy" in palabras:
        return "hoy"
    return "hoy"


def _tarea_json(it):
    return {
        "uid": it.get("uid"),
        "id": it.get("id"),
        "origen": it.get("origen") or "propia",
        "texto": it.get("texto") or "",
        "hecha": int(bool(it.get("hecha"))),
        "vencimiento": it.get("vencimiento") or "",
        "prioridad": it.get("prioridad") or "p2",
        "responsable": it.get("responsable") or "",
        "calendar_event_id": it.get("calendar_event_id") or "",
        "llamada": it.get("llamada") or "",
        "llamada_id": it.get("llamada_id"),
        "creada": it.get("creada") or "",
        "notas": it.get("notas") or "",
        "proyecto": it.get("proyecto") or "",
        "proyecto_id": it.get("proyecto_id"),
        "rrule_texto": it.get("rrule_texto") or "",
        "recordar_en": it.get("recordar_en") or "",
    }


def _linea_tarea(it):
    bits = [it.get("texto") or ""]
    et = ""
    try:
        from flow_lexa import tareas
        et = tareas.etiqueta_vencimiento(it.get("vencimiento"))
    except Exception:
        pass
    if et:
        bits.append(et)
    if it.get("proyecto"):
        bits.append("#" + it["proyecto"])
    if it.get("prioridad") and it["prioridad"] != "p2":
        bits.append(it["prioridad"])
    if it.get("rrule_texto"):
        bits.append(it["rrule_texto"])
    if it.get("uid"):
        bits.append(it["uid"])
    return " · ".join(bits)


def _imprimir_lista(filtro, json_mode=False, path=None):
    from flow_lexa import tareas
    if filtro == "proyectos":
        items = tareas.listar_proyectos(path=path)
        if json_mode:
            _json_print([
                {"id": p.get("id"), "nombre": p.get("nombre"), "color": p.get("color"),
                 "n": p.get("n")}
                for p in items
            ])
            return 0
        if not items:
            print("sin proyectos")
            return 0
        for p in items:
            print(f"#{p.get('nombre') or ''}  {p.get('n') or 0}")
        return 0
    items = [_tarea_json(t) for t in tareas.listar(filtro=filtro, path=path)]
    if json_mode:
        _json_print(items)
        return 0
    if not items:
        print("nada")
        return 0
    if filtro == "proximas":
        grupos = tareas.vista_proximas(path=path)
        for g in grupos:
            print(g.get("titulo") or "")
            for it in g.get("items") or []:
                print("  " + _linea_tarea(it))
        return 0
    vista = None
    if filtro == "hoy":
        vista = tareas.vista_hoy(path=path)
        for it in vista.get("vencidas") or []:
            print(_linea_tarea(it))
        for it in vista.get("hoy") or []:
            print(_linea_tarea(it))
        for it in vista.get("sin_fecha") or []:
            print(_linea_tarea(it))
        return 0
    for it in items:
        print(_linea_tarea(it))
    return 0


def _hablar_tareas(filtro, json_mode=False, path=None):
    from flow_lexa import tareas
    frase = tareas.frase_hablar(filtro=filtro, path=path)
    items = [_tarea_json(t) for t in tareas.listar(filtro=filtro, path=path)]
    if json_mode:
        _json_print({"ok": True, "frase": frase, "filtro": filtro, "n": len(items), "items": items})
        return 0
    print(frase)
    return 0


def _candidatas_json(cands):
    return [
        {
            "uid": c.get("uid"),
            "texto": c.get("texto") or "",
            "vencimiento": c.get("vencimiento") or "",
            "prioridad": c.get("prioridad") or "p2",
            "responsable": c.get("responsable") or "",
        }
        for c in (cands or [])
    ]


def _actuar_por_texto(accion, query, json_mode=False, hasta=None, path=None):
    from flow_lexa import tareas
    r = tareas.resolver_texto(query, path=path, filtro="pendientes")
    if r.get("ambiguo") or not r.get("ok"):
        payload = {
            "ok": False,
            "ambiguo": bool(r.get("ambiguo")),
            "aviso": r.get("aviso") or "",
            "candidatas": _candidatas_json(r.get("candidatas") or []),
        }
        if json_mode:
            _json_print(payload)
        else:
            print(payload["aviso"] or "no encontré esa tarea", file=sys.stderr)
            for c in r.get("candidatas") or []:
                print(f"  {c.get('uid')} {c.get('texto')}", file=sys.stderr)
        return 1
    it = r["item"]
    uid = it.get("uid")
    if accion == "hecha":
        ok = tareas.marcar(uid, True, path=path)
        if not ok:
            print("no encontré esa tarea", file=sys.stderr)
            return 1
        if json_mode:
            _json_print({"ok": True, "uid": uid, "hecha": 1, "texto": it.get("texto") or ""})
        else:
            print(uid)
        return 0
    if accion == "borrar":
        if it.get("origen") != "propia":
            print("no encontré esa tarea (solo propias van a la papelera)", file=sys.stderr)
            return 1
        res = tareas.borrar(uid, path=path)
        if res is None:
            print("no encontré esa tarea (solo propias van a la papelera)", file=sys.stderr)
            return 1
        if json_mode:
            _json_print({"ok": True, "uid": uid, "borrada": 1, "texto": it.get("texto") or ""})
        else:
            print(uid)
        return 0
    if accion == "posponer":
        if it.get("origen") != "propia":
            print("solo puedo posponer tareas propias", file=sys.stderr)
            return 1
        ok = tareas.posponer(uid, hasta=hasta, path=path)
        if not ok:
            print("no pude posponer esa tarea", file=sys.stderr)
            return 1
        d = tareas.obtener(int(str(uid).split(":")[-1]), path=path)
        if json_mode:
            _json_print({
                "ok": True, "uid": uid, "pospuesta": 1,
                "texto": (d or it).get("texto") or "",
                "vencimiento": (d or {}).get("vencimiento") or "",
            })
        else:
            print(uid)
        return 0
    print("acción no reconocida", file=sys.stderr)
    return 2


def cmd_tareas(argv=None):
    argv = list(argv or [])
    from flow_lexa import tareas
    if "--exportar-ics" in argv:
        i = argv.index("--exportar-ics")
        ruta = argv[i + 1] if i + 1 < len(argv) else ""
        if not ruta or ruta.startswith("-"):
            print("uso: flow-lexa tareas --exportar-ics ruta.ics", file=sys.stderr)
            return 2
        dest = exportar_ics(ruta)
        print(str(dest))
        return 0
    json_mode = "--json" in argv
    hablar = "--hablar" in argv
    if not json_mode and not hablar and not any(not str(a).startswith("-") for a in argv):
        print("uso: flow-lexa tareas --json|--hablar [--hoy|--pendientes|--hechas|--proximas]", file=sys.stderr)
        print("     flow-lexa tareas --exportar-ics ruta.ics", file=sys.stderr)
        return 2
    filtro = _filtro_tareas(argv)
    if hablar:
        return _hablar_tareas(filtro, json_mode=json_mode)
    return _imprimir_lista(filtro, json_mode=True if json_mode else False)


def _tomar_flag(argv, nombres):
    for n in nombres:
        if n in argv:
            i = argv.index(n)
            if i + 1 < len(argv) and not str(argv[i + 1]).startswith("-"):
                return argv[i + 1], [
                    a for j, a in enumerate(argv) if j not in (i, i + 1)
                ]
            return "", [a for j, a in enumerate(argv) if j != i]
    return None, argv


def _parse_vence(s):
    s = " ".join(str(s or "").split())
    if not s:
        return None
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        return s
    s2 = s.replace("T", " ")
    try:
        if len(s2) >= 16:
            dt = datetime.datetime.fromisoformat(s2[:16].replace(" ", "T"))
            return dt.isoformat()
        dt = datetime.datetime.fromisoformat(s.replace(" ", "T"))
        return dt.isoformat()
    except ValueError:
        return s


_RE_CALENDARIO = re.compile(
    r"[,;]?\s*\b(?:y\s+)?(?:(?:ponelo|ponela|agregalo|agregala|guardalo|guardala)\s+)?"
    r"(?:en|al)\s+(?:el\s+)?calendario(?=\s*(?:[,;.]|$))|[,;]?\s*\b(?:y\s+)?avisame\s+en\s+el\s+celular\b",
    re.IGNORECASE,
)


_RE_SIN_CALENDARIO = re.compile(
    r"[,;]?\s*\b(?:y\s+)?(?:sin\s+calendario|solo\s+(?:en|aca\s+en)\s+la\s+compu"
    r"|no\s+(?:lo\s+|la\s+)?(?:pongas|agregues)\s+(?:en|al)\s+(?:el\s+)?calendario)"
    r"(?=\s*(?:[,;.]|$))",
    re.IGNORECASE,
)


def _sacar_sin_calendario(texto):
    """'pagar luz el lunes, solo en la compu' -> ('pagar luz el lunes', True)."""
    limpio, n = _RE_SIN_CALENDARIO.subn("", str(texto or ""))
    return " ".join(limpio.split()), bool(n)


def _sacar_calendario(texto):
    """'llamar a Ana mañana 4pm en el calendario' -> ('llamar a Ana mañana 4pm', True)."""
    limpio, n = _RE_CALENDARIO.subn("", str(texto or ""))
    return " ".join(limpio.split()), bool(n)


def _subir_calendario(uids, explicito=True):
    """Sube cada tarea a Google Calendar; avisa por stderr y devuelve un resumen.

    explicito=False (automático): las tareas sin hora se saltan sin molestar.
    """
    from flow_lexa import tareas
    res = []
    for u in uids:
        if not explicito:
            d = tareas.obtener(int(u[2:]))
            if not d or not tareas.tiene_hora(d.get("vencimiento")):
                continue
        ok, msg = tareas.subir_a_calendario(u)
        res.append({"uid": u, "ok": ok, "aviso": msg})
        print(msg, file=sys.stderr)
    return {"ok": all(r["ok"] for r in res), "tareas": res}


def cmd_tarea(argv=None):
    argv = list(argv or [])
    from flow_lexa import tareas
    json_mode = "--json" in argv
    argv_n = [a for a in argv if a != "--json"]
    hasta, argv_n = _tomar_flag(argv_n, ("--hasta", "--para"))

    def _query_flag(flag):
        if flag not in argv_n:
            return None
        i = argv_n.index(flag)
        return " ".join(argv_n[i + 1:]).strip()

    q_hecha = _query_flag("--hecha")
    if q_hecha is not None or (argv_n and argv_n[0].lower() in ("hecha", "hecho", "listo")):
        if q_hecha is None:
            q_hecha = " ".join(argv_n[1:]).strip()
        if not q_hecha:
            print("uso: flow-lexa tarea --hecha ID|texto", file=sys.stderr)
            return 2
        return _actuar_por_texto("hecha", q_hecha, json_mode=json_mode)
    q_borrar = _query_flag("--borrar")
    if q_borrar is not None or (argv_n and argv_n[0].lower() in ("borrar", "borrá", "borra", "eliminar")):
        if q_borrar is None:
            q_borrar = " ".join(argv_n[1:]).strip()
        if not q_borrar:
            print("uso: flow-lexa tarea --borrar ID|texto", file=sys.stderr)
            return 2
        return _actuar_por_texto("borrar", q_borrar, json_mode=json_mode)
    q_posp = _query_flag("--posponer")
    if q_posp is not None or (argv_n and argv_n[0].lower() in ("posponer", "posponé", "pospone")):
        if q_posp is None:
            q_posp = " ".join(argv_n[1:]).strip()
        if hasta and q_posp:
            pass
        elif q_posp:
            # "la de la leche para el lunes"
            low = q_posp.lower()
            for sep in (" para ", " hasta "):
                if sep in low:
                    i = low.rfind(sep)
                    hasta = q_posp[i + len(sep):].strip() or hasta
                    q_posp = q_posp[:i].strip()
                    break
        if not q_posp:
            print("uso: flow-lexa tarea --posponer ID|texto [--hasta mañana]", file=sys.stderr)
            return 2
        return _actuar_por_texto("posponer", q_posp, json_mode=json_mode, hasta=hasta)
    quiere_cal = "--calendario" in argv_n
    argv_n = [a for a in argv_n if a != "--calendario"]
    cal, argv_n = _tomar_flag(argv_n, ("--cal-event", "--cal-id", "--calendar-event-id"))
    uid_flag, argv_n = _tomar_flag(argv_n, ("--id",))
    if uid_flag and cal is not None:
        ok = tareas.actualizar(uid_flag, calendar_event_id=cal)
        if not ok:
            print("no encontré esa tarea", file=sys.stderr)
            return 1
        print(uid_flag if str(uid_flag).startswith(("t:", "l:")) else f"t:{uid_flag}")
        return 0
    vence, argv_n = _tomar_flag(argv_n, ("--vence", "--vencimiento"))
    resp, argv_n = _tomar_flag(argv_n, ("--resp", "--responsable"))
    prio, argv_n = _tomar_flag(argv_n, ("--prioridad", "--prio"))
    flags = {a for a in argv_n if a.startswith("-")}
    palabras = [a for a in argv_n if not a.startswith("-")]
    if flags:
        print("flag no reconocida: " + " ".join(sorted(flags)), file=sys.stderr)
        return 2
    if not palabras:
        return _imprimir_lista("hoy", json_mode=json_mode)
    cabeza = palabras[0].lower()
    if cabeza in ("hoy", "prox", "proximas", "próximas", "hechas", "proyectos") and len(palabras) == 1:
        filtro = {"prox": "proximas", "proximas": "proximas", "próximas": "proximas"}.get(cabeza, cabeza)
        return _imprimir_lista(filtro, json_mode=json_mode)
    texto = " ".join(palabras).strip()
    texto, solo_local = _sacar_sin_calendario(texto)  # primero: «no lo pongas en el calendario»
    texto, pidio_cal = _sacar_calendario(texto)
    quiere_cal = quiere_cal or pidio_cal
    auto_cal = False
    if not quiere_cal and not solo_local and not cal:
        from flow_lexa import ajustes
        auto_cal = ajustes.tareas_calendario_auto()
    explicito_cal = quiere_cal
    quiere_cal = quiere_cal or auto_cal
    if not texto:
        print(
            'uso: flow-lexa tarea "texto" [--calendario] [--vence AAAA-MM-DD[ HH:MM]] '
            "[--resp NOMBRE] [--prioridad p1|p2|p3]",
            file=sys.stderr,
        )
        return 2
    venc = _parse_vence(vence) if vence else None
    if venc is None and prio is None and resp is None and cal is None:
        from flow_lexa.tarea_parse import parse_tareas
        lote = parse_tareas(texto)
        if lote.get("ok") and lote.get("tareas"):
            creadas = []
            for p in lote["tareas"]:
                tid = tareas.crear_desde_linea(p)
                creadas.append((f"t:{tid}", p))
            cal_res = _subir_calendario([u for u, _ in creadas], explicito=explicito_cal) if quiere_cal else None
            if json_mode:
                _json_print({
                    "ok": True,
                    "n": len(creadas),
                    "uids": [u for u, _ in creadas],
                    "aviso": lote.get("aviso") or "",
                    **({"calendario": cal_res} if cal_res else {}),
                    "tareas": [
                        {"uid": u, **{k: p.get(k) for k in (
                            "texto", "prioridad", "proyecto", "rrule_texto",
                            "responsable")}}
                        for u, p in creadas
                    ],
                })
            elif len(creadas) == 1:
                print(creadas[0][0])
            else:
                for u, _ in creadas:
                    print(u)
            return 0
    tid = tareas.crear(
        texto,
        vencimiento=venc,
        prioridad=prio or "p2",
        responsable=resp or "",
        calendar_event_id=cal or "",
        recordar=not cal,  # con hora avisa; si ya viene de un evento del calendario, no duplica
    )
    out = f"t:{tid}"
    cal_res = _subir_calendario([out], explicito=explicito_cal) if quiere_cal else None
    if json_mode:
        _json_print({"uid": out, **({"calendario": cal_res} if cal_res else {})})
    else:
        print(out)
    return 0


def _imprimir_lista_nombrada(d, json_mode=False, hablar=False, aviso=""):
    from flow_lexa import listas
    if d is None:
        msg = aviso or "no encontré esa lista"
        if json_mode:
            _json_print({"ok": False, "aviso": msg, "lista": None})
        else:
            print(msg, file=sys.stderr)
        return 1
    payload = listas.como_json(d)
    payload["ok"] = True
    if aviso:
        payload["aviso"] = aviso
    if hablar:
        textos = [it.get("texto") or "" for it in d.get("items") or [] if not it.get("hecha")]
        from flow_lexa.tarea_parse import frase_lista
        payload["frase"] = frase_lista(d.get("nombre") or "", textos)
        if json_mode:
            _json_print(payload)
        else:
            print(payload["frase"])
        return 0
    if json_mode:
        _json_print(payload)
        return 0
    print(d.get("nombre") or "")
    items = d.get("items") or []
    if not items:
        print("(vacía)")
        return 0
    for it in items:
        marca = "x" if it.get("hecha") else "-"
        print(f"{marca} {it.get('texto') or ''}")
    return 0


def cmd_lista(argv=None):
    """flow-lexa lista "compras: leche, pan y huevos" | lista compras | lista --hablar"""
    argv = list(argv or [])
    from flow_lexa import listas
    from flow_lexa.tarea_parse import parse_lista_frase, frase_listas
    json_mode = "--json" in argv
    hablar = "--hablar" in argv
    crear = "--crear" in argv
    argv_n = [a for a in argv if a not in ("--json", "--hablar", "--crear")]
    item_flag, argv_n = _tomar_flag(argv_n, ("--agregar", "--add", "--item"))
    nombre_flag, argv_n = _tomar_flag(argv_n, ("--lista", "--nombre"))
    flags = {a for a in argv_n if a.startswith("-")}
    if flags:
        print("flag no reconocida: " + " ".join(sorted(flags)), file=sys.stderr)
        return 2
    palabras = [a for a in argv_n if not a.startswith("-")]
    if item_flag:
        nombre = nombre_flag or (" ".join(palabras).strip() if palabras else "")
        if not nombre:
            print('uso: flow-lexa lista --agregar "manteca" --lista compras', file=sys.stderr)
            return 2
        from flow_lexa.tarea_parse import _partir_items
        d = listas.agregar_items(nombre, _partir_items(item_flag) or [item_flag])
        return _imprimir_lista_nombrada(d, json_mode=json_mode, hablar=hablar)
    if len(palabras) >= 3 and palabras[1].lower() in (
        "agregar", "agregá", "agrega", "sumá", "suma", "poné", "pone", "anotá", "anota",
    ):
        nombre = palabras[0]
        from flow_lexa.tarea_parse import _partir_items
        items = _partir_items(" ".join(palabras[2:]))
        d = listas.agregar_items(nombre, items)
        return _imprimir_lista_nombrada(d, json_mode=json_mode, hablar=hablar)
    frase = " ".join(palabras).strip()
    if not frase:
        todas = listas.listar()
        if hablar:
            if len(todas) == 1:
                return _imprimir_lista_nombrada(todas[0], json_mode=json_mode, hablar=True)
            frase_t = frase_listas([x.get("nombre") for x in todas])
            if json_mode:
                _json_print({
                    "ok": True, "frase": frase_t, "n": len(todas),
                    "listas": [listas.como_json(x) for x in todas],
                })
            else:
                print(frase_t)
            return 0
        if json_mode:
            _json_print([listas.como_json(x) for x in todas])
            return 0
        if not todas:
            print("sin listas")
            return 0
        for x in todas:
            print(f"{x.get('nombre')}  {x.get('n') or 0}")
        return 0
    p = parse_lista_frase(frase, crear=crear)
    if not p.get("ok"):
        if json_mode:
            _json_print({"ok": False, "aviso": p.get("aviso") or "no entendí la lista"})
        else:
            print(p.get("aviso") or "no entendí la lista", file=sys.stderr)
        return 1
    if p["accion"] in ("crear", "agregar"):
        d = listas.agregar_items(p["nombre"], p.get("items") or [])
        return _imprimir_lista_nombrada(d, json_mode=json_mode, hablar=hablar)
    d = listas.obtener(nombre=p["nombre"])
    if d is None:
        return _imprimir_lista_nombrada(
            None, json_mode=json_mode,
            aviso=f"No encontré la lista {p.get('nombre')}.",
        )
    return _imprimir_lista_nombrada(d, json_mode=json_mode, hablar=hablar)


def _evento_json(e):
    start = e.get("start")
    end = e.get("end")
    return {
        "titulo": e.get("titulo") or "",
        "inicio": start.isoformat() if hasattr(start, "isoformat") else str(start or ""),
        "fin": end.isoformat() if hasattr(end, "isoformat") else str(end or ""),
        "lugar": e.get("lugar") or "",
        "enlace": e.get("enlace") or "",
        "fuente": e.get("fuente") or "",
        "todo_el_dia": bool(e.get("todo_el_dia")),
        "uid": e.get("uid") or "",
    }


def cmd_agenda(argv=None):
    argv = list(argv or [])
    from flow_lexa import agenda
    if "--importar" in argv:
        i = argv.index("--importar")
        ruta = argv[i + 1] if i + 1 < len(argv) else ""
        if not ruta:
            print("uso: flow-lexa agenda --importar archivo.json", file=sys.stderr)
            return 2
        r = importar_agenda(ruta)
        if not r.get("ok"):
            print(r.get("aviso") or "JSON inválido", file=sys.stderr)
            return 1
        print(str(r["path"]))
        return 0
    if "--json" not in argv:
        print("uso: flow-lexa agenda --json", file=sys.stderr)
        print("     flow-lexa agenda --importar archivo.json", file=sys.stderr)
        return 2
    evs = agenda.eventos(refrescar=False)
    _json_print([_evento_json(e) for e in evs])
    return 0


def cmd_hoy(argv=None):
    argv = list(argv or [])
    from flow_lexa import hoy
    if "--leer" in argv:
        return 0 if hoy.leer_en_voz(hoy.texto_completo()) else 1
    if "--json" in argv:
        d = hoy.armar()
        out = {
            "saludo": d.get("saludo") or "",
            "fecha": d.get("fecha") or "",
            "dia": d.get("dia") or "",
            "eventos": [],
            "tareas": d.get("tareas") or [],
            "inbox": d.get("inbox") or [],
            "gasto_ayer": d.get("gasto_ayer") or {},
        }
        for e in d.get("eventos") or []:
            item = dict(e)
            if hasattr(item.get("start"), "isoformat"):
                item["start"] = item["start"].isoformat()
            out["eventos"].append(item)
        _json_print(out)
        return 0
    print(hoy.como_texto(), end="")
    return 0


def importar_agenda(archivo, dest=None):
    """Valida y escribe agenda.json. No toca la URL secreta ni el .ics local."""
    from flow_lexa import agenda
    p = Path(archivo)
    try:
        bruto = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"ok": False, "aviso": "No pude leer un JSON válido."}
    items = bruto
    if isinstance(bruto, dict):
        items = bruto.get("eventos") or bruto.get("items") or bruto.get("agenda") or []
    if not isinstance(items, list):
        return {"ok": False, "aviso": "El JSON tiene que ser una lista de eventos."}
    ok = []
    for it in items:
        if not isinstance(it, dict):
            continue
        titulo = " ".join(str(it.get("titulo") or it.get("title") or "").split())
        inicio = it.get("inicio") or it.get("start") or it.get("dtstart")
        if not titulo or not inicio:
            continue
        if agenda._parse_iso(inicio) is None:
            continue
        ok.append({
            "titulo": titulo,
            "inicio": str(inicio),
            "fin": str(it.get("fin") or it.get("end") or it.get("dtend") or ""),
            "lugar": str(it.get("lugar") or it.get("location") or "").strip(),
            "enlace": str(it.get("enlace") or it.get("url") or it.get("link") or "").strip(),
        })
    if not ok:
        return {"ok": False, "aviso": "Ningún evento válido (hace falta titulo e inicio ISO)."}
    dest = Path(dest) if dest else agenda.agenda_json_path()
    from flow_lexa.paths import exigir_escritura_ok
    exigir_escritura_ok(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"eventos": ok}, ensure_ascii=False, indent=2) + "\n"
    from flow_lexa.io_atomico import escribir_atomico
    escribir_atomico(dest, payload, backup=False, modo=0o600)
    return {"ok": True, "path": dest, "n": len(ok)}


def _ics_esc(s):
    return (
        str(s or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _ics_stamp(dt=None):
    dt = dt or datetime.datetime.now(datetime.timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _ics_cuando(iso):
    s = str(iso or "").strip()
    if not s:
        return None, True
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        dia = s[:10].replace("-", "")
        resto = s[10:].strip().lstrip("T")
        if len(resto) >= 5 and resto[2] == ":":
            hh = resto[0:2] + resto[3:5]
            ss = resto[6:8] if len(resto) >= 8 and resto[5:6] == ":" else "00"
            return dia + "T" + hh + ss, False
        return dia, True
    return None, True


def exportar_ics(ruta, path=None):
    """Tareas con vencimiento → VTODO + VEVENT."""
    from flow_lexa import tareas
    from flow_lexa.paths import exigir_escritura_ok
    dest = Path(ruta)
    exigir_escritura_ok(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    items = [
        t for t in tareas.listar(filtro="pendientes", path=path, n=None)
        if t.get("vencimiento")
    ]
    hechas = [
        t for t in tareas.listar(filtro="hechas", path=path, n=None)
        if t.get("vencimiento")
    ]
    items = items + hechas
    stamp = _ics_stamp()
    lineas = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Lexa//flow-lexa//ES",
        "CALSCALE:GREGORIAN",
    ]
    for t in items:
        uid = f"flow-lexa-{t.get('uid') or t.get('id')}@localhost"
        cuando, todo = _ics_cuando(t.get("vencimiento"))
        if not cuando:
            continue
        resumen = _ics_esc(t.get("texto") or "Tarea")
        cal_id = (t.get("calendar_event_id") or "").strip()
        status = "COMPLETED" if t.get("hecha") else "NEEDS-ACTION"
        # VTODO
        lineas += [
            "BEGIN:VTODO",
            f"UID:{uid}",
            f"DTSTAMP:{stamp}",
            f"SUMMARY:{resumen}",
            f"STATUS:{status}",
        ]
        if todo:
            lineas.append(f"DUE;VALUE=DATE:{cuando}")
        else:
            lineas.append(f"DUE:{cuando}")
        if t.get("responsable"):
            lineas.append(f"DESCRIPTION:{_ics_esc(t.get('responsable'))}")
        if cal_id:
            lineas.append(f"X-FLOW-LEXA-CALENDAR-EVENT-ID:{_ics_esc(cal_id)}")
        lineas.append("END:VTODO")
        # VEVENT (para importar en un calendario que no entiende VTODO)
        lineas += [
            "BEGIN:VEVENT",
            f"UID:{uid}-event",
            f"DTSTAMP:{stamp}",
            f"SUMMARY:{resumen}",
        ]
        if todo:
            lineas.append(f"DTSTART;VALUE=DATE:{cuando}")
            fin_dia = datetime.datetime.strptime(cuando, "%Y%m%d") + datetime.timedelta(days=1)
            lineas.append(f"DTEND;VALUE=DATE:{fin_dia:%Y%m%d}")
        else:
            lineas.append(f"DTSTART:{cuando}")
            fin_hora = datetime.datetime.strptime(cuando, "%Y%m%dT%H%M%S") + datetime.timedelta(hours=1)
            lineas.append(f"DTEND:{fin_hora:%Y%m%dT%H%M%S}")
        if cal_id:
            lineas.append(f"X-FLOW-LEXA-CALENDAR-EVENT-ID:{_ics_esc(cal_id)}")
        lineas.append("END:VEVENT")
    lineas.append("END:VCALENDAR")
    texto = "\r\n".join(lineas) + "\r\n"
    from flow_lexa.io_atomico import escribir_atomico
    escribir_atomico(dest, texto, backup=False, modo=0o600)
    return dest


def cmd_anotar(argv=None):
    """flow-lexa anotar "frase" [--solo-entender]: tarea o recordatorio desde una línea en español (JSON)."""
    from flow_lexa import cal_parse, tareas
    argv = list(argv or [])
    solo = "--solo-entender" in argv
    texto = " ".join(a for a in argv if not a.startswith("--")).strip()
    p = cal_parse.parse_linea(texto)
    ini = p.get("inicio")
    salida = {
        "ok": bool(p.get("ok")), "tipo": p.get("tipo"), "texto": p.get("texto"),
        "cuando": ini.isoformat() if ini is not None else None,
        "falta_hora": bool(p.get("falta_hora")), "responsable": p.get("responsable") or "",
        "prioridad": p.get("prioridad") or "p2", "aviso": p.get("aviso") or "", "id": None,
        "proyecto": p.get("proyecto") or "", "rrule_texto": p.get("rrule_texto") or "",
    }
    if not p.get("ok") or not (p.get("texto") or "").strip():
        salida["ok"] = False
    elif p.get("tipo") == "recordatorio" and ini is None:
        salida["ok"] = False
        salida["aviso"] = salida["aviso"] or "falta cuándo"
    elif not solo:
        tid = tareas.crear_desde_linea(p)
        salida["id"] = f"t:{tid}"
    print(json.dumps(salida, ensure_ascii=False, default=str))
    return 0 if salida["ok"] else 1


def cmd_config(argv=None, out=None):
    """lexa config [--json]: cada ruta que usa Lexa y si existe. Nunca lee el contenido."""
    from flow_lexa import paths
    argv = list(argv or [])
    out = out or sys.stdout
    filas = [{"clave": k, "descripcion": d, "ruta": str(p), "existe": p.exists()}
             for k, d, p in paths.rutas_lexa()]
    if "--json" in argv:
        out.write(json.dumps(filas, ensure_ascii=False, indent=2) + "\n")
        return 0
    ancho = max(len(f["clave"]) for f in filas)
    for f in filas:
        out.write(f"{f['clave']:<{ancho}}  {'si' if f['existe'] else 'no'}  {f['ruta']}\n")
    return 0


def cmd_doctor(argv=None, **kw):
    from flow_lexa.doctor import cmd_doctor as _doctor
    return _doctor(argv, **kw)


def main_lexa(argv=None):
    """Entrada del shim `lexa` para doctor/config (no necesita GTK)."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "doctor":
        return cmd_doctor(argv[1:])
    if argv and argv[0] == "config":
        return cmd_config(argv[1:])
    if argv and argv[0] == "actualizar":
        from flow_lexa import actualizar
        return actualizar.cmd_actualizar(argv[1:])
    print("uso: python -m flow_lexa.cli doctor|config|actualizar [--json]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main_lexa())
