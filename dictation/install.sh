#!/usr/bin/env bash
# Instala dictation (dictado) en el HOME del usuario. Uso:
#   ./install.sh              # intenta paquetes Arch si hay sudo -n
#   LEXA_SKIP_SYSTEM=1 ./install.sh
#   ./install.sh --skip-system
# No pisa tu configuración sin backup: lo que cambia queda como .bak-FECHA y los .txt
# de ~/.config/voz no se tocan si ya existen. Se puede correr de nuevo.
set -euo pipefail
# Idioma de los mensajes: LEXA_IDIOMA; si no, LC_ALL/LC_MESSAGES/LANG (es* = español, otro = inglés).
case "${LEXA_IDIOMA:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in es*|ES*) _LEXA_EN=0 ;; *) _LEXA_EN=1 ;; esac
t() { if [ "$_LEXA_EN" -eq 1 ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }
cd "$(dirname "$0")"

BIN="$HOME/.local/bin"
CFG="$HOME/.config/voz"
UNITS="$HOME/.config/systemd/user"
FECHA=$(date +%Y%m%d-%H%M%S)
SKIP_SYSTEM="${LEXA_SKIP_SYSTEM:-0}"
SIN_ECO="${LEXA_SIN_ECO:-0}"

# Chequeos comunes: si te llama el instalador raíz (LEXA_DESDE_RAIZ=1) los hace él una sola vez.
DESDE_RAIZ="${LEXA_DESDE_RAIZ:-0}"
# LEXA_SKIP_SYSTEMD=1: no habla con systemd de usuario (pruebas con HOME falso).
if [ "${LEXA_SKIP_SYSTEMD:-0}" = "1" ]; then
    systemctl() { return 1; }
fi

for arg in "$@"; do
    case "$arg" in
        --skip-system) SKIP_SYSTEM=1 ;;
        --sin-eco) SIN_ECO=1 ;;
        -h|--help)
            echo "$(t "uso: ./install.sh [--skip-system] [--sin-eco]" "usage: ./install.sh [--skip-system] [--sin-eco]")"
            echo "  LEXA_SKIP_SYSTEM=1  $(t "no llama a pacman/sudo" "does not call pacman/sudo")"
            echo "  --sin-eco / LEXA_SIN_ECO=1  $(t "agrega el micrófono sin eco (opcional, cualquier placa)" "adds the echo-free microphone (optional, any sound card)")"
            exit 0
            ;;
        *)
            echo "$(t "opción desconocida: $arg (probá --skip-system)" "unknown option: $arg (try --skip-system)")" >&2
            exit 2
            ;;
    esac
done

# copiar ORIGEN DESTINO MODO: si el destino existe y es distinto lo guarda como .bak-FECHA.
copiar() {
    if [ -e "$2" ] && cmp -s "$1" "$2"; then
        return 0
    fi
    # voice (instalación anterior) dejó su versión de voz-indicador / voz-tarjeta: no es tuya, no se respalda
    if [ -e "$2" ] && [ "$(dirname "$2")" = "$BIN" ] && cmp -s "$2" "../voice/bin/$(basename "$2")" 2>/dev/null; then
        install -m "$3" "$1" "$2"
        return 0
    fi
    # En ~/.local/bin el respaldo va a ~/.cache/lexa-backup-FECHA (un .bak al lado quedaría en el PATH).
    local bak="$2.bak-$FECHA"
    if [ "$(dirname "$2")" = "$BIN" ]; then
        bak="${XDG_CACHE_HOME:-$HOME/.cache}/lexa-backup-$FECHA/$(basename "$2")"
        mkdir -p "$(dirname "$bak")"
    fi
    [ -e "$2" ] && cp -p "$2" "$bak" && echo "   backup: $bak"
    install -m "$3" "$1" "$2"
}

falta_cmd() {
    local c
    for c in "$@"; do
        command -v "$c" >/dev/null 2>&1 || echo "$c"
    done
}

comprobar_deps() {
    echo
    echo "$(t "Dependencias externas (no se instalan aquí):" "External dependencies (not installed here):")"
    local f
    f=$(falta_cmd python3 curl wtype wl-copy jq zenity pw-record || true)
    if [ -n "$f" ]; then
        echo "  $(t "FALTAN comandos: $f" "MISSING commands: $f")"
        echo "  $(t "Corré ./install.sh desde la raíz (instala con pacman, apt, dnf o zypper) o mirá el README." "Run ./install.sh from the root (installs with pacman, apt, dnf or zypper) or see the README.")"
    else
        echo "  $(t "OK comandos básicos (python3, curl, wtype, wl-copy, jq, zenity, pw-record)" "OK basic commands (python3, curl, wtype, wl-copy, jq, zenity, pw-record)")"
    fi
    if command -v hyprwhspr >/dev/null 2>&1; then
        echo "  OK hyprwhspr ($(command -v hyprwhspr))"
    else
        HW_CMD="paru -S hyprwhspr"; command -v pacman >/dev/null 2>&1 || HW_CMD="curl -fsSL https://hyprwhspr.com/install.sh | bash"
        echo "  $(t "FALTA hyprwhspr ($HW_CMD). Después: hyprwhspr setup" "MISSING hyprwhspr ($HW_CMD). Then: hyprwhspr setup")"
    fi
    if python3 -c 'import gi; gi.require_version("Gtk","4.0"); from gi.repository import Gtk' 2>/dev/null; then
        echo "  OK PyGObject/Gtk4"
    else
        echo "  $(t "FALTA PyGObject/Gtk4 (python-gobject gtk4) — hace falta para la píldora del dictado" "MISSING PyGObject/Gtk4 (python-gobject gtk4) - needed for the dictation pill")"
    fi
}

echo "$(t "1/5 Paquetes del sistema" "1/5 System packages")"
if [ "$SKIP_SYSTEM" = "1" ]; then
    echo "   $(t "omitidos (LEXA_SKIP_SYSTEM=1 / --skip-system)" "skipped (LEXA_SKIP_SYSTEM=1 / --skip-system)")"
elif [ ! -f "$PWD/../lib/paquetes.sh" ]; then
    echo "   $(t "no encuentro lib/paquetes.sh; instalá deps a mano (README)." "lib/paquetes.sh not found; install dependencies by hand (README).")"
else
    # shellcheck source=../lib/paquetes.sh
    . "$PWD/../lib/paquetes.sh"
    if [ "$(id -u)" -ne 0 ] && ! sudo -n true 2>/dev/null && [ ! -t 0 ]; then
        echo "   $(t "sin sudo no interactivo; omito paquetes del sistema." "no non-interactive sudo; skipping system packages.")"
    else
        lexa_instalar python pipewire pipewire-audio pipewire-pulse wireplumber libpulse libnotify libcanberra sound-theme-freedesktop git curl wtype wl-clipboard jq zenity gtk4 gtk4-layer-shell python-gobject || echo "   $(t "AVISO: algunos paquetes no se instalaron." "WARNING: some packages were not installed.")"
    fi
fi

echo "$(t "2/5 hyprwhspr (motor de dictado)" "2/5 hyprwhspr (dictation engine)")"
if [ "$SKIP_SYSTEM" = "1" ]; then
    echo "   $(t "omitido (LEXA_SKIP_SYSTEM=1)" "skipped (LEXA_SKIP_SYSTEM=1)")"
else
    if command -v hyprwhspr >/dev/null 2>&1; then
        echo "   $(t "hyprwhspr ya está instalado ($(command -v hyprwhspr))" "hyprwhspr is already installed ($(command -v hyprwhspr))")"
    else
        AUR=$(command -v paru || command -v yay || true)
        if ! command -v pacman >/dev/null 2>&1; then
            # Debian/Ubuntu/Fedora/openSUSE: hyprwhspr tiene su instalador oficial (no lo corremos solos: baja código de internet).
            echo "   $(t "hyprwhspr (dictado) para tu distro:  curl -fsSL https://hyprwhspr.com/install.sh | bash" "hyprwhspr (dictation) for your distro:  curl -fsSL https://hyprwhspr.com/install.sh | bash")"
        elif [ -z "$AUR" ]; then
            echo "   $(t "falta paru/yay. Instalá a mano:  paru -S hyprwhspr" "paru/yay not found. Install by hand:  paru -S hyprwhspr")"
        elif [ -t 0 ]; then
            # Sin exigir sudo -n: paru/yay piden la clave ellos mismos.
            "$AUR" -S --needed hyprwhspr || echo "   $(t "no se pudo instalar hyprwhspr (instalá a mano:  $(basename "$AUR") -S hyprwhspr)" "could not install hyprwhspr (install by hand:  $(basename "$AUR") -S hyprwhspr)")"
        else
            echo "   $(t "terminal no interactiva; corré vos:  $(basename "$AUR") -S --needed hyprwhspr" "non-interactive terminal; run it yourself:  $(basename "$AUR") -S --needed hyprwhspr")"
        fi
    fi
    # Primera configuración: solo si nunca se hizo (ni datos ni servicio de usuario).
    if command -v hyprwhspr >/dev/null 2>&1; then
        if [ -d "$HOME/.local/share/hyprwhspr" ] || systemctl --user cat hyprwhspr.service >/dev/null 2>&1; then
            echo "   $(t "hyprwhspr ya fue configurado (setup no hace falta)" "hyprwhspr is already configured (no setup needed)")"
        elif [ -t 0 ]; then
            echo "   $(t "primera vez: corro  hyprwhspr setup  (interactivo; elegí rest-api/Groq si querés la nube)" "first time: running  hyprwhspr setup  (interactive; pick rest-api/Groq if you want the cloud)")"
            hyprwhspr setup || echo "   $(t "hyprwhspr setup no terminó: corré de nuevo  hyprwhspr setup" "hyprwhspr setup did not finish: run  hyprwhspr setup  again")"
        else
            # 'hyprwhspr setup auto' existe (--backend cpu|nvidia|vulkan|onnx-asr|..., --model, --no-systemd, --hypr-bindings)
            # pero no ofrece rest-api/groq, así que no se usa solo.
            echo "$(t "   corré: hyprwhspr setup" "   run: hyprwhspr setup")"
        fi
    fi
fi

echo "$(t "3/5 Scripts en $BIN" "3/5 Scripts in $BIN")"
mkdir -p "$BIN"
for f in bin/*; do
    [ -f "$f" ] || continue
    case "$(basename "$f")" in voz-test|voz-test-*|test_*.py|*.bak*) continue ;; esac  # pruebas: se corren desde el repo
    copiar "$f" "$BIN/$(basename "$f")" 755
done

echo "$(t "4/5 Configuración en $CFG (lo que ya existe no se toca)" "4/5 Configuration in $CFG (what already exists is left alone)")"
mkdir -p "$CFG"
chmod 700 "$CFG"
[ -e "$CFG/config.txt" ] || install -m 600 config/config.txt.ejemplo "$CFG/config.txt"
[ -e "$CFG/snippets.txt" ] || cp config/snippets.txt.ejemplo "$CFG/snippets.txt"
[ -e "$CFG/diccionario.txt" ] || cp config/diccionario.txt.ejemplo "$CFG/diccionario.txt"
[ -e "$CFG/estilos.txt" ] || cp config/estilos.txt.ejemplo "$CFG/estilos.txt"
[ -e "$CFG/edicion.txt" ] || cp config/edicion.txt.ejemplo "$CFG/edicion.txt"
[ -e "$CFG/correcciones.txt" ] || cp config/correcciones.txt.ejemplo "$CFG/correcciones.txt"
# Plantilla .env del monorepo (si existe al lado)
ENV_EJEMPLO="$(cd .. && pwd)/.env.example"
if [ -f "$ENV_EJEMPLO" ] && [ ! -e "$CFG/.env" ]; then
    echo "   $(t "tip: copiá $ENV_EJEMPLO → $CFG/.env (chmod 600) o cargá la clave de IA en la app, Ajustes › Claves API" "tip: copy $ENV_EJEMPLO -> $CFG/.env (chmod 600) or enter the AI key in the app, Settings > API keys")"
fi
[ -f "$CFG/.env" ] && chmod 600 "$CFG/.env"

# Fusiona las claves de Lexa en la config de hyprwhspr (crea desde el ejemplo si no existe; backup si cambia).
python3 bin/voz-hyprwhspr-config --bin "$BIN" --ejemplo config/hyprwhspr-config.ejemplo.json \
    || echo "   $(t "hyprwhspr: config.json NO se tocó (ver arriba); arreglalo y corré  voz-hyprwhspr-config" "hyprwhspr: config.json was NOT touched (see above); fix it and run  voz-hyprwhspr-config")"

echo "$(t "5/5 Servicios (dictado) y audio" "5/5 Services (dictation) and audio")"
mkdir -p "$UNITS"
mkdir -p "$UNITS/hyprwhspr.service.d"
copiar config/hyprwhspr-16khz.conf "$UNITS/hyprwhspr.service.d/16khz.conf" 644
# Píldora del dictado: 50 % más alta, blanca, barras negras y más rápidas (necesita "mic_osd_style": "pill").
mkdir -p "$HOME/.local/share/voz-lexa/pastilla"
copiar config/pill/sitecustomize.py "$HOME/.local/share/voz-lexa/pastilla/sitecustomize.py" 644
copiar config/hyprwhspr-pastilla.conf "$UNITS/hyprwhspr.service.d/pastilla.conf" 644
# Budgie 10.10 (labwc): el Ctrl+V de wtype no llega; hyprwhspr pega con ydotool (ver config/labwc/wtype).
case "$(printf '%s' "${XDG_CURRENT_DESKTOP:-}" | tr '[:upper:]' '[:lower:]')" in
    *budgie*)
        if [ -n "${WAYLAND_DISPLAY:-}" ]; then
            mkdir -p "$HOME/.local/share/voz-lexa/labwc"
            copiar config/labwc/wtype "$HOME/.local/share/voz-lexa/labwc/wtype" 755
            copiar config/hyprwhspr-labwc.conf "$UNITS/hyprwhspr.service.d/labwc.conf" 644
        fi ;;
    *) rm -f "$UNITS/hyprwhspr.service.d/labwc.conf" ;;
esac
systemctl --user daemon-reload 2>/dev/null || echo "   $(t "systemctl --user no disponible (¿sesión sin systemd de usuario?)" "systemctl --user not available (session without user systemd?)")"
if systemctl --user cat hyprwhspr.service >/dev/null 2>&1; then
    # restart (no solo --now): si ya corría, que tome los drop-ins y la config nuevos
    systemctl --user enable hyprwhspr.service 2>/dev/null; systemctl --user restart hyprwhspr.service 2>/dev/null || echo "   $(t "hyprwhspr.service no arrancó (mirá: systemctl --user status hyprwhspr.service)" "hyprwhspr.service did not start (check: systemctl --user status hyprwhspr.service)")"
else
    echo "   $(t "AVISO: hyprwhspr.service no existe todavía: corré  hyprwhspr setup  y después este instalador de nuevo" "WARNING: hyprwhspr.service does not exist yet: run  hyprwhspr setup  and then this installer again")"
fi
for u in pipewire-pulse wireplumber; do
    if systemctl --user is-active --quiet "$u" 2>/dev/null; then
        echo "   $(t "audio: $u activo" "audio: $u active")"
    else
        echo "   $(t "AVISO audio: $u no está corriendo (systemctl --user enable --now $u)" "WARNING audio: $u is not running (systemctl --user enable --now $u)")"
    fi
done

# Placa de la notebook original: micrófono sin eco, parlantes fijos y auriculares automáticos ya afinados para ella.
# En cualquier otra placa no se toca el audio; el micrófono sin eco genérico es opcional (--sin-eco).
PLACA=$(grep -ohE 'alsa_card\.[^"]+' config/wireplumber/51-lexa-parlantes.conf | head -1)
if [ -n "$PLACA" ] && pactl list short cards 2>/dev/null | grep -qF "$PLACA"; then
    mkdir -p "$HOME/.config/pipewire/pipewire.conf.d" "$HOME/.config/wireplumber/wireplumber.conf.d"
    ANTES=$(cat "$HOME/.config/pipewire/pipewire.conf.d/60-lexa-sin-eco.conf" "$HOME/.config/wireplumber/wireplumber.conf.d/51-lexa-parlantes.conf" 2>/dev/null | md5sum || true)
    copiar config/pipewire/60-lexa-sin-eco.conf "$HOME/.config/pipewire/pipewire.conf.d/60-lexa-sin-eco.conf" 644
    copiar config/wireplumber/51-lexa-parlantes.conf "$HOME/.config/wireplumber/wireplumber.conf.d/51-lexa-parlantes.conf" 644
    DESPUES=$(cat "$HOME/.config/pipewire/pipewire.conf.d/60-lexa-sin-eco.conf" "$HOME/.config/wireplumber/wireplumber.conf.d/51-lexa-parlantes.conf" | md5sum)
    if [ "$ANTES" != "$DESPUES" ]; then
        echo "   $(t "audio: micrófono sin eco y parlantes fijos copiados. Para activarlos (el sonido se corta 2 s):" "audio: echo-free microphone and fixed speakers copied. To activate them (sound cuts out for 2 s):")"
        echo "     systemctl --user restart pipewire wireplumber"
        echo "   $(t "y elegí \"Micrófono sin eco (Lexa)\" como micrófono:  wpctl status  →  wpctl set-default NÚMERO" "and pick \"Micrófono sin eco (Lexa)\" as your microphone:  wpctl status  ->  wpctl set-default NUMBER")"
    fi
    copiar config/voz-audio-auto.service "$UNITS/voz-audio-auto.service" 644
    systemctl --user daemon-reload 2>/dev/null || true
    systemctl --user enable --now voz-audio-auto.service 2>/dev/null || echo "   $(t "voz-audio-auto.service no arrancó (se prende solo al iniciar sesión)" "voz-audio-auto.service did not start (it starts by itself at login)")"
else
    # Cualquier otra placa: no se toca el audio salvo que se pida el micrófono sin eco (opcional).
    ECO_DEST="$HOME/.config/pipewire/pipewire.conf.d/60-lexa-sin-eco.conf"
    if [ "$SIN_ECO" = "1" ] && [ ! -e "$ECO_DEST" ]; then
        mkdir -p "$(dirname "$ECO_DEST")"
        install -m 644 config/pipewire/60-lexa-sin-eco-generico.conf "$ECO_DEST"
        echo "   $(t "audio: micrófono sin eco agregado (usa tu micrófono y salida por defecto). Para activarlo:" "audio: echo-free microphone added (uses your default microphone and output). To activate it:")"
        echo "     $(t "systemctl --user restart pipewire   y elegí \"Micrófono sin eco (Lexa)\":  wpctl status → wpctl set-default ID" "systemctl --user restart pipewire   and pick \"Micrófono sin eco (Lexa)\":  wpctl status -> wpctl set-default ID")"
    elif [ -e "$ECO_DEST" ]; then
        echo "   $(t "audio: ya tenés $ECO_DEST, no lo toco" "audio: you already have $ECO_DEST, I leave it alone")"
    else
        echo "   $(t "audio: uso tu micrófono por defecto. Opcional, si hay eco con parlantes: ./install.sh --sin-eco" "audio: using your default microphone. Optional, if there is echo with speakers: ./install.sh --sin-eco")"
    fi
fi

echo
echo "$(t "Atajos del dictado (Copilot/ALT+D, historial, modo charla): los pone el instalador raíz (./install.sh, paso \"atajos\"); sin él: flow-lexa atajos instalar" "Dictation shortcuts (Copilot key, or SUPER+ALT+D without it; history; chat mode): the root installer sets them (./install.sh, \"shortcuts\" step); without it: flow-lexa atajos instalar")"
echo "$(t "Esc / tope / manos libres: no toco ~/.config/hypr. voz-indicador pone y saca Esc (bindn) solo mientras graba." "Esc / cap / hands-free: I do not touch ~/.config/hypr. voz-indicador adds and removes Esc (bindn) only while recording.")"
echo "$(t "  Respaldo persistente (opcional): pegá las líneas de docs/hyprland-esc.lua en tu config de Hyprland y hyprctl reload." "  Persistent fallback (optional): paste the lines from docs/hyprland-esc.lua into your Hyprland config and run hyprctl reload.")"
echo "$(t "  Config (opcional, defaults: 300 s / Esc on / doble toque on): DICTADO_MAX_SEGUNDOS, DICTADO_ESC, DICTADO_MANOS_LIBRES, DICTADO_DOBLE_MS en $CFG/config.txt." "  Config (optional, defaults: 300 s / Esc on / double tap on): DICTADO_MAX_SEGUNDOS, DICTADO_ESC, DICTADO_MANOS_LIBRES, DICTADO_DOBLE_MS in $CFG/config.txt.")"
echo "$(t "  No cambies silence_timeout de hyprwhspr (sigue en 0)." "  Do not change hyprwhspr's silence_timeout (it stays at 0).")"

if [ "$DESDE_RAIZ" != "1" ]; then
comprobar_deps

echo
echo "$(t "Falta (a mano, ver README raíz / RECOVERY.md):" "Still to do (by hand, see root README / RECOVERY.md):")"
grep -q '^LEXA_\(ANTHROPIC\|IA\)_KEY=.\+' "$CFG/.env" 2>/dev/null \
    || grep -q '^LEXA_IA_PROVEEDOR=ollama' "$CFG/.env" 2>/dev/null \
    || echo "$(t " - falta la clave de IA: cargala en la app, Ajustes › Claves API" " - missing AI key: enter it in the app, Settings > API keys")"
echo "$(t " - Si es la primera vez:  hyprwhspr setup  (modelo de dictado / Groq según config)" " - If this is the first time:  hyprwhspr setup  (dictation model / Groq per config)")"
echo "$(t " - Probar:  VOZ_BIN=$BIN $BIN/voz-test-dictado   o dictá con la tecla Copilot" " - Try:  VOZ_BIN=$BIN $BIN/voz-test-dictado   or dictate with the Copilot key (SUPER+ALT+D without it)")"
fi
echo
echo "$(t "dictation: instalación de usuario lista en $BIN (HOME=$HOME)" "dictation: user install ready in $BIN (HOME=$HOME)")"
exit 0
