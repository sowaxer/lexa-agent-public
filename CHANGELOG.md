# Changelog

All notable changes are listed here. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); the project uses [SemVer](https://semver.org/). The root section covers the whole repository.

## [Unreleased]

## [1.7.2] - 2026-12-11

### Fixed
- The project moved to the `vurix-research` GitHub account. Download links, the one-line installer, the update check and the package repositories now use `github.com/vurix-research/lexa-agent-public` and `vurix-research.github.io/lexa-agent-public`. The one-line installer works again on Arch, Manjaro and EndeavourOS (it could not fetch the signing key).
- Installing this version switches apt, dnf/zypper and pacman to the new package address on its own. If your system updater can no longer reach the old address, install `lexa.deb` or `lexa.rpm` from this release once (Arch: run the one-line installer again).

## [1.7.1] - 2026-12-09

### Changed
- Call transcripts are no longer sent to your AI provider when a call ends. The call is saved transcribed and you tap "Summarize with Lexa" to send it. To get the old behaviour, turn on Settings → Recordings → "Summarize calls automatically".

### Fixed
- `PRIVACY.md` and the Privacy text in Settings now match what Lexa does: the screen thumbnail kept in RAM until you close the card, Groq in talk mode and for "Lexa …" phrases, the daily update check against GitHub, and call recordings not being deleted automatically.

## [1.7.0] - 2026-12-08

### Changed
- Folders renamed to English: `dicta/` → `dictation/`, `voz-lexa/` → `voice/`, `servicio/` → `service/`, `dictation/config/pastilla/` → `dictation/config/pill/`, `packaging/licencias/` → `packaging/licenses/`. Installed command names (`voz`, `voz-*`, `flow-lexa`, `lexa`) and your data folders do not change. If you installed from a git clone, run `./install.sh` again after updating.

## [1.6.6] - 2026-12-08

### Changed
- The public repository is English-only: Spanish docs, the Spanish legal section and the Spanish app history were removed or translated. The app itself still follows your system language (English or Spanish).
- The one-click installer (`instalar-lexa`) now speaks English unless the system is in Spanish. The shortcut is now `Install Lexa.desktop`.
- `uninstall.sh --purge` accepts `delete calls` as the confirmation (Spanish `borrar llamadas` still works).
- Download page, release titles and notes, and CI step names are in English. Releases are titled "Lexa Agent X.Y.Z".

## [1.6.5] - 2026-12-08

### Security
- API keys (AI provider, Groq, xAI) are now stored encrypted in the system keyring (Secret Service via libsecret: GNOME Keyring, KWallet, KeePassXC). Keys in plain text from older versions move there the first time Lexa opens, and are removed from `~/.config/voz/.env` (`~/.config/xai.env` is deleted). Without a keyring Lexa keeps working as before (plain text, `chmod 600`) and says so. `uninstall.sh` asks whether to delete the keys (`--borrar-claves` deletes them without asking); "Delete my data" with keys ticked also clears the keyring. New system dependency: libsecret. hyprwhspr's own copy of the Groq key stays in its file (hyprwhspr only reads files).

## [1.6.4] - 2026-12-08

### Changed
- New app icon and README logo: the violet knot on black replaces the white sphere.

## [1.6.3] - 2026-12-08

### Changed
- New package signing key `62B776C648B78D4FD892C2A25B6505C18F40D566` (repositories were rebuilt). If you installed an earlier version, reinstall once with the one-line installer so apt, dnf/zypper or pacman trust the new key.
- `install.sh --con-servicio` / `--sin-servicio` no longer do anything (the Discord service is gone).
- Provider tests now run in CI.

### Removed
- The Discord bot and its systemd units; `servicio/lexa_bot` keeps only the AI spend log and weather helpers.
- Unused files: `voz-probar-ordenes`, `lexa-abrir`, `barra/respaldo.sh`, `assets/esfera.svg`, `dicta/docs/hyprland-blur.lua`.

## [1.6.2] - 2026-12-08

### Changed
- No AI provider is built in anymore: Lexa is a shell and you choose yours in Settings → Keys. Suggested: Google Gemini (free tier) or Claude; OpenAI, OpenRouter, Ollama (local, no key) and OpenAI-compatible servers work the same. With nothing configured, AI features stay off with one clear message. Existing setups (`LEXA_IA_*` or the older `LEXA_ANTHROPIC_KEY`) keep working unchanged.
- Personal integrations now plug in through an optional local module (`voz_local`). Without it, pasting into a terminal always asks first and the mail menu shows "no mail connected".
- The Discord bot is no longer part of the public repository; `servicio/lexa_bot` keeps only the AI spend log and weather helpers the app uses.
- Install guide, privacy table and examples are provider-neutral.

## [1.6.1] - 2026-12-08

### Changed
- Public examples and tests use neutral data (a generic U.S. city instead of real places).
- `flow-lexa --ayuda-cli` prints the command-line reference for scripts and agents (`--ayuda-claude` still works).
- The Discord bot reads its token from `~/.config/voz/.env` and its allowlist from `LEXA_DISCORD_ACCESS`; its README is now in English.
- Personal example commands for specific AI apps were removed from `comandos-extra.txt.ejemplo`.

## [1.6.0] - 2026-12-08

### Changed
- The public repository is now `lexa-agent-public` (was `lexa-publico`). Package repositories move to the new GitHub Pages address; updating to 1.6.0 switches apt, dnf/zypper and pacman to the new address on its own. Old GitHub links keep redirecting.
- New README in English and Spanish, with current screenshots. Install details and development notes moved to `docs/`.
- `paquete/` is now `packaging/`.

## [1.5.5] - 2026-12-08

### Fixed
- Recordings: the "Record call" card was drawn crooked (its row sat higher than the card); it is now centered.
- Agenda: with a local calendar file (.ics) connected it said "No agenda connected yet." while showing the events; it now says "Agenda from a calendar file (read-only)".
- Settings → Voice & shortcuts: the task shortcuts "New task", "Search" and "Edit" showed up in Spanish in the English interface.

## [1.5.4] - 2026-12-08

### Fixed
- Typing on X11 (Cinnamon, MATE, Xfce...): capital letters outside ASCII (Ñ, Á, É, Í, Ó, Ú, Ü) came out lowercase because of an `xdotool type` quirk; they are now sent as `shift+<letter>`. Found testing 1.5.3 on Linux Mint X11.

## [1.5.3] - 2026-12-08

Full audit before going public: bugs, security, other desktops and the interface.

### Security
- The installer only types your password into sudo's own prompt (before, any prompt that mentioned "password", such as git's, could receive it). Git can no longer ask for credentials during install.
- Files with API keys, the calendar link and Lexa's private history are created private (600, folder 700) from the start; before, they were readable by other local users for a moment, and some under `~/.cache/voz` stayed readable.
- «Look at the screen» refuses outside Hyprland instead of capturing without checking for private windows.
- The app updater only accepts https or local sources; the CI publishing job only runs on `main`; CI runs with read-only permissions.
- `barra.log` rotates at 1 MB and no longer stores full meeting links.

### Fixed
- Calendar: viewing another month no longer wipes today's cached events; more than 250 events per range are fetched; Undo «create» no longer hides an event that is still in Google.
- Spending chart: past days were counted twice.
- Dates: «11:60», «a las 99» no longer crash; «12:30am» is half past midnight.
- Tasks: «every month» from the 31st keeps the 31st; the .ics export includes all tasks (not just 200) and events have a real end time; a shortcut already in use can't be assigned twice; Lexa's fixed shortcuts can't be reused.
- Two notes with the same title in the same minute no longer overwrite each other; concurrent writes to keys and the dictation engine config no longer lose changes.
- Outside Hyprland: «open X and open Y» opens both; copy, paste and typing work on X11 (Mint, XFCE, MATE) and GNOME Wayland; media keys use playerctl; missing tools show a clear message instead of failing silently.
- The bar's control thread survives errors; an X11 error no longer closes the bubble.
- Installer: waits for apt/zypper locks on freshly installed systems; clear message when sudo is missing (Debian) or the root password is needed (openSUSE); works with wget when curl is missing; `$USER` unset no longer aborts the end.
- Uninstall no longer leaves the dictation engine pointing to a deleted script, and lists (or with `--purge` removes) everything Lexa installed.
- Updating no longer re-adds shortcuts you removed.
- Discord bot: no endless restart loop when the token is missing; the installer creates its venv.

### Changed
- Interface: readable search highlights, danger colors and chart labels in the dark theme; notifications, dialogs, the sidebar, Agenda and Recordings fit small windows; English labels where Spanish text was hard-coded; scroll position kept when ticking a task.
- `dicta` and `voz-lexa` ship the same `voz-tarjeta` and `voz-indicador` (a test keeps them identical).
- Authorship: Vurix Research.

### Removed
- Home: the «What do you want to do?» block (Dictate / Record a note / Talk to Lexa); its buttons were unreadable in the dark theme.

## [1.5.2] - 2026-12-07

### Changed
- Settings › API keys: the AI provider selector now comes before the key field; the Groq block explains what it is (Groq, not Grok, free plan) and has a «Get a key» link; a line says what Lexa can do without an AI key.

## [1.5.1] - 2026-12-07

### Added
- Arch, Manjaro and EndeavourOS: signed pacman repository (`[lexa]`) and `lexa` package. The one-command installer now uses it, and updates arrive with `pacman -Syu`.

### Verified
- `instalar.sh` on a clean Fedora 45: installs the `.rpm` and registers the signed repo.

## [1.5.0] - 2026-12-07

### Added
- One-command install for any Linux: `curl -fsSL …/releases/latest/download/instalar.sh | bash` (apt → `.deb`, dnf/zypper → `.rpm`, others → `install.sh`).
- Home screen with three modes: Dictate, Record a note, Talk to Lexa.
- Settings › Keys: optional premium voice (xAI «Eve») with key, test and switch; off = local Piper voice. Also in the first-run guide.
- Change the Lexa key and the dictation key on any desktop (GNOME, KDE, Cinnamon, Hyprland…), from Settings or the first-run guide (new step «Your keys», scrollable on short screens). Lexa ships no keys: everyone brings their own (Groq, AI, xAI).

### Fixed
- Settings › Calendar: the «Connect» text no longer gets cut off or overlapped in a narrow window.

## [1.4.1] - 2026-12-07

### Added
- AppStream metainfo (`ar.lexa.flow`) in `lexa.deb` and `lexa.rpm`: App Center, GNOME Software and Discover show the name, description and icon of Lexa.

## [1.4.0] - 2026-12-07

### Added
- Install with a double click: `lexa.deb` (Ubuntu, Mint, Debian, Zorin, elementary) and `lexa.rpm` (Fedora, openSUSE). The package brings its own signed repository (like Chrome), so new versions arrive through the system updater. Built by `paquete/armar.sh`, published by `.github/workflows/publicar.yml` (GitHub Pages `apt/` and `rpm/` + fixed links `releases/latest/download/lexa.deb|rpm`).
- `lexa-iniciar` (the "Lexa" menu entry of the package): first run installs Lexa for the user with `instalar-lexa` from the local tarball; later it updates from the package when it is newer, then opens Lexa. The menu entry uses the same file name as the per-user one (`flow-lexa.desktop`), so there are never two "Lexa" icons.
- Update button / notice: when the system package is newer than the installed Lexa (`/usr/share/lexa`, `LEXA_PAQUETE_DIR` for tests), Lexa offers it and updates from it without internet; if GitHub has a newer one, that wins.

### Fixed
- `instalar-lexa` without curl (wget fallback): `file://` sources now work (wget does not understand them; copied with `cp`).
- Fedora with the Lexa repository added: `dnf info` (run as the user to check packages) waited forever on an invisible "import key?" question and the install hung at step 1; it now answers no on its own (`--assumeno`, stdin from `/dev/null`).
- KDE on Fedora: the "Installing Lexa…" bar never moved nor closed (Fedora ships `qdbus-qt6`, not `qdbus6`); it now finds `qdbus-qt6` and `/usr/lib64/qt6/bin/qdbus`, and closes the window anyway at the end.

### Fixed (tested on real VMs: Ubuntu 26.04 GNOME and Fedora 45 KDE Plasma)
- Ubuntu/Debian in a non-English locale: the installer read the translated `apt-cache policy` output and installed no system package at all; it now runs it with `LC_ALL=C`.
- Python 3.15 (Fedora 45): `piper-tts` cannot install (`onnxruntime` has no cp315 wheels) and the whole install stopped. Piper now uses a Python 3.10–3.14 (an installed `python3.1x`, or 3.13 downloaded by `uv`); if there is none it keeps going without Piper and says so.
- The launcher and the autostart entry use the absolute path of `flow-lexa`: right after installing, `~/.local/bin` is not on the session PATH on Ubuntu/Debian and "Lexa Agent" was hidden from the app search.
- hyprwhspr installed with its official installer (non-Arch, `~/.local/share/hyprwhspr`) is now triggered by F12 and dictation (its launcher or `hyprwhspr record toggle`); before, only the AUR path under `/usr/lib/hyprwhspr` worked.
- F12 without hyprwhspr shows a system notification with the install command instead of doing nothing.
- gtk4-layer-shell is found in `/usr/lib64` (Fedora, openSUSE) and `/usr/lib/<arch>-linux-gnu` (Debian, Ubuntu), not only `/usr/lib`.
- Installer texts follow the desktop (Hyprland, GNOME, KDE, others) and print the full path of `lexa doctor` when `~/.local/bin` is not on the PATH yet; `lexa doctor` also looks in `~/.local/bin` and checks the real Piper venv.
- Reinstalling no longer leaves `voz-indicador.bak-*` / `voz-tarjeta.bak-*` in `~/.local/bin`: backups go to `~/.cache/lexa-backup-DATE/`.

### Added
- KDE Plasma: the installer adds Lexa's 4 shortcuts as global shortcuts (hidden `net.local.lexa-N.desktop` + kglobalaccel over D-Bus), like GNOME; they work from the next login. `flow-lexa atajos quitar` removes them.
- Single installer: root `install.sh` runs the common checks once and calls the module installers (`LEXA_DESDE_RAIZ=1`); flags `--dry-run`, `--lite`, `--sin-servicio` / `--con-servicio`, `--skip-system`, `--help`. It backs up what it overwrites in `~/.local/bin` to `~/.cache/lexa-backup-DATE/`, links `~/.local/bin/lexa` to `bin/lexa` and creates `~/.config/lexa` -> `~/.config/voz` only when `~/.config/lexa` does not exist (data never moves). Module `install.sh` scripts still work standalone; `LEXA_SKIP_SYSTEMD=1` skips systemd calls (tests).
- Optional desktop bar: `./install.sh --con-barra` links `voz-barra` and `voz-barra-ctl` into `~/.local/bin` (warns if `gtk4-layer-shell` or numpy are missing); without the flag it is not installed and `lexa doctor` does not check it. `uninstall.sh` removes the links only if they point to this repo.
- Root `uninstall.sh` (`--dry-run`, `--purge`) merging `app/uninstall.sh`: removes commands, app, shortcuts and Lexa units; never touches `~/.config/voz`.
- README presents one product, Lexa, with one command (`lexa`, `lexa doctor`, `lexa config`, ...); module READMEs shortened and pointing to it.
- Anthropic web search (`web_search_20250305`) in `voz_llm` / `voz-buscar` / `voz-charla` / lexa-bot; `$10/1000` searches in `precios.json`; `LEXA_WEB_MAX_USES`; personal-data block. Level-0 weather via Open-Meteo (`voz-clima`, `LEXA_CIUDAD`, `LEXA_CLIMA_UNIDAD`) survives API budget cut.
- `PRIVACY.md`: what is sent to Anthropic, Groq, Google and the optional providers, what is stored locally and how to opt out.
- Settings > Privacy: "Borrar mis datos" button.
- Lexa page: living sphere (follows the cursor, breathes, ripples while listening), animated bars with count-up, staggered order rows; all honour reduced motion.
- Layered, blue-tinted card shadows.
- Single-step `install.sh` (`--skip-system`, `--lite`).
- Root MIT license, contributing guide, security policy, issue and pull request templates, CI workflow.
- White glass sphere logo and "Lexa Agent" launcher entry.
- `voz-lexa/config/comandos.txt.ejemplo`: generic command template; the installer copies it to `~/.config/voz/comandos.txt` when missing. `servicio/install.sh` installs the systemd units with the real path of the clone.

### Changed
- `./install.sh --lite` now means app + dictation only (before: it only skipped the Piper/Whisper downloads). The Discord service is optional and not installed by default.
- Anthropic Claude is now the default AI provider across dicta, flow-lexa and docs (Google Gemini stays available as an optional provider): `LEXA_ANTHROPIC_KEY` in `~/.config/voz/.env` (never `ANTHROPIC_API_KEY`), Haiku 5.5 by default / Sonnet 5.5 for vision, spend in `~/.local/share/lexa-bot/uso.jsonl` against monthly `LEXA_BOT_BUDGET_USD` (60). Shared client: `voz-lexa/bin/voz_llm.py` + `servicio/lexa_bot/gasto.py`. Legacy daily spend file is migrated once into `uso.jsonl`.
- Secrets are read from `~/.config/voz/.env`. Personal accounts, names, cities and the author's `comandos.txt` were removed from the shipped files (the personal `comandos.txt` is now git-ignored).
- Design mockups, planning notes and reference screenshots were removed from the repository.
- README documents external dependencies and how to run the GTK tests headless.

### Fixed
- `dicta/install.sh` aborted on machines that already had the matching sound card.

## App (flow-lexa) before 1.4.0

The desktop app had its own version numbers until the repository was unified in 1.4.0.

- **App 1.2.0** (2026-11-01): "Read my day" also reads mail and headlines (cached for 2 hours); Lexa remembers facts from chat, viewable and deletable in Settings › Privacy; keys are masked before any text is sent to an AI provider.
- **App 1.1.0** (2026-10-24): direct Google Calendar (desktop OAuth with PKCE, events scope only), `flow-lexa cal` CLI, local date parser, Calendar screen, daily summary, export of snippets and styles for dictation, global shortcut to start and stop call recording.
- **App 1.0.0** (2026-10-24): first version. GTK 4 + libadwaita dashboard (Home, Lexa, Calls, History, Dictionary, Snippets, Styles, Trash, Settings), call notetaker with two PipeWire tracks and local transcription, floating pill with a consent notice (recording never starts on its own), Ctrl+K palette, soft-delete trash with undo, local agenda and tasks, user-level installer.
