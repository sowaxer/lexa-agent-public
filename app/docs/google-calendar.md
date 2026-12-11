# Google Calendar for flow-lexa

OAuth as a **desktop app** (loopback + PKCE). Lexa and the Claude connector write to **the same** calendar. The app only keeps a cache. No new packages.

## 1. Project and API

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) with **your** account.
2. **New project** → name `flow-lexa` → Create.
3. At the top, select that project.
4. **APIs & Services → Library** → search **Google Calendar API** → **Enable**.

## 2. Consent screen

1. **APIs & Services → OAuth consent screen**.
2. User type: **External** (or Internal on Workspace).
3. App name: `Lexa`. Support email: yours.
4. **Scopes** → no need to add them by hand: flow-lexa only asks for
   `calendar.events` and `calendar.calendarlist.readonly`.
5. **Test users** → **Add** → test user = **your own Gmail account**.
   Without it, Google blocks the sign-in.
6. Save.

## 3. "Desktop app" credential

1. **APIs & Services → Credentials → + Create credentials → OAuth client ID**.
2. Type: **Desktop app**.
3. Name: `flow-lexa`.
4. Create. Copy the **Client ID** and the **Client secret**.

Do not commit those values to the repo or paste them in a chat.

## 4. Paste them in Lexa

1. Open Lexa → **Settings** → **Google Calendar**.
2. Paste `client_id` and `client_secret` → **Save credentials**
   (they go to `~/.local/share/flow-lexa/gcal/client.json`, mode `600`).
3. **Sign in** (or `flow-lexa cal login`): the browser opens, you accept, you come back.
4. By default Lexa uses **only** the primary calendar. Turn on others with the switches. Pick the one to **write** to.

## 5. Daily use (0 tokens)

```
flow-lexa cal hoy
flow-lexa cal manana
flow-lexa cal semana
flow-lexa cal proximo
flow-lexa cal buscar dentist
flow-lexa cal agregar "mañana a las 10 teléfono con el dentista"
flow-lexa cal agregar "Meeting" --inicio 2026-10-25T10:00:00 --duracion 60m --recordar 30m
flow-lexa cal mover ID --inicio 2026-10-25T11:00:00
flow-lexa cal editar ID --titulo "Other" --lugar Meet
flow-lexa cal borrar ID          # asks for confirmation; --si skips it
flow-lexa cal deshacer
flow-lexa cal logout
```

The subcommands are in Spanish: `hoy` today, `manana` tomorrow, `semana` week, `proximo` next, `buscar` search, `agregar` add, `mover` move, `editar` edit, `borrar` delete, `deshacer` undo. `cal agregar` with a single quoted sentence reads the date and time from Spanish text (example above: "tomorrow at 10, phone call with the dentist").

`--json` on listings. Deleting from Lexa uses `voz-tarjeta confirmar`.

## If something fails

| What you see | What to do |
|---|---|
| 403 / API disabled | Step 1: Calendar API enabled in **this** project. |
| Access blocked | Step 2: your Gmail is in **test users**. |
| No internet | Lexa shows the cache. |
| Token revoked | Run `flow-lexa cal login` again. |
