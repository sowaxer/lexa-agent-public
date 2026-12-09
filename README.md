<p align="center">
  <img src="assets/lexa-nudo.png" alt="Lexa Agent" width="128">
</p>

<h1 align="center">Lexa Agent</h1>

<p align="center">
  <b>A voice assistant for the Linux desktop.</b><br>
  It types what you say, does what you ask and takes notes in your meetings.
</p>

<p align="center">
  <a href="https://github.com/sowaxer/lexa-agent-public/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/sowaxer/lexa-agent-public?label=release"></a>
  <a href="https://github.com/sowaxer/lexa-agent-public/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/sowaxer/lexa-agent-public/ci.yml?branch=main&label=CI"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

<p align="center">
  <a href="https://lexa-ai-agent.vercel.app">Website</a>
</p>

![Lexa Agent: home screen](docs/screenshots/home.webp)

Lexa runs on your computer, with your own API keys. There is no account, no server of ours and no telemetry. Everyday commands are handled by local rules and cost nothing; an AI model (the provider you choose) is only called when the local rules don't understand you, or when you ask for a summary.

## What it does

| | |
|---|---|
| **Dictation** | Hold the key, speak, release. Clean text appears where your cursor is, in any app. |
| **Voice commands** | Press <kbd>F12</kbd> and say it: open an app, search, add a task, check your agenda or the weather. Or just say "Lexa, …". |
| **Recordings** | Record a call or a class. You get the transcript, a summary, the tasks and the key points. |
| **Agenda** | Tasks and calendar in one place. Works offline, or synced with an iCal link or Google Calendar. |

<table>
  <tr>
    <td><img src="docs/screenshots/lexa.webp" alt="Lexa: commands and spending"></td>
    <td><img src="docs/screenshots/recordings.webp" alt="Recordings: transcript and summary"></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/agenda.webp" alt="Agenda: tasks"></td>
    <td><img src="docs/screenshots/dictation.webp" alt="Dictation history"></td>
  </tr>
</table>

<sub>Screenshots use demo data.</sub>

## Install

**Ubuntu, Linux Mint, Debian, Zorin, elementary OS:** download [`lexa.deb`](https://github.com/sowaxer/lexa-agent-public/releases/latest/download/lexa.deb), double-click it and choose **Install**.

**Fedora, openSUSE:** the same with [`lexa.rpm`](https://github.com/sowaxer/lexa-agent-public/releases/latest/download/lexa.rpm).

**Any distro, one command** (Arch and Manjaro get a pacman package and the `[lexa]` repository):

```bash
curl -fsSL https://github.com/sowaxer/lexa-agent-public/releases/latest/download/instalar.sh | bash
```

Then open **Lexa Agent** from your app menu. The first launch sets everything up. Updates arrive through your system's updater, and the app also tells you when a new version is out.

From source, flags, dependencies and uninstalling: [docs/install.md](docs/install.md).

## API keys

The app works without any key, and no AI provider is built in: you choose one. Each key you add in **Settings → API keys** turns on one part:

| Key | What it turns on |
|---|---|
| *None* | Local agenda and tasks, recordings, settings |
| An AI provider of your choice. Suggested: [Google Gemini](https://aistudio.google.com/apikey) (easiest, has a free tier), then Claude (simple, high quality). Also OpenAI, OpenRouter, any OpenAI-compatible server, or Ollama (local, free, no key) | <kbd>F12</kbd> commands, talk mode, summaries |
| [Groq](https://groq.com) (Whisper speech-to-text, not Grok) | Dictation and transcription of recordings |
| A calendar: iCal link or Google | Agenda synced with your calendar |

What can leave your computer, and when, is listed in [PRIVACY.md](PRIVACY.md).

## Desktops

| Desktop | Support |
|---|---|
| Hyprland | Everything: shortcuts set up for you, workspace commands, the floating bubble |
| GNOME, KDE Plasma, Cinnamon, XFCE, MATE, Budgie, Sway, COSMIC | Shortcuts set up for you |
| niri and others | Works; add the shortcuts by hand (`flow-lexa atajos instalar` prints them) |

Packages are built and tested in CI on Arch, Debian/Ubuntu, Fedora and openSUSE. <kbd>F12</kbd> and dictation need [hyprwhspr](https://github.com/goodroot/hyprwhspr) on any desktop; without it the app works and <kbd>F12</kbd> tells you how to install it.

## The `lexa` command

```bash
lexa                 # open the app
lexa doctor          # read-only diagnosis (--arreglar applies safe fixes, never sudo)
lexa config          # every path Lexa uses, without printing keys
lexa dictar test     # dictation self-test
lexa gasto           # AI spending this month
lexa --help          # everything else
```

## How it's built

| Folder | What's inside |
|---|---|
| [`app/`](app) | The desktop app (Python, GTK 4, libadwaita): agenda, recordings, dictation history, settings |
| [`voice/`](voice) | The voice assistant behind <kbd>F12</kbd>: local command rules, AI fallback, spoken replies (Piper) |
| [`dictation/`](dictation) | Dictation: hyprwhspr integration, text cleanup, the on-screen pill |
| [`service/`](service) | Shared helpers used by the app: AI spend log and weather |
| [`packaging/`](packaging) | `.deb`, `.rpm` and pacman packages, and the signed repositories |
| [`docs/`](docs) | Install guide, development notes, screenshots |

Speech-to-text runs through hyprwhspr (Whisper or Parakeet on your machine, or Groq). Lexa's voice is [Piper](https://github.com/rhasspy/piper). The always-on "Lexa, …" wake word uses [Vosk](https://alphacephei.com/vosk/). Your data lives in SQLite and plain files under your home folder.

## Contributing

Bug reports and pull requests are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/development.md](docs/development.md) (tests, layout, how a release is made). Security issues: [SECURITY.md](SECURITY.md). Where it's going: [ROADMAP.md](ROADMAP.md). What changed: [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE). Lexa is an independent project, not affiliated with any AI provider. **Recording people may require their consent by law**; see [LEGAL.md](LEGAL.md). Third-party software: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Made by Vurix Research.
