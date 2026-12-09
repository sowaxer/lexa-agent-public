# Convivencia: dictado · llamada · Lexa (F12)

Estado compartido: `$XDG_RUNTIME_DIR/lexa-modo-audio.json` (o `FLOW_LEXA_MODO_AUDIO`).
Módulo: `flow_lexa.modo_audio`. Locks por PID; si el proceso murió, se limpia solo.

## Reglas

| Situación | Qué pasa |
|-----------|----------|
| **Grabando llamada + Copilot** | Ambos OK. PipeWire permite varios lectores. La píldora muestra *Grabando · Dictando · m:ss*. |
| **Dictando + F12** | Lexa **espera** hasta 3 s a que termine el dictado. Si seguís dictando, avisa (*Estoy dictando…*) y **no arranca**. No corta el dictado (lo más natural). |
| **Grabando llamada + F12** | Lexa funciona. Los tramos de Lexa se **marcan** (`lexa_marcas` en el estado) para no contarlos como la otra persona en la transcripción. |
| **Dos dictados o dos grabaciones** | Imposible. Aviso amable, sin pisar la sesión activa. |
| **Proceso muerto** | `limpiar_muertos()` saca el modo si el PID no responde. |

## Un solo lugar de verdad

`modo_audio.resumen_ui()` alimenta la píldora (`pildora.texto_pildora`) y la app (`lexa.estado`). Misma frase: *Dictando*, *Grabando*, *Lexa escuchando/pensando/hablando*.

## Política F12 + dictado

`POLITICA_F12_CON_DICTADO = "esperar"` — elegida frente a “cortar con aviso” porque cortar Copilot a mitad de frase es peor UX; el script `voz` ya esperaba 3 s.
