# flow-lexa from scripts and agents

Stable subcommands. JSON output. They do not open the window. Tasks with a due date can carry `calendar_event_id` (the id of the event you created in Google Calendar) so they are not duplicated.

```
flow-lexa --ayuda-cli
flow-lexa tareas --json
flow-lexa tareas --json --hoy
flow-lexa tareas --json --pendientes
flow-lexa tareas --json --hechas
flow-lexa tarea "Call the dentist" --vence 2026-10-28 --resp Me --prioridad alta
flow-lexa tarea "Meeting" --vence "2026-10-28 15:30"
flow-lexa tarea --id t:12 --cal-event evt_abc123
flow-lexa tarea --hecha t:12
flow-lexa tarea --hecha "milk"
flow-lexa tarea --posponer "milk"
flow-lexa tarea --borrar t:12
flow-lexa tareas --hablar
flow-lexa lista "shopping: milk, bread and eggs"
flow-lexa lista shopping --hablar
flow-lexa agenda --json
flow-lexa agenda --importar /tmp/eventos.json
flow-lexa hoy --json
flow-lexa tareas --exportar-ics /tmp/tareas.ics
flow-lexa cal hoy --json
flow-lexa cal agregar "Call the dentist" --inicio 2026-10-25T10:00:00 --duracion 60m
```

The command and option names are in Spanish (`tareas` = tasks, `tarea` = task, `lista` = list, `hoy` = today, `vence` = due, `hecha` = done, `posponer` = postpone, `borrar` = delete, `hablar` = speak, `importar` = import, `agregar` = add).

`tarea "text"` prints the uid it created (`t:12`). `--vence` is `YYYY-MM-DD` or `YYYY-MM-DD HH:MM`. Priority: `alta|media|baja` (high, medium, low; `media` = `normal`). `--borrar` moves the task to the trash (7 days). If the text matches several tasks, it lists the candidates and does nothing. `tareas --hablar` and `lista --hablar` build a short sentence for the voice.

`agenda --importar` validates and writes `~/.local/share/flow-lexa/agenda.json`: a list of `{titulo,inicio,fin,lugar,enlace}` (ISO 8601). See `docs/agenda-json.md`.

`tareas --exportar-ics` exports the tasks **with a due date** as VTODO and VEVENT.
