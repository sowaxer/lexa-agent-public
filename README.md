# Lexa Agent

A local voice assistant for the Linux desktop: dictation, voice commands and meeting notes.

[![Release](https://img.shields.io/github/v/release/vurix-research/lexa-agent-public?label=release)](https://github.com/vurix-research/lexa-agent-public/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-black)](LICENSE)

## Demo

<!-- assets/demo.webp -->

| | |
|---|---|
| **Dictation** | Hold the key, speak, release. The text appears where your cursor is, in any app. |
| **Voice commands** | Press <kbd>F12</kbd> or say "Lexa, ...": open an app, search, add a task, check your agenda or the weather. |
| **Recordings** | Record a call or a class and get the transcript, a summary, the tasks and the key points. |
| **Agenda** | Tasks and calendar in one place, offline or synced with an iCal link or Google Calendar. |

## Installation

**Ubuntu, Linux Mint, Debian, Zorin, elementary OS:** download [`lexa.deb`](https://github.com/vurix-research/lexa-agent-public/releases/latest/download/lexa.deb), double-click it and choose **Install**.

**Fedora, openSUSE:** download [`lexa.rpm`](https://github.com/vurix-research/lexa-agent-public/releases/latest/download/lexa.rpm) and do the same.

**Arch, Manjaro, EndeavourOS:**

```bash
curl -fsSL https://github.com/vurix-research/lexa-agent-public/releases/latest/download/instalar.sh | bash
```

This installs the pacman package and adds the signed `[lexa]` repository, so updates arrive with `pacman -Syu`.

Then open **Lexa Agent** from your app menu; the first launch walks you through setup. Installing from source, install flags and uninstalling: [docs/install.md](docs/install.md).

## Why it exists

Voice input on Linux is usually either a cloud service or a set of scripts to wire up by hand. Lexa is one app that types what you say in any program, runs everyday commands by voice and takes notes in your calls, and keeps your data on your computer.

## Privacy

Lexa runs on your computer. There is no account, no server of ours and no telemetry.

- Everyday commands are matched by local rules and use no AI at all.
- No AI provider is built in. You choose one (Gemini, Claude, OpenAI, OpenRouter, any OpenAI-compatible server) or run Ollama locally so nothing leaves the machine. It is only called when the local rules do not understand you or when you ask for a summary.
- Speech-to-text can run on your machine (Whisper or Parakeet through hyprwhspr) or through Groq if you add a key.
- Recordings, notes and settings stay under your home folder. API keys are stored encrypted in the system keyring.

Every case in which something can leave your computer is listed in [PRIVACY.md](PRIVACY.md).

## Requirements

- A Linux desktop on Wayland or X11.
- Python 3.11+, GTK 4 and libadwaita. The first launch installs the system packages that are missing.
- [hyprwhspr](https://github.com/goodroot/hyprwhspr) for dictation and <kbd>F12</kbd>. Without it the app still opens and tells you how to install it.
- Optional: an API key from the AI provider you choose, a Groq key for cloud speech-to-text, a calendar (iCal link or Google).

| Desktop | Support |
|---|---|
| Hyprland | Full: shortcuts set up for you, workspace commands, the floating bubble |
| GNOME, KDE Plasma, Cinnamon, Xfce, MATE, Budgie, Sway, COSMIC | Shortcuts set up for you |
| niri and others | Works; add the shortcuts by hand (`flow-lexa atajos instalar` prints them) |

Packages are built and tested in CI on Arch, Debian/Ubuntu, Fedora and openSUSE.

## Usage

Open **Lexa Agent**, add your keys in **Settings → API keys**, then hold the dictation key to type by voice or press <kbd>F12</kbd> to give a command.

```bash
lexa                 # open the app
lexa doctor          # read-only diagnosis (--arreglar applies safe fixes, never sudo)
lexa config          # every path Lexa uses, without printing keys
lexa dictar test     # dictation self-test
lexa gasto           # AI spending this month
lexa --help          # everything else
```

Development, tests and the release process: [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/development.md](docs/development.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE). Lexa is an independent project, not affiliated with any AI provider. Recording people may require their consent by law; see [LEGAL.md](LEGAL.md). Third-party software: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
