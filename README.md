# MomaHome

This repository contains information and settings used in a home.


# Tree

```
.
├── adguardhome        => Folder that contain the DNS used in home
├── home_automation    => Folder that contain home_automation devices, configuration and deploy tools
│   └── *
├── immich             => Self-hosted photo & video management (LAN-only)
├── monitoring         => [WIP] Basic monitoring for the server and other elements.
├── naturaleando       => Static web Naturaleando (nginx serving a `dist/` copied to the host; LAN-only)
├── pets               => Self-hosted pet health & care tracker (EinVault; LAN-only)
├── reverse-proxy      => Proxy used to route all public incoming http/tcp/udp traffic to each container.
├── samba              => LAN-only network drive to quickly drop phone photos for a temporary backup
├── syncthing          => Tool to sync folders and also create history of files
├── travel             => Self-hosted TREK collaborative travel planner (LAN-only)
├── wg-easy            => VPN to access home from outside, with a web panel (LAN-only)
├── wireguard          => Previous VPN server, being replaced by wg-easy
└── README.md
```
