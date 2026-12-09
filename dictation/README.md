# dictation: dictation

Hold a key, speak, release. Clean text is pasted where your cursor is, in any app. A small pill shows while it records.

Recording and transcription are done by [hyprwhspr](https://github.com/goodroot/hyprwhspr) (Whisper or Parakeet on your machine, or Groq). This folder adds what happens around it: cleaning the text, snippets, voice editing, command mode, history and stats.

Most cleanup is local and costs nothing. An AI model (Claude Haiku by default, through `voice/bin/voz_llm.py`) polishes punctuation and tone only when a key is set, the monthly budget allows it, and the dictation is long enough (`DICTADO_IA_DESDE`). Without internet, a key or budget, a local cleanup still pastes tidy text: your dictionary, no "eh/um", capitals, ¿ ¡ and a final period.

## What it does

- **Dictation.** Tap to start and tap again to stop, or hold the key and release to paste (600 ms by default). Double-tap starts a hands-free session. Esc cancels while recording or transcribing. A recording stops by itself after 300 seconds.
- **Cleanup.** Removes filler words, fixes accents and punctuation, and adapts the tone to the focused app (mail, chat, terminal, code).
- **Snippets.** A trigger or "pegá …" / "insertá …" expands a text you defined, locally.
- **Voice editing.** Right after a paste (same window, under 2 minutes) you can say "borrá eso" / "scratch that", delete the last sentence or word, or ask for a new line. "Cambiá X por Y" is local if X is in the last paste.
- **Command mode.** Select text, press the shortcut and say what to do with it: make it more formal, translate, summarize, fix spelling. The result replaces the selection. One AI call.
- **History and stats.** The last 500 dictations, plus words per day, minutes saved and streak. Nothing leaves your machine.
- **Recovery.** `voz-recuperar` re-transcribes one of your last three dictations if one got lost. They are kept in RAM for 30 minutes.

## Shortcuts

| Shortcut | What it does |
|---|---|
| Copilot key (or Super+Alt+D if you have none) | Dictate |
| Super+Shift+H | Last dictations |
| Super+Shift+C | Command mode |

The installer sets them up for your desktop. See [docs/install.md](../docs/install.md#hyprland-shortcuts-what-gets-touched) for what it touches on Hyprland, and `flow-lexa atajos instalar` to run it again.

## Install

Use the installers in [docs/install.md](../docs/install.md); `./install.sh --lite` installs the app and dictation only. `dictation/install.sh` works on its own: it copies the scripts to `~/.local/bin`, copies the templates in `config/` to `~/.config/voz` without overwriting existing files, and saves anything it replaces as `.bak-DATE`. It does not touch your Hyprland binds.

You need hyprwhspr and run its `hyprwhspr setup` once to download a model. `voz-hyprwhspr-config` merges Lexa's keys into your hyprwhspr `config.json` without overwriting your own, and makes a backup first.

An AI key is optional: pick a provider (suggested: Google Gemini, free tier; then Claude) with `LEXA_IA_PROVEEDOR` + `LEXA_IA_KEY` in `~/.config/voz/.env` (mode 600), or in the app under Settings → Keys. An older `LEXA_ANTHROPIC_KEY` still works as Claude.

## Commands

```bash
voz-gasto                    # AI spending this month vs the budget
voz-historial                # recent dictations, pick one to copy (--pegar types it)
voz-comando                  # command mode (needs a selection)
voz-recuperar [N]            # recover a lost dictation (1 = the last one)
voz-sincronizar-diccionario  # copy your dictionary into hyprwhspr word_overrides
voz-estadisticas             # dictation stats (--json for scripts)
voz-panel                    # local stats page in your browser
voz-test-dictado             # dictation self-test, no APIs
```

`lexa dictar test`, `lexa gasto`, `lexa estadisticas` and `lexa diccionario sync` run the same scripts.

## Configuration

Files in `~/.config/voz/`. Examples are in `config/`.

| File | What it does |
|---|---|
| `config.txt` | Settings (below) |
| `diccionario.txt` | `misheard=correct`, your vocabulary |
| `snippets.txt` | `trigger\|alias=expansion` |
| `estilos.txt` | `class:` / `title:` pattern → `mail`, `chat`, `terminal`, `codigo`, `normal` |
| `edicion.txt` | Phrases for voice editing |
| `.env` | `LEXA_IA_PROVEEDOR`, `LEXA_IA_KEY`, `LEXA_BOT_BUDGET_USD` (monthly budget, default 60) |

The app also exports your text shortcuts and styles to `~/.local/share/flow-lexa/export/{snippets,estilos}.json`; dictation reads them first.

Settings in `config.txt`:

| Key | Default | Meaning |
|---|---|---|
| `DICTADO_INDICADOR` | on | Show "Grabando…" / "Procesando…"; `0` turns it off |
| `DICTADO_IDIOMA` | `auto` | `auto`, `es` or `en` |
| `DICTADO_EDICION` | `on` | Voice editing; `off` pastes those phrases as text |
| `DICTADO_MANTENER_MS` | 600 | Hold at least this long to paste on release; `0` = tap only |
| `DICTADO_MAX_SEGUNDOS` | 300 | Stops by itself; `0` = no limit |
| `DICTADO_ESC` | 1 | Esc cancels; `0` turns it off |
| `DICTADO_MANOS_LIBRES` | 1 | Double-tap for hands-free; `0` turns it off |
| `DICTADO_DOBLE_MS` | 400 | Double-tap window |
| `DICTADO_IA_DESDE` | 10 | Dictations up to this many words are cleaned locally; `0` = always use AI |
| `DICTADO_RESPALDO` | 1 | Keep audio of the last dictations in RAM for `voz-recuperar`; `0` = don't |

## What leaves your computer

The audio goes wherever hyprwhspr sends it: nowhere if you use a local model, Groq if you chose Groq. The AI model only gets the dictated phrase, never your clipboard, screen, files or audio. Short dictations skip it. History (`~/.local/state/voz/historial.jsonl`) and stats stay on disk with mode 600; stats store a word count, not text.

## Layout

```
bin/       scripts (voz-ia, voz-indicador, voz_dictado.py, …)
config/    templates copied to ~/.config/voz
docs/      Hyprland blur and Esc rules
install.sh
```

## License

[MIT](../LICENSE)
