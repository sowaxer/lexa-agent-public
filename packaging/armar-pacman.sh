#!/usr/bin/env bash
# armar-pacman.sh SITIO — arma lexa-<VERSION>-1-any.pkg.tar.zst con makepkg, lo firma y deja en SITIO/pacman el
# repositorio pacman firmado (lexa.db, lexa.files, alias lexa.pkg.tar.zst), conservando lo que ya hubiera.
# Necesita pacman (makepkg, repo-add) y la clave privada en gpg. Corre en un contenedor archlinux en el CI.
# Si es root se arma como el usuario "lexabuild" (makepkg no corre como root).
set -euo pipefail
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="*"   # contenedor: el repo es de otro usuario
SITIO="$(cd "$1" && pwd)"
HUELLA="${HUELLA:-62B776C648B78D4FD892C2A25B6505C18F40D566}"
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$AQUI")"
if [ "$(id -u)" -eq 0 ]; then
  id lexabuild >/dev/null 2>&1 || useradd -m lexabuild
  # el usuario necesita leer el repo y escribir en SITIO
  chmod -R a+rX "$REPO"; mkdir -p "$SITIO/pacman"; chown -R lexabuild "$SITIO/pacman"
  [ -n "${GNUPGHOME:-}" ] && chown -R lexabuild "$GNUPGHOME"
  exec su lexabuild -p -c "HOME=/home/lexabuild bash '$AQUI/armar-pacman.sh' '$SITIO'"
fi
VERSION="$(head -n1 "$REPO/VERSION" | tr -d '[:space:]')"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
"$AQUI/armar.sh" --solo-arbol "$T/arbol" >/dev/null
cat > "$T/PKGBUILD" <<P
pkgname=lexa
pkgver=$VERSION
pkgrel=1
pkgdesc="Lexa, asistente de voz local y privado"
arch=(any)
url="https://github.com/vurix-research/lexa-agent-public"
license=(MIT)
depends=(bash python curl)
install=lexa.install
package() { cp -a "$T/arbol/pacman/." "\$pkgdir/"; }
P
cp "$AQUI/lexa.install" "$T/"
( cd "$T" && PKGDEST="$T/out" makepkg -f -d --nocheck --sign --key "$HUELLA" --noconfirm >/dev/null )
PKG="lexa-$VERSION-1-any.pkg.tar.zst"
mkdir -p "$SITIO/pacman"; cd "$SITIO/pacman"
cp "$T/out/$PKG" "$T/out/$PKG.sig" .
repo-add --sign --key "$HUELLA" lexa.db.tar.zst "$PKG" >/dev/null
# pacman pide lexa.db / lexa.files (sin .tar.zst): copias, no symlinks, porque gh-pages no los sigue
for x in db files; do rm -f lexa.$x lexa.$x.sig; cp lexa.$x.tar.zst lexa.$x; cp lexa.$x.tar.zst.sig lexa.$x.sig; done
cp -f "$PKG" lexa.pkg.tar.zst; cp -f "$PKG.sig" lexa.pkg.tar.zst.sig
cp "$AQUI/lexa-firma.asc" "$SITIO/lexa-firma.asc"
echo "Repo pacman listo en $SITIO/pacman ($PKG)"
