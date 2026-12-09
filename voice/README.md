# voice: the voice assistant

Press <kbd>F12</kbd>, say what you want, and Lexa does it: opens an app, searches the web, adds a task, checks your agenda, reads the weather, plays music. It can answer out loud. You can also say "Lexa, …" while the bubble is open.

Everyday commands run from a list of local rules and cost nothing. An AI model is only called when no rule matches, or for things like web search and talk mode. The commands that actually run always come from your rule list, never from the model.

## What it does

- **Voice commands.** <kbd>F12</kbd> is a toggle: press, speak, press again (or stop talking). Dictation records and transcribes it, and Lexa runs it. You don't have to say "Lexa".
- **Local rules.** `comandos.txt` maps phrases to shell commands. A match runs immediately. If nothing matches, the AI model gets the phrase; what it resolves is remembered in `aprendidas.txt`.
- **Spoken replies.** Local text-to-speech with Piper: Daniela (`es_AR`) for Spanish, Jenny (`en_GB`) for English.
- **Mail drafts.** Opens a Proton Mail draft in LibreWolf for a contact from `contactos.txt`. It never sends.
- **Documents.** A new LibreOffice Writer file in `~/Documents/Dictados`. It never overwrites one.
- **Hands.** Chained keyboard steps (`voz-manos`): open a new document, type, press shortcuts, then hand over to dictation.
- **Eyes.** Only when you ask ("look at the screen…", "click Download"): one screenshot of the active monitor goes to the AI, and Lexa answers aloud or moves the cursor and clicks. Risky clicks ask first. It refuses while a password manager is in focus.
- **Talk mode.** A short spoken conversation: "hablar con Lexa".
- **Agenda, search, media, reading aloud.** Agenda by voice (through `flow-lexa`), web search, play/pause/volume, read the selection.
- **The bubble.** A floating bubble (`voz-esfera`, `voz-isla`) listens for "Lexa, …" using [Vosk](https://alphacephei.com/vosk/) offline. It needs a small Vosk model in `~/.local/share/lexa-escucha/modelo`.

Commands are understood in Spanish and English; the default rule list is mostly Spanish.

## Requirements

- [hyprwhspr](https://github.com/goodroot/hyprwhspr) and the dictation module ([`dictation/`](../dictation)); <kbd>F12</kbd> uses its recording and transcription.
- Python, PipeWire, `wl-clipboard`, `jq`, `zenity`, `playerctl`, `uv` (for Piper). The main installer sets them up for your distro.
- LibreWolf and LibreOffice for the mail and document commands. The shipped rules open a browser through `voz-app`; edit `comandos.txt` to use yours.
- Optional: an AI key for unmatched phrases, search, talk mode and screen questions. You choose the provider; none is built in. Suggested: Google Gemini (easiest, free tier, key at https://aistudio.google.com/apikey), then Claude (simple, high quality). OpenAI, OpenRouter, OpenAI-compatible servers and Ollama (local, no key) are supported too (`LEXA_IA_PROVEEDOR`, `LEXA_IA_KEY`, `LEXA_IA_MODELO` in `~/.config/voz/.env`). An older `LEXA_ANTHROPIC_KEY` alone still works as Claude. You can also pick one in the app, under Settings → Keys. Server-side web search only works with Claude; other providers answer without it.

## Install

Use the installers in [docs/install.md](../docs/install.md). `voice/install.sh` works on its own, but dictation has to be installed first. It copies the scripts to `~/.local/bin`, copies the templates in `config/` to `~/.config/voz` without overwriting, sets up Piper and its voices, and installs the `voz-hablar` user service. Anything it replaces is saved as `.bak-DATE`.

By hand after installing:

- Put your contacts in `~/.config/voz/contactos.txt` (`name|email`) and your city in `config.txt` (`ZONA`, `LEXA_CIUDAD`).
- Sign in to the browser and mail account the commands use.
- The installer sets up <kbd>F12</kbd> for your desktop (`flow-lexa atajos instalar` runs it again; it prints the list if your desktop is unsupported). For what it touches on Hyprland, see [Hyprland shortcuts](../docs/install.md#hyprland-shortcuts-what-gets-touched).

## Commands

```bash
voz-test voice/config/pruebas.txt   # check the rules against example phrases (no network, no AI)
voz-charla "hola Lexa"                 # talk mode from a terminal (--reset clears history)
voz-modo-charla                        # talk mode by voice
voz-olvidar                            # forget the last phrase the AI taught Lexa
voz-aprender --migrar                  # copy old correcciones.txt into diccionario.txt
voz-modo-clase on|off                  # silent mode: no voice, no beeps
voz-memoria                            # show what Lexa remembers
lexa hablar "text"                     # the main command, from the lexa launcher
```

## Configuration

Files in `~/.config/voz/`. Examples are in `config/`.

| File | What it does |
|---|---|
| `comandos.txt` | `phrase1\|phrase2=shell command`. Placeholders: `{q}` search, `{n}` number, `{v}` volume, `{contacto}` `{asunto}` `{cuerpo}` `{texto}` |
| `diccionario.txt` | `misheard=correct`, shared with dictation |
| `aprendidas.txt` | Phrases the AI resolved (`voz-olvidar` deletes them) |
| `contactos.txt` | `name\|email`. The only source of recipient addresses |
| `config.txt` | Search zone, search limits, voice on/off, talk-mode limits |
| `.env` | AI keys and settings, mode 600 |

Some `config.txt` keys: `VOZ_HABLA` (Lexa speaks), `VOZ_CONFIRMA` (confirms actions aloud), `VOZ_ERRORES` (speaks errors), `CHARLA_TURNOS`, `CHARLA_MINUTOS`, `CHARLA_SILENCIO`. The comments in `config/config.txt.ejemplo` explain them all.

## What leaves your computer

The AI model only gets the phrase you said (and the zone from `config.txt` for searches). With the eyes, it also gets the one screenshot you asked for. Never your clipboard, files or audio. Spending is logged in `~/.local/share/lexa-bot/uso.jsonl` and shown by `lexa gasto`. See [PRIVACY.md](../PRIVACY.md).

## Layout

```
bin/       voz-* scripts and their Python modules
config/    templates copied to ~/.config/voz, and example phrases for the tests
install.sh
```

After installing: scripts in `~/.local/bin`, Piper in `~/.local/share/voz/piper`, user units in `~/.config/systemd/user/`.

## License

[MIT](../LICENSE)
