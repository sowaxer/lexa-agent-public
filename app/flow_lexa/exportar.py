"""Exportar llamada o dictados a PDF / Markdown / txt. Sin paquetes extra.

PDF: Cairo (pycairo o gi.repository.cairo). WeasyPrint/reportlab solo si
ya están instalados; si no, Cairo con paginado propio.
"""
import datetime
import os
import re
import subprocess
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from flow_lexa.paths import exigir_escritura_ok, es_test
from flow_lexa.util import formatear_duracion

_abrir = None
FORMATOS = ("pdf", "md", "markdown", "txt")
A4_W, A4_H = 595.0, 842.0
MARGEN = 48.0
LEXA_RESUMIENDO = "Lexa está resumiendo…"


def set_abrir(fn):
    global _abrir
    _abrir = fn


def documentos_llamadas():
    """Carpeta por defecto. FLOW_LEXA_DOCUMENTOS pisa (tests)."""
    env = os.environ.get("FLOW_LEXA_DOCUMENTOS")
    if env:
        return Path(env)
    return Path.home() / "Documents" / "Llamadas"


def _slug(titulo, n=48):
    s = re.sub(r"[^\w\s-]", "", (titulo or "").lower(), flags=re.UNICODE)
    s = re.sub(r"[-\s]+", "-", s).strip("-")
    return (s[: int(n)] or "llamada").strip("-") or "llamada"


def _parse_fecha(s):
    s = str(s or "").strip()
    if not s:
        return datetime.datetime.now().astimezone()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(s)
    except ValueError:
        if len(s) >= 10 and s[4] == "-" and s[7] == "-":
            try:
                d = datetime.date.fromisoformat(s[:10])
                return datetime.datetime(d.year, d.month, d.day, 12, 0)
            except ValueError:
                pass
        return datetime.datetime.now().astimezone()
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt


def stem_export(titulo, fecha, ahora_dt=None):
    dt = _parse_fecha(fecha) if fecha else (ahora_dt or datetime.datetime.now().astimezone())
    return f"{dt.strftime('%Y-%m-%d-%H%M')}-{_slug(titulo)}"


def destino_unico(carpeta, stem, ext):
    """No pisa: agrega ' (2)', ' (3)', …"""
    carpeta = Path(carpeta)
    ext = str(ext or "pdf").lstrip(".").lower()
    if ext == "markdown":
        ext = "md"
    dest = carpeta / f"{stem}.{ext}"
    n = 2
    while dest.exists():
        dest = carpeta / f"{stem} ({n}).{ext}"
        n += 1
    return dest


def _linea_tarea(t):
    marca = "x" if t.get("hecha") else " "
    texto = t.get("texto") or ""
    resp = (t.get("responsable") or "").strip()
    if resp:
        return f"- [{marca}] {texto} · {resp}"
    return f"- [{marca}] {texto}"


def markdown_llamada(d, con_transcripcion=True):
    from flow_lexa.resumen import etiqueta_plantilla
    lineas = [f"# {d.get('titulo') or 'Llamada'}", ""]
    meta = d.get("fecha") or ""
    if d.get("duracion"):
        meta = f"{meta} · {formatear_duracion(d['duracion'])}".strip(" ·")
    plantilla = d.get("plantilla") or ""
    if plantilla:
        meta = f"{meta} · {etiqueta_plantilla(plantilla)}".strip(" ·")
    if meta:
        lineas += [meta, ""]
    lineas += ["## Resumen", d.get("resumen") or "(sin resumen)", ""]
    lineas.append("## Tareas")
    if d.get("tareas"):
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
        md = transcripcion_md(d.get("transcripcion") or []).rstrip()
        lineas.append(md)
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def txt_llamada(d, con_transcripcion=True):
    from flow_lexa.hablantes import transcripcion_plana
    lineas = [d.get("titulo") or "Llamada", ""]
    meta = d.get("fecha") or ""
    if d.get("duracion"):
        meta = f"{meta} · {formatear_duracion(d['duracion'])}".strip(" ·")
    if meta:
        lineas += [meta, ""]
    lineas += ["Resumen", d.get("resumen") or "(sin resumen)", "", "Tareas"]
    if d.get("tareas"):
        for t in d["tareas"]:
            lineas.append(_linea_tarea(t))
    else:
        lineas.append("- (ninguna)")
    lineas.append("")
    if d.get("decisiones"):
        lineas.append("Decisiones")
        for x in d["decisiones"]:
            lineas.append(f"- {x}")
        lineas.append("")
    if con_transcripcion:
        lineas.append("Transcripción")
        lineas.append(transcripcion_plana(d.get("transcripcion") or []))
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def markdown_dictados(entradas, titulo="Dictados"):
    lineas = [f"# {titulo}", ""]
    if not entradas:
        lineas.append("(sin dictados)")
        lineas.append("")
        return "\n".join(lineas)
    from flow_lexa.util import formatear_fecha
    for e in entradas:
        when = formatear_fecha(e.get("fecha")) if e.get("fecha") else ""
        app = e.get("app") or ""
        cab = " · ".join(x for x in (when, app) if x)
        if cab:
            lineas.append(f"## {cab}")
        else:
            lineas.append("## Dictado")
        lineas.append("")
        lineas.append((e.get("texto") or "").strip() or "(vacío)")
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def txt_dictados(entradas, titulo="Dictados"):
    return markdown_dictados(entradas, titulo=titulo).replace("# ", "").replace("#", "")


def _cairo():
    """pycairo con PDFSurface. gi.repository.cairo no sirve (sin PDFSurface)."""
    try:
        import cairo
        if hasattr(cairo, "PDFSurface"):
            return cairo
    except ImportError:
        pass
    return None


def _sin_cairo_pdf():
    return RuntimeError("Instalá python-cairo")


def _hex_rgb(h):
    h = str(h or "").lstrip("#")
    if len(h) != 6:
        return (0.11, 0.11, 0.12)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _wrap_cairo(cr, texto, max_w):
    texto = (texto or "").replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for para in texto.split("\n"):
        if not para.strip():
            out.append("")
            continue
        words = para.split(" ")
        cur = ""
        for w in words:
            trial = (cur + " " + w).strip() if cur else w
            if cr.text_extents(trial).width <= max_w or not cur:
                cur = trial
            else:
                out.append(cur)
                cur = w
        if cur:
            out.append(cur)
    return out or [""]


def _motor_pdf():
    try:
        import weasyprint  # noqa: F401
        return "weasyprint"
    except Exception:
        pass
    try:
        import reportlab  # noqa: F401
        return "reportlab"
    except Exception:
        pass
    if _cairo() is not None:
        return "cairo"
    return None


def _pdf_cairo(path, bloques):
    """bloques: lista de dicts {tipo, texto, fg, bg, quien, marca}."""
    cairo = _cairo()
    if cairo is None:
        raise _sin_cairo_pdf()
    exigir_escritura_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    surface = cairo.PDFSurface(str(path), A4_W, A4_H)
    cr = cairo.Context(surface)
    ancho = A4_W - 2 * MARGEN
    y = MARGEN
    page = 1

    def nueva():
        nonlocal y, page
        cr.show_page()
        page += 1
        y = MARGEN

    def font(size, bold=False):
        cr.select_font_face(
            "Sans",
            cairo.FONT_SLANT_NORMAL,
            cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL,
        )
        cr.set_font_size(size)

    def color(h):
        r, g, b = _hex_rgb(h)
        cr.set_source_rgb(r, g, b)

    def espacio(h):
        nonlocal y
        if y + h > A4_H - MARGEN:
            nueva()
        y += h

    def texto_lineas(lineas, size=11, bold=False, fg="#1d1d1f", leading=None):
        nonlocal y
        leading = leading if leading is not None else size + 4
        font(size, bold=bold)
        for ln in lineas:
            if y + leading > A4_H - MARGEN:
                nueva()
                font(size, bold=bold)
            color(fg)
            cr.move_to(MARGEN, y + size)
            cr.show_text(ln)
            y += leading

    for b in bloques:
        tipo = b.get("tipo")
        if tipo == "h1":
            font(20, bold=True)
            lineas = _wrap_cairo(cr, b.get("texto") or "", ancho)
            texto_lineas(lineas, size=20, bold=True, leading=26)
            espacio(8)
        elif tipo == "h2":
            espacio(10)
            font(13, bold=True)
            lineas = _wrap_cairo(cr, b.get("texto") or "", ancho)
            texto_lineas(lineas, size=13, bold=True, leading=18)
            espacio(4)
        elif tipo == "meta":
            font(10)
            lineas = _wrap_cairo(cr, b.get("texto") or "", ancho)
            texto_lineas(lineas, size=10, fg="#5f6168", leading=14)
            espacio(6)
        elif tipo == "p":
            font(11)
            lineas = _wrap_cairo(cr, b.get("texto") or "", ancho)
            texto_lineas(lineas, size=11, leading=15)
        elif tipo == "habla":
            quien = b.get("quien") or ""
            marca = b.get("marca") or ""
            texto = b.get("texto") or ""
            fg = b.get("fg") or "#1d1d1f"
            bg = b.get("bg") or "#f4f4f6"
            font(10, bold=True)
            cab = f"{quien}" + (f"  {marca}" if marca else "")
            font(11)
            cuerpo = _wrap_cairo(cr, texto, ancho - 18)
            alto = 16 + 8 + len(cuerpo) * 15 + 10
            if y + alto > A4_H - MARGEN and y > MARGEN + 20:
                nueva()
            r, g, bl = _hex_rgb(bg)
            cr.set_source_rgb(r, g, bl)
            cr.rectangle(MARGEN, y, ancho, alto)
            cr.fill()
            r, g, bl = _hex_rgb(fg)
            cr.set_source_rgb(r, g, bl)
            cr.rectangle(MARGEN, y, 4, alto)
            cr.fill()
            font(10, bold=True)
            color(fg)
            cr.move_to(MARGEN + 12, y + 14)
            cr.show_text(cab)
            yy = y + 28
            font(11)
            color("#1d1d1f")
            for ln in cuerpo:
                if yy + 15 > A4_H - MARGEN:
                    y = yy
                    nueva()
                    yy = y
                    font(11)
                    color("#1d1d1f")
                cr.move_to(MARGEN + 12, yy)
                cr.show_text(ln)
                yy += 15
            y = yy + 8
        elif tipo == "espacio":
            espacio(float(b.get("h") or 8))
    cr.show_page()
    surface.finish()
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def _bloques_llamada(d):
    from flow_lexa.hablantes import agrupar_intervenciones, color_hablante
    bloques = [{"tipo": "h1", "texto": d.get("titulo") or "Llamada"}]
    f = _parse_fecha(d.get("fecha") or "")
    meta = f.strftime("%d/%m/%Y %H:%M") if f else (d.get("fecha") or "")
    if d.get("duracion"):
        meta = f"{meta} · {formatear_duracion(d['duracion'])}".strip(" ·")
    if meta:
        bloques.append({"tipo": "meta", "texto": meta})
    for linea in (d.get("resumen") or "(sin resumen)").splitlines():
        if linea.startswith("#"):
            bloques.append({"tipo": "h2", "texto": linea.lstrip("# ")})
        elif linea.strip():
            bloques.append({"tipo": "p", "texto": re.sub(r"^\s*[-*]\s+", "• ", linea)})
    bloques.append({"tipo": "h2", "texto": "Tareas"})
    if d.get("tareas"):
        for t in d["tareas"]:
            bloques.append({"tipo": "p", "texto": _linea_tarea(t)})
    else:
        bloques.append({"tipo": "p", "texto": "(ninguna)"})
    if d.get("decisiones"):
        bloques.append({"tipo": "h2", "texto": "Decisiones"})
        for x in d["decisiones"]:
            bloques.append({"tipo": "p", "texto": f"• {x}"})
    bloques.append({"tipo": "h2", "texto": "Transcripción"})
    grupos = agrupar_intervenciones(d.get("transcripcion") or [])
    if not grupos:
        bloques.append({"tipo": "p", "texto": "(sin transcripción)"})
    for g in grupos:
        col = color_hablante(g.get("quien") or "")
        bloques.append({
            "tipo": "habla",
            "quien": g.get("quien") or "",
            "marca": g.get("marca") or "",
            "texto": g.get("texto") or "",
            "fg": col["fg"],
            "bg": col["bg"],
        })
    return bloques


def _bloques_dictados(entradas, titulo="Dictados"):
    from flow_lexa.util import formatear_fecha
    bloques = [{"tipo": "h1", "texto": titulo}]
    if not entradas:
        bloques.append({"tipo": "p", "texto": "(sin dictados)"})
        return bloques
    for e in entradas:
        when = formatear_fecha(e.get("fecha")) if e.get("fecha") else ""
        app = e.get("app") or ""
        cab = " · ".join(x for x in (when, app) if x) or "Dictado"
        bloques.append({"tipo": "h2", "texto": cab})
        bloques.append({"tipo": "p", "texto": (e.get("texto") or "").strip() or "(vacío)"})
    return bloques


def escribir_pdf(path, bloques):
    # El PDF no tiene negrita en línea: las marcas de markdown no se imprimen.
    bloques = [{**b, "texto": (b.get("texto") or "").replace("**", "")} for b in bloques]
    motor = _motor_pdf()
    if motor is None:
        raise _sin_cairo_pdf()
    # WeasyPrint/reportlab solo si ya están: el paginado con colores
    # por hablante lo resolvemos siempre con Cairo cuando existe.
    if _cairo() is not None:
        return _pdf_cairo(path, bloques)
    if motor == "weasyprint":
        import weasyprint
        html = _html_bloques(bloques)
        exigir_escritura_ok(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        weasyprint.HTML(string=html).write_pdf(str(path))
        return path
    if motor == "reportlab":
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as rl_canvas
        exigir_escritura_ok(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        c = rl_canvas.Canvas(str(path), pagesize=A4)
        y = A4[1] - MARGEN
        for b in bloques:
            t = (b.get("texto") or b.get("quien") or "")[:120]
            c.drawString(MARGEN, y, t)
            y -= 16
            if y < MARGEN:
                c.showPage()
                y = A4[1] - MARGEN
        c.save()
        return path
    raise _sin_cairo_pdf()


def _html_bloques(bloques):
    partes = ["<html><body style='font-family:sans-serif;padding:24px'>"]
    for b in bloques:
        t = (b.get("texto") or "").replace("&", "&amp;").replace("<", "&lt;")
        if b.get("tipo") == "h1":
            partes.append(f"<h1>{t}</h1>")
        elif b.get("tipo") == "h2":
            partes.append(f"<h2>{t}</h2>")
        elif b.get("tipo") == "habla":
            q = (b.get("quien") or "").replace("&", "&amp;")
            m = (b.get("marca") or "").replace("&", "&amp;")
            fg, bg = b.get("fg") or "#1d1d1f", b.get("bg") or "#eee"
            partes.append(
                f"<div style='background:{bg};border-left:4px solid {fg};"
                f"padding:8px 12px;margin:8px 0'><b style='color:{fg}'>"
                f"{q} {m}</b><br>{t}</div>"
            )
        else:
            partes.append(f"<p>{t}</p>")
    partes.append("</body></html>")
    return "".join(partes)


def _runs_docx(texto, negrita=False):
    """Párrafo de Word: **negrita** se respeta; el resto es texto normal."""
    runs = []
    for i, parte in enumerate(re.split(r"\*\*", texto or "")):
        if not parte:
            continue
        rpr = "<w:rPr><w:b/></w:rPr>" if negrita or i % 2 else ""
        runs.append(f'<w:r>{rpr}<w:t xml:space="preserve">{escape(parte)}</w:t></w:r>')
    return "".join(runs)


def _parrafo_docx(texto, estilo=None, negrita=False):
    ppr = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
    return f"<w:p>{ppr}{_runs_docx(texto, negrita)}</w:p>"


def escribir_docx(path, bloques):
    """Word real sin dependencias: un .docx es un zip con XML."""
    cuerpo = []
    for b in bloques:
        tipo, texto = b.get("tipo"), b.get("texto") or ""
        if tipo == "h1":
            cuerpo.append(_parrafo_docx(texto, "Title"))
        elif tipo == "h2":
            cuerpo.append(_parrafo_docx(texto, "Heading1"))
        elif tipo == "habla":
            quien = " · ".join(x for x in (b.get("quien"), b.get("marca")) if x)
            cuerpo.append(_parrafo_docx(quien, negrita=True))
            cuerpo.append(_parrafo_docx(texto))
        else:
            for linea in texto.splitlines() or [""]:
                if linea.startswith("#"):
                    cuerpo.append(_parrafo_docx(linea.lstrip("# "), "Heading2"))
                elif linea.strip():
                    cuerpo.append(_parrafo_docx(re.sub(r"^\s*[-*]\s+", "• ", linea)))
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    estilo = lambda i, n, tam: (
        f'<w:style w:type="paragraph" w:styleId="{i}"><w:name w:val="{n}"/>'
        f'<w:pPr><w:spacing w:before="240" w:after="80"/></w:pPr>'
        f'<w:rPr><w:b/><w:color w:val="2A2145"/><w:sz w:val="{tam}"/></w:rPr></w:style>'
    )
    cab = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    partes = {
        "[Content_Types].xml": cab + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>',
        "_rels/.rels": cab + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels": cab + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "word/styles.xml": f"{cab}<w:styles {ns}>{estilo('Title', 'Title', 40)}{estilo('Heading1', 'heading 1', 30)}{estilo('Heading2', 'heading 2', 25)}</w:styles>",
        "word/document.xml": f"{cab}<w:document {ns}><w:body>{''.join(cuerpo)}</w:body></w:document>",
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, xml in partes.items():
            z.writestr(nombre, xml)
    os.chmod(path, 0o600)


def _norm_fmt(formato):
    s = str(formato or "pdf").strip().lower().lstrip(".")
    if s in ("markdown", "md"):
        return "md"
    if s in ("txt", "text"):
        return "txt"
    if s in ("docx", "word"):
        return "docx"
    if s == "transcripcion":
        return "transcripcion"
    return "pdf"


def _escribir_texto(path, texto):
    from flow_lexa.io_atomico import escribir_atomico
    escribir_atomico(path, texto, backup=False, modo=0o600)
    return path


def exportar_llamada(lid, formato="pdf", dest_dir=None, path=None):
    from flow_lexa import llamadas
    d = llamadas.obtener(lid, path=path)
    if d is None:
        return {"ok": False, "aviso": "No encontré esa llamada.", "path": None}
    fmt = _norm_fmt(formato)
    carpeta = Path(dest_dir) if dest_dir else documentos_llamadas()
    exigir_escritura_ok(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(carpeta, 0o700)
    except OSError:
        pass
    stem = stem_export(d.get("titulo") or "Llamada", d.get("fecha") or "")
    if fmt == "transcripcion":
        from flow_lexa.transcribir import como_texto
        dest = destino_unico(carpeta, f"{stem}-transcripcion", "txt")
        _escribir_texto(dest, (como_texto(d.get("transcripcion")) or "(sin transcripción)") + "\n")
        return {"ok": True, "path": dest, "aviso": f"Guardado · {dest.name}", "formato": fmt}
    dest = destino_unico(carpeta, stem, fmt)
    if fmt == "docx":
        escribir_docx(dest, _bloques_llamada(d))
    elif fmt == "md":
        _escribir_texto(dest, markdown_llamada(d, con_transcripcion=True))
    elif fmt == "txt":
        _escribir_texto(dest, txt_llamada(d, con_transcripcion=True))
    else:
        escribir_pdf(dest, _bloques_llamada(d))
    return {"ok": True, "path": dest, "aviso": f"Guardado · {dest.name}", "formato": fmt}


def exportar_dictados(entradas, formato="pdf", dest_dir=None, titulo="Dictados",
                      ahora_dt=None):
    fmt = _norm_fmt(formato)
    carpeta = Path(dest_dir) if dest_dir else documentos_llamadas()
    exigir_escritura_ok(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(carpeta, 0o700)
    except OSError:
        pass
    dt = ahora_dt or datetime.datetime.now().astimezone()
    stem = stem_export(titulo, dt.isoformat(), ahora_dt=dt)
    dest = destino_unico(carpeta, stem, fmt)
    if fmt == "docx":
        escribir_docx(dest, _bloques_dictados(entradas, titulo))
    elif fmt == "md":
        _escribir_texto(dest, markdown_dictados(entradas, titulo=titulo))
    elif fmt == "txt":
        _escribir_texto(dest, txt_dictados(entradas, titulo=titulo))
    else:
        escribir_pdf(dest, _bloques_dictados(entradas, titulo=titulo))
    return {"ok": True, "path": dest, "aviso": f"Guardado · {dest.name}", "formato": fmt}


def abrir(path):
    p = Path(path)
    if _abrir is not None:
        return bool(_abrir(p))
    if es_test() and not os.environ.get("FLOW_LEXA_XDG_OPEN"):
        return False
    cmd = os.environ.get("FLOW_LEXA_XDG_OPEN") or "xdg-open"
    try:
        r = subprocess.run([cmd, str(p)], capture_output=True, timeout=8, check=False)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def mostrar_carpeta(path):
    p = Path(path)
    carpeta = p if p.is_dir() else p.parent
    return abrir(carpeta)
