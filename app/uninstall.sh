#!/usr/bin/env bash
# Desinstalación de usuario (sin sudo).
# NUNCA borra ~/.local/share/flow-lexa/ (llamadas + base) salvo --purge con confirmación.
set -euo pipefail
# Idioma de los mensajes: LEXA_IDIOMA; si no, LC_ALL/LC_MESSAGES/LANG (es* = español, otro = inglés).
case "${LEXA_IDIOMA:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in es*|ES*) _LEXA_EN=0 ;; *) _LEXA_EN=1 ;; esac
t() { if [ "$_LEXA_EN" -eq 1 ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }

PREFIX="${FLOW_LEXA_PREFIX:-$HOME/.local}"
APPDIR="$PREFIX/share/flow-lexa-app"
BINDIR="$PREFIX/bin"
BIN="$BINDIR/flow-lexa"
APP_SHARE="$PREFIX/share"
ICON_BASE="$APP_SHARE/icons/hicolor"
DESKTOP_DIR="$APP_SHARE/applications"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
DATADIR="$PREFIX/share/flow-lexa"

PURGE=0

uso() {
  echo "$(t "uso: uninstall.sh [--purge]" "usage: uninstall.sh [--purge]")"
  echo "  $(t "quita el comando, el ícono y el menú." "removes the command, the icon and the menu.")"
  echo "  $(t "no toca las llamadas ni la base en $DATADIR" "does not touch the calls or the database in $DATADIR")"
  echo "  --purge  $(t "borra TAMBIÉN esos datos, pidiendo confirmación" "ALSO deletes that data, asking for confirmation")"
}

log() { echo "flow-lexa: $*"; }
err() { echo "flow-lexa: $*" >&2; }

quitar_si_existe() {
  local path="$1"
  if [ -L "$path" ] || [ -e "$path" ]; then
    rm -f "$path"
    log "$(t "quitado $path" "removed $path")"
  fi
}

quitar_appdir() {
  if [ -L "$APPDIR" ]; then
    rm -f "$APPDIR"
    log "$(t "quitado enlace $APPDIR" "removed link $APPDIR")"
    return 0
  fi
  if [ ! -d "$APPDIR" ]; then
    return 0
  fi
  if [ -e "$APPDIR/.git" ]; then
    err "$(t "aviso: $APPDIR tiene .git; no lo borro (parece el repo, no una copia)" "note: $APPDIR has .git; I do not delete it (it looks like the repo, not a copy)")"
    return 1
  fi
  rm -rf "$APPDIR"
  log "$(t "quitado $APPDIR" "removed $APPDIR")"
}

purgar_datos() {
  if [ ! -e "$DATADIR" ]; then
    log "$(t "no hay datos en $DATADIR" "no data in $DATADIR")"
    return 0
  fi
  echo
  echo "$(t "ATENCIÓN: --purge borra para siempre:" "WARNING: --purge deletes permanently:")"
  echo "  $DATADIR"
  echo "  $(t "(base SQLite, audios de llamadas, papelera de Lexa)" "(SQLite database, call audio, Lexa's trash)")"
  echo "$(t "NO se tocan dictados de hyprwhspr ni ~/.config/voz ni ~/.config/hyprwhspr." "hyprwhspr dictations, ~/.config/voz and ~/.config/hyprwhspr are NOT touched.")"
  echo
  echo "$(t "Escribí exactamente: borrar llamadas" "Type exactly: delete calls")"
  printf "> "
  local ans=""
  if ! IFS= read -r ans; then
    err "$(t "sin confirmación (stdin cerrado). No se borraron datos." "no confirmation (stdin closed). No data was deleted.")"
    return 1
  fi
  if [ "$ans" != "borrar llamadas" ] && [ "$ans" != "delete calls" ]; then
    err "$(t "cancelado. Los datos siguen en $DATADIR" "cancelled. The data is still in $DATADIR")"
    return 1
  fi
  rm -rf "$DATADIR"
  log "$(t "borrado $DATADIR" "deleted $DATADIR")"
}

while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help|help) uso; exit 0 ;;
    --purge) PURGE=1 ;;
    *) err "$(t "opción desconocida: $1" "unknown option: $1")"; uso >&2; exit 2 ;;
  esac
  shift
done

if [ -z "${HOME:-}" ]; then
  err "$(t "HOME no está definido" "HOME is not set")"
  exit 1
fi

quitar_si_existe "$BIN"
if [ -L "$BINDIR/t" ]; then
  tgt="$(readlink -f "$BINDIR/t" 2>/dev/null || true)"
  ours="$(readlink -f "$APPDIR/bin/t" 2>/dev/null || true)"
  if [ -n "$tgt" ] && [ -n "$ours" ] && [ "$tgt" = "$ours" ]; then
    quitar_si_existe "$BINDIR/t"
  else
    log "$(t "dejo intacto $BINDIR/t (no es el atajo de Lexa)" "leaving $BINDIR/t untouched (it is not Lexa's shortcut)")"
  fi
fi
quitar_appdir || true
quitar_si_existe "$DESKTOP_DIR/flow-lexa.desktop"
quitar_si_existe "$AUTOSTART_DIR/flow-lexa.desktop"
quitar_si_existe "$ICON_BASE/scalable/apps/flow-lexa.svg"
quitar_si_existe "$ICON_BASE/256x256/apps/flow-lexa.png"
quitar_si_existe "$ICON_BASE/128x128/apps/flow-lexa.png"
quitar_si_existe "$ICON_BASE/64x64/apps/flow-lexa.png"

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$ICON_BASE" >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi

if [ "$PURGE" -eq 1 ]; then
  purgar_datos
else
  if [ -e "$DATADIR" ]; then
    log "$(t "datos intactos en $DATADIR  (para borrarlos: uninstall.sh --purge)" "data untouched in $DATADIR  (to delete it: uninstall.sh --purge)")"
  fi
fi

log "$(t "listo" "done")"
exit 0
