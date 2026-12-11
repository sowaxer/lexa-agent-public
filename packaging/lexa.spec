# Paquete RPM de Lexa (Fedora, openSUSE). Lo arma packaging/armar.sh con rpmbuild:
#   rpmbuild -bb --define "_topdir ..." --define "arbol <carpeta con el árbol>" --define "lexa_version <X.Y.Z>" lexa.spec
# No instala nada del sistema: eso lo hace /usr/share/lexa/instalar-lexa por usuario, la primera vez que se abre Lexa.
Name:           lexa
Version:        %{lexa_version}
Release:        1
Summary:        Lexa, asistente de voz local y privado
License:        MIT
Vendor:         Vurix Research
URL:            https://github.com/vurix-research/lexa-agent-public
BuildArch:      noarch
Requires:       bash
Requires:       python3
AutoReqProv:    no

%global debug_package %{nil}
%global __os_install_post %{nil}

%description
Lexa: dictado por voz, notas de llamadas y asistente, local y privado.
Instala el ícono "Lexa" en el menú; la primera vez que se abre prepara todo
en la cuenta de la persona. Las versiones nuevas llegan por el actualizador
del sistema (este paquete trae su propio repositorio firmado).

%prep

%build

%install
cp -a %{arbol}/. %{buildroot}/

%posttrans
# Confía en la clave del repo de Lexa: si no, PackageKit/Discover/GNOME Software dejan afuera las versiones
# nuevas sin avisar (probado en Fedora 45). Dentro de la transacción rpm tiene su base bloqueada, así que la
# importación se programa con systemd para unos segundos después (y se intenta directo por si se puede).
if ! rpmkeys --list 2>/dev/null | grep -qi 6fe7027a4b82e5b8f86a512284e79e01941042a7; then
  rpmkeys --import /usr/share/lexa/lexa-firma.asc >/dev/null 2>&1 \
    || systemd-run --quiet --collect --on-active=15 /usr/bin/rpmkeys --import /usr/share/lexa/lexa-firma.asc >/dev/null 2>&1 \
    || :
fi

%files
%defattr(-,root,root,-)
%license /usr/share/licenses/lexa/LICENSE
%doc /usr/share/doc/lexa/THIRD_PARTY_NOTICES.md
%dir /usr/share/lexa
/usr/share/lexa/lexa.tar.gz
/usr/share/lexa/VERSION
/usr/share/lexa/instalar-lexa
/usr/share/lexa/lexa-firma.asc
/usr/bin/lexa-iniciar
/usr/share/applications/flow-lexa.desktop
/usr/share/metainfo/ar.lexa.flow.metainfo.xml
/usr/share/icons/hicolor/64x64/apps/flow-lexa.png
/usr/share/icons/hicolor/128x128/apps/flow-lexa.png
/usr/share/icons/hicolor/256x256/apps/flow-lexa.png
/usr/share/icons/hicolor/scalable/apps/flow-lexa.svg
%config(noreplace) /etc/yum.repos.d/lexa.repo
%config(noreplace) /etc/zypp/repos.d/lexa.repo

%changelog
* Mon Dec 07 2026 Lexa <noreply@users.noreply.github.com> - %{lexa_version}-1
- Paquete automático.
