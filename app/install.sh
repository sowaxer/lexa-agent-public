#!/usr/bin/env bash
# Instalación de usuario (sin sudo). No toca ~/.local/share/flow-lexa/ (datos).
set -euo pipefail
# Idioma de los mensajes: LEXA_IDIOMA; si no, LC_ALL/LC_MESSAGES/LANG (es* = español, otro = inglés).
case "${LEXA_IDIOMA:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in es*|ES*) _LEXA_EN=0 ;; *) _LEXA_EN=1 ;; esac
t() { if [ "$_LEXA_EN" -eq 1 ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }

ROOT="$(cd "$(dirname "$0")" && pwd)"
PREFIX="${FLOW_LEXA_PREFIX:-$HOME/.local}"
APPDIR="$PREFIX/share/flow-lexa-app"
BINDIR="$PREFIX/bin"
BIN="$BINDIR/flow-lexa"
case "$BIN" in *[[:space:]\"]*) BIN_EXEC="\"$BIN\"" ;; *) BIN_EXEC="$BIN" ;; esac
APP_SHARE="$PREFIX/share"
ICON_BASE="$APP_SHARE/icons/hicolor"
DESKTOP_DIR="$APP_SHARE/applications"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
DATADIR="$PREFIX/share/flow-lexa"

LINK=0
AUTOSTART=0
# Si te llama el instalador raíz (LEXA_DESDE_RAIZ=1) él chequea las dependencias una sola vez.
DESDE_RAIZ="${LEXA_DESDE_RAIZ:-0}"

uso() {
  echo "$(t "uso: install.sh [--link] [--autostart]" "usage: install.sh [--link] [--autostart]")"
  echo "  $(t "instala Lexa para este usuario en $APPDIR" "installs Lexa for this user in $APPDIR")"
  echo "  --link       $(t "enlaza el código de este repo (desarrollo)" "links the code of this repo (development)")"
  echo "  --autostart  $(t "también arranca al iniciar sesión" "also starts at login")"
  echo
  echo "$(t "No usa sudo. No instala paquetes. No toca datos en $DATADIR" "Does not use sudo. Does not install packages. Does not touch data in $DATADIR")"
}

log() { echo "flow-lexa: $*"; }
err() { echo "flow-lexa: $*" >&2; }

backup() {
  local path="$1"
  if [ -e "$path" ] || [ -L "$path" ]; then
    local bak="${path}.bak.$(date +%Y%m%d%H%M%S)"
    if [ -e "$bak" ] || [ -L "$bak" ]; then
      bak="${bak}.$$"
    fi
    mv "$path" "$bak"
    log "$(t "backup → $bak" "backup -> $bak")"
  fi
}

nuestra_app() {
  [ -f "$APPDIR/flow_lexa/__init__.py" ] && [ -f "$APPDIR/bin/flow-lexa" ]
}

copiar_paquete() {
  mkdir -p "$APPDIR/flow_lexa" "$APPDIR/bin" "$APPDIR/data"
  cp -a "$ROOT"/flow_lexa/*.py "$APPDIR/flow_lexa/"
  rm -rf "$APPDIR/flow_lexa/__pycache__"
  cp -a "$ROOT/bin/flow-lexa" "$APPDIR/bin/flow-lexa"
  chmod 755 "$APPDIR/bin/flow-lexa"
  [ -f "$ROOT/../VERSION" ] && cp -a "$ROOT/../VERSION" "$APPDIR/VERSION"
  if [ -f "$ROOT/bin/t" ]; then
    cp -a "$ROOT/bin/t" "$APPDIR/bin/t"
    chmod 755 "$APPDIR/bin/t"
  fi
  if [ -d "$ROOT/data" ]; then
    mkdir -p "$APPDIR/data"
    cp -a "$ROOT/data/." "$APPDIR/data/"
  fi
}

instalar_iconos() {
  local src="$ROOT/data/icons/hicolor"
  [ -d "$src" ] || return 0
  mkdir -p "$ICON_BASE/scalable/apps" \
           "$ICON_BASE/256x256/apps" \
           "$ICON_BASE/128x128/apps" \
           "$ICON_BASE/64x64/apps"
  if [ -f "$src/scalable/apps/flow-lexa.svg" ]; then
    cp -a "$src/scalable/apps/flow-lexa.svg" "$ICON_BASE/scalable/apps/flow-lexa.svg"
  fi
  local sz
  for sz in 256x256 128x128 64x64; do
    if [ -f "$src/$sz/apps/flow-lexa.png" ]; then
      cp -a "$src/$sz/apps/flow-lexa.png" "$ICON_BASE/$sz/apps/flow-lexa.png"
    fi
  done
  if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$ICON_BASE" >/dev/null 2>&1 || true
  fi
}

instalar_desktop() {
  local src="$ROOT/data/flow-lexa.desktop"
  [ -f "$src" ] || return 0
  mkdir -p "$DESKTOP_DIR"
  # Ruta absoluta: recién instalado, ~/.local/bin no está en el PATH de la sesión en muchas distros (Ubuntu,
  # Debian) y con TryExec=flow-lexa el menú escondería a Lexa hasta volver a entrar.
  local tmp
  tmp="$(mktemp "$DESKTOP_DIR/.flow-lexa.XXXXXX")"
  # Exec entre comillas dobles (ruta con espacios); en la sustitución de sed se escapan \ & y | de la ruta.
  local execq trye
  case "$BIN" in *[[:space:]\"]*) execq="$(printf '"%s"' "$BIN")" ;; *) execq="$BIN" ;; esac
  execq="$(printf '%s' "$execq" | sed 's/[\&|]/\\&/g')"
  trye="$(printf '%s' "$BIN" | sed 's/[\&|]/\\&/g')"
  sed -e "s|^Exec=flow-lexa|Exec=$execq|" -e "s|^TryExec=flow-lexa|TryExec=$trye|" "$src" > "$tmp"
  if [ -e "$DESKTOP_DIR/flow-lexa.desktop" ] || [ -L "$DESKTOP_DIR/flow-lexa.desktop" ]; then
    if ! cmp -s "$tmp" "$DESKTOP_DIR/flow-lexa.desktop" 2>/dev/null; then
      backup "$DESKTOP_DIR/flow-lexa.desktop"
    fi
  fi
  rm -f "$DESKTOP_DIR/flow-lexa.desktop"
  install -m 644 "$tmp" "$DESKTOP_DIR/flow-lexa.desktop"
  rm -f "$tmp"
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
  fi
}

instalar_autostart() {
  mkdir -p "$AUTOSTART_DIR"
  local dest="$AUTOSTART_DIR/flow-lexa.desktop"
  local tmp
  tmp="$(mktemp "$AUTOSTART_DIR/.flow-lexa.XXXXXX")"
  cat > "$tmp" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Lexa (recordatorios)
Comment=Recordatorios de Lexa en segundo plano
Comment[es]=Recordatorios de Lexa en segundo plano
Exec=$BIN_EXEC --background
TryExec=$BIN
Icon=flow-lexa
Terminal=false
Categories=Utility;
StartupNotify=false
X-GNOME-Autostart-enabled=true
X-GNOME-UsesNotifications=true
EOF
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    if ! cmp -s "$tmp" "$dest" 2>/dev/null; then
      backup "$dest"
    fi
  fi
  cp -a "$tmp" "$dest"
  rm -f "$tmp"
  log "$(t "autoarranque en $dest (flow-lexa --background)" "autostart in $dest (flow-lexa --background)")"
}

# --- dependencias: informa, no instala ---
check_cmd() {
  local name="$1"
  if command -v "$name" >/dev/null 2>&1; then
    echo "  OK    $name  ($(command -v "$name"))"
    return 0
  fi
  echo "  $(t "FALTA $name" "MISSING $name")"
  return 1
}

check_gi() {
  local mod="$1"
  local ver="$2"
  local etiqueta="$3"
  _LEXA_EN="$_LEXA_EN" python3 - "$mod" "$ver" "$etiqueta" <<'PY' 2>/dev/null || return 1
import os, sys
falta = "MISSING" if os.environ.get("_LEXA_EN") == "1" else "FALTA"
mod, ver, etiqueta = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    import gi
    if mod != "Gtk":
        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk  # noqa: F401
    gi.require_version(mod, ver)
    getattr(__import__("gi.repository", fromlist=[mod]), mod)
except Exception:
    print(f"  {falta} {etiqueta}")
    sys.exit(1)
print(f"  OK    {etiqueta}")
PY
}

comprobar_deps() {
  local falta=0
  echo "$(t "Dependencias (no se instala nada):" "Dependencies (nothing is installed):")"
  if command -v python3 >/dev/null 2>&1; then
    echo "  OK    python3  ($(python3 --version 2>&1 | tr -d '\n')  $(command -v python3))"
  else
    echo "  $(t "FALTA python3" "MISSING python3")"
    falta=1
  fi
  if command -v python3 >/dev/null 2>&1; then
    if python3 -c 'import gi' 2>/dev/null; then
      echo "  OK    PyGObject"
    else
      echo "  $(t "FALTA PyGObject (paquete python-gobject / pygobject)" "MISSING PyGObject (package python-gobject / pygobject)")"
      falta=1
    fi
    check_gi Gtk 4.0 "Gtk 4" || falta=1
    check_gi Adw 1 "libadwaita" || falta=1
    check_gi Gtk4LayerShell 1.0 "$(t "gtk4-layer-shell (píldora de grabación)" "gtk4-layer-shell (recording pill)")" || falta=1
    if python3 -c 'import cairo; assert hasattr(cairo, "PDFSurface")' 2>/dev/null; then
      echo "  OK    python-cairo (pycairo)"
    else
      echo "  $(t "FALTA python-cairo (pacman -S python-cairo) — export PDF" "MISSING python-cairo (pacman -S python-cairo) - PDF export")"
      falta=1
    fi
  fi
  check_cmd pw-record || falta=1
  check_cmd wl-copy || falta=1
  if [ "$falta" -ne 0 ]; then
    echo
    echo "$(t "Falta algo de lo de arriba. La app se copia igual; puede no arrancar o" "Something above is missing. The app is copied anyway; it may not start or")"
    echo "$(t "grabar hasta que lo instales vos (pacman / el gestor de tu distro)." "record until you install it yourself (pacman / your distro's package manager).")"
    echo "$(t "Este script no instala paquetes." "This script does not install packages.")"
  else
    echo "$(t "Todas las dependencias están." "All dependencies are present.")"
  fi
  return 0
}

while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help|help) uso; exit 0 ;;
    --link) LINK=1 ;;
    --autostart) AUTOSTART=1 ;;
    *) err "$(t "opción desconocida: $1" "unknown option: $1")"; uso >&2; exit 2 ;;
  esac
  shift
done

if [ ! -f "$ROOT/flow_lexa/__init__.py" ] || [ ! -f "$ROOT/bin/flow-lexa" ]; then
  err "$(t "no encuentro el paquete en $ROOT" "cannot find the package in $ROOT")"
  exit 1
fi

if [ -z "${HOME:-}" ]; then
  err "$(t "HOME no está definido" "HOME is not set")"
  exit 1
fi

# Nunca escribir en el dir de datos del usuario.
if [ -e "$DATADIR" ]; then
  log "$(t "dejo intactos los datos en $DATADIR" "leaving the data in $DATADIR untouched")"
fi

mkdir -p "$BINDIR" "$APP_SHARE"

if [ "$LINK" -eq 1 ]; then
  if [ -L "$APPDIR" ] && [ "$(readlink -f "$APPDIR" 2>/dev/null || true)" = "$(readlink -f "$ROOT")" ]; then
    log "$(t "ya enlazado $APPDIR → $ROOT" "already linked $APPDIR -> $ROOT")"
  else
    backup "$APPDIR"
    mkdir -p "$(dirname "$APPDIR")"
    ln -sfn "$ROOT" "$APPDIR"
    log "$(t "enlace $APPDIR → $ROOT" "link $APPDIR -> $ROOT")"
  fi
else
  if [ -L "$APPDIR" ]; then
    backup "$APPDIR"
  elif [ -d "$APPDIR" ] && ! nuestra_app; then
    backup "$APPDIR"
  fi
  copiar_paquete
  log "$(t "copiado en $APPDIR" "copied to $APPDIR")"
fi

if [ -L "$BIN" ]; then
  dest="$(readlink -f "$BIN" 2>/dev/null || true)"
  ours="$(readlink -f "$APPDIR/bin/flow-lexa" 2>/dev/null || true)"
  if [ -n "$dest" ] && [ "$dest" = "$ours" ]; then
    :
  else
    backup "$BIN"
    ln -sfn "$APPDIR/bin/flow-lexa" "$BIN"
  fi
elif [ -e "$BIN" ]; then
  backup "$BIN"
  ln -sfn "$APPDIR/bin/flow-lexa" "$BIN"
else
  ln -sfn "$APPDIR/bin/flow-lexa" "$BIN"
fi
chmod 755 "$APPDIR/bin/flow-lexa" 2>/dev/null || true
chmod 755 "$APPDIR/bin/t" 2>/dev/null || true
log "$(t "comando $BIN" "command $BIN")"

instalar_t() {
  local dest="$BINDIR/t"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    log "$(t "aviso: ya existe $dest — no lo piso. Usá: flow-lexa tarea" "note: $dest already exists - I do not overwrite it. Use: flow-lexa tarea")"
    return 0
  fi
  if [ ! -f "$APPDIR/bin/t" ]; then
    return 0
  fi
  ln -sfn "$APPDIR/bin/t" "$dest"
  log "$(t "comando $dest  (atajo de flow-lexa tarea)" "command $dest  (shortcut for flow-lexa tarea)")"
}
instalar_t

instalar_iconos
instalar_desktop
if [ "$AUTOSTART" -eq 1 ]; then
  instalar_autostart
fi

echo
[ "$DESDE_RAIZ" = "1" ] || comprobar_deps

echo
log "$(t "listo. Probalo con:  flow-lexa --version" "done. Try it with:  flow-lexa --version")"
case ":$PATH:" in
  *":$BINDIR:"*) ;;
  *)
    echo "$(t "aviso: $BINDIR no está en PATH. Agregalo (en fish: fish_add_path $BINDIR)" "note: $BINDIR is not on PATH. Add it (in fish: fish_add_path $BINDIR)")"
    ;;
esac
echo "$(t "Datos de llamadas (no se tocan): $DATADIR" "Call data (left untouched): $DATADIR")"
if [ "$AUTOSTART" -eq 0 ]; then
  echo "$(t "Autoarranque: ./install.sh --autostart" "Autostart: ./install.sh --autostart")"
fi
exit 0
