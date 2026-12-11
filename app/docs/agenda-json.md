# agenda.json: events for Lexa

Another tool (a script or an AI agent) can write this file. Lexa reads it when it builds the **Today** agenda. No internet needed.

## Where

```
~/.local/share/flow-lexa/agenda.json
```

Recommended permissions: `600`. In tests, `FLOW_LEXA_AGENDA_JSON` overrides the path.

## Format

JSON with an `eventos` list. Each item:

| Field | Required | What it is |
|---|---|---|
| `titulo` | yes | Short title |
| `inicio` | yes | Date/time in **ISO 8601** |
| `fin` | no | ISO 8601. If missing: 1 h (or the next day for an all-day event) |
| `lugar` | no | Office, Meet, etc. |
| `enlace` | no | Meeting URL |

The aliases `title`/`start`/`end`/`location`/`url` and a bare array (without `{ "eventos": ... }`) are also accepted.

Example:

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
      "titulo": "Trip",
      "inicio": "2026-10-24",
      "fin": "2026-10-25",
      "lugar": ""
    }
  ]
}
```

- A date alone (`YYYY-MM-DD`) = **all day**.
- If the same event is also in the local `.ics` file or in the Google Calendar secret URL, Lexa shows it **only once** (same title and same start minute).

Do not put keys or tokens in this file. The secret iCal URL is pasted in **Settings** and stored separately (`ics.url`, mode 600).
