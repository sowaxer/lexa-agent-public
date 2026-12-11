# Installing Lexa

Most people should use the `.deb`, `.rpm` or one-line installer from the [README](../README.md#installation). This page is for installing from source, choosing what gets installed, and removing Lexa.

## From source

```bash
git clone https://github.com/vurix-research/lexa-agent-public && cd lexa-agent-public
./install.sh --dry-run   # see everything it would do; writes nothing
./install.sh             # system packages (sudo; pacman/apt/dnf/zypper) + dictation + voice agent + app
lexa doctor              # check that everything is in place
```

| Flag | Effect |
|------|--------|
| `--dry-run` | Prints what it would do, writes nothing |
| `--lite` | Only app + dictation (no voice agent, Piper, Whisper or extras) |
| `--skip-system` | Skip system packages (also `LEXA_SKIP_SYSTEM=1`): install the packages below yourself first |
| `--sin-eco` | Add the optional echo-cancelled microphone |
| `--con-barra` | Also install the desktop bar (`voz-barra`, needs `gtk4-layer-shell`; off by default) |
| `--link`, `--autostart` | App options: link the repo for development / start with the session |
| `--help` | Usage |

The installer runs the common checks once, backs up anything it overwrites in `~/.local/bin` to `~/.cache/lexa-backup-DATE/`, links `~/.local/bin/lexa` to `bin/lexa`, and creates `~/.config/lexa` as a symlink to `~/.config/voz` only if `~/.config/lexa` does not exist (your data never moves). It creates `~/.config/voz/.env` from `.env.example` (mode 600): add your keys there, then open **Lexa Agent** from your launcher. Each module's `install.sh` still works on its own. To remove everything: `./uninstall.sh` (`--dry-run`; `--purge` also removes what Lexa installed separately: Piper voices, dictation pill, echo-free mic config, `ydotool.service`, and offers to restore your original hyprwhspr `config.json` from its backup); it never touches `~/.config/voz` (your data) and asks before deleting your API keys (encrypted in the system keyring; `--borrar-claves` deletes them without asking). Without `--purge` it lists what stays and where the backups are. License: MIT.

## Known limits

- Hyprland gets the full experience (shortcuts written for you, workspace commands, the always-on-top bubble). On GNOME, Cinnamon, XFCE, MATE and Budgie the installer adds them as custom keyboard shortcuts (plus Super+Alt+D for dictation where hyprwhspr leaves none); on KDE Plasma as global shortcuts (they work from your next login); on Sway in `~/.config/sway/config.d/60-lexa.conf` (Super+Alt+L/H/C, since Super+Shift+H/L/C are Sway's); on COSMIC in its custom shortcuts (Ctrl+Alt+L/H/C); on niri and others add them in your desktop settings (`flow-lexa atajos instalar` prints the list). F12 toggles (press to talk, press again to stop). Voice commands that drive Hyprland (workspaces, closing windows) only work there. GNOME has no layer-shell: the bubble opens as a normal borderless window. On X11 desktops (Cinnamon, XFCE, MATE) it sits centered at the top, above other windows, out of the taskbar, and reserves its strip so windows open below it.
- Dictation uses hyprwhspr: AUR on Arch (`paru -S hyprwhspr`), its official installer elsewhere (`curl -fsSL https://hyprwhspr.com/install.sh | bash`).
- Piper (Lexa's voice) needs Python 3.10–3.14 (its `onnxruntime` has no wheels for 3.15 yet). On distros with Python 3.15 (Fedora 45) the installer uses an older `python3.1x` if you have one, or lets `uv` download 3.13; without either it keeps going and Lexa answers in text.
- After installing, log out and back in once: some distros (Ubuntu, Debian) only add `~/.local/bin` to your PATH at login, and KDE loads the new shortcuts then.
- Audio works with your default microphone on any sound card. If speakers cause echo, `./install.sh --sin-eco` adds an echo-cancelled microphone (optional).
- The GTK suite needs a display (see [development.md](development.md)).

## System packages (for `--skip-system`)

Without `--skip-system`, `./install.sh` installs these with your distro's package manager (names are translated in `lib/paquetes.sh`; anything your distro lacks is skipped with a notice). By hand on Arch/CachyOS:

```bash
sudo pacman -S --needed python python-gobject python-cairo gtk4 libadwaita gtk4-layer-shell \
  pipewire pipewire-audio pipewire-pulse wireplumber libpulse wtype wl-clipboard jq libnotify zenity \
  libcanberra sound-theme-freedesktop playerctl grim ydotool git curl diffutils uv
# Headless app tests: xorg-server-xvfb ttf-dejavu
# ydotool: add your user to the input group, then re-login
```

Ensure `~/.local/bin` is on your PATH (fish: `fish_add_path ~/.local/bin`). Bind F12 → `~/.local/bin/voz` and Copilot → `~/.local/bin/voz-indicador` in Hyprland (the installer sets the shortcuts via `flow-lexa atajos instalar`, **only if you agree**: see below). Set `LEXA_USER_NAME` if you want a name in prompts (default: `Usuario`). Details per module: [`dictation/`](../dictation/README.md), [`voice/`](../voice/README.md), [`app/`](../app/README.md).

**Dictation shortcut:** with a Copilot key it is Copilot (`SUPER+SHIFT+code:201`); without one (no Copilot key detected) dictation is on **SUPER+ALT+D** (`flow-lexa atajos instalar --dictado alt` forces it).

**Language:** the installers (`install.sh`, `uninstall.sh` and each module's) print in English or Spanish: `LEXA_IDIOMA=en|es`, otherwise `LC_ALL`/`LANG` (es* = Spanish, anything else = English). The runtime scripts (`voz-*`: voice replies and terminal messages) are in Spanish only; the app has its own language setting (system locale, or `FLOW_LEXA_IDIOMA=es|en`).

### Hyprland shortcuts: what gets touched

`flow-lexa atajos instalar` writes its own file, `~/.config/hypr/flow-lexa-binds.lua` (or `.conf`), and **appends one line (plus a marker comment) at the end of your `hyprland.lua` / `hyprland.conf`**, with a `.bak` backup next to it:

```lua
dofile(os.getenv("HOME") .. "/.config/hypr/flow-lexa-binds.lua")   -- Lua config
source = ~/.config/hypr/flow-lexa-binds.conf                       # classic .conf
```

`./install.sh` asks before doing it when it runs in a terminal. With no terminal (CI, pipes) it does **not** touch your Hyprland config. `--sin-atajos` never does it; `--si-atajos` does it without asking. To undo: `flow-lexa atajos quitar` (removes the line and the file), or delete the line by hand.

## External dependencies

Install these on the host (`./install.sh` does it with pacman, apt, dnf or zypper unless you pass `--skip-system`; the module scripts only copy files to your HOME and install nothing else: no editor, browser, terminal, music player or office suite):

| Dependency | Why | How to get it |
|------------|-----|----------------|
| Hyprland (Wayland), optional | Full experience: hotkeys (F12, Copilot), window focus. Window control uses the Lua dispatchers (`hl.dsp.*`), so use a Hyprland release that supports the Lua config. Binds can be written in Lua or classic `.conf` (see "Hyprland shortcuts" below) | Your distro / [hyprland.org](https://hyprland.org) |
| Python 3.11+ | All scripts and the GTK app | Distro package `python` |
| PipeWire + WirePlumber | Mic / speakers | Distro `pipewire` stack |
| `wtype`, `wl-clipboard`, `jq`, `libnotify`, `zenity` | Typing, clipboard, JSON, notifications | Distro packages |
| GTK4, libadwaita, PyGObject, gtk4-layer-shell | flow-lexa UI + dictation pill | `gtk4` `libadwaita` `python-gobject` `gtk4-layer-shell` |
| `python-cairo` | PDF export in flow-lexa (GI cairo alone has no `PDFSurface`) | `pacman -S python-cairo` |
| `libcanberra`, `sound-theme-freedesktop`, `playerctl`, `grim`, `git`, `curl` | Sounds, media control, screenshots, tooling | Distro packages |
| `ydotool` (+ user in group `input`) | Hands / typing simulation | Distro package; `ydotool.service` needs the `input` group |
| `uv` | Creates the Piper venv (unless `LEXA_SKIP_PIPER=1`) | [astral.sh/uv](https://docs.astral.sh/uv/) or distro `uv` |
| hyprwhspr | Local / cloud STT for dictation | AUR: `paru -S hyprwhspr`, then `hyprwhspr setup` |
| Whisper / Parakeet (via hyprwhspr) or Groq Whisper | Speech-to-text | hyprwhspr config; optional `GROQ_API_KEY` |
| Piper (`piper-tts`) + voice models | Lexa spoken replies | `uv` + `voice/install.sh` (or set `LEXA_PIPER_PYTHON` / `LEXA_PIPER_DIR`) |
| AI provider key (your choice) | Agent / cleanup / summaries when local match fails | Suggested: Google Gemini ([free tier](https://aistudio.google.com/apikey)); then Claude ([console.anthropic.com](https://console.anthropic.com/)). Also OpenAI, OpenRouter, Ollama (local, no key). Pick it in Settings → Keys, or set `LEXA_IA_PROVEEDOR` + `LEXA_IA_KEY` in `~/.config/voz/.env` (an older `LEXA_ANTHROPIC_KEY` still works as Claude; never `ANTHROPIC_API_KEY`) |
| Google Calendar OAuth (optional) | flow-lexa calendar | `GCAL_CLIENT_ID` / `GCAL_CLIENT_SECRET` in `.env` |

Optional Python / system extras (each feature degrades gracefully if missing):

| Extra | Used for | How to get it |
|-------|----------|---------------|
| `vosk` + a model in `~/.local/share/lexa-escucha/modelo` | The always-on ear ("Lexa, …" without pressing F12), `voz-escucha` | `pip install vosk` (or `uv pip`), then download a small Spanish model from alphacephei.com/vosk/models |
| `numpy` (`python-numpy`) | The sphere / bar animations (`voz-esfera`, `barra/forma.py`) | Distro package |
| `evdev` (`python-evdev`) + user in group `input` | Closing panels when you type in another window | Distro package |
| `onnx_asr` / `onnxruntime` | Local transcription of call recordings. Not installed by this repo: they come from the Python venv of hyprwhspr (Parakeet/ONNX); Piper also uses `onnxruntime` from its own venv | Installed with hyprwhspr / `voice/install.sh` |
| A web browser | Opening pages and searches by voice. The shipped commands use LibreWolf; edit `~/.config/voz/comandos.txt` to use yours | Distro package |

## Configuration (`.env.example`)

API keys saved from the app (Settings → Keys) are stored encrypted in the system keyring; keys written by hand in `~/.config/voz/.env` (`LEXA_IA_PROVEEDOR` + `LEXA_IA_KEY`) move there the next time Lexa opens. Without a keyring they stay in that file, not encrypted. OAuth JSON lives under XDG data. See `.env.example`. Never commit a real `.env`.
