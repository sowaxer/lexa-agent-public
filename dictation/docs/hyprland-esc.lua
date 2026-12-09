-- Esc cancela el dictado SOLO mientras graba o transcribe.
-- Hyprland 0.56, config en Lua.
--
-- NO es obligatorio pegar esto. voz-indicador ya pone y saca un bindn transitorio:
--   hyprctl keyword bindn ", Escape, exec, ~/.local/bin/voz-indicador cancelar"
--   hyprctl keyword unbind ", Escape"
-- Eso no toca SUPER+Escape (hyprctl kill) ni CONTROL+SHIFT+Escape (btop).
--
-- Si keyword bindn no te funciona (Hyprland no acepta binds por hyprctl), pegá el
-- submap de abajo en ~/.config/hypr/config/binds.lua y agregá submap_universal = true
-- a las líneas YA existentes de Copilot (code:201), soltar y F12. No dupliques binds.
-- Después: hyprctl reload.
--
-- Un submap vacío se come TODAS las teclas. No hagas hyprctl dispatch submap dictado
-- si no pegaste el define_submap.

-- 1) En los binds que ya tenés de Copilot / F12, agregá { submap_universal = true }:
-- hl.bind(mainMod .. " + SHIFT + code:201", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/voz-indicador"), { submap_universal = true })
-- hl.bind("code:201", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/voz-indicador soltar"), { release = true, ignore_mods = true, submap_universal = true })
-- hl.bind("F12", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/voz --f12"), { submap_universal = true })
-- hl.bind("F12", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/voz-indicador soltar"), { release = true, submap_universal = true })

-- 2) Submap (solo si el bindn transitorio no anda). bindn = non_consuming:
hl.define_submap("dictado", "reset", function()
    hl.bind("Escape", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/voz-indicador cancelar"), { non_consuming = true })
end)
