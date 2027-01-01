# pets → Home Assistant (EinVault)

One-tap **pee / poop** logs for the dog from a native phone button, for both of
us (Android + iOS), so logging doesn't mean opening the web while walking.

```
native button (HA Companion app) ─► script.perro_pipi / script.perro_caca
   ─► script.perro_registrar_bano (who pressed? context.user_id → person)
   ─► rest_command.einvault_<pee|poop>_<manolo|monica>
   ─► EinVault  POST /api/quick-logs/<id>/execute   (that person's token)
```

Why through HA and not the phone straight to EinVault: EinVault is **LAN-only**
(Traefik `ipAllowList`, see `pets/docker-compose.yml`), so on the street a
direct call needs WireGuard up. HA is already reachable from outside
(`momahome_url`) and runs `network_mode: host` on woody, so it reaches EinVault
through the LAN route, as galley does.

## What this package creates

| File | Domain | Entities |
|------|--------|----------|
| `script.yaml` | `script` | `script.perro_pipi`, `script.perro_caca` (the buttons), `script.perro_registrar_bano` (the logic) |
| `rest_command.yaml` | `rest_command` | `einvault_{pee,poop}_{manolo,monica}` |
| `input_datetime.yaml` | `input_datetime` | `input_datetime.perro_ultimo_pipi`, `input_datetime.perro_ultima_caca` |

- **Multi-user:** the Companion app calls HA with the logged-in HA user, so
  `context.user_id` tells who pressed. It's matched against the `user_id` of
  `person.manolo` / `person.monica` and that person's token is used, so the log
  is theirs in EinVault. Unknown user → nothing is logged.
- **Feedback on failure:** if EinVault doesn't answer `201`, a persistent
  notification "🐶 Fallo al registrar en EinVault" appears in HA (it is
  dismissed on the next successful log). Each success goes to the logbook.
- **Quick logs** (and not `POST /api/logs`) because the quick log already holds
  the dog, type and subtype, so no companion id or payload lives in git and the
  call has no body. HA can't template `!secret`, hence one command per person
  and action.

## One-time setup

### 1. EinVault (each of us, with our own account)
1. **Settings → Quick logs**: make sure there is a *Pipí* (bathroom → pee) and
   a *Caca* (bathroom → poop) quick log for the dog.
2. **Settings → API tokens**: create a token, access **write-only** is enough.
   Copy it (it is shown only once). If the option is missing, an admin enables
   API access for that user in Admin → Users → Manage.
3. Get the quick-log ids with that token, from the LAN:

   ```bash
   curl -s https://<einvault-domain>/api/quick-logs \
     -H "Authorization: Bearer <token>" | jq '.quickLogs[] | {id, name}'
   ```

   (Or use the Try-It panel at `https://<einvault-domain>/api/docs`.)

### 2. Secrets
Add to `config/secrets.yaml` (placeholders in `secrets.example.yaml`):

```yaml
einvault_quicklog_pee_manolo_url:  https://<einvault-domain>/api/quick-logs/<id>/execute
einvault_quicklog_poop_manolo_url: https://<einvault-domain>/api/quick-logs/<id>/execute
einvault_quicklog_pee_monica_url:  https://<einvault-domain>/api/quick-logs/<id>/execute
einvault_quicklog_poop_monica_url: https://<einvault-domain>/api/quick-logs/<id>/execute
einvault_token_manolo: "Bearer <token>"
einvault_token_monica: "Bearer <token>"
```

The token goes **with** the `Bearer ` prefix (it's the whole header value).

### 3. Restart and test
Symlinks under `__auto_generated-config/{rest_command,script,input_datetime}/pets.yaml`
are already committed (or regenerate with `scripts/HA_generate_real_config.sh`).
Check config, restart HA, then run `script.perro_pipi` **from the Companion app
logged in as yourself** (e.g. a dashboard button) and check the entry in
EinVault. Running it from Developer Tools works too, as long as you're logged
in with your own user.

## Phone buttons

Both apps must be logged in with **each person's own HA user** (that's what
makes it multi-user).

### Android (HA Companion app)
- **Quick Settings tile** (the pull-down panel, next to Bluetooth): Settings →
  Companion app → **Manage tiles** → pick a free tile → entity
  `script.perro_pipi`, label "Pipí", icon `mdi:water`. Repeat with
  `script.perro_caca`. Then edit the Quick Settings panel on the phone and drag
  both tiles in. Turn on the tile's vibrate option, if offered, to feel that it
  was sent.
- Optional: a home-screen **entity/button widget**, or a **Wear OS** tile.

### iOS (HA Companion app)
- **Control Center** (iOS 18+): edit Control Center → add control → *Home
  Assistant* → **Script** → `script.perro_pipi`; again for `script.perro_caca`.
  The same controls can go on the **Lock Screen** (bottom buttons) and on the
  **Action button** (iPhone 15 Pro and later: Settings → Action Button →
  Controls).
- Alternative: **Shortcuts** app → action *Home Assistant → Run script* →
  assign it to the Action button or Back Tap.
- Optional: a Home/Lock Screen **widget**, or **Apple Watch** actions.

## Notes
- **Timestamp** = when EinVault receives the call (quick-log `execute` without
  `loggedAt`). Fine for one-tap use; if the phone is offline the app fails the
  call rather than queuing it, so check the failure notification.
- **Rate limit:** EinVault allows 30 API requests/min per client IP (HA's IP
  here), far above this use.
- **Meals** are left out for now: they need more data (amount). A later step
  could be a script with fields, asked from the dashboard.
