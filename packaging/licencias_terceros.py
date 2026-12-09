#!/usr/bin/env python3
"""Genera THIRD_PARTY_NOTICES.md desde packaging/terceros.json y comprueba que no esté desactualizado.

  python3 packaging/licencias_terceros.py          escribe THIRD_PARTY_NOTICES.md
  python3 packaging/licencias_terceros.py --check  no escribe; sale con 1 si algo no cuadra:
    (a) THIRD_PARTY_NOTICES.md difiere de lo que se genera con el manifiesto;
    (b) una versión, commit, modelo o URL fijados en el código no coincide con el manifiesto;
    (c) hay una voz de Piper nueva en el instalador sin declarar, un paquete de las listas
        (lib/paquetes.sh, PAQUETES de install.sh, lexa_instalar) que no está en el manifiesto,
        o un archivo de licencia de terceros en git (LICENSE-*, COPYING*, NOTICE*, vendor/).
Solo usa la biblioteca estándar. Lo corre packaging/test-armar.sh, que ya está en el CI.
"""
import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent
MANIFIESTO = AQUI / "terceros.json"
SALIDA = REPO / "THIRD_PARTY_NOTICES.md"

LLEGADAS = ("incluido", "instalador", "primer_uso", "sistema", "solo_ci", "manual")
# Secciones del aviso, en orden. solo_ci y manual no llegan con el instalador: no salen.
SECCIONES = (
    ("incluido", "1. Included in the Lexa package"),
    ("instalador", "2. Installed or built by the installer"),
    ("primer_uso", "3. Downloaded on first use"),
    ("sistema", "4. System packages installed by the installer"),
)
CAMPOS_OBLIGATORIOS = ("id", "nombre", "licencia", "codigo", "llegada")
PATRON_ARCHIVO_LICENCIA = re.compile(r"^(LICEN[CS]E|COPYING|NOTICE)([-._].*)?$", re.IGNORECASE)
CARPETAS_PROHIBIDAS = {"vendor", "vendored", "third_party", "third-party", "node_modules"}
VOZ_RE = re.compile(r"\b[a-z]{2}_[A-Z]{2}-[a-z_]+-(?:x_low|low|medium|high)\b")


def cargar(errores):
    try:
        datos = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        errores.append(f"no pude leer {MANIFIESTO.name}: {e}")
        return None
    ids = set()
    for c in datos.get("componentes", []):
        nombre = c.get("id", "?")
        for campo in CAMPOS_OBLIGATORIOS:
            if not c.get(campo):
                errores.append(f"{nombre}: falta el campo «{campo}»")
        if c.get("llegada") not in LLEGADAS:
            errores.append(f"{nombre}: llegada «{c.get('llegada')}» no es válida ({', '.join(LLEGADAS)})")
        if nombre in ids:
            errores.append(f"{nombre}: id repetido")
        ids.add(nombre)
        if c.get("version") is not None and not isinstance(c["version"], str):
            errores.append(f"{nombre}: version debe ser texto o null")
        for f in c.get("fijados", []):
            if not all(k in f for k in ("archivo", "patron", "valor")):
                errores.append(f"{nombre}: un fijado no tiene archivo, patron y valor")
                continue
            try:
                if re.compile(f["patron"]).groups != 1:
                    errores.append(f"{nombre}: el patrón {f['patron']!r} debe tener exactamente un grupo")
            except re.error as e:
                errores.append(f"{nombre}: patrón inválido {f['patron']!r}: {e}")
    return datos


def _celda(texto):
    return (texto or "").replace("|", "/").replace("\n", " ")


def _tabla(comps):
    out = ["| Component | Version | License | Source | Note |", "|---|---|---|---|---|"]
    for c in comps:
        lic = c["licencia"]
        if lic == "unconfirmed":
            lic = "Unconfirmed (see note)"
        version = c.get("version") or "not pinned"
        if len(version) == 40 and re.fullmatch(r"[0-9a-f]{40}", version):
            version = f"commit {version[:12]}"
        nota = c.get("nota", "")
        if c.get("atribucion"):
            nota = (nota + " " if nota else "") + "Attribution: " + c["atribucion"]
        out.append(f"| {_celda(c['nombre'])} | {_celda(version)} | {_celda(lic)} | "
                   f"[link]({c['codigo']}) | {_celda(nota)} |")
    return out


def generar(datos, errores):
    comps = datos["componentes"]
    out = [
        "# Lexa Agent — © Vurix Research — MIT",
        "",
        "## Third-party notices",
        "",
        "Lexa Agent itself is released under the MIT License (see `LICENSE`). This file lists the third-party "
        "software and data that reach your computer with the Lexa installer: where each one comes from and its "
        "license. For copyleft licenses (GPL, LGPL, AGPL) the source code is linked from the table; the project "
        "pages above are the upstream sources. Components that you install yourself, outside the Lexa installer, "
        "are not listed.",
        "",
        "This file is generated from `packaging/terceros.json` by `packaging/licencias_terceros.py`. "
        "Do not edit it by hand. \"Unconfirmed\" means the license was not checked against the upstream source.",
        "",
    ]
    for llegada, titulo in SECCIONES:
        grupo = [c for c in comps if c["llegada"] == llegada]
        if not grupo:
            continue
        out += [f"### {titulo}", ""]
        out += _tabla(grupo)
        out.append("")
        for c in grupo:
            if not c.get("texto"):
                continue
            ruta = REPO / c["texto"]
            if not ruta.is_file():
                errores.append(f"{c['id']}: no existe el texto de licencia {c['texto']}")
                continue
            texto = ruta.read_text(encoding="utf-8", errors="replace").rstrip("\n")
            out += [f"#### Full license text: {c['nombre']} ({c['licencia']})", "", "```text", texto, "```", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def check_fijados(datos, errores):
    for c in datos["componentes"]:
        valores = []
        for f in c.get("fijados", []):
            ruta = REPO / f["archivo"]
            if not ruta.is_file():
                errores.append(f"{c['id']}: no existe {f['archivo']}")
                continue
            texto = ruta.read_text(encoding="utf-8", errors="replace")
            hallados = re.findall(f["patron"], texto)
            if not hallados:
                errores.append(f"{c['id']}: no encuentro {f['patron']!r} en {f['archivo']} "
                               f"(cambió el código: actualizá packaging/terceros.json)")
            for h in hallados:
                if h != f["valor"]:
                    errores.append(f"{c['id']}: {f['archivo']} fija {h!r} y el manifiesto dice {f['valor']!r}")
            valores.append(f["valor"])
        if c.get("version") is not None and c["version"] not in valores:
            errores.append(f"{c['id']}: version {c['version']!r} no coincide con ningún valor fijado")


def check_voces(datos, errores):
    hallados = set(VOZ_RE.findall((REPO / "voice/install.sh").read_text(encoding="utf-8")))
    declaradas = {c["voz"] for c in datos["componentes"] if c.get("voz")}
    for v in sorted(hallados - declaradas):
        errores.append(f"voz de Piper «{v}» en voice/install.sh sin declarar en el manifiesto")
    for v in sorted(declaradas - hallados):
        errores.append(f"voz «{v}» declarada, pero voice/install.sh ya no la baja")


def archivos_shell():
    rutas = set(REPO.glob("*.sh")) | set(REPO.glob("lib/*.sh")) | set(REPO.glob("*/install.sh")) \
        | set(REPO.glob("packaging/*.sh")) | {REPO / "instalar-lexa"}
    return sorted(p for p in rutas if p.is_file())


def nombres_de_paquetes():
    nombres = set()
    texto = (REPO / "lib/paquetes.sh").read_text(encoding="utf-8")
    mapa = re.search(r"_LEXA_MAPA='\n(.*?)\n'", texto, re.S)
    if mapa:
        for linea in mapa.group(1).splitlines():
            if "|" in linea:
                nombres.add(linea.split("|")[0].strip())
    m = re.search(r"PAQUETES=\((.*?)\)", (REPO / "install.sh").read_text(encoding="utf-8"), re.S)
    if m:
        nombres |= set(m.group(1).split())
    for ruta in archivos_shell():
        for m in re.finditer(r"lexa_instalar((?:[ \t]+[a-z0-9][a-z0-9+._-]*)+)", ruta.read_text(encoding="utf-8")):
            nombres |= set(m.group(1).split())
    return nombres


def check_paquetes(datos, errores):
    declarados = set()
    for c in datos["componentes"]:
        declarados |= set(c.get("paquetes", []))
    faltan = sorted(nombres_de_paquetes() - declarados)
    if faltan:
        errores.append("paquetes de las listas sin declarar en packaging/terceros.json: " + ", ".join(faltan))


def archivos_git():
    try:
        out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [p for p in out.decode("utf-8", "replace").split("\0") if p]


def check_licencias_en_git(datos, errores):
    archivos = archivos_git()
    if archivos is None:
        print("aviso: no hay git; no reviso archivos de licencia de terceros", file=sys.stderr)
        return
    conocidos = {"LICENSE"} | set(datos.get("archivos_de_terceros_conocidos", []))
    for p in archivos:
        partes = p.split("/")
        if PATRON_ARCHIVO_LICENCIA.match(partes[-1]) and p not in conocidos:
            errores.append(f"archivo de licencia sin declarar en el manifiesto: {p}")
        for carpeta in partes[:-1]:
            if carpeta.lower() in CARPETAS_PROHIBIDAS:
                errores.append(f"código de terceros en una carpeta «{carpeta}» sin declarar: {p}")
                break


def main():
    ap = argparse.ArgumentParser(description="Genera THIRD_PARTY_NOTICES.md y comprueba que esté al día.")
    ap.add_argument("--check", action="store_true", help="no escribe: sale con 1 si algo está desactualizado")
    args = ap.parse_args()

    errores = []
    datos = cargar(errores)
    if datos is None:
        for e in errores:
            print("ERROR: " + e, file=sys.stderr)
        return 1
    texto = generar(datos, errores)

    if not args.check:
        if errores:
            for e in errores:
                print("ERROR: " + e, file=sys.stderr)
            return 1
        SALIDA.write_text(texto, encoding="utf-8")
        print(f"Escrito {SALIDA} ({len(datos['componentes'])} componentes)")
        return 0

    # (a) el archivo commiteado tiene que ser exactamente lo generado
    actual = SALIDA.read_text(encoding="utf-8") if SALIDA.is_file() else ""
    if actual != texto:
        diff = list(difflib.unified_diff(actual.splitlines(), texto.splitlines(), "commiteado", "generado", lineterm="", n=0))
        errores.append("THIRD_PARTY_NOTICES.md no coincide con lo generado; corré python3 packaging/licencias_terceros.py "
                       "y commiteá el resultado. Primeras diferencias:\n" + "\n".join(diff[:12]))
    # (b) versiones y modelos fijados en el código
    check_fijados(datos, errores)
    # (c) voces, paquetes y archivos de licencia de terceros sin declarar
    check_voces(datos, errores)
    check_paquetes(datos, errores)
    check_licencias_en_git(datos, errores)

    if errores:
        for e in errores:
            print("FALLA: " + e, file=sys.stderr)
        return 1
    print(f"OK: THIRD_PARTY_NOTICES.md al día; {len(datos['componentes'])} componentes en el manifiesto")
    return 0


if __name__ == "__main__":
    sys.exit(main())
