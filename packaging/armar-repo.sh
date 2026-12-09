#!/usr/bin/env bash
# armar-repo.sh SITIO DEB RPM — suma el .deb y el .rpm (ya armados; el .rpm se firma acá) a los repositorios
# firmados de SITIO/apt (plano) y SITIO/rpm, conservando lo que ya hubiera. Lo usa publicar.yml y las pruebas
# en VM. Necesita: dpkg-scanpackages, apt-ftparchive, createrepo_c, rpmsign y la clave privada en gpg.
set -euo pipefail
SITIO="$1"; DEB="$2"; RPM="$3"
HUELLA="${HUELLA:-62B776C648B78D4FD892C2A25B6505C18F40D566}"
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
G=(gpg --batch --yes --pinentry-mode loopback -u "$HUELLA")
mkdir -p "$SITIO/apt" "$SITIO/rpm"

# .rpm firmado
grep -q '^%_gpg_name' ~/.rpmmacros 2>/dev/null || echo "%_gpg_name $HUELLA" >> ~/.rpmmacros
grep -q '^%__gpg ' ~/.rpmmacros 2>/dev/null || echo "%__gpg $(command -v gpg)" >> ~/.rpmmacros   # Mint: rpm busca gpg2
rpmsign --addsign "$RPM" >/dev/null
cp "$RPM" "$SITIO/rpm/"
cp "$DEB" "$SITIO/apt/"

# apt plano: Packages + Release firmados (InRelease y Release.gpg)
(
  cd "$SITIO/apt"
  dpkg-scanpackages --multiversion . /dev/null > Packages 2>/dev/null
  gzip -9nk -f Packages
  rm -f Release InRelease Release.gpg
  apt-ftparchive -o APT::FTPArchive::Release::Origin=Lexa -o APT::FTPArchive::Release::Label=Lexa release . > "$SITIO/Release.tmp"
  mv "$SITIO/Release.tmp" Release
  "${G[@]}" --clearsign -o InRelease Release
  "${G[@]}" -abs -o Release.gpg Release
)

# rpm: metadatos + repomd.xml.asc
(
  cd "$SITIO/rpm"
  createrepo_c --update . >/dev/null
  rm -f repodata/repomd.xml.asc
  "${G[@]}" --detach-sign --armor repodata/repomd.xml
)
cp "$AQUI/lexa-firma.asc" "$SITIO/lexa-firma.asc"
echo "Repos listos en $SITIO (apt y rpm)"
