# Contributing

Thanks for helping with Lexa. This file is short on purpose.

## Setup

```bash
git clone https://github.com/vurix-research/lexa-agent-public && cd lexa-agent-public
./install.sh --dry-run                # see what it would do
./install.sh --skip-system --lite     # app + dictation only, after installing the system packages (see docs/install.md)
lexa doctor                           # check the result
```

Fork the repo first if you want to open a pull request, and clone your fork instead.

## Before you open a pull request

- Run the tests that cover what you changed. How to run each suite, and what needs a display, is in [docs/development.md](docs/development.md). Some tests also need a microphone, a systemd user session or the network and will fail in a sandbox. Say so in the pull request instead of hiding it.
- Keep changes small and focused. One topic per pull request.
- Never commit secrets. Keys live in `~/.config/voz/.env`, which is gitignored. Use `.env.example` to document a new variable.
- Do not commit personal data: names, emails, account IDs, contact lists, audio, transcripts or model files.
- Match the style of the code around your change (naming, comment density). Text the user sees in the app goes through `app/flow_lexa/textos.py` and `textos_en.py`, so both languages stay in step. Folder and script names are Spanish and stay that way.

## Reporting bugs

Open an issue with your distro, your desktop (GNOME, KDE Plasma, Hyprland, …), the command you ran and the exact error. The output of `lexa doctor` helps. For security problems see [SECURITY.md](SECURITY.md).
