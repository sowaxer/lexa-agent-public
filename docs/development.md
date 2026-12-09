# Development

See also [CONTRIBUTING.md](../CONTRIBUTING.md).

## Verify

First: `lexa doctor` (read-only diagnosis). Then the suites:

```bash
# The tests live in the repo (the installer does not copy them to ~/.local/bin) and test the repo's scripts.
export LEXA_AGENT_ROOT="$PWD"

# Dicta (no mic, no AI-provider network)
dictation/bin/voz-test-dictado
dictation/bin/voz-test-ia

# Lexa (no mic; uses the repo's example commands)
voice/bin/voz-test voice/config/pruebas.txt
voice/bin/voz-test-accion
voice/bin/voz-test-charla
# Other: voz-test-flow, voz-test-agenda, voz-test-manos, voz-test-encadenados, …

# App
python3 app/tests/run.py
```

The GTK suite needs a display. On a desktop session Wayland or X11 is enough. On a VM, CI or any headless host use a virtual display, otherwise `Gtk.Widget.measure` can crash with exit 139 (an environment issue, not a failed assertion):

```bash
sudo pacman -S --needed xorg-server-xvfb python-cairo ttf-dejavu
xvfb-run -a env GSK_RENDERER=cairo GDK_BACKEND=x11 python3 app/tests/run.py
```

Each suite prints its own `N/N OK` (or exits non-zero). For the app, `python3 app/tests/run.py` runs everything in one process; if a test leaks state into the next, run each module in its own process: `uv run --with pytest pytest app/tests/test_X.py`. Some tests need a display, a microphone, a systemd user session or the network; on a headless or sandboxed machine those fail for environmental reasons, not code ones. Missing hyprwhspr, Piper voices or API keys are external; install scripts print `FALTA …` for those. See `CONTRIBUTING.md` for the full list of suites.

## Layout

```
app/          desktop app, Python package flow_lexa (GTK 4 + libadwaita); tests in app/tests
voice/     voice assistant: voz-* scripts in bin/, example commands in config/
dictation/        dictation: hyprwhspr hooks, text cleanup, the on-screen pill
service/     shared helpers (lexa_bot: AI spend log, weather)
packaging/    .deb / .rpm / pacman builders and the signed repositories
lib/          shell helpers shared by the installers (package names per distro)
bin/lexa      the single entry point installed to ~/.local/bin
docs/         install guide, this file, screenshots
```

Folder names are English (`app`, `dictation`, `voice`, `service`). Many script names keep their original Spanish prefix (`voz-*` = voice); they are installed command names, so they stay.

## Releases

1. Bump `VERSION` and add an entry at the top of `CHANGELOG.md`.
2. Push to `main`. The **CI** workflow runs shellcheck, the packaging test and the test suites on Arch, Debian/Ubuntu, Fedora and openSUSE.
3. The **Publish packages** workflow builds `lexa.deb`, `lexa.rpm`, the pacman package and `instalar.sh`, signs the apt/rpm/pacman repositories, publishes them to GitHub Pages and creates the `vX.Y.Z` release.

Installed copies pick the new version up through the system updater (packages) or the app's own update button.
