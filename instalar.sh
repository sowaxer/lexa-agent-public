#!/usr/bin/env bash
# Lexa: instalación de un solo comando para cualquier Linux.
#   curl -fsSL https://github.com/vurix-research/lexa-agent-public/releases/latest/download/instalar.sh | bash
# Debian/Ubuntu/Mint… → lexa.deb · Fedora/openSUSE… → lexa.rpm · Arch/Manjaro/Endeavour… → paquete pacman · el resto → install.sh del código.
# Lexa no trae claves: cada persona pone las suyas (Groq, IA, voz xAI) en la guía inicial.
set -euo pipefail
case "${LEXA_IDIOMA:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in es*|ES*) EN=0 ;; *) EN=1 ;; esac
t() { if [ "$EN" -eq 1 ]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi; }
BASE="https://github.com/vurix-research/lexa-agent-public"
TMP="$(mktemp -d)"; chmod 755 "$TMP"; trap 'rm -rf "$TMP"' EXIT
SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 || {
    t "Falta sudo (en Debian instalado con clave de root: su -c 'apt install sudo' y agregate al grupo sudo)." \
      "sudo is missing (on Debian installed with a root password: su -c 'apt install sudo' and add yourself to the sudo group)."
    exit 1
  }
  SUDO="sudo"
fi

bajar() {
  if command -v curl >/dev/null 2>&1; then curl -fL --progress-bar -o "$2" "$1"
  elif command -v wget >/dev/null 2>&1; then wget -q -O "$2" "$1"
  else
    t "Falta curl o wget para bajar Lexa: instalá uno (p. ej. sudo apt install curl) y volvé a correr esto."       "curl or wget is needed to download Lexa: install one (e.g. sudo apt install curl) and run this again."
    return 1
  fi
}

if [ -e /run/ostree-booted ] || command -v rpm-ostree >/dev/null 2>&1 || [ -e /etc/steamos-release ]; then
  t "Este Linux es inmutable (Silverblue, Kinoite, Bazzite, SteamOS…): Lexa todavía no se instala acá." \
    "This Linux is immutable (Silverblue, Kinoite, Bazzite, SteamOS…): Lexa can't be installed here yet."
  exit 1
fi

if command -v apt-get >/dev/null 2>&1; then
  t "Instalando Lexa (paquete .deb)…" "Installing Lexa (.deb package)…"
  bajar "$BASE/releases/latest/download/lexa.deb" "$TMP/lexa.deb"
  $SUDO apt-get -o DPkg::Lock::Timeout=300 install -y "$TMP/lexa.deb"
elif command -v dnf >/dev/null 2>&1; then
  t "Instalando Lexa (paquete .rpm)…" "Installing Lexa (.rpm package)…"
  bajar "$BASE/releases/latest/download/lexa.rpm" "$TMP/lexa.rpm"
  $SUDO dnf install -y "$TMP/lexa.rpm"
elif command -v zypper >/dev/null 2>&1; then
  t "Instalando Lexa (paquete .rpm)…" "Installing Lexa (.rpm package)…"
  bajar "$BASE/releases/latest/download/lexa.rpm" "$TMP/lexa.rpm"
  $SUDO env ZYPP_LOCK_TIMEOUT=300 zypper --non-interactive install --allow-unsigned-rpm "$TMP/lexa.rpm"
elif command -v pacman >/dev/null 2>&1; then
  t "Instalando Lexa (paquete pacman)…" "Installing Lexa (pacman package)…"
  # pacman -U baja también el .sig y lo comprueba; el paquete deja su repo [lexa] y su clave (se actualiza con pacman -Syu).
  # La clave se confía antes, para que pacman -U acepte la firma del paquete.
  PAGES="https://vurix-research.github.io/lexa-agent-public"
  bajar "$PAGES/lexa-firma.asc" "$TMP/lexa-firma.asc"
  $SUDO pacman-key --add "$TMP/lexa-firma.asc"
  $SUDO pacman-key --lsign-key 62B776C648B78D4FD892C2A25B6505C18F40D566
  $SUDO pacman -U --noconfirm "$PAGES/pacman/lexa.pkg.tar.zst"
else
  t "Instalando Lexa desde el código…" "Installing Lexa from source…"
  bajar "$BASE/archive/refs/heads/main.tar.gz" "$TMP/lexa.tar.gz"
  tar -xzf "$TMP/lexa.tar.gz" -C "$TMP"
  ( cd "$(dirname "$(find "$TMP" -maxdepth 2 -name install.sh -print -quit)")" && ./install.sh )
fi
t "Listo. Abrí «Lexa Agent» desde el menú de aplicaciones; la primera vez te guía (teclas, claves)." \
  "Done. Open “Lexa Agent” from the app menu; first run walks you through keys and shortcuts."
