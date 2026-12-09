"""Diario del día en <Obsidian>/Diario/AAAA-MM-DD.md.

Solo reescribe el bloque entre <!-- flow-lexa:inicio --> y
<!-- flow-lexa:fin -->. Nunca toca lo que escribió el usuario afuera.
No corre git.
"""
import datetime
import os
from pathlib import Path

from flow_lexa.io_atomico import escribir_atomico
from flow_lexa.paths import cerebro_diario, cerebro_raiz, data_dir, exigir_escritura_ok
from flow_lexa import textos as tx
from flow_lexa.util import fecha_larga, formatear_hora, formatear_usd, truncar

MARCA_INICIO = "<!-- flow-lexa:inicio -->"
MARCA_FIN = "<!-- flow-lexa:fin -->"
HORA_CIERRE = 21


def _dia(ahora_dt=None):
    from flow_lexa.cerebro import ahora
    t = ahora(ahora_dt)
    return t, t.date()


def _palabras(dia):
    from flow_lexa import estadisticas, historial
    n_pal = 0
    n_dic = 0
    iso = dia.isoformat()
    try:
        dictados = estadisticas.leer_dictados()
    except Exception:
        dictados = []
    for e in dictados:
        if (e.get("dia") or "")[:10] == iso and e.get("fuente") != "edicion":
            n_pal += int(e.get("palabras") or 0)
            n_dic += 1
    if n_dic == 0:
        try:
            for e in historial.leer():
                if str(e.get("fecha") or "")[:10] == iso:
                    n_pal += len(str(e.get("texto") or "").split())
                    n_dic += 1
        except Exception:
            pass
    return n_pal, n_dic


def _ordenes(dia):
    from flow_lexa import lexa
    iso = dia.isoformat()
    out = []
    try:
        ords = lexa.leer_ordenes(n=80, dia=iso)
    except Exception:
        return out
    for o in ords:
        if not o.get("hoy") and not str(o.get("fecha") or "").startswith(iso):
            continue
        hora = formatear_hora(str(o.get("fecha") or ""))
        frase = truncar(o.get("frase") or "", 72)
        res = truncar(o.get("resultado") or "", 40)
        if hora != "—":
            out.append(f"- {hora} {frase}" + (f" · {res}" if res else ""))
        else:
            out.append(f"- {frase}")
    return out


def _llamadas(dia, raiz=None):
    from flow_lexa import llamadas
    iso = dia.isoformat()
    raiz = Path(raiz) if raiz else cerebro_raiz()
    if raiz is None:
        return []
    inbox = raiz / "Inbox"
    out = []
    try:
        lista = llamadas.listar()
    except Exception:
        return out
    for c in lista:
        if str(c.get("fecha") or "")[:10] != iso:
            continue
        titulo = c.get("titulo") or "Llamada"
        slug = llamadas._slug(titulo)
        nombre = f"{iso}-{slug}.md"
        enlace = None
        try:
            if inbox.is_dir():
                cand = inbox / nombre
                if cand.is_file():
                    enlace = cand.stem
                else:
                    for p in inbox.glob(f"{iso}-{slug}*.md"):
                        enlace = p.stem
                        break
        except OSError:
            enlace = None
        dur = c.get("duracion") or 0
        try:
            mins = max(1, int(dur) // 60) if int(dur) >= 60 else int(dur)
            ud = f"{mins} min" if int(dur) >= 60 else f"{int(dur)} s"
        except (TypeError, ValueError):
            ud = ""
        if enlace:
            linea = f"- [[{enlace}]]"
        else:
            linea = f"- {titulo}"
        if ud:
            linea += f" ({ud})"
        if c.get("resumen"):
            linea += " — " + truncar(c.get("resumen"), 80)
        out.append(linea)
    return out


def _tareas(dia):
    from flow_lexa import tareas
    hechas = []
    pend = []
    try:
        for it in tareas.listar(filtro="hechas", ahora=dia, n=40):
            hechas.append("- " + (it.get("texto") or ""))
        for it in tareas.listar(filtro="hoy", ahora=dia, n=40):
            pend.append("- " + (it.get("texto") or ""))
    except Exception:
        pass
    return hechas, pend


def _gasto(dia):
    from flow_lexa import gasto
    try:
        u = gasto.unificado(dia=dia)
    except Exception:
        u = None
    if not u:
        try:
            e = gasto.leer_gasto(dia=dia)
            return f"{formatear_usd(e.get('usd') or 0)} USD (Claude)"
        except Exception:
            return "sin datos"
    hoy = u.get("hoy") or {}
    claude = float((hoy.get("claude_texto") or 0) + (hoy.get("claude_vision") or 0))
    groq = float(hoy.get("groq") or 0)
    ped = [f"{formatear_usd(claude)} USD Claude"]
    if groq:
        ped.append(f"{formatear_usd(groq)} USD Groq (estimación)")
    return " + ".join(ped)


def armar_bloque(dia=None, raiz=None, ahora_dt=None):
    t, d = _dia(ahora_dt)
    dia = dia or d
    pal, nd = _palabras(dia)
    ords = _ordenes(dia)
    calls = _llamadas(dia, raiz=raiz)
    hechas, pend = _tareas(dia)
    gasto_txt = _gasto(dia)
    lineas = [MARCA_INICIO, "## Palabras dictadas"]
    if nd:
        lineas.append(f"{pal} palabras ({nd} dictado" + ("s" if nd != 1 else "") + ")")
    else:
        lineas.append("Sin dictados registrados.")
    lineas.append("")
    lineas.append("## Órdenes de Lexa")
    if ords:
        lineas.extend(ords)
    else:
        lineas.append("Ninguna.")
    lineas.append("")
    lineas.append("## Llamadas")
    if calls:
        lineas.extend(calls)
    else:
        lineas.append("Ninguna.")
    lineas.append("")
    lineas.append("## Tareas")
    lineas.append("Hechas:")
    lineas.extend(hechas or ["- (ninguna)"])
    lineas.append("Pendientes:")
    lineas.extend(pend or ["- (ninguna)"])
    lineas.append("")
    lineas.append("## Gasto")
    lineas.append(gasto_txt)
    lineas.append(MARCA_FIN)
    return "\n".join(lineas) + "\n"


def _fundir(existente, bloque):
    texto = existente or ""
    i = texto.find(MARCA_INICIO)
    j = texto.find(MARCA_FIN)
    if i >= 0 and j > i:
        j2 = j + len(MARCA_FIN)
        if j2 < len(texto) and texto[j2] == "\n":
            j2 += 1
        return texto[:i] + bloque + texto[j2:]
    if not texto.strip():
        return bloque
    # Conservar el título del usuario si es la primera línea # 
    if texto.lstrip().startswith("#"):
        nl = texto.find("\n")
        if nl >= 0:
            cabeza, resto = texto[: nl + 1], texto[nl + 1 :]
            return cabeza + "\n" + bloque + (resto if resto.startswith("\n") else resto)
    return bloque + "\n" + texto


def path_dia(dia=None, raiz=None, ahora_dt=None):
    _t, d = _dia(ahora_dt)
    dia = dia or d
    base = Path(raiz) / "Diario" if raiz else cerebro_diario()
    if base is None:
        return None
    return base / f"{dia.isoformat()}.md"


def escribir(dia=None, raiz=None, ahora_dt=None):
    """Crea o actualiza el diario. Preserva texto fuera del bloque."""
    t, d = _dia(ahora_dt)
    dia = dia or d
    dest = path_dia(dia=dia, raiz=raiz, ahora_dt=t)
    if dest is None:
        return None
    exigir_escritura_ok(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(dest.parent, 0o700)
    except OSError:
        pass
    try:
        viejo = dest.read_text(encoding="utf-8", errors="replace")
    except OSError:
        viejo = ""
    if not viejo.strip():
        viejo = f"# {fecha_larga(dia)}\n\n"
    bloque = armar_bloque(dia=dia, raiz=raiz, ahora_dt=t)
    nuevo = _fundir(viejo, bloque)
    escribir_atomico(dest, nuevo, backup=False, modo=0o600)
    return dest


def _stamp_path():
    return data_dir() / "diario.stamp"


def cierre_si_toca(ahora_dt=None, forzar=False):
    """Al cierre (≥21 h) escribe el diario de hoy, a lo sumo una vez."""
    t, d = _dia(ahora_dt)
    if not forzar and t.hour < HORA_CIERRE:
        return None
    if not cerebro_raiz():
        return None
    stamp = _stamp_path()
    iso = d.isoformat()
    if not forzar:
        try:
            if stamp.read_text(encoding="utf-8").strip() == iso:
                return None
        except OSError:
            pass
    dest = escribir(dia=d, ahora_dt=t)
    try:
        exigir_escritura_ok(stamp)
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(iso + "\n", encoding="utf-8")
    except (OSError, RuntimeError):
        pass
    return dest


def cmd_diario(argv=None):
    dest = escribir()
    if dest is None:
        print(tx.OBSIDIAN_SIN_CARPETA)
        return 1
    print(str(dest))
    return 0
