#!/usr/bin/env python3
"""Convert a linuxserver/wireguard config folder into a wg-easy v14 backup
(wg0.json), which the wg-easy v15 setup wizard can import. Keys and client IPs
are kept, so phones do not need a new QR.

    python3 linuxserver_to_wgeasy.py ./config -o ./wg0.json [--skip NAME ...]

wg0.conf decides which peers are active: linuxserver keeps the folder of peers
that were removed from PEERS, and importing those would give them access again.

The output holds every private key: it is created with mode 0600, never
overwrites a file, and must be deleted after the import. Keys are never printed.
Python 3.8+, standard library only. Read-only on the source folder.
"""
import argparse
import base64
import binascii
import datetime
import ipaddress
import json
import os
import re
import sys

# wg-easy writes "PresharedKey = <value>" for every peer and wg rejects an empty
# value. An all-zero key is WireGuard's own definition of "no preshared key".
NO_PSK = base64.b64encode(bytes(32)).decode()


class ConfigError(Exception):
    pass


def warn(msg):
    print(f"WARNING: {msg}", file=sys.stderr)


def raw_key(value, what):
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raw = b""
    if len(raw) != 32 or base64.b64encode(raw).decode() != value:
        raise ConfigError(f"{what}: not a valid WireGuard key (value not shown)")
    return raw


def public_from_private(private, what):
    """X25519 with the base point (RFC 7748), to check that key pairs match."""
    p = 2**255 - 19
    k = bytearray(raw_key(private, what))
    k[0] &= 248
    k[31] = (k[31] & 127) | 64
    k = int.from_bytes(k, "little")
    x2, z2, x3, z3, swap = 1, 0, 9, 1, 0
    for t in reversed(range(255)):
        bit = (k >> t) & 1
        if swap ^ bit:
            x2, x3, z2, z3 = x3, x2, z3, z2
        swap = bit
        a, b, c, d = x2 + z2, x2 - z2, x3 + z3, x3 - z3
        da, cb, aa, bb = d * a % p, c * b % p, a * a % p, b * b % p
        e = aa - bb
        x3, z3 = (da + cb) ** 2 % p, 9 * (da - cb) ** 2 % p
        x2, z2 = aa * bb % p, e * (aa + 121665 * e) % p
    if swap:
        x2, z2 = x3, z3
    return base64.b64encode((x2 * pow(z2, p - 2, p) % p).to_bytes(32, "little")).decode()


def read_text(path, required=True):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        if required:
            raise ConfigError(f"missing file: {path}") from None
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"cannot read {path}: {type(exc).__name__}") from None


def read_key(path, required=True):
    text = read_text(path, required)
    if text is None:
        return None
    if not text.strip():
        raise ConfigError(f"empty key file: {path}")
    raw_key(text.strip(), path)
    return text.strip()


def parse_conf(path):
    """[(section, {lowercase key: value})]; repeated keys are joined with commas."""
    sections = []
    for number, line in enumerate(read_text(path).splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            sections.append((line[1:-1].strip().lower(), {}))
            continue
        key, sep, value = line.partition("=")
        if not sep or not sections:
            raise ConfigError(f"{path}, line {number}: not understood")
        values, key = sections[-1][1], key.strip().lower()
        values[key] = f"{values[key]},{value.strip()}" if key in values else value.strip()
    return sections


def section(sections, name, path):
    found = [values for kind, values in sections if kind == name]
    if len(found) != 1:
        raise ConfigError(f"{path}: expected one [{name.capitalize()}], found {len(found)}")
    return found[0]


def networks(value, what):
    try:
        return [ipaddress.ip_interface(v.strip()) for v in value.split(",") if v.strip()]
    except ValueError:
        raise ConfigError(f"{what}: invalid address") from None


def single_ipv4(value, what):
    found = [n.ip for n in networks(value, what) if n.version == 4]
    if len(found) != 1:
        raise ConfigError(f"{what}: expected one IPv4 address, found {len(found)}")
    return found[0]


def load_folders(config):
    """Public key -> peer data, for every peer folder that has a public key."""
    folders = {}
    for entry in sorted(os.listdir(config)):
        path = os.path.join(config, entry)
        if not os.path.isdir(path) or not re.fullmatch(r"peer(_.+|\d+)", entry):
            continue
        name = entry[5:] if entry.startswith("peer_") else entry
        conf_path = os.path.join(path, f"{entry}.conf")
        folder = {"name": name, "path": path, "id": entry, "conf": conf_path}
        public = read_key(os.path.join(path, f"publickey-{entry}"), required=False)
        if public is None:
            private = read_key(os.path.join(path, f"privatekey-{entry}"), required=False)
            if private is None:
                warn(f"{path}: no key files, folder ignored")
                continue
            public = public_from_private(private, path)
        if public in folders:
            raise ConfigError(f"{path} and {folders[public]['path']} have the same key")
        folders[public] = folder
    return folders


def convert_peer(number, live, folder, server_public, subnet):
    name, entry, conf_path = folder["name"], folder["id"], folder["conf"]
    public = live["publickey"]
    private = read_key(os.path.join(folder["path"], f"privatekey-{entry}"))
    if public_from_private(private, entry) != public:
        raise ConfigError(f"{name}: private key does not match the public key in wg0.conf")

    allowed = networks(live.get("allowedips", ""), f"{name}: AllowedIPs in wg0.conf")
    tunnel = [n for n in allowed if n.version == 4 and n.network.prefixlen == 32 and n.ip in subnet]
    if len(tunnel) != 1:
        raise ConfigError(f"{name}: expected one /32 of {subnet} in wg0.conf, found {len(tunnel)}")
    address = tunnel[0].ip
    extra = [str(n.network) for n in allowed if n is not tunnel[0]]
    if extra:
        warn(f"{name}: server-side AllowedIPs {', '.join(extra)} are not imported; "
             "add them by hand as Server Allowed IPs")
    if live.get("persistentkeepalive", "0") not in ("0", "off"):
        warn(f"{name}: wg-easy has no server-side PersistentKeepalive, it is lost")

    # The running server is the reference: a phone that connects today uses this PSK.
    psk = live.get("presharedkey")
    if psk:
        raw_key(psk, f"{name}: PresharedKey in wg0.conf")
    psk_file = read_key(os.path.join(folder["path"], f"presharedkey-{entry}"), required=False)
    if psk and psk_file and psk != psk_file:
        raise ConfigError(f"{name}: preshared key file and wg0.conf differ")
    if psk_file and not psk:
        warn(f"{name}: has a preshared key file but wg0.conf does not use it; importing without")
    if not psk:
        print(f"note: {name}: no preshared key, using the all-zero key (same as none)", file=sys.stderr)

    uses_server_dns = False
    if os.path.exists(conf_path):
        # What the phone scanned must agree with what is imported.
        conf = parse_conf(conf_path)
        interface, peer = section(conf, "interface", conf_path), section(conf, "peer", conf_path)
        checks = {
            "Address": single_ipv4(interface.get("address", ""), conf_path) == address,
            "PrivateKey": interface.get("privatekey") == private,
            "server PublicKey": peer.get("publickey") == server_public,
            "PresharedKey": (peer.get("presharedkey") or NO_PSK) == (psk or NO_PSK),
        }
        bad = [what for what, ok in checks.items() if not ok]
        if bad:
            raise ConfigError(f"{name}: {', '.join(bad)} in {conf_path} differ from the running server")
        uses_server_dns = str(subnet[1]) in [d.strip() for d in interface.get("dns", "").split(",")]
    else:
        warn(f"{name}: missing {conf_path}; cannot compare with what the phone has")

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    client = {
        "id": str(number), "name": name, "address": str(address),
        "privateKey": private, "publicKey": public, "preSharedKey": psk or NO_PSK,
        "createdAt": now, "updatedAt": now, "enabled": True,
    }
    return client, uses_server_dns


def convert(config, skip):
    if not os.path.isdir(config):
        raise ConfigError(f"not a folder: {config}")
    candidates = [os.path.join(config, "wg_confs", "wg0.conf"), os.path.join(config, "wg0.conf")]
    wg_conf = next((c for c in candidates if os.path.exists(c)), None)
    if wg_conf is None:
        raise ConfigError(f"missing file: {candidates[0]} (needed to know which peers are active)")
    sections = parse_conf(wg_conf)
    interface = section(sections, "interface", wg_conf)

    private = read_key(os.path.join(config, "server", "privatekey-server"))
    public = read_key(os.path.join(config, "server", "publickey-server"))
    if public_from_private(private, "server private key") != public:
        raise ConfigError("server: the private and public key files do not match")
    if interface.get("privatekey") != private:
        raise ConfigError(f"server: the private key in {wg_conf} differs from privatekey-server")

    server_ip = single_ipv4(interface.get("address", ""), f"{wg_conf}: Address")
    subnet = ipaddress.ip_network(f"{server_ip}/24", strict=False)
    if server_ip != subnet[1]:
        raise ConfigError(f"server address {server_ip}: wg-easy always uses the first one, {subnet[1]}")
    port = interface.get("listenport", "51820")
    if port != "51820":
        warn(f"ListenPort is {port}: the import keeps 51820, change it in the admin panel")

    folders = load_folders(config)
    clients, seen, dns_users, skipped = {}, {}, [], set()
    for number, live in enumerate((v for kind, v in sections if kind == "peer"), 1):
        raw_key(live.get("publickey", ""), f"{wg_conf}: PublicKey of peer number {number}")
        folder = folders.pop(live["publickey"], None)
        if folder is None:
            raise ConfigError(f"{wg_conf}: peer number {number} is repeated or has no peer folder "
                              "with its keys")
        if folder["name"] in skip:
            skipped.add(folder["name"])
            continue
        client, server_dns = convert_peer(number, live, folder, public, subnet)
        if client["address"] in seen:
            raise ConfigError(f"{client['name']} and {seen[client['address']]} have the same IP")
        seen[client["address"]] = client["name"]
        clients[client["id"]] = client
        if server_dns:
            dns_users.append(client["name"])

    for folder in folders.values():
        warn(f"{folder['name']}: folder exists but the peer is not in wg0.conf; NOT imported")
    unknown = set(skip) - skipped
    if unknown:
        raise ConfigError(f"--skip: no active peer called {', '.join(sorted(unknown))}")
    if not clients:
        raise ConfigError("no peers to import")
    if dns_users:
        warn(f"{', '.join(dns_users)}: use {server_ip} as DNS. wg-easy has no DNS server: without a "
             "redirect of port 53 these phones connect but cannot resolve names")
    server = {"privateKey": private, "publicKey": public, "address": str(server_ip)}
    return {"server": server, "clients": clients}


def write_private(path, text):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise ConfigError(f"{path} already exists; delete it or choose another -o") from None
    except OSError as exc:
        raise ConfigError(f"cannot create {path}: {exc.strerror}") from None
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        os.fchmod(fd, 0o600)
        fh.write(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", help="linuxserver config folder (the one mounted at /config)")
    parser.add_argument("-o", "--output", default="wg0.json", help="default: ./wg0.json")
    parser.add_argument("--skip", action="append", default=[], metavar="NAME",
                        help="active peer to leave out, without the peer_ prefix (repeatable)")
    args = parser.parse_args()
    try:
        data = convert(args.config, args.skip)
        write_private(args.output, json.dumps(data, indent=2) + "\n")
    except ConfigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"{args.output}: server {data['server']['address']} and {len(data['clients'])} clients")
    for client in data["clients"].values():
        print(f"  {client['address']:<15} {client['name']}")
    print("The file contains private keys: delete it after the import.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
