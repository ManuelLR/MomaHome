#!/bin/sh
# Network rules of the VPN, run by wg-quick inside the container. Set in the
# admin panel (Hooks), replacing the default PostUp and PostDown:
#   PostUp:   sh /hooks/firewall.sh up
#   PostDown: sh /hooks/firewall.sh down
set -eu

WG=wg0
SUBNET=10.13.13.0/24
SERVER=10.13.13.1
: "${WG_DNS:?}" "${PROXY_SUBNET:?}"

rules() { # $1: append or delete, $2: insert first or delete
    # LAN and internet see the container's address. Not tied to eth0: with two
    # Docker networks the interface names can swap between restarts.
    iptables -t nat "$1" POSTROUTING -s "$SUBNET" ! -o "$WG" -j MASQUERADE

    # Phones imported from linuxserver/wireguard use the server as DNS, and
    # wg-easy has none: send those queries to AdGuard.
    for proto in udp tcp; do
        iptables -t nat "$1" PREROUTING -i "$WG" -d "$SERVER" -p "$proto" --dport 53 \
            -j DNAT --to-destination "$WG_DNS:53"
    done

    # The panel only through Traefik, which limits login attempts.
    iptables "$2" INPUT -i "$WG" -p tcp --dport 51821 -j DROP

    iptables "$1" FORWARD -i "$WG" -j ACCEPT
    iptables "$1" FORWARD -o "$WG" -j ACCEPT

    # Being on Traefik's network must not let VPN clients reach the other
    # containers behind its back. $2 puts it first, ahead of any ACCEPT.
    iptables "$2" FORWARD -i "$WG" -d "$PROXY_SUBNET" -j DROP
}

case "${1:-}" in
    up) rules -A -I ;;
    down) rules -D -D ;;
    *) echo "usage: $0 up|down" >&2; exit 2 ;;
esac
