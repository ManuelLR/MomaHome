# media

Downloads and local playback. Currently:

- **transmission** — BitTorrent client, web UI on `http://<MEDIA_BIND_IP>:9091`.
- **transmission-telegram-bot** — manages Transmission from Telegram
  ([pyed/transmission-telegram](https://github.com/pyed/transmission-telegram)).
- **minidlna** — DLNA server for the TV and other players at home. Status page
  on port 8200.

None of them goes through Traefik. From outside home, connect through WireGuard.

## Setup

1. Copy the env template and fill it in:

   ```bash
   cp .env.example .env && chmod 600 .env
   ```

2. Create the data directories. The bot always runs as uid 1000; MiniDLNA runs
   as `MEDIA_PUID:MEDIA_PGID` and cannot fix permissions itself. Keep them out
   of `MINIDLNA_MEDIA_DIR`, so that the DLNA container does not see them:

   ```bash
   sudo mkdir -p /data/media-config/{transmission,transmission-incomplete,transmission-telegram-bot,minidlna}
   sudo chown 1000:1000 /data/media-config/{transmission,transmission-incomplete,transmission-telegram-bot,minidlna}
   ```

3. Start it:

   ```bash
   docker compose up -d
   ```

4. Send `/help` to the bot. In a group, send `/notify on` there to get the
   notifications in it.

## Coming from the old containers

The old containers use the same names, so they have to be moved aside first.

1. See which host directories they use. Point `TRANSMISSION_CONFIG_DIR`,
   `TRANSMISSION_DOWNLOADS_DIR`, `TRANSMISSION_INCOMPLETE_DIR` and
   `MINIDLNA_MEDIA_DIR` to them:

   ```bash
   docker inspect transmission minidlna \
     -f '{{.Name}}{{range .Mounts}}{{"\n"}}  {{.Source}} -> {{.Destination}}{{end}}'
   ```

   The torrents remember the path **inside** the container. If Transmission has
   anything else in use (e.g. `/watch`), add
   that volume to `docker-compose.yml` with the same destination.

2. Stop and rename them, and copy the Transmission configuration (the new
   version rewrites it):

   ```bash
   for c in transmission transmission-telegram-bot minidlna; do
     docker update --restart=no $c && docker stop $c && docker rename $c $c-old
   done
   sudo cp -a <TRANSMISSION_CONFIG_DIR> <TRANSMISSION_CONFIG_DIR>.bak
   ```

3. If `/watch` is not used, set `"watch-dir-enabled": false` in `settings.json`
   while Transmission is stopped.

4. Start the new ones (see Setup) and check that the torrents are there.

If the old bot had usernames as masters, start the new one with
`TRANSMISSION_BOT_MASTERS=1`: it answers each person with their numeric ID.

To go back: `docker compose down`, restore the copy, and rename and start the
old containers (with `docker update --restart=unless-stopped`). Once everything works, delete them with `docker rm`.

## Notes

- **Peer port.** 51413 is not published because the router does not forward it.
  Downloads work, but nobody can start a connection to us, so sharing is slower.
- **Transmission login.** `USER` and `PASS` are written to `settings.json` on
  every start: change them in `.env`, not in the web UI.
- **Whitelists.** The image turns off `rpc-whitelist` and `rpc-host-whitelist` on
  every start; access is protected by the login and by `MEDIA_BIND_IP`.
- **Web UI.** Alternative themes (Combustion...) are no longer in the image: it
  uses the standard one.
- **The bot can delete downloads.** Only put trusted people in
  `TRANSMISSION_BOT_MASTERS`, by numeric ID.
- **DLNA has no login.** Anyone on the LAN can see what is in
  `MINIDLNA_MEDIA_DIR`. It is mounted read-only.
- **Updating.** Image tags are pinned; Renovate opens PRs for new versions.
