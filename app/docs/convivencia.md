# Sharing the microphone: dictation · call recording · Lexa (F12)

Shared state: `$XDG_RUNTIME_DIR/lexa-modo-audio.json` (or `FLOW_LEXA_MODO_AUDIO`).
Module: `flow_lexa.modo_audio`. Locks by PID; if the process died, the lock is cleaned up on its own.

## Rules

| Situation | What happens |
|-----------|--------------|
| **Recording a call + Copilot** | Both work. PipeWire allows several readers. The pill shows *Recording · Dictating · m:ss*. |
| **Dictating + F12** | Lexa **waits** up to 3 s for the dictation to end. If you keep dictating, it says so (*I'm dictating…*) and **does not start**. It never cuts the dictation (the most natural choice). |
| **Recording a call + F12** | Lexa works. Lexa's own stretches are **marked** (`lexa_marcas` in the state) so the transcript does not count them as the other person. |
| **Two dictations or two recordings** | Not possible. A friendly notice, without touching the active session. |
| **Dead process** | `limpiar_muertos()` clears the mode if the PID does not respond. |

## One source of truth

`modo_audio.resumen_ui()` feeds the pill (`pildora.texto_pildora`) and the app (`lexa.estado`). Same wording everywhere: *Dictating*, *Recording*, *Lexa listening/thinking/speaking*.

## F12 + dictation policy

`POLITICA_F12_CON_DICTADO = "esperar"` (wait). Chosen over "cut with a notice" because cutting Copilot mid-sentence is worse UX; the `voz` script already waited 3 s.
