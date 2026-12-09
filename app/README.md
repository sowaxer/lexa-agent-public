# app: the Lexa desktop app

The window you open from your app menu (**Lexa Agent**). It is a Python package, `flow_lexa`, built with GTK 4 and libadwaita. It holds your agenda, records calls and classes, shows your dictation history and lets you change settings. It reads the files that dictation ([`dictation/`](../dictation)) and the voice assistant ([`voice/`](../voice)) write; it does not replace them.

![Home](../docs/screenshots/home.webp)

## Pages

| Page | What's there |
|---|---|
| Home | Today's briefing: agenda, tasks, a spending line, dictation streak and word counts |
| Agenda | Tasks and calendar. A dated task can also be a calendar event |
| Recordings | Record your mic and the system audio, read the transcript, summarize it, export it |
| Dictation | History, dictionary, text shortcuts and styles |
| Lexa | Voice assistant status, talk mode, commands, AI spending, shortcut list |
| Settings | System status, API keys, calendar, privacy, trash |

![Lexa page](../docs/screenshots/lexa.webp)

Inside the app: <kbd>Ctrl</kbd>+<kbd>K</kbd> command palette, <kbd>Ctrl</kbd>+<kbd>N</kbd> quick note, <kbd>Ctrl</kbd>+<kbd>Z</kbd> undo a delete, <kbd>Ctrl</kbd>+<kbd>F</kbd> search, <kbd>Ctrl</kbd>+<kbd>L</kbd> go to the Lexa page and focus its input.

The interface is in English or Spanish (you pick it on first launch; otherwise it follows your system language). Voice commands and quick task entry understand Spanish only.

## Install

Use the installers described in [docs/install.md](../docs/install.md); they also install the system packages. `app/install.sh` works on its own if you already have the dependencies:

```bash
./install.sh                 # copy to ~/.local/share/flow-lexa-app
./install.sh --link          # link this checkout instead (development)
./install.sh --autostart     # also start with your session
```

It creates `~/.local/bin/flow-lexa`, the icon and the menu entry. It reports missing dependencies but installs nothing.

Dependencies: Python 3.11+, GTK 4, libadwaita, PyGObject, `gtk4-layer-shell` (the floating recording pill), `pw-record` from PipeWire (recording) and `wl-copy` from `wl-clipboard` (copy). Package names per distro are in `lib/paquetes.sh`.

To remove the app: `./uninstall.sh`. It keeps your recordings and database. `./uninstall.sh --purge` also deletes `~/.local/share/flow-lexa/` after you type `delete calls`. It never touches dictation history or `~/.config/voz`.

## Command line

`lexa` and `flow-lexa` take the same app commands. Command names are in Spanish.

```bash
flow-lexa --version
flow-lexa                       # open the window
flow-lexa --smoke               # open and close; exit 0 if it works
flow-lexa hoy                   # today's briefing as text (--json for scripts)
flow-lexa tareas --hoy          # list tasks (--json, --hablar)
flow-lexa tarea "call dentist" --vence 2026-10-28 --prioridad alta
flow-lexa tarea --hecha "dentist"
flow-lexa lista "compras: leche, pan y huevos"
flow-lexa recordar "water" --en 30m
flow-lexa cal hoy               # calendar events
flow-lexa nota "idea"           # note to the Inbox of your Obsidian folder
flow-lexa grabar                # start recording; flow-lexa detener stops it
flow-lexa grabacion             # toggle recording, no window (bind it to a shortcut)
flow-lexa --background          # reminders and morning briefing, no window
flow-lexa --ayuda-cli        # short cheat-sheet for scripts and agents
lexa doctor                     # read-only diagnosis
lexa config                     # every path in use, without keys
```

Recording never starts by itself. Only one recording runs at a time, and it won't start while you are dictating.

## Recording and consent

The pill reminds you to tell the other person you are recording. In many places every participant has to agree before you record. That is your responsibility; see [LEGAL.md](../LEGAL.md).

## Optional pieces

- **Obsidian folder:** choose it in Settings → General. Until you do, the Obsidian options are hidden and nothing is written outside the app's own data.
- **API keys** (Settings → API keys, none required): an AI provider of your choice (suggested: Gemini, then Claude; also OpenAI, OpenRouter or Ollama) for summaries, chat and fallback answers; Groq for transcription; Google Calendar with your own OAuth client, see [docs/google-calendar.md](docs/google-calendar.md).
- **Dictation and shortcuts:** need [hyprwhspr](https://github.com/goodroot/hyprwhspr). Without it the app still works as agenda, recorder and notes.

## What leaves your computer

| Data | Leaves? |
|---|---|
| Call audio | No. Local disk only |
| Call transcript | Only when you ask for a summary: the text goes to your AI provider |
| Google Calendar | Sync with your own Google project, if you connect it |
| Phrases Lexa doesn't understand | The text of the phrase goes to your AI provider. Never clipboard, screen, files or audio |
| Dictation | The app uploads nothing. hyprwhspr may send audio to Groq, depending on its own config |

Keys live in `~/.config/voz/.env` (mode 600). The full list is in [PRIVACY.md](../PRIVACY.md).

## Where the data lives

| What | Where |
|---|---|
| The installed app | `~/.local/share/flow-lexa-app/` |
| Recordings, database, trash, calendar tokens | `~/.local/share/flow-lexa/` (`llamadas/`, `flow-lexa.db`, `papelera/`, `gcal/`) |
| Text shortcuts and styles shared with dictation | `~/.local/share/flow-lexa/export/{snippets,estilos}.json` |
| Dictation history (read only) | `~/.local/state/voz/historial.jsonl` |
| hyprwhspr config | `~/.config/hyprwhspr/config.json` |
| Keys and Lexa config | `~/.config/voz/` |
| AI spending (read only) | `~/.local/share/lexa-bot/uso.jsonl` |

`lexa config` prints the real paths on your machine. The `FLOW_LEXA_*` variables that override them are listed in `flow_lexa/paths.py`.

## Troubleshooting

| Symptom | Check |
|---|---|
| `flow-lexa: command not found` | `~/.local/bin` in your `PATH`; log out and back in |
| The window doesn't open | `flow-lexa --smoke`, then `lexa doctor` |
| No pill while recording | `gtk4-layer-shell` installed |
| Recording fails | PipeWire and `pw-record`; maybe dictation is already recording |
| Copy does nothing | `wl-clipboard` installed |
| A message about a missing key | Add it in Settings → API keys, or in `~/.config/voz/.env` |

## Layout

```
bin/flow-lexa      launcher
flow_lexa/         the Python package (UI and logic)
data/              menu entry and icons
tests/             test suite (fake data, no network)
docs/              Google Calendar, agenda JSON, coexistence, command-line (JSON) reference
install.sh         user install, no sudo
uninstall.sh
```

Tests: see [docs/development.md](../docs/development.md).

## License

[MIT](../LICENSE)
