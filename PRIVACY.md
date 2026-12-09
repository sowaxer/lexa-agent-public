# Privacy

Lexa Agent is designed to keep personal data on your machine. This page lists what can leave the computer when you enable cloud features.

## What can be sent

| Feature | Provider | What is sent | When |
|---------|----------|--------------|------|
| Dictation cleanup | Your chosen AI provider (e.g. Google Gemini, Claude, OpenAI, OpenRouter, or Ollama on your own machine) | Dictated text | When the cleanup step runs (`voz-ia`) |
| Lexa orders (F12) | Your chosen AI provider | The text of what you said | Only when local rules do not understand the phrase |
| Search, talk mode, edit, agenda by voice | Your chosen AI provider (a fast model for short phrases, a stronger one for hard search/vision) | The text of your request (+ the provider's server-side web search, only available with Claude, when needed) | Only when you ask; personal data (calendar/mail/tasks/expenses/notes/contacts, emails, keys, long numbers) is never sent to web search |
| Weather (level 0) | Open-Meteo | City name (geocoding) and the resulting coordinates (forecast); no personal data | Local script; no LLM; works even if API budget is exhausted |
| Automatic location (optional) | ipapi.co | Your public IP address | Only if you set `LEXA_UBICACION_AUTO=1`; off by default |
| Headlines ("Today" panel) | news.google.com (RSS) | A plain HTTPS request (your IP, no account, no personal text) | When the panel fetches headlines |
| Your AI provider (you choose; none is built in) | Google Gemini (suggested, has a free tier), Claude (Anthropic), OpenAI, OpenRouter, an OpenAI-compatible server, or Ollama (runs locally: nothing leaves your machine) | The text described in the rows above, to the one provider you picked | Only after you pick a provider in Settings and add its key (Ollama needs none). With no provider set, nothing is sent |
| Spoken voice "Eve" (optional) | xAI (`api.x.ai`) | The text to be spoken | Only if you enable the xAI voice with your own key |
| "Look at the screen" | Your chosen AI provider (vision model) | One screenshot (JPEG) | Only on request; skipped if a password manager or Chrome is in view. A small thumbnail is kept in `$XDG_RUNTIME_DIR/voz` (RAM, `chmod 600`) while the result card is open and deleted when you close it; nothing is written to your home folder |
| Call notes and summaries | Your chosen AI provider | The call **transcript text** and your notes (never raw audio) | When you tap "Summarize with Lexa". If you turn on Settings → Recordings → "Summarize calls automatically" (off by default), it is sent as soon as the call ends |
| Cloud speech-to-text | Groq (optional) | Audio for Whisper | When hyprwhspr uses the REST backend for dictation, and, if you added a Groq key, in talk mode and for phrases starting with "Lexa" while the bubble is open |
| Calendar | Google Calendar | Event titles/times via OAuth | When you connect Calendar |
| Update check | GitHub (`raw.githubusercontent.com`) | A plain HTTPS request for the `VERSION` file (your IP, no personal data) | A few seconds after Lexa opens and at most once every 24 hours; on by default, turn it off in Settings → General. Nothing is downloaded until you tap "Update" |

Local scripts handle everyday commands with **0 tokens**. The AI provider you choose is a fallback for phrases the local match does not cover, and for cleanup/summaries you request. Lexa has no built-in provider and never picks one for you.

## What stays local

- Audio recordings of calls (both sides, `yo.wav` and `otra.wav`) and dictation (unless you enable cloud STT). Call recordings are not deleted automatically: delete them from the app or with "Borrar mis datos"
- Contacts, learned phrases, SQLite, notes in your Obsidian folder
- API keys (AI provider, Groq, xAI) are stored **encrypted in your system keyring** (Secret Service: GNOME Keyring, KWallet, KeePassXC), unlocked with your login, and never in a file. Keys saved in plain text by older versions move to the keyring the first time you open Lexa, and are removed from the file. Non-secret settings (`LEXA_IA_PROVEEDOR`, model, budget) stay in `~/.config/voz/.env` (`chmod 600`). An older `LEXA_ANTHROPIC_KEY` still works as Claude; `ANTHROPIC_API_KEY` is never read.
- **No keyring** (for example, Linux without a desktop or without gnome-keyring/KWallet): Lexa keeps working and stores the keys **not encrypted** in `~/.config/voz/.env` and `~/.config/xai.env` (`chmod 600`, readable only by your user), and tells you so in the app.
- Dictation with Groq: hyprwhspr, the separate dictation program, keeps its own copy of the Groq key in `~/.local/share/hyprwhspr/credentials` (`chmod 600`, not encrypted; hyprwhspr can only read it that way). Google Calendar tokens stay in `~/.local/share/flow-lexa/gcal/` (`chmod 600`).
- Spend log: `~/.local/share/lexa-bot/uso.jsonl` (tokens/USD vs monthly budget `LEXA_BOT_BUDGET_USD`, default 60)

## Opt out / delete

- **Stop cloud use:** delete your keys (Settings → Privacy → "Borrar mis datos" with keys ticked, or remove the «Lexa: …» entries in your password manager such as Seahorse or KWallet). Without an AI provider key (`LEXA_IA_KEY`, or the older `LEXA_ANTHROPIC_KEY`) and with no local Ollama chosen, nothing is sent to an AI provider; without a Groq key use a local dictation backend.
- **Uninstall:** `./uninstall.sh` asks whether to delete your API keys too (default: keep them; `--borrar-claves` deletes them without asking).
- **Delete local data:** Settings → Privacy → "Borrar mis datos", or remove `~/.local/share/flow-lexa`, `~/.local/share/lexa-bot`, and `~/.local/state/voz` yourself.
- Logs do not print API keys or full request bodies.

The AI provider you choose (Google, Anthropic, OpenAI, OpenRouter, ...), Groq, Google, xAI, ipapi.co and Open-Meteo apply their own terms and privacy policies to what you send them. Check them before using your own keys.

## No telemetry

The authors run no server and receive nothing: no analytics, crash reports or accounts. Only the providers you configure with your own keys (table above) receive data.

## Recording other people

Audio of calls and dictation can contain other people's voices and personal data. Tell them and get consent where the law requires it. See `LEGAL.md`.
