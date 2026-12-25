# wg-easy

WireGuard VPN to reach home from outside, with a web panel to add, disable,
expire and delete clients and show their QR codes. Replaces
[`../wireguard`](../wireguard) (linuxserver), which stays in the repo as a way
back until the migration has settled.

- **Only 51820/udp faces the internet**, and the host's kernel handles it: what
  keeps that door safe is updating the host's kernel **and rebooting**.
- **The panel is LAN/WireGuard only, permanently.** Whoever enters it can give
  themselves access to home. Use a long password and 2FA.
- **Keys are stored in plain text** in `WG_EASY_DATA_DIR`. Anyone with a key, a
  `.conf` or a QR gets in: treat them as passwords.
- `hooks/firewall.sh` has the network rules and explains each one.

## Migration from linuxserver/wireguard

Phones keep their current profile: server keys, client keys and addresses are
imported. Do it **from home**, not through the VPN, with a phone at hand to test
on mobile data.

### 1. Prepare (the VPN keeps working)

1. Load the kernel modules now and on every boot. The container is not allowed
   to do it, and without them the VPN does not start:

   ```sh
   printf 'wireguard\niptable_nat\niptable_filter\n' | sudo tee /etc/modules-load.d/wireguard.conf
   sudo modprobe -a wireguard iptable_nat iptable_filter && echo OK
   ```

   Stop here if it does not print `OK`.
2. `cp .env.example .env` and fill it in. Create the data folder, which must be
   empty: `sudo install -d -m 700 /data/wg-easy` (your `WG_EASY_DATA_DIR`).
3. Check that no Docker network uses `172.21.0.0/16`:

   ```sh
   docker network inspect $(docker network ls -q) -f '{{.Name}} {{range .IPAM.Config}}{{.Subnet}}{{end}}'
   ```
4. Convert the current configuration, leaving out devices you no longer use
   (`--skip` takes the name without `peer_`):

   ```sh
   sudo python3 linuxserver_to_wgeasy.py ../wireguard/config -o wg0.json --skip oldphone
   ```

   It lists what it will import. Devices already removed from `PEERS` are
   reported and never imported. The file belongs to root: copy it to the
   computer with the browser by a safe route (`scp`, not a chat).

### 2. Switch (the VPN is down for a few minutes)

1. `(cd ../wireguard && docker compose down)`. Its `config/` folder is not
   touched.
2. `docker compose up -d`
3. Open `https://<WG_EASY_EXTERNAL_DOMAIN>` **straight away**: until the
   administrator exists, anyone on the LAN can claim the panel. Create it,
   answer that you already have a configuration, and upload `wg0.json`.
4. In the admin panel:
   - **Config**: set *Host* to the public name of the VPN (`WIREGUARD_DOMAIN` in
     `../wireguard/.env`). The import leaves it empty and new QRs would not work.
   - **Hooks**: replace the whole *PostUp* with `sh /hooks/firewall.sh up` and
     the whole *PostDown* with `sh /hooks/firewall.sh down`.
5. `docker compose up -d --force-recreate`. **Required**: the import only
   takes effect after a restart.

### 3. Check

- `docker compose exec wg-easy wg show wg0`: the imported clients, port 51820.
- `docker compose exec wg-easy iptables -S`: the two `DROP` rules come before
  the `ACCEPT` ones.
- A phone on mobile data with its old profile: a website and a home service.
- Turn on 2FA in the panel (Account).
- Delete every copy of `wg0.json`.

### Way back

```sh
docker compose down && (cd ../wireguard && docker compose up -d)
```

Clients created meanwhile in wg-easy will not work there, and devices deleted
in wg-easy **get their access back**. After a few weeks without problems, delete
`../wireguard` with its `config/`: it still holds every key.

## Two profiles per phone

- **completo**: the imported client. All traffic goes through home; for public
  Wi-Fi.
- **casa**: only home traffic, for daily use. Create a client (for example
  `manuel-casa`), edit its *Allowed IPs* to `192.168.200.0/24` and
  `10.13.13.0/24`, and scan its QR. Leave its DNS as it is.

Only one is active at a time. The *Allowed IPs* of a client are what its phone
sends through the VPN, not a restriction: a "casa" client can be edited on the
phone to send everything.

## Lost phone or old device

Disable or delete **all** its clients (`casa` and `completo`): access is cut at
once. For guests, set an expiry date when creating the client.
