# Restore Lexa on a new machine

For CachyOS with Hyprland. Commands are for fish; paste them one at a time.

## 1. Install hypr-dicta first

Lexa needs hypr-dicta (dictation, shared modules in `~/.local/bin`). Install that project and run its `./install.sh` before this one.

## 2. Clone Lexa

Replace `USUARIO` with your GitHub username (first: `sudo pacman -S github-cli` and `gh auth login`).

```
gh repo clone USUARIO/voz-lexa ~/voz-lexa
```

## 3. Install

```
cd ~/voz-lexa; ./install.sh
```

If it prints `primero instalá hypr-dicta`, go back to step 1.

It asks for your password (installs packages). Downloads the voices (~180 MB).

## 4. New AI key

Create a key with the provider you choose (suggested: Google Gemini, https://aistudio.google.com/apikey, free tier; or Claude, https://console.anthropic.com/). The old one is not stored anywhere, on purpose. Copy it and (use `anthropic`, `openai`, `openrouter`... instead of `gemini` for another provider):

```
printf 'LEXA_IA_PROVEEDOR=gemini\nLEXA_IA_KEY=%s\n' "$(wl-paste)" >> ~/.config/voz/.env; chmod 600 ~/.config/voz/.env
```

## 5. Contacts

One line per person, `nombre|mail`:

```
gnome-text-editor ~/.config/voz/contactos.txt
```

While you are there, set your search zone in `~/.config/voz/config.txt` (`ZONA=` line).

## 6. Test without the microphone

```
voz-test
```

Everything should end in OK.

## 7. Test with voice

Sign out and sign back in. Press **F12** and say: "abrí YouTube, Lexa".

## If something fails

- F12 does nothing: `hyprctl reload`. If it still fails, check that `~/.config/hypr/config/binds.lua` has the F12 line.
- Lexa does not speak: `systemctl --user status voz-hablar`
- It does not transcribe: `systemctl --user restart hyprwhspr` (hypr-dicta)
- Echo-cancelled microphone and pinned speakers: hypr-dicta installs those on the original notebook. See that project's RECOVERY.
- The display looks wrong: the monitor in `~/.config/hypr/config/variables.lua` is from another machine. The previous config was left next to it as `.bak-FECHA`.
- The rest of the manual steps are in `README.md`.
