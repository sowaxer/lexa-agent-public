#!/usr/bin/env bash
# Prueba packaging/armar.sh --solo-arbol (no necesita dpkg-deb ni rpmbuild) y la sintaxis de los scripts.
set -euo pipefail
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
D="$(mktemp -d)"; trap 'rm -rf "$D"' EXIT
fallos=0
mal() { echo "FALLA: $*" >&2; fallos=$((fallos+1)); }

for s in "$AQUI/armar.sh" "$AQUI/armar-pacman.sh" "$AQUI/lexa-iniciar" "$AQUI/test-armar.sh" "$AQUI/../instalar-lexa"; do
  bash -n "$s" || mal "sintaxis de $s"
done
"$AQUI/armar.sh" --solo-arbol "$D" >/dev/null || { echo "FALLA: armar.sh --solo-arbol" >&2; exit 1; }
# Aviso de terceros al día con el manifiesto (y sin terceros de licencia sin declarar en git)
python3 "$AQUI/licencias_terceros.py" --check || mal "THIRD_PARTY_NOTICES.md desactualizado (ver packaging/licencias_terceros.py)"

comunes="usr/share/lexa/lexa.tar.gz usr/share/lexa/VERSION usr/share/lexa/instalar-lexa usr/share/lexa/lexa-firma.asc
usr/bin/lexa-iniciar usr/share/applications/flow-lexa.desktop usr/share/metainfo/ar.lexa.flow.metainfo.xml usr/share/icons/hicolor/256x256/apps/flow-lexa.png
usr/share/doc/lexa/THIRD_PARTY_NOTICES.md usr/share/licenses/lexa/LICENSE"
for f in $comunes etc/apt/sources.list.d/lexa.sources usr/share/keyrings/lexa.gpg; do [ -f "$D/deb/$f" ] || mal "deb: falta $f"; done
[ -f "$D/pacman/usr/bin/lexa-iniciar" ] || mal "pacman: falta lexa-iniciar"
[ ! -e "$D/pacman/etc" ] || mal "pacman no trae etc (lo pone lexa.install)"
for f in $comunes etc/yum.repos.d/lexa.repo etc/zypp/repos.d/lexa.repo; do [ -f "$D/rpm/$f" ] || mal "rpm: falta $f"; done
[ ! -e "$D/rpm/usr/share/keyrings" ] || mal "rpm no debe traer keyrings"
[ -x "$D/deb/usr/bin/lexa-iniciar" ] || mal "lexa-iniciar sin permiso de ejecución"
[ "$(cat "$AQUI/../VERSION")" = "$(cat "$D/deb/usr/share/lexa/VERSION" 2>/dev/null)" ] || mal "VERSION distinta"   # sin cmp: Arch base no trae diffutils
grep -q '^Signed-By: /usr/share/keyrings/lexa.gpg' "$D/deb/etc/apt/sources.list.d/lexa.sources" || mal "Signed-By"
grep -q '^Suites: \./' "$D/deb/etc/apt/sources.list.d/lexa.sources" || mal "Suites"
grep -q '^repo_gpgcheck=1' "$D/rpm/etc/yum.repos.d/lexa.repo" || mal "repo_gpgcheck"
grep -q '<launchable type="desktop-id">flow-lexa.desktop</launchable>' "$D/deb/usr/share/metainfo/ar.lexa.flow.metainfo.xml" || mal "metainfo: launchable"
grep -q "<release version=\"$(cat "$AQUI/../VERSION")\"" "$D/deb/usr/share/metainfo/ar.lexa.flow.metainfo.xml" || mal "metainfo: versión"
grep -q '^Exec=lexa-iniciar' "$D/deb/usr/share/applications/flow-lexa.desktop" || mal "Exec del .desktop"

lista="$(tar tzf "$D/deb/usr/share/lexa/lexa.tar.gz")"
echo "$lista" | grep -q '^lexa-agent-public-main/install.sh$' || mal "el tar no tiene lexa-agent-public-main/install.sh"
echo "$lista" | grep -qv '^lexa-agent-public-main/' && mal "hay archivos fuera de lexa-agent-public-main/"
echo "$lista" | grep -qE '(^|/)(graphify-out|\.obrero|\.git)(/|$)' && mal "el tar trae graphify-out/.obrero/.git"
echo "$lista" | grep -qE '(^|/)-l\.txt$' && mal "el tar trae -l.txt"
echo "$lista" | grep -q 'packaging/salida' && mal "el tar trae packaging/salida"
[ "$fallos" -eq 0 ] && echo "OK: armar.sh --solo-arbol" || { echo "$fallos fallos" >&2; exit 1; }
