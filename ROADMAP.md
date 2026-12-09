# Roadmap

Goal: an open-source assistant that anyone on Linux can install and use, later Windows and macOS.

## Linux for everyone (in progress)

| # | Item | Why |
|---|---|---|
| 1 | **Global shortcuts through the XDG Desktop Portal** (GNOME, KDE, Hyprland), fallback to Hyprland binds | Today: Hyprland binds, GNOME custom shortcuts and KDE global shortcuts are written by the installer; other desktops add them by hand |
| 2 | **Built-in dictation:** record, transcribe, paste (portal RemoteDesktop, wtype or ydotool) | Removes the hyprwhspr requirement |
| 3 | **Local transcription** (Whisper on the computer) as an alternative to Groq | Free, private, no account |
| 4 | **Flatpak** (Flathub), plus AUR | One-click install on any distro |
| 5 | **More calendars:** CalDAV (Nextcloud, Fastmail, iCloud); read-only iCal links already work | Not everyone uses Google |

## Later: Windows and macOS

Split the app into a **core** (agenda, tasks, AI, transcription, storage) and a **platform layer** (shortcuts, paste, top bar, notifications). Each new system only needs its own platform layer. `lexa-agent-win` should share the core instead of being a separate copy.

## Done

- Faster page switching (lazy pages, less work on the GTK thread), opt-in timing log `FLOW_LEXA_PERF=1`.
- Cleaner visuals: lighter type, one selection marker, readable rows, no emojis.
- Spanish and English interface with a selector in Settings.
- Obsidian folder is configurable; nothing personal is hard-coded.
- First-run setup: language, API keys with a Test button, calendar, Obsidian, microphone test.
- Bring-your-own AI provider, none built in: Google Gemini (suggested), Claude, OpenAI, OpenRouter, Ollama and OpenAI-compatible servers.
- Lexa controls on the Lexa page: status, listening switch, Talk (F12), typed commands and written chat with an answer panel.
