#!/usr/bin/env bash
# Lexa: instalador único (app + dictado + agente de voz). Instalación de usuario.
#   ./install.sh                instala paquetes del sistema (pacman, apt, dnf o zypper; pide sudo) y los módulos
#   ./install.sh --dry-run      muestra todo lo que haría, sin escribir nada
#   ./install.sh --lite         solo app + dictado (sin agente de voz, Piper ni Whisper)
#   ./install.sh --skip-system  no toca paquetes del sistema (también: LEXA_SKIP_SYSTEM=1)
#   ./install.sh --sin-eco      agrega el micrófono sin eco (opcional)
#   ./install.sh --con-barra    instala también la barra de escritorio (voz-barra; opcional, necesita gtk4-layer-shell)
#   ./install.sh --sin-atajos   no toca tu config de Hyprland (nunca agrega la línea de atajos)
#   ./install.sh --si-atajos    agrega la línea de atajos sin preguntar (si no, pregunta; sin terminal no la agrega)
#   ./install.sh --link --autostart   opciones de la app (desarrollo / arranque con la sesión)
# Los install.sh de cada módulo siguen andando solos; desde acá se llaman con LEXA_DESDE_RAIZ=1
# para no repetir los chequeos. Lo que se pisa en ~/.local/bin se respalda en ~/.cache/lexa-backup-FECHA/.
set -euo pipefail
# Idioma de los mensajes: LEXA_IDIOMA; si no, LC_ALL/LC_MESSAGES/LANG (es* = español, otro = inglés).
case "${LEXA_IDIOMA:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in es*|ES*) _LEXA_EN=0 ;; *) _LEXA_EN=1 ;; esac
t() { if [ "$_LEXA_EN" -eq 1 ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FECHA="$(date +%Y%m%d-%H%M%S)"
BIN="$HOME/.local/bin"
CFG_HOME="$HOME/.config"
CFG="$CFG_HOME/voz"
BACKUP="$HOME/.cache/lexa-backup-$FECHA"

DRY=0
LITE=0
CON_BARRA=0
ATAJOS=auto   # auto: pregunta si hay terminal, si no omite | si | no
SKIP_SYSTEM="${LEXA_SKIP_SYSTEM:-0}"
ARGS_APP=()

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    --lite) LITE=1 ;;
    --sin-servicio|--con-servicio) ;;   # opciones viejas: ya no hacen nada
    --con-barra) CON_BARRA=1 ;;
    --skip-system) SKIP_SYSTEM=1 ;;
    --sin-atajos) ATAJOS=no ;;
    --si-atajos) ATAJOS=si ;;
    --sin-eco) export LEXA_SIN_ECO=1 ;;
    --link|--autostart) ARGS_APP+=("$arg") ;;
    -h|--help) sed -n 2,15p "$0"; exit 0 ;;
    *) echo "$(t "Opción desconocida: $arg (probá --help)" "Unknown option: $arg (try --help)")" >&2; exit 2 ;;
  esac
done

if [ -z "${HOME:-}" ]; then echo "$(t "HOME no está definido" "HOME is not set")" >&2; exit 1; fi

PAQUETES=(python python-gobject python-cairo gtk4 libadwaita libsecret gtk4-layer-shell
  pipewire pipewire-audio pipewire-pulse wireplumber libpulse wtype wl-clipboard jq libnotify zenity
  libcanberra sound-theme-freedesktop playerctl grim ydotool git curl diffutils uv)

# shellcheck source=lib/paquetes.sh
. "$ROOT/lib/paquetes.sh"
paso() { echo; echo "==> $*"; }
dry() { [ "$DRY" -eq 1 ]; }
# hace(cmd...): en --dry-run solo lo imprime.
hace() { if dry; then echo "   [dry-run] $*"; else "$@"; fi; }

# Archivos que van a ~/.local/bin: "origen|destino" (misma regla que cada módulo).
lista_bin() {
  local f n
  for f in "$ROOT"/dictation/bin/*; do
    [ -f "$f" ] || continue
    case "$(basename "$f")" in voz-test|voz-test-*|test_*.py|*.bak*) continue ;; esac  # pruebas: desde el repo
    echo "$f|$(basename "$f")"
  done
  # Las claves cifradas (llavero) las usa también la app: va siempre, aun con --lite.
  [ "$LITE" -eq 1 ] && [ -f "$ROOT/voice/bin/voz_secreto.py" ] && echo "$ROOT/voice/bin/voz_secreto.py|voz_secreto.py"
  if [ "$LITE" -eq 0 ]; then
    for f in "$ROOT"/voice/bin/*; do
      [ -f "$f" ] || continue
      n=$(basename "$f")
      case "$n" in
        voz-barra|voz-barra-ctl|voz-test|voz-test-*|test_*.py|*.bak*) continue ;;  # pruebas: se corren desde el repo
        voz-esfera) n=voz-esfera-vieja ;;
        voz-esfera-shim) n=voz-esfera ;;
      esac
      echo "$f|$n"
    done
  fi
  [ -f "$ROOT/app/bin/flow-lexa" ] && echo "$ROOT/app/bin/flow-lexa|flow-lexa"
  return 0
}

respaldar() {
  local linea src n dest hay=0
  while IFS='|' read -r src n; do
    dest="$BIN/$n"
    if [ -L "$dest" ] || { [ -e "$dest" ] && ! cmp -s "$src" "$dest"; }; then
      # flow-lexa de la app es un symlink propio: lo maneja app/install.sh con su backup
      [ "$n" = "flow-lexa" ] && continue
      hay=1
      if dry; then
        echo "   [dry-run] backup $dest -> $BACKUP/$n"
      else
        mkdir -p "$BACKUP"
        cp -P -p "$dest" "$BACKUP/$n"
      fi
    fi
  done < <(lista_bin)
  if [ "$hay" -eq 0 ]; then
    echo "   $(t "nada que respaldar" "nothing to back up")"
  elif ! dry; then
    echo "$(t "   backup en $BACKUP" "   backup in $BACKUP")"
  fi
}

hw_cmd() { if [ "$(lexa_gestor)" = pacman ]; then echo "paru -S hyprwhspr"; else echo "curl -fsSL https://hyprwhspr.com/install.sh | bash"; fi; }

comprobar_deps() {
  local faltan=() c
  for c in python3 curl jq wtype wl-copy zenity pw-record playerctl grim ydotool; do
    command -v "$c" >/dev/null 2>&1 || faltan+=("$c")
  done
  if [ "${#faltan[@]}" -gt 0 ]; then
    echo "   $(t "FALTAN comandos: ${faltan[*]}" "MISSING commands: ${faltan[*]}")"
  else
    echo "   $(t "OK comandos básicos" "OK basic commands")"
  fi
  if python3 -c 'import gi; gi.require_version("Gtk","4.0"); gi.require_version("Adw","1"); from gi.repository import Gtk, Adw' 2>/dev/null; then
    echo "   OK PyGObject / Gtk4 / libadwaita"
  else
    echo "   $(t "FALTA PyGObject / Gtk4 / libadwaita (python-gobject gtk4 libadwaita)" "MISSING PyGObject / Gtk4 / libadwaita (python-gobject gtk4 libadwaita)")"
  fi
  if command -v hyprwhspr >/dev/null 2>&1 || [ -x "$HOME/.local/bin/hyprwhspr" ] || [ -x "$HOME/.local/share/hyprwhspr/launcher" ]; then
    echo "   OK hyprwhspr"
  else
    echo "   $(t "FALTA hyprwhspr ($(hw_cmd)) — hace falta para el dictado" "MISSING hyprwhspr ($(hw_cmd)) - needed for dictation")"
  fi
  if id -nG 2>/dev/null | tr ' ' '\n' | grep -qx input; then
    echo "   $(t "OK grupo input" "OK input group")"
  else
    echo "   $(t "AVISO: no estás en el grupo input (lo usa ydotool). Corré: sudo usermod -aG input \$USER y reiniciá sesión" "WARNING: you are not in the input group (ydotool uses it). Run: sudo usermod -aG input \$USER and log out and back in")"
  fi
}

# ---------------------------------------------------------------- 1. sistema
paso "$(t "1. Paquetes del sistema" "1. System packages")"
if [ "$SKIP_SYSTEM" -eq 1 ]; then
  echo "   $(t "omitidos (--skip-system / LEXA_SKIP_SYSTEM=1)" "skipped (--skip-system / LEXA_SKIP_SYSTEM=1)")"
elif [ -z "$(lexa_gestor)" ]; then
  echo "$(t "No encontré pacman, apt, dnf ni zypper: instalá a mano los equivalentes de: ${PAQUETES[*]}" "No pacman, apt, dnf or zypper found: install the equivalents of these by hand: ${PAQUETES[*]}")" >&2
  echo "$(t "y volvé a correr con --skip-system." "and run again with --skip-system.")" >&2
  dry || exit 1
  echo "   [dry-run] $(t "seguiría con --skip-system" "would continue with --skip-system")"
else
  echo "   $(t "gestor: $(lexa_gestor)" "package manager: $(lexa_gestor)")"
  if dry; then
    echo "   [dry-run] $(lexa_nombres "$(lexa_gestor)" "${PAQUETES[@]}" | tr '\n' ' ')"
  else
    lexa_instalar "${PAQUETES[@]}" || echo "   $(t "AVISO: algunos paquetes no se instalaron; sigo." "WARNING: some packages were not installed; continuing.")"
    lexa_falta_pipewire_alsa && { lexa_instalar pipewire-alsa || true; }
    if lexa_falta_layer_shell; then
      echo "   $(t "compilando gtk4-layer-shell (tu distro no lo trae; con él la isla reserva su franja)…" "building gtk4-layer-shell (your distro does not ship it; the island needs it to reserve its strip)…")"
      lexa_compilar_layer_shell || echo "   $(t "AVISO: no pude compilar gtk4-layer-shell; la isla sigue por XWayland" "WARNING: could not build gtk4-layer-shell; the island keeps using XWayland")"
    fi
    if lexa_falta_ydotoold; then
      echo "   $(t "compilando ydotool (el de tu distro no tiene demonio; el dictado lo usa para escribir)…" "building ydotool (your distro's has no daemon; dictation uses it to type)…")"
      if lexa_compilar_ydotool; then
        systemctl --user try-restart hyprwhspr.service 2>/dev/null || true
      else
        echo "   $(t "AVISO: no pude compilar ydotool; en GNOME el dictado puede no escribir" "WARNING: could not build ydotool; on GNOME dictation may not type")"
      fi
    fi
  fi
fi
export LEXA_SKIP_SYSTEM=1
export LEXA_DESDE_RAIZ=1
[ "$LITE" -eq 1 ] && export LEXA_SKIP_PIPER=1 LEXA_SKIP_WHISPER=1

# ---------------------------------------------------------------- 2. backup
paso "$(t "2. Backup de lo que se va a pisar en $BIN" "2. Backup of what will be overwritten in $BIN")"
respaldar

# ---------------------------------------------------------------- 3. módulos
paso "$(t "3. Dictado (dictation)" "3. Dictation (dictation)")"
if dry; then
  echo "   [dry-run] dictation/install.sh --skip-system: $(t "copia dictation/bin/* a $BIN, config a $CFG, units de usuario" "copies dictation/bin/* to $BIN, config to $CFG, user units")"
else
  "$ROOT/dictation/install.sh" --skip-system
fi

if [ "$LITE" -eq 0 ]; then
  paso "$(t "4. Agente de voz (voice)" "4. Voice agent (voice)")"
  if dry; then
    echo "   [dry-run] voice/install.sh --skip-system: $(t "copia voice/bin/* a $BIN, voces Piper, Whisper small, voz-hablar.service" "copies voice/bin/* to $BIN, Piper voices, Whisper small, voz-hablar.service")"
  else
    "$ROOT/voice/install.sh" --skip-system
  fi
else
  paso "$(t "4. Agente de voz: omitido (--lite)" "4. Voice agent: skipped (--lite)")"
fi

paso "5. App"
if dry; then
  echo "   [dry-run] app/install.sh ${ARGS_APP[*]:-}: $(t "copia la app a ~/.local/share/flow-lexa-app, comando flow-lexa, ícono y menú" "copies the app to ~/.local/share/flow-lexa-app, flow-lexa command, icon and menu")"
else
  "$ROOT/app/install.sh" "${ARGS_APP[@]}"
fi


# ---------------------------------------------------------------- 6b. barra (opcional)
# La barra de escritorio (voz-barra + paquete barra/) corre desde el repo: se enlaza, no se copia.
paso "$(t "6. Barra de escritorio (voz-barra)" "6. Desktop bar (voz-barra)")"
if [ "$CON_BARRA" -eq 1 ] && [ "$LITE" -eq 0 ]; then
  for n in voz-barra voz-barra-ctl; do
    src="$ROOT/voice/bin/$n"
    if [ -L "$BIN/$n" ] && [ "$(readlink -f "$BIN/$n")" = "$(readlink -f "$src")" ]; then
      echo "   $BIN/$n $(t "ya apunta a $src" "already points to $src")"; continue
    fi
    if [ -e "$BIN/$n" ] || [ -L "$BIN/$n" ]; then
      if dry; then echo "   [dry-run] backup $BIN/$n -> $BACKUP/$n"
      else mkdir -p "$BACKUP"; cp -P -p "$BIN/$n" "$BACKUP/$n"; fi
    fi
    hace mkdir -p "$BIN"
    hace ln -sfn "$src" "$BIN/$n"
    dry || echo "   $BIN/$n -> $src"
  done
  if ! python3 -c 'import gi; gi.require_version("Gtk4LayerShell","1.0"); from gi.repository import Gtk4LayerShell' 2>/dev/null; then
    echo "   $(t "AVISO: falta gtk4-layer-shell; la barra no va a arrancar sin él" "WARNING: gtk4-layer-shell is missing; the bar will not start without it")"
  fi
  python3 -c 'import numpy' 2>/dev/null || echo "   $(t "AVISO: falta numpy (python-numpy) para las animaciones de la barra" "WARNING: numpy (python-numpy) is missing for the bar animations")"
  echo "   $(t "Arrancala con:  voz-barra   (o  lexa barra)" "Start it with:  voz-barra   (or  lexa barra)")"
else
  echo "   $(t "omitida (opcional; usá --con-barra, sin --lite)" "skipped (optional; use --con-barra, without --lite)")"
fi

# ---------------------------------------------------------------- 7. comando lexa y config
paso "$(t "7. Comando lexa y carpeta de config" "7. lexa command and config folder")"
# Los scripts copiados a ~/.local/bin buscan acá el repo (gasto, clima, diccionario), se llame como se llame el clone.
if dry; then echo "   [dry-run] $(t "guardaría la ruta del repo en $CFG/repo" "would save the repo path in $CFG/repo")"
else mkdir -p "$CFG"; printf '%s\n' "$ROOT" > "$CFG/repo"; echo "   $CFG/repo -> $ROOT"; fi
LEXA_SRC="$ROOT/bin/lexa"
if [ -f "$LEXA_SRC" ]; then
  if [ -L "$BIN/lexa" ] && [ "$(readlink -f "$BIN/lexa")" = "$(readlink -f "$LEXA_SRC")" ]; then
    echo "   $BIN/lexa $(t "ya apunta a $LEXA_SRC" "already points to $LEXA_SRC")"
  else
    if [ -e "$BIN/lexa" ] || [ -L "$BIN/lexa" ]; then
      if dry; then echo "   [dry-run] backup $BIN/lexa -> $BACKUP/lexa"
      else mkdir -p "$BACKUP"; cp -P -p "$BIN/lexa" "$BACKUP/lexa"; fi
    fi
    hace mkdir -p "$BIN"
    hace ln -sfn "$LEXA_SRC" "$BIN/lexa"
    dry || echo "   $BIN/lexa -> $LEXA_SRC"
  fi
else
  echo "   $(t "AVISO: todavía no existe $LEXA_SRC; sigo sin el comando lexa (volvé a correr el instalador cuando esté)" "WARNING: $LEXA_SRC does not exist yet; continuing without the lexa command (run the installer again once it exists)")"
fi
if [ -e "$CFG_HOME/lexa" ] || [ -L "$CFG_HOME/lexa" ]; then
  echo "   $CFG_HOME/lexa$(t " ya existe; no lo toco" " already exists; I leave it alone")"
else
  hace ln -s "$CFG" "$CFG_HOME/lexa"
  dry || echo "   $CFG_HOME/lexa -> $CFG $(t "(los datos siguen en $CFG)" "(your data stays in $CFG)")"
fi

# ---------------------------------------------------------------- 8. .env y atajos
paso "$(t "8. Claves (.env) y atajos" "8. Keys (.env) and shortcuts")"
if [ -f "$CFG/.env" ]; then
  echo "   $CFG/.env$(t " ya existe; no lo toco" " already exists; I leave it alone")"
elif dry; then
  echo "   [dry-run] $(t "crearía $CFG/.env desde .env.example (chmod 600)" "would create $CFG/.env from .env.example (chmod 600)")"
else
  mkdir -p "$CFG"; chmod 700 "$CFG"
  cp "$ROOT/.env.example" "$CFG/.env"; chmod 600 "$CFG/.env"
  echo "   $(t "Creé $CFG/.env: elegí tu proveedor de IA en la app (Ajustes › Claves; sugerido: Google Gemini, tiene nivel gratis; también Claude, OpenAI, OpenRouter u Ollama) o completá LEXA_IA_PROVEEDOR y LEXA_IA_KEY en ese archivo. Nunca ANTHROPIC_API_KEY." "Created $CFG/.env: pick your AI provider in the app (Settings > Keys; suggested: Google Gemini, free tier; also Claude, OpenAI, OpenRouter or Ollama) or set LEXA_IA_PROVEEDOR and LEXA_IA_KEY in that file. Never ANTHROPIC_API_KEY.")"
fi
# Atajos según el escritorio. Hyprland: escriben ~/.config/hypr/flow-lexa-binds.(lua|conf) y AGREGAN UNA LÍNEA
# al final de tu hyprland.lua / hyprland.conf (con un respaldo .bak al lado). GNOME: atajos personalizados con
# gsettings (los tuyos quedan). Cinnamon (Mint), XFCE y MATE: igual (gsettings / xfconf / dconf), más Super+Alt+D para
# dictar. KDE Plasma: atajos globales propios (net.local.lexa-N.desktop + kglobalaccel), también con el de dictar.
# Otros: no se toca nada, se imprime la lista para cargarla. Con terminal se pregunta antes.
_esc="$(printf '%s' "${XDG_CURRENT_DESKTOP:-}${XDG_SESSION_DESKTOP:-}" | tr '[:upper:]' '[:lower:]')"
ESC_LHC="Super+Shift+L/H/C"
if [ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ] || case "$_esc" in *hyprland*) true ;; *) false ;; esac; then
  ESCRITORIO=hypr
elif case "$_esc" in *cinnamon*) true ;; *) false ;; esac; then
  ESCRITORIO=cinnamon; ESC_NOMBRE=Cinnamon
elif case "$_esc" in *xfce*) true ;; *) false ;; esac; then
  ESCRITORIO=cinnamon; ESC_NOMBRE=XFCE      # misma tanda que Cinnamon: 5 atajos con el de dictado
elif case "$_esc" in mate*|*:mate*) true ;; *) false ;; esac; then
  ESCRITORIO=cinnamon; ESC_NOMBRE=MATE
elif case "$_esc" in *cosmic*) true ;; *) false ;; esac; then
  ESCRITORIO=cinnamon; ESC_NOMBRE=COSMIC; ESC_LHC="Ctrl+Alt+L/H/C"   # Super+Shift/Alt+H/L ya mueven ventanas
elif case "$_esc" in *sway*) true ;; *) false ;; esac; then
  ESCRITORIO=cinnamon; ESC_NOMBRE=Sway; ESC_LHC="Super+Alt+L/H/C"   # Super+Shift+C/H/L ya son de Sway
elif case "$_esc" in *budgie*) true ;; *) false ;; esac; then
  ESCRITORIO=cinnamon; ESC_NOMBRE=Budgie    # Budgie 10.10: su esquema propio, con el atajo de dictado
elif case "$_esc" in *gnome*|*ubuntu*|*unity*|*pop*) true ;; *) false ;; esac; then
  ESCRITORIO=gnome
elif case "$_esc" in *kde*|*plasma*) true ;; *) false ;; esac; then
  ESCRITORIO=kde
else
  ESCRITORIO=otro
fi
LINEA_ATAJOS='lua: dofile(os.getenv("HOME") .. "/.config/hypr/flow-lexa-binds.lua")  |  conf: source = ~/.config/hypr/flow-lexa-binds.conf'
atajos_ok=0
case "$ATAJOS" in
  si) atajos_ok=1 ;;
  no) echo "   $(t "atajos omitidos (--sin-atajos)" "shortcuts skipped (--sin-atajos)")" ;;
  *)
    if dry || [ "$ESCRITORIO" = otro ]; then
      atajos_ok=1   # en "otro" solo se imprime la lista: no hay nada que preguntar
    elif [ -t 0 ] && [ -t 1 ]; then
      if [ "$ESCRITORIO" = cinnamon ]; then
        echo "   $(t "Lexa quiere agregar 5 atajos de $ESC_NOMBRE (F12, Super+Alt+D para dictar y $ESC_LHC); los tuyos quedan." "Lexa wants to add 5 $ESC_NOMBRE shortcuts (F12, Super+Alt+D to dictate and $ESC_LHC); yours stay as they are.")"
        echo "   $(t "Se sacan con:  flow-lexa atajos quitar" "Remove them with:  flow-lexa atajos quitar")"
        read -r -p "   $(t "¿Agregar los atajos de Lexa? [s/N]" "Add Lexa's shortcuts? [y/N]") " resp || resp=""
      elif [ "$ESCRITORIO" = gnome ] || [ "$ESCRITORIO" = kde ]; then
        _n_esc=GNOME; [ "$ESCRITORIO" = kde ] && _n_esc="KDE Plasma"
        echo "   $(t "Lexa quiere agregar 4 atajos de $_n_esc (F12 y Super+Shift+L/H/C); los tuyos quedan." "Lexa wants to add 4 $_n_esc shortcuts (F12 and Super+Shift+L/H/C); yours stay as they are.")"
        echo "   $(t "Se sacan con:  flow-lexa atajos quitar" "Remove them with:  flow-lexa atajos quitar")"
        read -r -p "   $(t "¿Agregar los atajos de Lexa? [s/N]" "Add Lexa's shortcuts? [y/N]") " resp || resp=""
      else
        echo "   $(t "Lexa quiere crear ~/.config/hypr/flow-lexa-binds.(lua|conf) y agregar UNA línea al final de tu" "Lexa wants to create ~/.config/hypr/flow-lexa-binds.(lua|conf) and add ONE line at the end of your")"
        echo "   $(t "hyprland.lua / hyprland.conf (con backup .bak). Se saca con:  flow-lexa atajos quitar" "hyprland.lua / hyprland.conf (with a .bak backup). Remove it with:  flow-lexa atajos quitar")"
        read -r -p "   $(t "¿Instalar los atajos de Hyprland? [s/N]" "Install the Hyprland shortcuts? [y/N]") " resp || resp=""
      fi
      case "$resp" in [sSyY]*) atajos_ok=1 ;; *) echo "   $(t "atajos omitidos" "shortcuts skipped")" ;; esac
    else
      echo "   $(t "sin terminal: no toco tus atajos (usá --si-atajos o corré después: flow-lexa atajos instalar)" "no terminal: I won't touch your shortcuts (use --si-atajos or run later: flow-lexa atajos instalar)")"
    fi ;;
esac
if [ "$atajos_ok" -eq 1 ]; then
  if dry; then
    case "$ESCRITORIO" in
      hypr)
        echo "   [dry-run] flow-lexa atajos instalar: $(t "crea ~/.config/hypr/flow-lexa-binds.(lua|conf) y agrega UNA línea" "creates ~/.config/hypr/flow-lexa-binds.(lua|conf) and adds ONE line")"
        echo "   [dry-run]   $(t "al final de tu hyprland.lua/.conf (con backup .bak): $LINEA_ATAJOS" "at the end of your hyprland.lua/.conf (with a .bak backup): $LINEA_ATAJOS")" ;;
      gnome)
        echo "   [dry-run] flow-lexa atajos instalar: $(t "agrega 4 atajos personalizados de GNOME (F12, Super+Shift+L/H/C); los tuyos quedan" "adds 4 GNOME custom shortcuts (F12, Super+Shift+L/H/C); yours stay")" ;;
      cinnamon)
        echo "   [dry-run] flow-lexa atajos instalar: $(t "agrega 5 atajos personalizados de $ESC_NOMBRE (F12, Super+Alt+D, $ESC_LHC); los tuyos quedan" "adds 5 $ESC_NOMBRE custom shortcuts (F12, Super+Alt+D, $ESC_LHC); yours stay")" ;;
      kde)
        echo "   [dry-run] flow-lexa atajos instalar: $(t "agrega 5 atajos de KDE Plasma (F12, Super+Alt+D para dictar, Super+Shift+L/H/C); los tuyos quedan" "adds 5 KDE Plasma shortcuts (F12, Super+Alt+D to dictate, Super+Shift+L/H/C); yours stay")" ;;
      *)
        echo "   [dry-run] flow-lexa atajos instalar: $(t "imprime la lista de atajos para cargarla en la configuración de tu escritorio (no toca nada)" "prints the shortcut list to add in your desktop settings (touches nothing)")" ;;
    esac
    echo "   [dry-run]   $(t "(en la corrida real pregunta antes; --sin-atajos la omite, --si-atajos no pregunta; se saca con flow-lexa atajos quitar)" "(the real run asks first; --sin-atajos skips it, --si-atajos does not ask; remove with flow-lexa atajos quitar)")"
  else
    FLOW_BIN="$BIN/flow-lexa"
    [ -x "$FLOW_BIN" ] || FLOW_BIN="$(command -v flow-lexa || true)"
    if [ -n "$FLOW_BIN" ]; then
      "$FLOW_BIN" atajos instalar || echo "   $(t "no pude poner los atajos (probá: flow-lexa atajos instalar)" "could not set up the shortcuts (try: flow-lexa atajos instalar)")"
    else
      echo "   $(t "flow-lexa no está en el PATH: corré después  flow-lexa atajos instalar" "flow-lexa is not on PATH: run later  flow-lexa atajos instalar")"
    fi
  fi
fi

# ---------------------------------------------------------------- 9. chequeo único
paso "$(t "9. Dependencias (se chequean una sola vez)" "9. Dependencies (checked only once)")"
comprobar_deps

# La versión instalada queda anotada: la app la compara con la nueva para avisar de actualizaciones.
if ! dry && [ -f "$ROOT/VERSION" ]; then
  _VDIR="${XDG_DATA_HOME:-$HOME/.local/share}/lexa"
  mkdir -p "$_VDIR" && head -1 "$ROOT/VERSION" | tr -d '[:space:]' > "$_VDIR/version" && echo >> "$_VDIR/version" || true
fi

# Recién instalado, ~/.local/bin puede no estar en el PATH (Ubuntu/Debian lo suman al entrar a la sesión).
LEXA_CMD=lexa; PATH_AVISO=""
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) LEXA_CMD="$BIN/lexa"
     PATH_AVISO="$(t "($BIN todavía no está en tu PATH: cerrá sesión y volvé a entrar para usar lexa y flow-lexa sin la ruta)" "($BIN is not on your PATH yet: log out and back in to use lexa and flow-lexa without the path)")" ;;
esac

cat <<MSG

$(t "Listo" "Done")$( dry && echo " ($(t "dry-run: no se escribió nada" "dry-run: nothing was written"))" ).
$(t "Falta, a mano:" "Still to do, by hand:")
  1. $(t "Elegir tu proveedor de IA y su clave en la app (Ajustes > Claves; sugerido: Google Gemini, tiene nivel gratis) o editar $CFG/.env." "Pick your AI provider and its key in the app (Settings > Keys; suggested: Google Gemini, free tier) or edit $CFG/.env.")
  2. $(t "hyprwhspr si querés dictado: $(hw_cmd)  y después  hyprwhspr setup" "hyprwhspr if you want dictation: $(hw_cmd)  and then  hyprwhspr setup")
  3. $(t 'Abrir "Lexa Agent" desde el buscador de aplicaciones.' 'Open "Lexa Agent" from your application launcher.')
  4. $(case "$ESCRITORIO" in
        hypr) t "Si omitiste los atajos de Hyprland (F12, Copilot):  flow-lexa atajos instalar  (agrega una línea a tu hyprland.lua/.conf; se saca con  flow-lexa atajos quitar)" "If you skipped the Hyprland shortcuts (F12, Copilot):  flow-lexa atajos instalar  (adds one line to your hyprland.lua/.conf; remove with  flow-lexa atajos quitar)" ;;
        cinnamon) t "Si omitiste los atajos (F12, Super+Alt+D para dictar y $ESC_LHC):  flow-lexa atajos instalar  (se sacan con  flow-lexa atajos quitar)" "If you skipped the shortcuts (F12, Super+Alt+D to dictate and $ESC_LHC):  flow-lexa atajos instalar  (remove with  flow-lexa atajos quitar)" ;;
        gnome|kde) t "Si omitiste los atajos (F12 y Super+Shift+L/H/C):  flow-lexa atajos instalar  (se sacan con  flow-lexa atajos quitar)" "If you skipped the shortcuts (F12 and Super+Shift+L/H/C):  flow-lexa atajos instalar  (remove with  flow-lexa atajos quitar)" ;;
        *) t "Cargá los atajos de arriba en la configuración de tu escritorio (Teclado → Atajos personalizados). La lista otra vez:  flow-lexa atajos instalar" "Add the shortcuts above in your desktop settings (Keyboard → Custom shortcuts). The list again:  flow-lexa atajos instalar" ;;
      esac)
$(t "Verificá todo con:" "Check everything with:")  $LEXA_CMD doctor
$PATH_AVISO
MSG
