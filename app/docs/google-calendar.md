# Google Calendar para flow-lexa

OAuth de **app de escritorio** (loopback + PKCE). Lexa y el conector de Claude escriben en **el mismo** calendario. La app solo cachea. Sin paquetes nuevos.

## 1. Proyecto y API

1. Entrá a [Google Cloud Console](https://console.cloud.google.com/) con **tu** cuenta.
2. **Nuevo proyecto** → nombre `flow-lexa` → Crear.
3. Arriba, elegí ese proyecto.
4. **APIs y servicios → Biblioteca** → buscá **Google Calendar API** → **Habilitar**.

## 2. Pantalla de consentimiento

1. **APIs y servicios → Pantalla de consentimiento de OAuth**.
2. Usuario: **Externo** (o Interno si es Workspace).
3. Nombre de la app: `Lexa`. Correo de soporte: el tuyo.
4. **Ámbitos** → no hace falta cargarlos a mano: flow-lexa pide solo
   `calendar.events` y `calendar.calendarlist.readonly`.
5. **Usuarios de prueba** → **Agregar** → usuario de prueba = **tu misma cuenta de Gmail**.
   Sin eso, Google bloquea el login.
6. Guardá.

## 3. Credencial «App de escritorio»

1. **APIs y servicios → Credenciales → + Crear credenciales → ID de cliente de OAuth**.
2. Tipo: **Aplicación de escritorio** (Desktop).
3. Nombre: `flow-lexa`.
4. Crear. Copiá **ID de cliente** y **secreto de cliente**.

No subas esos valores al repo ni los pegues en el chat.

## 4. Pegarlos en Lexa

1. Abrí Lexa → **Ajustes** → **Google Calendar**.
2. Pegá `client_id` y `client_secret` → **Guardar credenciales**
   (van a `~/.local/share/flow-lexa/gcal/client.json`, permiso `600`).
3. **Entrar** (o `flow-lexa cal login`): se abre el navegador, aceptás, volvés.
4. Por defecto Lexa **solo** usa el calendario principal. Activá otros con los interruptores. Elegí el de **escritura**.

## 5. Uso diario (0 tokens)

```
flow-lexa cal hoy
flow-lexa cal manana
flow-lexa cal semana
flow-lexa cal proximo
flow-lexa cal buscar dentista
flow-lexa cal agregar "mañana a las 10 teléfono con el dentista"
flow-lexa cal agregar "Reunión" --inicio 2026-10-25T10:00:00 --duracion 60m --recordar 30m
flow-lexa cal mover ID --inicio 2026-10-25T11:00:00
flow-lexa cal editar ID --titulo "Otro" --lugar Meet
flow-lexa cal borrar ID          # pide s/N; --si salta
flow-lexa cal deshacer
flow-lexa cal logout
```

`--json` en listados. Borrar desde Lexa usa `voz-tarjeta confirmar`.

## Si falla

| Qué ves | Qué hacer |
|---|---|
| 403 / API apagada | Paso 1: Calendar API habilitada en **este** proyecto. |
| Acceso bloqueado | Paso 2: tu Gmail está en **usuarios de prueba**. |
| No hay internet | Lexa muestra la caché. |
| Token revocado | `flow-lexa cal login` de nuevo. |
