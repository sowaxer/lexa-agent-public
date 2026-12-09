# flow-lexa desde scripts y agentes

Subcomandos estables. Salida JSON. No abras la ventana. Tareas con vencimiento pueden llevar `calendar_event_id` (el id del evento que vos creaste en Google Calendar) para no duplicar.

```
flow-lexa --ayuda-cli
flow-lexa tareas --json
flow-lexa tareas --json --hoy
flow-lexa tareas --json --pendientes
flow-lexa tareas --json --hechas
flow-lexa tarea "Llamar al dentista" --vence 2026-10-28 --resp Yo --prioridad alta
flow-lexa tarea "Reunión" --vence "2026-10-28 15:30"
flow-lexa tarea --id t:12 --cal-event evt_abc123
flow-lexa tarea --hecha t:12
flow-lexa tarea --hecha "la de la leche"
flow-lexa tarea --posponer "la de la leche"
flow-lexa tarea --borrar t:12
flow-lexa tareas --hablar
flow-lexa lista "compras: leche, pan y huevos"
flow-lexa lista compras --hablar
flow-lexa agenda --json
flow-lexa agenda --importar /tmp/eventos.json
flow-lexa hoy --json
flow-lexa tareas --exportar-ics /tmp/tareas.ics
flow-lexa cal hoy --json
flow-lexa cal agregar "Teléfono con el dentista" --inicio 2026-10-25T10:00:00 --duracion 60m
```

`tarea "texto"` imprime el uid creado (`t:12`). `--vence` es `AAAA-MM-DD` o `AAAA-MM-DD HH:MM`. Prioridad: `alta|media|baja` (`media` = `normal`). `--borrar` va a la papelera (7 días). Si el texto coincide con varias tareas, lista candidatas y no actúa. `tareas --hablar` y `lista --hablar` arman una frase corta para voz.

`agenda --importar` valida y escribe `~/.local/share/flow-lexa/agenda.json`: lista de `{titulo,inicio,fin,lugar,enlace}` (ISO 8601). Ver `docs/agenda-json.md`.

`tareas --exportar-ics` exporta las tareas **con vencimiento** como VTODO y VEVENT.
