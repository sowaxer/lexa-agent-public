#!/usr/bin/env bash
# armar.sh [salida]            arma lexa_<VERSION>_all.deb y lexa-<VERSION>-1.noarch.rpm (por defecto en packaging/salida)
# armar.sh --solo-arbol DIR    solo deja los árboles de archivos en DIR/deb, DIR/rpm y DIR/pacman (sin dpkg-deb ni rpmbuild; para tests)
set -euo pipefail
umask 022

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$AQUI")"
VERSION="$(head -n1 "$REPO/VERSION" | tr -d '[:space:]')"
[ -n "$VERSION" ] || { echo "armar.sh: el archivo VERSION está vacío" >&2; exit 1; }
# Mismo nombre que el menú de usuario que crea app/install.sh (~/.local/share/applications/flow-lexa.desktop):
# así, con Lexa ya instalada, el del usuario tapa al del sistema y no aparecen dos "Lexa".
ID_DESKTOP="flow-lexa.desktop"
URL_APT="https://vurix-research.github.io/lexa-agent-public/apt"
URL_RPM="https://vurix-research.github.io/lexa-agent-public/rpm"

SOLO_ARBOL=""
if [ "${1:-}" = "--solo-arbol" ]; then
  SOLO_ARBOL="${2:?uso: armar.sh --solo-arbol DIR}"; shift 2
fi
SALIDA="${1:-$AQUI/salida}"

if [ -z "$SOLO_ARBOL" ]; then
  faltan=()
  for c in dpkg-deb rpmbuild; do command -v "$c" >/dev/null 2>&1 || faltan+=("$c"); done
  if [ ${#faltan[@]} -gt 0 ]; then
    echo "armar.sh: faltan herramientas: ${faltan[*]}" >&2
    echo "  Debian/Ubuntu: sudo apt install dpkg-dev rpm      Fedora: sudo dnf install dpkg rpm-build" >&2
    echo "  (para solo probar los archivos sin armar paquetes: armar.sh --solo-arbol DIR)" >&2
    exit 1
  fi
fi
for c in tar gpg git find sort; do
  command -v "$c" >/dev/null 2>&1 || { [ "$c" = git ] && [ ! -d "$REPO/.git" ] && continue; echo "armar.sh: falta '$c'" >&2; exit 1; }
done

TRABAJO="$(mktemp -d)"
trap 'rm -rf "$TRABAJO"' EXIT

# ---- 1. el tar del código, como el archive de GitHub (carpeta raíz lexa-agent-public-main/)
EXCLUIR='^(sitio|salida|graphify-out|\.obrero|\.git|packaging/salida)(/|$)|^voice/bin/-l\.txt$'
lista="$TRABAJO/lista"
(
  cd "$REPO"
  if [ -d .git ] && command -v git >/dev/null 2>&1; then
    git ls-files -z --cached --others --exclude-standard
  else
    find . \( -name .git -o -name graphify-out -o -name .obrero \) -prune -o \( -type f -o -type l \) -print0 | sed -z 's,^\./,,'
  fi | while IFS= read -r -d '' f; do
    [ -e "$f" ] || [ -L "$f" ] || continue
    printf '%s\0' "$f"
  done | grep -zEv "$EXCLUIR" | sort -z
) > "$lista"
[ -s "$lista" ] || { echo "armar.sh: no encontré archivos para empaquetar" >&2; exit 1; }
TAR="$TRABAJO/lexa.tar.gz"
(cd "$REPO" && tar --null -T "$lista" --transform 's,^,lexa-agent-public-main/,' \
    --owner=0 --group=0 --numeric-owner --mtime=@"${SOURCE_DATE_EPOCH:-$(date +%s)}" -cf - ) | gzip -n -9 > "$TAR"

# ---- 2. la clave pública en binario (apt la quiere así)
GPGHOME="$TRABAJO/gnupg"; mkdir -m 700 "$GPGHOME"
GNUPGHOME="$GPGHOME" gpg --dearmor < "$AQUI/lexa-firma.asc" > "$TRABAJO/lexa.gpg"
[ -s "$TRABAJO/lexa.gpg" ] || { echo "armar.sh: no pude convertir lexa-firma.asc" >&2; exit 1; }

# ---- 3. árboles de archivos
poner() {  # poner modo origen destino
  install -D -m "$1" "$2" "$3"
}
arbol_comun() {
  local R="$1"
  poner 644 "$TAR" "$R/usr/share/lexa/lexa.tar.gz"
  poner 644 "$REPO/VERSION" "$R/usr/share/lexa/VERSION"
  poner 755 "$REPO/instalar-lexa" "$R/usr/share/lexa/instalar-lexa"
  poner 644 "$AQUI/lexa-firma.asc" "$R/usr/share/lexa/lexa-firma.asc"
  poner 755 "$AQUI/lexa-iniciar" "$R/usr/bin/lexa-iniciar"
  cat > "$TRABAJO/$ID_DESKTOP" <<D
[Desktop Entry]
Type=Application
Version=1.0
Name=Lexa Agent
Comment=Asistente de voz local y privado
Comment[en]=Local and private voice assistant
GenericName=Asistente de voz
Exec=lexa-iniciar
TryExec=lexa-iniciar
Icon=flow-lexa
Terminal=false
Categories=Utility;AudioVideo;
StartupNotify=true
StartupWMClass=ar.lexa.flow
Keywords=agent;agente;dictado;llamadas;notas;voz;lexa;
D
  poner 644 "$TRABAJO/$ID_DESKTOP" "$R/usr/share/applications/$ID_DESKTOP"
  # AppStream: App Center / GNOME Software / Discover muestran nombre, descripción e ícono
  local fecha; fecha="$(date -u -d "@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%F)"
  sed -e "s/@VERSION@/$VERSION/" -e "s/@FECHA@/$fecha/" "$AQUI/ar.lexa.flow.metainfo.xml" > "$TRABAJO/ar.lexa.flow.metainfo.xml"
  poner 644 "$TRABAJO/ar.lexa.flow.metainfo.xml" "$R/usr/share/metainfo/ar.lexa.flow.metainfo.xml"
  local ic="$REPO/app/data/icons/hicolor" sz
  for sz in 64x64 128x128 256x256; do
    poner 644 "$ic/$sz/apps/flow-lexa.png" "$R/usr/share/icons/hicolor/$sz/apps/flow-lexa.png"
  done
  poner 644 "$ic/scalable/apps/flow-lexa.svg" "$R/usr/share/icons/hicolor/scalable/apps/flow-lexa.svg"
  # licencias: la de Lexa y el aviso de terceros (lo que llega con el instalador; lo genera licencias_terceros.py)
  poner 644 "$REPO/LICENSE" "$R/usr/share/licenses/lexa/LICENSE"
  poner 644 "$REPO/THIRD_PARTY_NOTICES.md" "$R/usr/share/doc/lexa/THIRD_PARTY_NOTICES.md"
}
arbol_deb() {
  local R="$1"
  arbol_comun "$R"
  poner 644 "$TRABAJO/lexa.gpg" "$R/usr/share/keyrings/lexa.gpg"
  install -d -m 755 "$R/usr/share/doc/lexa"   # licencia legible para App Center / Software (DEP-5)
  { printf 'Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/\nUpstream-Name: lexa\nSource: https://github.com/vurix-research/lexa-agent-public\n\nFiles: *\nCopyright: 2026 Vurix Research\nLicense: MIT\n'
    sed 's/^$/./; s/^/ /' "$REPO/LICENSE"; } > "$R/usr/share/doc/lexa/copyright"
  chmod 644 "$R/usr/share/doc/lexa/copyright"
  install -d -m 755 "$R/etc/apt/sources.list.d"
  cat > "$R/etc/apt/sources.list.d/lexa.sources" <<D
Types: deb
URIs: $URL_APT
Suites: ./
Signed-By: /usr/share/keyrings/lexa.gpg
D
  chmod 644 "$R/etc/apt/sources.list.d/lexa.sources"
}
arbol_rpm() {
  local R="$1" d
  arbol_comun "$R"
  for d in etc/yum.repos.d etc/zypp/repos.d; do
    install -d -m 755 "$R/$d"
    cat > "$R/$d/lexa.repo" <<D
[lexa]
name=Lexa
baseurl=$URL_RPM
enabled=1
autorefresh=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=file:///usr/share/lexa/lexa-firma.asc
D
    chmod 644 "$R/$d/lexa.repo"
  done
}

if [ -n "$SOLO_ARBOL" ]; then
  rm -rf "$SOLO_ARBOL/deb" "$SOLO_ARBOL/rpm" "$SOLO_ARBOL/pacman"
  mkdir -p "$SOLO_ARBOL"
  arbol_deb "$SOLO_ARBOL/deb"
  arbol_rpm "$SOLO_ARBOL/rpm"
  arbol_comun "$SOLO_ARBOL/pacman"   # el repo y la clave los pone lexa.install (ver armar-pacman.sh)
  echo "Árboles listos en $SOLO_ARBOL/deb, rpm y pacman (versión $VERSION)"
  exit 0
fi

mkdir -p "$SALIDA"
SALIDA="$(cd "$SALIDA" && pwd)"

# ---- 4. .deb
DEB="$TRABAJO/deb"
arbol_deb "$DEB"
install -d -m 755 "$DEB/DEBIAN"
tam="$(du -sk --exclude=DEBIAN "$DEB" | cut -f1)"
cat > "$DEB/DEBIAN/control" <<D
Package: lexa
Version: $VERSION
Architecture: all
Maintainer: Vurix Research <282371509+vurix-research@users.noreply.github.com>
Installed-Size: $tam
Depends: bash, python3, curl | wget
Section: utils
Priority: optional
Homepage: https://github.com/vurix-research/lexa-agent-public
Description: Lexa, asistente de voz local y privado
 Dictado por voz, notas de llamadas y asistente. Al abrir "Lexa" por
 primera vez prepara todo en la cuenta de la persona. Las versiones nuevas
 llegan por el actualizador del sistema.
D
echo /etc/apt/sources.list.d/lexa.sources > "$DEB/DEBIAN/conffiles"
dpkg-deb --root-owner-group --build "$DEB" "$SALIDA/lexa_${VERSION}_all.deb" >/dev/null

# ---- 5. .rpm
RPMR="$TRABAJO/rpm"
arbol_rpm "$RPMR"
mkdir -p "$TRABAJO/rpmtop"
rpmbuild -bb --quiet --define "_topdir $TRABAJO/rpmtop" --define "arbol $RPMR" \
  --define "lexa_version $VERSION" --define "_build_id_links none" "$AQUI/lexa.spec"
cp "$TRABAJO"/rpmtop/RPMS/noarch/lexa-"$VERSION"-1.noarch.rpm "$SALIDA/"

echo "Listo en $SALIDA:"
ls -1 "$SALIDA"/lexa_"${VERSION}"_all.deb "$SALIDA"/lexa-"${VERSION}"-1.noarch.rpm
