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

2. Create the data directories. Settings and state live in `./data` (not in
   git). The bot always runs as uid 1000; MiniDLNA runs as
   `MEDIA_PUID:MEDIA_PGID` and cannot fix permissions itself:

   ```bash
   mkdir -p data/{transmission/config,transmission-telegram-bot,minidlna}
   sudo chown -R 1000:1000 data
   ```

   Also create `TRANSMISSION_INCOMPLETE_DIR`, with the same owner, somewhere the
   backups leave out: unfinished downloads are big and change all the time.

3. Start it:

   ```bash
   docker compose up -d
   ```

4. Send `/help` to the bot. In a group, send `/notify on` there to get the
   notifications in it.

## Coming from the old containers

The old containers use the same names, so they have to be moved aside first.

1. See which host directories they use, and point `TRANSMISSION_DOWNLOADS_DIR`
   and `MINIDLNA_MEDIA_DIR` to the same ones:

   ```bash
   docker inspect transmission minidlna \
     -f '{{.Name}}{{range .Mounts}}{{"\n"}}  {{.Source}} -> {{.Destination}}{{end}}'
   ```

   The torrents remember the path **inside** the container. If Transmission uses
   anything else (e.g. `/watch`), add that volume to `docker-compose.yml` with
   the same destination.

2. Stop and rename them:

   ```bash
   for c in transmission transmission-telegram-bot minidlna; do
     docker update --restart=no $c && docker stop $c && docker rename $c $c-old
   done
   ```

3. Copy the Transmission settings and unfinished downloads. The old directories
   are not touched, so they are the backup:

   ```bash
   sudo cp -a <old config dir>/. data/transmission/config/
   sudo cp -a <old incomplete dir>/. <TRANSMISSION_INCOMPLETE_DIR>/
   ```

   If `/watch` is not used, set `"watch-dir-enabled": false` in
   `data/transmission/config/settings.json` before starting.

4. Start the new ones (see Setup) and check that the torrents are there.

If the old bot had usernames as masters, start the new one with
`TRANSMISSION_BOT_MASTERS=1`: it answers each person with their numeric ID.

To go back: `docker compose down`, then rename the old containers back, start
them and run `docker update --restart=unless-stopped` on them. Once everything
works, delete them with `docker rm`.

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
