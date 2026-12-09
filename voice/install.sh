#!/usr/bin/env bash
# Instala Lexa (agente de voz) en el HOME del usuario. Uso:
#   ./install.sh              # intenta paquetes Arch si hay sudo -n
#   LEXA_SKIP_SYSTEM=1 ./install.sh
#   ./install.sh --skip-system
# Requiere dictation instalado antes (módulos en ~/.local/bin).
# No pisa tu configuración sin backup. Se puede correr de nuevo.
set -euo pipefail
# Idioma de los mensajes: LEXA_IDIOMA; si no, LC_ALL/LC_MESSAGES/LANG (es* = español, otro = inglés).
case "${LEXA_IDIOMA:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in es*|ES*) _LEXA_EN=0 ;; *) _LEXA_EN=1 ;; esac
t() { if [ "$_LEXA_EN" -eq 1 ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }
cd "$(dirname "$0")"

BIN="$HOME/.local/bin"
CFG="$HOME/.config/voz"
HYPR="$HOME/.config/hypr/config"
PIPER="$HOME/.local/share/voz/piper"
UNITS="$HOME/.config/systemd/user"
FECHA=$(date +%Y%m%d-%H%M%S)
# Voces Piper fijadas a una revisión concreta (tag v1.0.0 de rhasspy/piper-voices) y verificadas con sha256.
VOCES_REV="375a0fe641dea077c2a47b4e9a056d6da521eed3"
VOCES_URL="https://huggingface.co/rhasspy/piper-voices/resolve/$VOCES_REV"
voz_sha256() {
    case "$1" in
        es_AR-daniela-high.onnx) echo 7ceb1fc0dab349418c5b54a639ae9ee595212d7c9ea422220d8419163d5cc985 ;;
        es_AR-daniela-high.onnx.json) echo aedbf69647e1d754c62ecf8e0366ca5f16af3e768e3c6b5329af6eb6bde3852b ;;
        en_GB-jenny_dioco-medium.onnx) echo 469c630d209e139dd392a66bf4abde4ab86390a0269c1e47b4e5d7ce81526b01 ;;
        en_GB-jenny_dioco-medium.onnx.json) echo a9a7a93a317c9a3cb6563e37eb057df9ef09c06188a8a4341b0fcb58cba54dd4 ;;
        *) echo "" ;;
    esac
}
SKIP_SYSTEM="${LEXA_SKIP_SYSTEM:-0}"
SKIP_PIPER="${LEXA_SKIP_PIPER:-0}"
SKIP_WHISPER="${LEXA_SKIP_WHISPER:-0}"

# Chequeos comunes: si te llama el instalador raíz (LEXA_DESDE_RAIZ=1) los hace él una sola vez.
DESDE_RAIZ="${LEXA_DESDE_RAIZ:-0}"
# LEXA_SKIP_SYSTEMD=1: no habla con systemd de usuario (pruebas con HOME falso).
if [ "${LEXA_SKIP_SYSTEMD:-0}" = "1" ]; then
    systemctl() { return 1; }
fi
# Raíz del monorepo (para VOZ_REPO en mensajes / tests)
AGENT_ROOT="$(cd .. && pwd)"
if [ -d "$AGENT_ROOT/voice" ] && [ -d "$AGENT_ROOT/dictation" ]; then
    : "${LEXA_AGENT_ROOT:=$AGENT_ROOT}"
    export LEXA_AGENT_ROOT
fi

for arg in "$@"; do
    case "$arg" in
        --skip-system) SKIP_SYSTEM=1 ;;
        --skip-piper) SKIP_PIPER=1 ;;
        --skip-whisper) SKIP_WHISPER=1 ;;
        -h|--help)
            echo "$(t "uso: ./install.sh [--skip-system] [--skip-piper] [--skip-whisper]" "usage: ./install.sh [--skip-system] [--skip-piper] [--skip-whisper]")"
            echo "  LEXA_SKIP_SYSTEM=1   $(t "no llama a pacman/sudo" "does not call pacman/sudo")"
            echo "  LEXA_SKIP_PIPER=1    $(t "no baja voces Piper" "does not download Piper voices")"
            echo "  LEXA_SKIP_WHISPER=1  $(t "no baja Whisper small" "does not download Whisper small")"
            exit 0
            ;;
        *)
            echo "$(t "opción desconocida: $arg" "unknown option: $arg")" >&2
            exit 2
            ;;
    esac
done

if [ ! -f "$BIN/voz_dictado.py" ]; then
    echo "$(t "Falta dictation: no está $BIN/voz_dictado.py" "dictation is missing: $BIN/voz_dictado.py not found")" >&2
    echo "$(t "Instalá primero el módulo dictation:" "Install the dictation module first:")" >&2
    echo "  LEXA_SKIP_SYSTEM=1 $AGENT_ROOT/dictation/install.sh" >&2
    echo "$(t "o copiá dictation/bin/* a $BIN" "or copy dictation/bin/* to $BIN")" >&2
    exit 1
fi

# copiar ORIGEN DESTINO MODO: si el destino existe y es distinto lo guarda como .bak-FECHA.
copiar() {
    if [ -e "$2" ] && cmp -s "$1" "$2"; then
        return 0
    fi
    # dictation (en esta misma instalación) ya dejó su versión de voz-indicador / voz-tarjeta: no es tuya, no se respalda
    if [ -e "$2" ] && [ "$(dirname "$2")" = "$BIN" ] && cmp -s "$2" "../dictation/bin/$(basename "$2")" 2>/dev/null; then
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

completar_config() {
    # Suma claves que falten (dictation puede haber creado config.txt antes). No pisa las que ya están.
    local dest="$1" src="$2" k
    if [ ! -e "$dest" ]; then
        install -m 600 "$src" "$dest"
        return 0
    fi
    while IFS= read -r line || [ -n "$line" ]; do
        case "$line" in
            ''|\#*) continue ;;
        esac
        k=${line%%=*}
        grep -qE "^[[:space:]]*${k}[[:space:]]*=" "$dest" 2>/dev/null || printf '\n%s\n' "$line" >> "$dest"
    done < "$src"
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
    f=$(falta_cmd python3 curl jq wl-copy wtype playerctl zenity grim || true)
    if [ -n "$f" ]; then
        echo "  $(t "FALTAN comandos: $f" "MISSING commands: $f")"
        echo "  $(t "En Arch/CachyOS: ver README raíz." "On Arch/CachyOS: see root README.")"
    else
        echo "  $(t "OK comandos básicos" "OK basic commands")"
    fi
    if command -v uv >/dev/null 2>&1; then
        echo "  $(t "OK uv (para Piper)" "OK uv (for Piper)")"
    else
        echo "  $(t "sin uv: el venv de Piper se arma con python3 -m venv (más lento)" "no uv: the Piper venv is built with python3 -m venv (slower)")"
    fi
    if [ -x "$PIPER/venv/bin/python" ] && "$PIPER/venv/bin/python" -c 'import piper' 2>/dev/null; then
        echo "  $(t "OK piper-tts en $PIPER" "OK piper-tts in $PIPER")"
    else
        echo "  $(t "FALTA Piper / voces (LEXA_SKIP_PIPER=0 y red, o LEXA_PIPER_PYTHON / LEXA_PIPER_DIR)" "MISSING Piper / voices (LEXA_SKIP_PIPER=0 and network, or LEXA_PIPER_PYTHON / LEXA_PIPER_DIR)")"
    fi
    if [ -n "${LEXA_ANTHROPIC_KEY:-}${LEXA_IA_KEY:-}" ] || grep -q '^[[:space:]]*LEXA_\(ANTHROPIC\|IA\)_KEY=.\+' "$CFG/.env" 2>/dev/null \
       || grep -q '^[[:space:]]*LEXA_IA_PROVEEDOR=ollama' "$CFG/.env" 2>/dev/null; then
        echo "  $(t "OK clave de IA (env o $CFG/.env)" "OK AI key (env or $CFG/.env)")"
    else
        echo "  $(t "FALTA elegir un proveedor de IA: Ajustes › Claves en la app (sugerido: Google Gemini, nivel gratis)" "MISSING an AI provider: pick one in the app, Settings > Keys (suggested: Google Gemini, free tier)")"
    fi
}

echo "$(t "1/6 Paquetes del sistema" "1/6 System packages")"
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
        lexa_instalar python pipewire pipewire-audio pipewire-pulse wireplumber libpulse libnotify libcanberra sound-theme-freedesktop git curl uv playerctl wtype wl-clipboard jq zenity grim ydotool || echo "   $(t "AVISO: algunos paquetes no se instalaron." "WARNING: some packages were not installed.")"
    fi
fi

echo "$(t "2/6 Paquetes del AUR" "2/6 AUR packages")"
if [ "$SKIP_SYSTEM" = "1" ]; then
    echo "   $(t "omitidos (LEXA_SKIP_SYSTEM=1)" "skipped (LEXA_SKIP_SYSTEM=1)")"
else
    echo "   $(t "nada que instalar desde el AUR (hyprwhspr lo instalás vos: paru -S hyprwhspr)" "nothing to install from the AUR (you install hyprwhspr yourself: paru -S hyprwhspr)")"
    echo "   $(t "Navegador, terminal y reproductor de música: usá los tuyos (comandos.txt los llama por nombre)." "Browser, terminal and music player: use your own (comandos.txt calls them by name).")"
fi

echo "$(t "3/6 Scripts en $BIN" "3/6 Scripts in $BIN")"
mkdir -p "$BIN"
# Una sola burbuja: voz-isla. "voz-esfera" queda como alias (el shim) y la esfera vieja solo para sus tests.
# voz-barra / voz-barra-ctl (barra de escritorio, opcional): no se copian; ./install.sh --con-barra los enlaza al repo.
for f in bin/*; do
    [ -f "$f" ] || continue
    nombre=$(basename "$f")
    case "$nombre" in
        voz-barra|voz-barra-ctl|voz-test|voz-test-*|test_*.py|*.bak*) continue ;;  # pruebas: se corren desde el repo
        voz-esfera) nombre=voz-esfera-vieja ;;
        voz-esfera-shim) nombre=voz-esfera ;;
    esac
    copiar "$f" "$BIN/$nombre" 755
done
# Para tests desde bin instalado: apuntá al repo de este monorepo
if [ -n "${LEXA_AGENT_ROOT:-}" ]; then
    echo "export VOZ_REPO=\"${LEXA_AGENT_ROOT}/voice\"" > "$CFG/voz-repo.sh" 2>/dev/null || true
    echo "   $(t "tip: export VOZ_REPO=${LEXA_AGENT_ROOT}/voice  (tests y plantillas)" "tip: export VOZ_REPO=${LEXA_AGENT_ROOT}/voice  (tests and templates)")"
fi

echo "$(t "4/6 Configuración en $CFG (lo que ya existe no se toca)" "4/6 Configuration in $CFG (what already exists is left alone)")"
mkdir -p "$CFG"
chmod 700 "$CFG"
for f in pruebas.txt pruebas-habla.txt; do
    [ -e "$CFG/$f" ] || cp "config/$f" "$CFG/$f"
done
[ -e "$CFG/comandos.txt" ] || cp config/comandos.txt.ejemplo "$CFG/comandos.txt"
[ -e "$CFG/contactos.txt" ] || install -m 600 config/contactos.txt.ejemplo "$CFG/contactos.txt"
completar_config "$CFG/config.txt" config/config.txt.ejemplo
[ -e "$CFG/aprendidas.txt" ] || : > "$CFG/aprendidas.txt"
[ -f "$CFG/.env" ] && chmod 600 "$CFG/.env"
ENV_EJEMPLO="${LEXA_AGENT_ROOT:-$AGENT_ROOT}/.env.example"
if [ -f "$ENV_EJEMPLO" ] && [ ! -e "$CFG/.env" ]; then
    echo "   $(t "tip: copiá $ENV_EJEMPLO → $CFG/.env (chmod 600) con tu clave de IA (o cargala en la app, Ajustes › Claves API)" "tip: copy $ENV_EJEMPLO -> $CFG/.env (chmod 600) with your AI key (or enter it in the app, Settings > API keys)")"
fi

echo "$(t "5/6 Piper (voz de Lexa) en $PIPER" "5/6 Piper (Lexa's voice) in $PIPER")"
if [ "$SKIP_PIPER" = "1" ]; then
    echo "   $(t "omitido (LEXA_SKIP_PIPER=1). Definí LEXA_PIPER_PYTHON / LEXA_PIPER_DIR si ya lo tenés." "skipped (LEXA_SKIP_PIPER=1). Set LEXA_PIPER_PYTHON / LEXA_PIPER_DIR if you already have it.")"
elif ! command -v uv >/dev/null 2>&1 && ! python3 -c 'import venv, ensurepip' 2>/dev/null; then
    echo "   $(t "FALTA uv o python3-venv: no puedo crear el venv de Piper. Instalá uno y corré de nuevo, o LEXA_SKIP_PIPER=1." "MISSING uv or python3-venv: I cannot create the Piper venv. Install one and run again, or LEXA_SKIP_PIPER=1.")"
else
    mkdir -p "$PIPER"
    # piper-tts necesita onnxruntime, que no tiene wheels para todas las versiones de Python (p. ej. 3.15 en
    # Fedora 45). Se usa la versión del sistema si es <= 3.14; si no, otro python3.1x instalado o uno que
    # baja uv. Si no hay ninguno, Piper queda afuera con un aviso: nunca corta la instalación.
    piper_py=""
    for c in python3 python3.14 python3.13 python3.12 python3.11; do
        command -v "$c" >/dev/null 2>&1 || continue
        "$c" -c 'import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)' 2>/dev/null || continue
        if command -v uv >/dev/null 2>&1 || "$c" -c 'import venv, ensurepip' 2>/dev/null; then piper_py="$(command -v "$c")"; break; fi
    done
    [ -z "$piper_py" ] && command -v uv >/dev/null 2>&1 && piper_py="3.13"   # uv lo baja si hace falta
    piper_ok=0
    if [ -x "$PIPER/venv/bin/python" ] && "$PIPER/venv/bin/python" -c 'import piper' 2>/dev/null; then
        piper_ok=1
    elif [ -z "$piper_py" ]; then
        echo "   $(t "AVISO: Piper necesita Python 3.10–3.14 (tenés $(python3 -V 2>&1)). Instalá uv o python3.13 y corré de nuevo; mientras tanto Lexa responde por escrito, sin voz." "WARNING: Piper needs Python 3.10-3.14 (you have $(python3 -V 2>&1)). Install uv or python3.13 and run again; until then Lexa answers in text, without a voice.")"
    else
        rm -rf "$PIPER/venv"
        if command -v uv >/dev/null 2>&1; then
            UV_PYTHON_DOWNLOADS=automatic uv venv -q --python "$piper_py" "$PIPER/venv" && uv pip install -q --python "$PIPER/venv/bin/python" piper-tts==1.8.0 && piper_ok=1
        else  # Debian/Ubuntu no empaquetan uv: venv + pip de Python, mismo resultado
            "$piper_py" -m venv "$PIPER/venv" && "$PIPER/venv/bin/python" -m pip install -q piper-tts==1.8.0 && piper_ok=1
        fi
        if [ "$piper_ok" -eq 0 ]; then
            rm -rf "$PIPER/venv"
            echo "   $(t "AVISO: no pude instalar piper-tts (red o Python sin soporte). Sigo sin Piper; corré de nuevo más tarde." "WARNING: could not install piper-tts (network or unsupported Python). Continuing without Piper; run again later.")"
        fi
    fi
    for v in es/es_AR/daniela/high/es_AR-daniela-high en/en_GB/jenny_dioco/medium/en_GB-jenny_dioco-medium; do
        for ext in onnx onnx.json; do
            destino="$PIPER/$(basename "$v").$ext"
            [ -s "$destino" ] && continue
            echo "   $(t "bajando $(basename "$destino")" "downloading $(basename "$destino")")"
            esperado=$(voz_sha256 "$(basename "$destino")")
            if curl -fL --retry 3 -sS -o "$destino.part" "$VOCES_URL/$v.$ext"; then
                if [ -n "$esperado" ] && printf '%s  %s\n' "$esperado" "$destino.part" | sha256sum -c --quiet - >/dev/null 2>&1; then
                    mv "$destino.part" "$destino"
                else
                    rm -f "$destino.part"
                    echo "   $(t "sha256 NO coincide en $(basename "$destino"): lo borré (no se instala una voz sin verificar)" "sha256 does NOT match for $(basename "$destino"): I deleted it (a voice is not installed unverified)")"
                fi
            else
                rm -f "$destino.part"
                echo "   $(t "NO se pudo bajar $(basename "$destino"): red o Hugging Face. Reintentá o LEXA_SKIP_PIPER=1" "could NOT download $(basename "$destino"): network or Hugging Face. Retry or LEXA_SKIP_PIPER=1")"
            fi
        done
    done
fi

echo "$(t "6/6 Servicios y Whisper small" "6/6 Services and Whisper small")"
mkdir -p "$UNITS"
copiar config/voz-hablar.service "$UNITS/voz-hablar.service" 644
systemctl --user daemon-reload 2>/dev/null || echo "   $(t "systemctl --user no disponible" "systemctl --user not available")"
systemctl --user enable --now voz-hablar.service 2>/dev/null || echo "   $(t "voz-hablar.service no arrancó (se prende al iniciar sesión)" "voz-hablar.service did not start (it starts at login)")"
systemctl --user enable --now ydotool.service 2>/dev/null || echo "   $(t "ydotool.service no arrancó (¿paquete ydotool + grupo input?)" "ydotool.service did not start (ydotool package + input group?)")"

if [ "$SKIP_WHISPER" = "1" ]; then
    echo "   $(t "Whisper small omitido (LEXA_SKIP_WHISPER=1)" "Whisper small skipped (LEXA_SKIP_WHISPER=1)")"
elif [ -d "$HOME/.cache/huggingface/hub/models--onnx-community--whisper-small" ]; then
    echo "   $(t "Whisper small: ya en caché" "Whisper small: already cached")"
else
    HV="$HOME/.local/share/hyprwhspr/venv/bin/python"
    # Instalador oficial nuevo de hyprwhspr: el venv está en environments/backend-* (current.json).
    if [ ! -x "$HV" ] && [ -f "$HOME/.local/share/hyprwhspr/current.json" ]; then
        _hb=$(python3 -c 'import json,sys; print((json.load(open(sys.argv[1])).get("backend") or {}).get("path") or "")' "$HOME/.local/share/hyprwhspr/current.json" 2>/dev/null || true)
        [ -n "$_hb" ] && [ -x "$_hb/bin/python" ] && HV="$_hb/bin/python"
    fi
    if [ -x "$HV" ]; then
        echo "   $(t "bajando Whisper small" "downloading Whisper small")"
        "$HV" -c 'import onnx_asr; onnx_asr.load_model("onnx-community/whisper-small", quantization="int8")' \
            || echo "   $(t "NO se pudo bajar Whisper small (Lexa anda igual, sin el segundo intento)" "could NOT download Whisper small (Lexa still works, without the second pass)")"
    else
        echo "   $(t "Whisper small: falta  hyprwhspr setup ; después corré ./install.sh de nuevo" "Whisper small: run  hyprwhspr setup  first; then run ./install.sh again")"
    fi
fi

# Atajos de Hyprland: no se copian configs enteras; los escribe `flow-lexa atajos instalar` en un archivo propio.
echo "   $(t "Atajos de Lexa: los agrega el instalador raíz en un archivo propio (no toca tus binds)." "Lexa shortcuts: the root installer adds them in its own file (it does not touch your binds).")"

if [ "$DESDE_RAIZ" != "1" ]; then
comprobar_deps

echo
echo "$(t "Prueba sin micrófono (usa config de $CFG):" "Test without a microphone (uses the config in $CFG):")"
if [ -x "$BIN/voz-test" ] && [ -f "$CFG/pruebas.txt" ]; then
    VOZ_BIN="$BIN" VOZ_REPO="$(pwd)" "$BIN/voz-test" 2>/dev/null | tail -3 || true
else
    echo "   $(t "(skip: falta voz-test o pruebas.txt)" "(skip: voz-test or pruebas.txt missing)")"
fi

echo
echo "$(t "Falta (a mano, ver README raíz / RECOVERY.md):" "Still to do (by hand, see root README / RECOVERY.md):")"
[ -n "${LEXA_ANTHROPIC_KEY:-}${LEXA_IA_KEY:-}" ] || grep -q '^[[:space:]]*LEXA_\(ANTHROPIC\|IA\)_KEY=.\+' "$CFG/.env" 2>/dev/null \
    || grep -q '^[[:space:]]*LEXA_IA_PROVEEDOR=ollama' "$CFG/.env" 2>/dev/null \
    || echo "$(t " - falta elegir un proveedor de IA: Ajustes › Claves en la app (sugerido: Google Gemini, nivel gratis)" " - missing AI provider: pick one in the app, Settings > Keys (suggested: Google Gemini, free tier)")"
echo "$(t " - Contactos en $CFG/contactos.txt (nombre|mail)" " - Contacts in $CFG/contactos.txt (name|mail)")"
echo "$(t " - Zona en $CFG/config.txt" " - Timezone/region in $CFG/config.txt")"
echo "$(t " - Probar: F12 → «abrí YouTube, Lexa»" " - Try: F12 -> say «abrí YouTube, Lexa» (Spanish voice commands)")"
fi
echo
echo "$(t "voice: instalación de usuario lista en $BIN (HOME=$HOME)" "voice: user install ready in $BIN (HOME=$HOME)")"
exit 0
