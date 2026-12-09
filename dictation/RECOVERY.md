# Restore hypr-dicta on a new machine

For CachyOS with Hyprland. Commands are for fish; paste them one at a time.

## 1. Clone and install

```
cd ~/hypr-dicta
./install.sh
```

It asks for your password (installs packages). If it says `hyprwhspr setup` is missing:

```
hyprwhspr setup
```

and then run `./install.sh` again.

If it printed Hyprland bind lines, paste them into `~/.config/hypr/config/binds.lua` and `hyprctl reload`.

## 2. Optional AI key (provider of your choice)

```
mkdir -p ~/.config/voz
printf 'LEXA_IA_PROVEEDOR=gemini\nLEXA_IA_KEY=%s\n' "$(wl-paste)" >> ~/.config/voz/.env
chmod 600 ~/.config/voz/.env
```

Use `LEXA_IA_PROVEEDOR` / `LEXA_IA_KEY` (`gemini` is only an example: `anthropic`, `openai`, `openrouter`, `ollama` work too; the older `LEXA_ANTHROPIC_KEY` still works as Claude) — never `ANTHROPIC_API_KEY`. One `.env` file; no legacy `*.key` files.

## 3. Test

Press **Copilot** and dictate a sentence. You should see **Grabando…** then the text pastes.

## If something fails

- Copilot does nothing: paste the bind lines from `install.sh` into `binds.lua`, then `hyprctl reload`.
- Esc does not cancel: no Hyprland edit required; `voz-indicador` adds a transient bindn. Optional persistent submap: paste `docs/hyprland-esc.lua` into `binds.lua`. Config: `DICTADO_MAX_SEGUNDOS`, `DICTADO_ESC`, `DICTADO_MANOS_LIBRES` in `~/.config/voz/config.txt`. Leave hyprwhspr `silence_timeout` at 0.
- It does not transcribe: `systemctl --user restart hyprwhspr`
- Echo-cancelled microphone: on the original notebook `install.sh` already copies it. By hand: `mkdir -p ~/.config/pipewire/pipewire.conf.d && cp config/pipewire/60-lexa-sin-eco.conf ~/.config/pipewire/pipewire.conf.d/`, then `systemctl --user restart pipewire` (audio cuts out for 2 s) and set "Micrófono sin eco (Lexa)" as the default (`wpctl status`; `wpctl set-default NÚMERO`).
