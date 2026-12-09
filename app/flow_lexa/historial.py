"""historial.jsonl de solo lectura salvo borrar (escritura atómica). Formato de voz_dictado."""
import json
from pathlib import Path

from flow_lexa.io_atomico import bloqueo, escribir_atomico
from flow_lexa.paths import historial_path
from flow_lexa.util import normalizar

MAX_HISTORIAL = 500


def leer(path=None, n=MAX_HISTORIAL):
    """Últimas n entradas, más reciente primero. Cada dict lleva _i = índice de línea (0 = más vieja)."""
    ruta = Path(path or historial_path())
    try:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    crudas = []
    for i, line in enumerate(lineas):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and d.get("texto"):
            d["_i"] = i
            crudas.append(d)
    crudas.reverse()
    try:
        from flow_lexa.papelera import esta_oculto, huellas_historial
        huellas = huellas_historial()
    except Exception:
        huellas = []
    if huellas:
        crudas = [d for d in crudas if not esta_oculto(d, huellas)]
    return crudas[:n]


def buscar(q, entradas=None, path=None):
    """Filtra por texto, app o fecha (sin tildes). q vacío = todas."""
    entradas = leer(path) if entradas is None else entradas
    nq = normalizar(q)
    if not nq:
        return list(entradas)
    out = []
    for e in entradas:
        blob = normalizar(
            f"{e.get('texto', '')} {e.get('app', '')} {e.get('fecha', '')}"
        )
        if nq in blob:
            out.append(e)
    return out


def borrar(entrada, path=None):
    """Saca del archivo la entrada con la misma fecha+texto (identidad estable; el índice `_i` cambia si se dicta
    en el medio). Si hay repetidas borra la más reciente. True si reescribió. Con lock, atómico, sin backup."""
    from flow_lexa.paths import exigir_escritura_ok
    if not isinstance(entrada, dict) or not entrada.get("texto"):
        return False
    fecha, texto = entrada.get("fecha"), entrada.get("texto")
    ruta = Path(path or historial_path())
    exigir_escritura_ok(ruta)
    if not ruta.exists():
        return False
    with bloqueo(ruta):
        try:
            lineas = ruta.read_text(encoding="utf-8").splitlines()
        except OSError:
            return False
        for i in range(len(lineas) - 1, -1, -1):
            try:
                d = json.loads(lineas[i])
            except json.JSONDecodeError:
                continue
            if isinstance(d, dict) and d.get("texto") == texto and d.get("fecha") == fecha:
                del lineas[i]
                escribir_atomico(ruta, "\n".join(lineas) + ("\n" if lineas else ""), backup=False)
                return True
    return False
