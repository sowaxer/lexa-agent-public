# shellcheck shell=bash
# Paquetes del sistema en cualquier distro: Arch/CachyOS/Manjaro (pacman), Debian/Ubuntu/Mint/Pop (apt),
# Fedora/RHEL (dnf), openSUSE (zypper). Lo usan install.sh y los install.sh de cada módulo (con `source`).
#
#   lexa_gestor                     -> pacman | apt | dnf | zypper | ""   (el gestor de esta compu)
#   lexa_nombres GESTOR NOMBRE...   -> los nombres de esa distro para esos paquetes (nombres de Arch)
#   lexa_instalar NOMBRE...         -> los instala (sudo si no sos root). Lo que tu distro no tiene se saltea
#                                      y se avisa: nunca corta la instalación por un nombre que no existe.
#
# Los nombres "lógicos" son los de Arch. Para sumar uno: una línea en _LEXA_MAPA (vacío = no existe ahí).

# arch|apt|dnf|zypper   (varios paquetes separados por espacio)
_LEXA_MAPA='
python|python3 python3-venv|python3|python3
python-gobject|python3-gi gir1.2-gtk-4.0|python3-gobject|python3-gobject typelib-1_0-Gtk-4_0
python-cairo|python3-cairo python3-gi-cairo|python3-cairo python3-gobject-base|python3-cairo python3-gobject-cairo
gtk4|libgtk-4-1 gir1.2-gtk-4.0|gtk4|libgtk-4-1 typelib-1_0-Gtk-4_0
libadwaita|libadwaita-1-0 gir1.2-adw-1|libadwaita|libadwaita-1-0 typelib-1_0-Adw-1
libsecret|gir1.2-secret-1|libsecret|typelib-1_0-Secret-1
gtk4-layer-shell|libgtk4-layer-shell0 gir1.2-gtk4layershell-1.0|gtk4-layer-shell|libgtk4-layer-shell0 typelib-1_0-Gtk4LayerShell-1_0
pipewire|pipewire|pipewire|pipewire
pipewire-audio|pipewire-audio pipewire-bin|pipewire-utils|pipewire-tools
pipewire-pulse|pipewire-pulse|pipewire-pulseaudio|pipewire-pulseaudio
pipewire-alsa|pipewire-alsa|pipewire-alsa|pipewire-alsa
wireplumber|wireplumber|wireplumber|wireplumber
libpulse|pulseaudio-utils|pulseaudio-utils|pulseaudio-utils
wtype|wtype|wtype|wtype
wl-clipboard|wl-clipboard|wl-clipboard|wl-clipboard
jq|jq|jq|jq
libnotify|libnotify-bin|libnotify|libnotify-tools
zenity|zenity|zenity|zenity
libcanberra|gnome-session-canberra|libcanberra-gtk3|canberra-gtk-play
sound-theme-freedesktop|sound-theme-freedesktop|sound-theme-freedesktop|sound-theme-freedesktop
playerctl|playerctl|playerctl|playerctl
grim|grim|grim|grim
ydotool|ydotool|ydotool|ydotool
git|git|git|git
curl|curl|curl|curl
diffutils|diffutils|diffutils|diffutils
uv||uv|uv
xorg-server-xvfb|xvfb|xorg-x11-server-Xvfb|xvfb-run
ttf-dejavu|fonts-dejavu-core|dejavu-sans-fonts|dejavu-fonts
gcc|gcc libc6-dev|gcc glibc-devel kernel-headers|gcc glibc-devel linux-glibc-devel
'

lexa_gestor() {
  local g
  for g in pacman apt-get dnf zypper; do
    if command -v "$g" >/dev/null 2>&1; then
      [ "$g" = apt-get ] && g=apt
      echo "$g"
      return 0
    fi
  done
  echo ""
}

lexa_nombres() {
  local gestor=$1 n linea col
  shift
  case "$gestor" in pacman) col=1 ;; apt) col=2 ;; dnf) col=3 ;; zypper) col=4 ;; *) return 1 ;; esac
  for n in "$@"; do
    linea=$(printf '%s\n' "$_LEXA_MAPA" | grep -m1 "^$n|") || { [ "$col" = 1 ] && echo "$n"; continue; }
    [ "$col" = 1 ] && { echo "$n"; continue; }
    printf '%s\n' "$linea" | cut -d'|' -f"$col" | tr ' ' '\n' | grep -v '^$'
  done
}

# ¿Existe el paquete en los repos de esta distro? (para saltear lo que no hay, en vez de cortar todo)
_lexa_existe() {
  case "$1" in
    pacman) pacman -Si "$2" >/dev/null 2>&1 || pacman -Qi "$2" >/dev/null 2>&1 ;;
    apt) [ -n "$(LC_ALL=C apt-cache policy "$2" 2>/dev/null | awk '/Candidate:/ {print $2}' | grep -v '(none)')" ] ;;
    dnf) dnf -q --assumeno info "$2" </dev/null >/dev/null 2>&1 ;;  # sin </dev/null pregunta «¿importar la clave?» de un repo nuevo y se cuelga
    # En openSUSE "python3" o "python3-gobject" son capacidades (el paquete real es python313-…): se busca por provides.
    zypper) zypper --non-interactive --quiet search --match-exact --provides "$2" >/dev/null 2>&1 ;;
  esac
}

lexa_instalar() {
  local gestor sudo="" p hay=() faltan=()
  gestor=$(lexa_gestor)
  if [ -z "$gestor" ]; then
    echo "   No encontré pacman, apt, dnf ni zypper: instalá a mano los equivalentes de: $*" >&2
    return 1
  fi
  if [ "$(id -u)" -ne 0 ]; then
    command -v sudo >/dev/null 2>&1 || {
      echo "   Falta sudo (en Debian instalado con clave de root: su -c 'apt install sudo' y agregate al grupo sudo). Instalá a mano: $*" >&2
      return 1
    }
    sudo=sudo
  fi
  [ "$gestor" = apt ] && $sudo apt-get -o DPkg::Lock::Timeout=300 update -qq
  for p in $(lexa_nombres "$gestor" "$@" | awk '!v[$0]++'); do
    if _lexa_existe "$gestor" "$p"; then hay+=("$p"); else faltan+=("$p"); fi
  done
  [ "${#faltan[@]}" -gt 0 ] && echo "   (tu distro no tiene: ${faltan[*]}; sigo sin eso)"
  [ "${#hay[@]}" -gt 0 ] || return 0
  _lexa_poner "$gestor" "$sudo" "${hay[@]}" && return 0
  # Un solo choque (p. ej. busybox-diffutils contra diffutils en openSUSE) cancela toda la transacción y no se
  # instala nada: entonces va de a uno, para que lo demás (libadwaita, gtk4…) entre igual.
  local mal=()
  for p in "${hay[@]}"; do _lexa_poner "$gestor" "$sudo" "$p" >/dev/null 2>&1 || mal+=("$p"); done
  [ "${#mal[@]}" -eq 0 ] && return 0
  echo "   (no se pudo instalar: ${mal[*]}; sigo sin eso)"
  return 1
}

_lexa_poner() {
  local gestor=$1 sudo=$2
  shift 2
  case "$gestor" in
    pacman) if [ -t 0 ]; then $sudo pacman -Syu --needed "$@"; else $sudo pacman -Syu --needed --noconfirm "$@"; fi ;;
    apt) $sudo env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 install -y --no-install-recommends "$@" ;;
    dnf) $sudo dnf install -y "$@" ;;
    zypper) $sudo env ZYPP_LOCK_TIMEOUT=300 zypper --non-interactive install --no-recommends "$@" ;;
  esac
}

# ¿Hace falta el puente ALSA→PipeWire? El dictado graba por ALSA ("default"): si PipeWire es el servidor de sonido
# pero ALSA no pasa por él (openSUSE sin pipewire-alsa), graba la placa en crudo y no el micrófono que elegiste en
# el sistema (o nada, si PipeWire la tiene tomada). Con PulseAudio, o si ALSA ya pasa por PipeWire/Pulse, no.
lexa_falta_pipewire_alsa() {
  LC_ALL=C pactl info 2>/dev/null | grep -q "on PipeWire" || return 1
  local f
  for f in /etc/alsa/conf.d/* /usr/share/alsa/alsa.conf.d/*; do
    case "${f##*/}" in *pipewire-default*|*pulse*default*|99-pulse*|pulse.conf) return 1 ;; esac
  done
  return 0
}

# La isla y las tarjetas se ponen arriba de todo con gtk4-layer-shell. Ubuntu 24.04 (y Pop!_OS COSMIC, que sale de
# ahí) no lo empaqueta: sin él la isla va por XWayland y no puede reservar su franja. Se compila la versión fijada
# (con su suma) y se instala donde lo pondría el paquete de Debian/Ubuntu; si un día la distro lo trae, su paquete
# lo pisa. Solo con apt, en Wayland, fuera de GNOME (GNOME no tiene layer-shell) y si la distro no lo tiene.
LEXA_GLS_VERSION=1.3.0
LEXA_GLS_SHA256=1ebb01ab14e98afd1727f68f64981c37bd23305b1f131f5667c02b94cf593192

lexa_falta_layer_shell() {
  [ "$(lexa_gestor)" = apt ] && [ -n "${WAYLAND_DISPLAY:-}" ] || return 1
  case "$(printf '%s' "${XDG_CURRENT_DESKTOP:-}" | tr '[:upper:]' '[:lower:]')" in ""|*gnome*) return 1 ;; esac
  python3 -c 'import gi; gi.require_version("Gtk4LayerShell", "1.0")' 2>/dev/null && return 1
  _lexa_existe apt libgtk4-layer-shell0 && return 1
  return 0
}

lexa_compilar_layer_shell() {
  local sudo="" d arq rc
  [ "${EUID:-$(id -u)}" -ne 0 ] && sudo=sudo
  $sudo env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 install -y --no-install-recommends meson ninja-build gcc pkg-config \
    libgtk-4-dev libwayland-dev wayland-protocols libwayland-bin gobject-introspection libgirepository1.0-dev \
    >/dev/null || return 1
  d="$(mktemp -d)"
  curl -fsSL "https://github.com/wmww/gtk4-layer-shell/archive/refs/tags/v$LEXA_GLS_VERSION.tar.gz" -o "$d/f.tgz" \
    && echo "$LEXA_GLS_SHA256  $d/f.tgz" | sha256sum -c --quiet - \
    && tar xzf "$d/f.tgz" -C "$d" \
    && arq="$(gcc -dumpmachine)" \
    && meson setup "$d/b" "$d/gtk4-layer-shell-$LEXA_GLS_VERSION" --prefix=/usr --libdir="lib/$arq" --buildtype=release \
         -Dexamples=false -Ddocs=false -Dtests=false -Dsmoke-tests=false -Dvapi=false >/dev/null \
    && ninja -C "$d/b" >/dev/null \
    && $sudo ninja -C "$d/b" install >/dev/null
  rc=$?
  rm -rf "$d"
  return $rc
}

# El dictado escribe en GNOME (y donde no hay wtype) con ydotool + su demonio ydotoold. Ubuntu 24.04 y lo que sale
# de ahí (Zorin 18, Mint 22, elementary 8) traen ydotool 0.1.8, que no tiene demonio: el texto no llegaba
# ("Text not delivered"). Se compila la versión fijada (C puro, solo gcc) y va a /usr/local/bin, que está antes que
# /usr/bin en el PATH; el ydotool de la distro queda como estaba.
LEXA_YDOTOOL_VERSION=1.0.4
LEXA_YDOTOOL_SHA256=ba075a43aa6ead51940e892ecffa4d0b8b40c241e4e2bc4bd9bd26b61fde23bd

lexa_falta_ydotoold() {
  [ -n "${WAYLAND_DISPLAY:-}" ] && ! command -v ydotoold >/dev/null 2>&1
}

lexa_compilar_ydotool() {
  local sudo="" d s rc
  [ "${EUID:-$(id -u)}" -ne 0 ] && sudo=sudo
  command -v gcc >/dev/null 2>&1 || lexa_instalar gcc >/dev/null || return 1
  d="$(mktemp -d)"
  s="$d/ydotool-$LEXA_YDOTOOL_VERSION"
  curl -fsSL "https://github.com/ReimuNotMoe/ydotool/archive/refs/tags/v$LEXA_YDOTOOL_VERSION.tar.gz" -o "$d/f.tgz" \
    && echo "$LEXA_YDOTOOL_SHA256  $d/f.tgz" | sha256sum -c --quiet - \
    && tar xzf "$d/f.tgz" -C "$d" \
    && gcc -O2 -std=gnu99 -o "$d/ydotoold" "$s/Daemon/ydotoold.c" \
    && gcc -O2 -std=gnu99 -o "$d/ydotool" "$s/Client/ydotool.c" "$s/Client/tool_click.c" "$s/Client/tool_mousemove.c" \
         "$s/Client/tool_type.c" "$s/Client/tool_key.c" \
    && $sudo install -m 755 "$d/ydotoold" "$d/ydotool" /usr/local/bin/
  rc=$?
  rm -rf "$d"
  return $rc
}
