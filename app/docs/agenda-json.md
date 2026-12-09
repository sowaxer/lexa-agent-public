# agenda.json — eventos para Lexa

Otra herramienta (un script o un agente de IA) puede escribir este archivo. Lexa lo lee al armar la agenda de **Hoy**. No hace falta internet.

## Dónde

```
~/.local/share/flow-lexa/agenda.json
```

Permisos recomendados: `600`. En tests, `FLOW_LEXA_AGENDA_JSON` pisa la ruta.

## Formato

JSON con una lista `eventos`. Cada ítem:

| Campo | Obligatorio | Qué es |
|---|---|---|
| `titulo` | sí | Texto corto |
| `inicio` | sí | Fecha/hora en **ISO 8601** |
| `fin` | no | ISO 8601. Si falta: 1 h (o el día siguiente si es todo el día) |
| `lugar` | no | Oficina, Meet, etc. |
| `enlace` | no | URL de la reunión |

También se aceptan alias `title`/`start`/`end`/`location`/`url` y un array suelto (sin `{ "eventos": ... }`).

Ejemplo:

```json
{
  "eventos": [
    {
      "titulo": "Standup",
      "inicio": "2026-10-24T09:00:00-04:00",
      "fin": "2026-10-24T09:15:00-04:00",
      "lugar": "Meet",
      "enlace": "https://meet.google.com/xxx"
    },
    {
      "titulo": "Viaje",
      "inicio": "2026-10-24",
      "fin": "2026-10-25",
      "lugar": ""
    }
  ]
}
```

- Fecha sola (`YYYY-MM-DD`) = **todo el día**.
- Si el mismo evento está también en el `.ics` local o en la URL secreta de Google Calendar, Lexa lo muestra **una sola vez** (mismo título y mismo minuto de inicio).

No pongas claves ni tokens en este archivo. La URL secreta iCal se pega en **Ajustes** y se guarda aparte (`ics.url`, modo 600).
