#!/usr/bin/env bash
# Lexa: desinstalador único (usuario, sin sudo). Fusiona app/uninstall.sh con lo que instala ./install.sh.
#   ./uninstall.sh              quita comandos, app, ícono, menú, atajos y units de Lexa
#   ./uninstall.sh --dry-run    muestra qué quitaría, sin borrar nada
#   ./uninstall.sh --borrar-claves   también borra tus claves de API sin preguntar (si no, pregunta; sin terminal, no)
#   ./uninstall.sh --purge      además saca lo que Lexa instaló aparte (voces Piper, píldora, audio sin eco,
#                               ~/.config/voz/repo; ydotool.service solo se nombra) y borra las llamadas/base de la app (pide confirmación escrita)
# NUNCA toca ~/.config/voz (config, datos de dictado; solo el puntero repo con --purge) ni paquetes del sistema.
# Claves de API (cifradas en el llavero del sistema, o en ~/.config/voz/.env y ~/.config/xai.env si no hay llavero):
# pregunta si borrarlas (por defecto NO). La copia de Groq de hyprwhspr es de hyprwhspr: se nombra, no se toca.
# Las claves que Lexa fusionó en la config de hyprwhspr: con --purge se restaura el backup original si lo confirmás
# (o se lista cómo hacerlo). Los backups (~/.cache/lexa-backup-*, config.json.bak-*) nunca se borran.
set -euo pipefail
# Idioma de los mensajes: LEXA_IDIOMA; si no, LC_ALL/LC_MESSAGES/LANG (es* = español, otro = inglés).
case "${LEXA_IDIOMA:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in es*|ES*) _LEXA_EN=0 ;; *) _LEXA_EN=1 ;; esac
t() { if [ "$_LEXA_EN" -eq 1 ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin"
CFG_HOME="$HOME/.config"
UNITS="$CFG_HOME/systemd/user"
DRY=0
PURGE=0
BORRAR_CLAVES=0

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    --purge) PURGE=1 ;;
    --borrar-claves) BORRAR_CLAVES=1 ;;
    -h|--help) sed -n 2,12p "$0"; exit 0 ;;
    *) echo "$(t "Opción desconocida: $arg (probá --help)" "Unknown option: $arg (try --help)")" >&2; exit 2 ;;
  esac
done
[ -n "${HOME:-}" ] || { echo "$(t "HOME no está definido" "HOME is not set")" >&2; exit 1; }
[ "${LEXA_SKIP_SYSTEMD:-0}" = "1" ] && systemctl() { return 1; }

quitar() {
  local p="$1"
  if [ -L "$p" ] || [ -e "$p" ]; then
    if [ "$DRY" -eq 1 ]; then echo "   [dry-run] $(t "quitaría $p" "would remove $p")"; else rm -f "$p"; echo "   $(t "quitado $p" "removed $p")"; fi
  fi
}

# Claves de API: antes de quitar los scripts (voz_secreto.py es el que sabe hablar con el llavero).
echo "==> $(t "Claves de API" "API keys")"
SECRETO="$ROOT/voice/bin/voz_secreto.py"
[ -f "$SECRETO" ] || SECRETO="$BIN/voz_secreto.py"
ARCH_CLAVES=("$CFG_HOME/voz/.env" "$CFG_HOME/xai.env")
if [ "$DRY" -eq 1 ]; then
  echo "   [dry-run] $(t "preguntaría si borrar tus claves (llavero del sistema y ${ARCH_CLAVES[*]})" "would ask whether to delete your keys (system keyring and ${ARCH_CLAVES[*]})")"
else
  if [ "$BORRAR_CLAVES" -eq 0 ] && [ -t 0 ] && [ -t 1 ]; then
    read -r -p "   $(t "¿Borrar también tus claves de API (Claude, OpenAI, Gemini, Groq, xAI…)? Si reinstalás Lexa las vas a tener que poner de nuevo. [s/N]" "Also delete your API keys (Claude, OpenAI, Gemini, Groq, xAI…)? If you reinstall Lexa you will have to enter them again. [y/N]") " resp || resp=""
    case "$resp" in [sSyY]*) BORRAR_CLAVES=1 ;; esac
  fi
  if [ "$BORRAR_CLAVES" -eq 1 ] && [ -f "$SECRETO" ] && command -v python3 >/dev/null 2>&1; then
    python3 "$SECRETO" borrar "${ARCH_CLAVES[@]}" | sed 's/^/   /' || echo "   $(t "no pude borrar las claves del llavero" "could not delete the keys from the keyring")"
  elif [ "$BORRAR_CLAVES" -eq 1 ]; then
    echo "   $(t "no encontré voz_secreto.py: borrá las claves «Lexa: …» con el gestor de contraseñas (Seahorse/KWallet)" "voz_secreto.py not found: delete the «Lexa: …» keys with your password manager (Seahorse/KWallet)")"
  else
    echo "   $(t "tus claves quedan (para borrarlas después:  ./uninstall.sh --borrar-claves, o en Lexa: Ajustes › Borrar mis datos › claves)" "your keys stay (to delete them later:  ./uninstall.sh --borrar-claves, or in Lexa: Settings › Delete my data › keys)")"
  fi
  [ -f "$HOME/.local/share/hyprwhspr/credentials" ] && echo "   $(t "la clave de Groq que guarda hyprwhspr (programa de dictado aparte) queda en ~/.local/share/hyprwhspr/credentials" "the Groq key kept by hyprwhspr (separate dictation program) stays in ~/.local/share/hyprwhspr/credentials")"
fi

echo "==> $(t "Atajos de Hyprland" "Hyprland shortcuts")"
if [ "$DRY" -eq 1 ]; then
  echo "   [dry-run] flow-lexa atajos quitar"
elif [ -x "$BIN/flow-lexa" ]; then
  "$BIN/flow-lexa" atajos quitar || echo "   $(t "no pude quitar los atajos (flow-lexa atajos quitar)" "could not remove the shortcuts (flow-lexa atajos quitar)")"
fi

echo "==> $(t "Units de systemd (usuario)" "systemd units (user)")"
for u in voz-hablar.service voz-audio-auto.service lexa-bot.service lexa-discord.service lexa-discord.timer; do
  if [ -e "$UNITS/$u" ]; then
    [ "$DRY" -eq 1 ] || systemctl --user disable --now "$u" 2>/dev/null || true
    quitar "$UNITS/$u"
  fi
done
quitar "$UNITS/hyprwhspr.service.d/16khz.conf"
quitar "$UNITS/hyprwhspr.service.d/pastilla.conf"
quitar "$UNITS/hyprwhspr.service.d/labwc.conf"
[ "$DRY" -eq 1 ] || systemctl --user daemon-reload 2>/dev/null || true

echo "==> $(t "Scripts en $BIN (solo los que vienen de este repo)" "Scripts in $BIN (only those that come from this repo)")"
for f in "$ROOT"/dictation/bin/* "$ROOT"/voice/bin/*; do
  [ -f "$f" ] || continue
  n=$(basename "$f")
  case "$n" in
    voz-barra|voz-barra-ctl|voz-test-barra*|*.bak*) continue ;;
    voz-esfera) n=voz-esfera-vieja ;;
    voz-esfera-shim) n=voz-esfera ;;
  esac
  quitar "$BIN/$n"
done

# hyprwhspr: si su post_transcription_hook apunta a voz-ia (que se acaba de quitar), sacar solo esa clave.
limpiar_hook_hyprwhspr() {
  local cfg="$CFG_HOME/hyprwhspr/config.json"
  [ -f "$cfg" ] || return 0
  command -v python3 >/dev/null 2>&1 || return 0
  python3 - "$cfg" check <<'PY' || return 0
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception:
    sys.exit(1)
h = d.get("post_transcription_hook") if isinstance(d, dict) else None
sys.exit(0 if isinstance(h, str) and h.rstrip().endswith("/voz-ia") else 1)
PY
  if [ "$DRY" -eq 1 ]; then
    echo "   [dry-run] $(t "quitaría post_transcription_hook de $cfg (backup antes)" "would remove post_transcription_hook from $cfg (backup first)")"
    return 0
  fi
  cp -p "$cfg" "$cfg.pre-uninstall-$(date +%Y%m%d%H%M%S)" || return 0
  python3 - "$cfg" <<'PY' && echo "   $(t "quitado post_transcription_hook de $cfg" "removed post_transcription_hook from $cfg")"
import json, os, sys, tempfile
p = sys.argv[1]
d = json.load(open(p))
d.pop("post_transcription_hook", None)
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p))
with os.fdopen(fd, "w") as f:
    json.dump(d, f, indent=2, ensure_ascii=False)
    f.write("\n")
os.chmod(tmp, os.stat(p).st_mode & 0o777)
os.replace(tmp, p)
PY
}
limpiar_hook_hyprwhspr

# Barra (--con-barra): son symlinks al repo; solo se sacan si apuntan acá.
for n in voz-barra voz-barra-ctl; do
  if [ -L "$BIN/$n" ] && [ "$(readlink -f "$BIN/$n")" = "$(readlink -f "$ROOT/voice/bin/$n")" ]; then
    quitar "$BIN/$n"
  fi
done

echo "==> $(t "Comando lexa y carpeta de config" "lexa command and config folder")"
if [ -L "$BIN/lexa" ] && [ "$(readlink -f "$BIN/lexa")" = "$(readlink -f "$ROOT/bin/lexa")" ]; then
  quitar "$BIN/lexa"
elif [ -e "$BIN/lexa" ] || [ -L "$BIN/lexa" ]; then
  echo "   $(t "dejo $BIN/lexa (no apunta a este repo)" "leaving $BIN/lexa (it does not point to this repo)")"
fi
# Solo el symlink que creó el instalador; ~/.config/voz (los datos) no se toca.
if [ -L "$CFG_HOME/lexa" ] && [ "$(readlink -f "$CFG_HOME/lexa")" = "$(readlink -f "$CFG_HOME/voz")" ]; then
  quitar "$CFG_HOME/lexa"
fi

# Lo que instala Lexa fuera de ~/.local/bin (solo con --purge). Nada de esto son datos tuyos.
purgar_extras() {
  local d ruta bak
  echo "==> $(t "--purge: lo que Lexa instaló aparte" "--purge: what Lexa installed separately")"
  if [ -d "$HOME/.local/share/voz/piper" ]; then
    if [ "$DRY" -eq 1 ]; then echo "   [dry-run] $(t "quitaría $HOME/.local/share/voz/piper (voces y venv de Piper)" "would remove $HOME/.local/share/voz/piper (Piper voices and venv)")"
    else rm -rf "$HOME/.local/share/voz/piper"; echo "   $(t "quitado $HOME/.local/share/voz/piper" "removed $HOME/.local/share/voz/piper")"; fi
  fi
  quitar "$HOME/.local/share/voz-lexa/pastilla/sitecustomize.py"
  quitar "$HOME/.local/share/voz-lexa/labwc/wtype"
  [ "$DRY" -eq 1 ] || rmdir "$HOME/.local/share/voz-lexa/pastilla" "$HOME/.local/share/voz-lexa/labwc" \
    "$HOME/.local/share/voz-lexa" 2>/dev/null || true
  quitar "$CFG_HOME/pipewire/pipewire.conf.d/60-lexa-sin-eco.conf"
  quitar "$CFG_HOME/wireplumber/wireplumber.conf.d/51-lexa-parlantes.conf"
  [ "$DRY" -eq 1 ] || echo "   $(t "(si tenías el micrófono sin eco, reiniciá el audio: systemctl --user restart pipewire wireplumber)" "(if you had the echo-free microphone, restart audio: systemctl --user restart pipewire wireplumber)")"
  if systemctl --user is-enabled ydotool.service >/dev/null 2>&1 || systemctl --user is-active ydotool.service >/dev/null 2>&1; then
    # No se apaga solo: hyprwhspr y otros programas también lo usan para escribir.
    echo "   $(t "ydotool.service sigue activo (lo usa hyprwhspr). Si no lo usás:  systemctl --user disable --now ydotool.service" "ydotool.service is still active (hyprwhspr uses it). If you do not use it:  systemctl --user disable --now ydotool.service")"
  fi
  quitar "$CFG_HOME/voz/repo"
  for d in "$HOME/.local/share/lexa" "$HOME/.cache/lexa"; do
    [ -d "$d" ] || continue
    if [ "$DRY" -eq 1 ]; then echo "   [dry-run] $(t "quitaría $d" "would remove $d")"
    else rm -rf "$d"; echo "   $(t "quitado $d" "removed $d")"; fi
  done
  # Claves de Lexa fusionadas en la config de hyprwhspr: restaurar el backup más viejo (el de antes de Lexa).
  ruta="$CFG_HOME/hyprwhspr/config.json"
  bak=$(ls -1 "$ruta".bak-* 2>/dev/null | head -1 || true)
  if [ -n "$bak" ]; then
    if [ "$DRY" -eq 1 ]; then
      echo "   [dry-run] $(t "ofrecería restaurar $bak -> $ruta (guardando la actual como $ruta.lexa-purge)" "would offer to restore $bak -> $ruta (saving the current one as $ruta.lexa-purge)")"
    elif [ -t 0 ] && [ -t 1 ]; then
      read -r -p "   $(t "¿Restaurar $ruta desde $bak (la actual queda como config.json.lexa-purge)? [s/N]" "Restore $ruta from $bak (the current one is kept as config.json.lexa-purge)? [y/N]") " resp || resp=""
      case "$resp" in
        [sSyY]*) cp -p "$ruta" "$ruta.lexa-purge" && cp -p "$bak" "$ruta" && echo "   $(t "restaurado $ruta" "restored $ruta")" ;;
        *) echo "   $(t "no restauré $ruta" "I did not restore $ruta")" ;;
      esac
    else
      echo "   $(t "sin terminal: no toqué $ruta. Para volver al original:  cp -p $bak $ruta" "no terminal: I did not touch $ruta. To go back to the original:  cp -p $bak $ruta")"
    fi
  elif [ -e "$ruta" ]; then
    echo "   $(t "$ruta no tiene backup: si querés sacar las claves de Lexa, editala a mano" "$ruta has no backup: to remove Lexa's keys, edit it by hand")"
  fi
}
if [ "$PURGE" -eq 1 ]; then purgar_extras; fi

# Lo que queda (siempre se muestra al final).
listar_restos() {
  local hay=0 p
  echo
  echo "$(t "Quedó en tu máquina (no lo borra este desinstalador sin --purge, o nunca):" "Left on your machine (this uninstaller does not delete it without --purge, or ever):")"
  for p in "$CFG_HOME/voz" "$HOME/.local/share/flow-lexa" "$HOME/.local/share/voz/piper" \
           "$HOME/.local/share/voz-lexa/pastilla/sitecustomize.py" \
           "$CFG_HOME/pipewire/pipewire.conf.d/60-lexa-sin-eco.conf" \
           "$CFG_HOME/wireplumber/wireplumber.conf.d/51-lexa-parlantes.conf"; do
    [ -e "$p" ] && { echo "   $p"; hay=1; }
  done
  if systemctl --user is-enabled ydotool.service >/dev/null 2>&1; then echo "   $(t "ydotool.service (activo en tu sesión)" "ydotool.service (active in your session)")"; hay=1; fi
  if ls "$CFG_HOME"/hyprwhspr/config.json.bak-* >/dev/null 2>&1; then
    echo "   $(t "claves de Lexa en $CFG_HOME/hyprwhspr/config.json (backup del original: $(ls -1 "$CFG_HOME"/hyprwhspr/config.json.bak-* | head -1))" "Lexa keys in $CFG_HOME/hyprwhspr/config.json (backup of the original: $(ls -1 "$CFG_HOME"/hyprwhspr/config.json.bak-* | head -1))")"; hay=1
  fi
  # Lo que instaló instalar-lexa / lib/paquetes.sh (fuera de tu carpeta: hace falta sudo; el comando va al lado).
  for p in "$HOME/.local/share/lexa" "$HOME/.cache/lexa"; do
    [ -e "$p" ] && { echo "   $p   ($(t "se borra con --purge, o: rm -rf $p" "removed with --purge, or: rm -rf $p"))"; hay=1; }
  done
  if [ -f "$HOME/.local/share/lexa/instalar.log" ] || ls "$CFG_HOME"/hyprwhspr/config.json.bak-* >/dev/null 2>&1; then
    for p in "$UNITS/hyprwhspr.service" "$CFG_HOME/hyprwhspr" "$HOME/.local/share/hyprwhspr"; do
      [ -e "$p" ] && { echo "   $p   (hyprwhspr, $(t "lo instaló Lexa; para sacarlo:" "installed by Lexa; to remove:") rm -rf $p)"; hay=1; }
    done
    [ -e "$UNITS/hyprwhspr.service" ] && echo "   $(t "antes:" "first:") systemctl --user disable --now hyprwhspr.service"
  fi
  for p in /etc/modules-load.d/lexa-uinput.conf /usr/local/bin/ydotool /usr/local/bin/ydotoold; do
    [ -e "$p" ] && { echo "   $p   (sudo rm -f $p)"; hay=1; }
  done
  for p in /usr/local/lib*/libgtk4-layer-shell* /usr/local/lib*/girepository-1.0/Gtk4LayerShell-* \
           /usr/lib/*/libgtk4-layer-shell.so* /usr/lib/*/girepository-1.0/Gtk4LayerShell-1.0.typelib \
           /usr/lib/*/pkgconfig/gtk4-layer-shell-0.pc /usr/include/gtk4-layer-shell; do
    # lib/paquetes.sh compila en /usr/lib/<arq>; si lo puso el paquete de la distro, que lo saque el gestor.
    [ -e "$p" ] || continue
    if command -v dpkg >/dev/null 2>&1 && dpkg -S "$p" >/dev/null 2>&1; then continue; fi
    echo "   $p   (sudo rm -rf $p)"; hay=1
  done
  for p in "$HOME"/.cache/lexa-backup-*; do [ -e "$p" ] && { echo "   backup: $p"; hay=1; }; done
  [ "$hay" -eq 1 ] || echo "   $(t "nada" "nothing")"
  [ "$PURGE" -eq 1 ] || echo "   $(t "Para sacar también lo instalado aparte (Piper, píldora, audio sin eco): ./uninstall.sh --purge" "To also remove what was installed separately (Piper, pill, echo-free audio): ./uninstall.sh --purge")"
}

echo "==> App"
if [ "$DRY" -eq 1 ]; then
  echo "   [dry-run] app/uninstall.sh: $(t "quita flow-lexa, t, ícono, menú y autoarranque" "removes flow-lexa, t, icon, menu and autostart")"
else
  if [ "$PURGE" -eq 1 ]; then "$ROOT/app/uninstall.sh" --purge; else "$ROOT/app/uninstall.sh"; fi
fi

listar_restos
echo
echo "$(t "Listo. Tus datos (~/.config/voz, ~/.local/share/flow-lexa) no se borran solos; --purge solo suma lo instalado aparte y las llamadas de la app." "Done. Your data (~/.config/voz, ~/.local/share/flow-lexa) is not deleted automatically; --purge only adds what was installed separately and the app's calls.")"
