# Gateway VPN for phones on mobile data

These are the configuration files of the WireGuard VPN that records phones away from the study WiFi
(design and reasons: [process/MobileDataVPN.md](../process/MobileDataVPN.md)). The files match the HP
gateway `cmn-gateway` as of 29.11.2026. Keys and the DuckDNS token are left out and replaced by
placeholders. The real files live only on the gateway.

| File in this folder | Goes to on the gateway | Notes |
| --- | --- | --- |
| `wg0.conf.example` | `/etc/wireguard/wg0.conf` (600, root) | Fill in the server key and one `[Peer]` per phone. `systemctl enable --now wg-quick@wg0` |
| `tapcap@wg0.override.conf` | `/etc/systemd/system/tapcap@wg0.service.d/override.conf` | Own capture folder, starts after the tunnel. `systemctl enable --now tapcap@wg0` |
| `tapcap-vpn.tmpfiles.conf` | appended to `/etc/tmpfiles.d/tapcap.conf` | Then `systemd-tmpfiles --create` |
| `dnsmasq-vpn.conf` | `/etc/dnsmasq.d/vpn.conf` | DNS on the tunnel, no DHCP |
| `duckdns-update` | `/usr/local/bin/duckdns-update` (755) | Sets the A record (public IPv4) and AAAA record (the HP's IPv6) |
| `duckdns.service`, `duckdns.timer` | `/etc/systemd/system/` | `systemctl enable --now duckdns.timer`, every 5 min |
| `duckdns.env.example` | `/etc/duckdns.env` (600, root) | Domain and token |
| `phone-client.conf.example` | the phone's WireGuard app | One per phone, own address and key |

Also part of the setup, but in other folders:

- Firewall: the lines marked "VPN" in [traffic-runner/gateway/nftables.conf](../traffic-runner/gateway/nftables.conf).
- Ingest: `--watch /var/lib/tapcap/vpn/ready` and the three `--gateway-ip`/`--lan-net` pairs in
  [app_pcap_to_dsm5/ingest/tapingest.service](../app_pcap_to_dsm5/ingest/tapingest.service). Each
  phone's VPN address goes as an IP-only line into the gateway-local `/etc/tapingest/devices.real.csv`,
  e.g. `karla_phone_vpn,phone,,10.42.2.21,gw_karla_a`.
- Home router (Wingo, Internet-Box): public IPv4 switched on in myWingo (the line had carrier-grade
  NAT), fixed address `192.168.0.58` for `cmn-gateway`, and Portweiterleitung UDP 51820 to it.
- IPv6 on the uplink (only needed if phones should also connect over IPv6): `accept-ra: true` and
  `ipv6-privacy: false` for `wlp0s20f3` in `/etc/netplan/00-installer-config.yaml`, plus an IPv6
  allow rule for UDP 51820 in the Internet-Box firewall.

**Adding a phone:** `add-phone.sh` does the gateway part in one step (step-by-step guide for a
new phone: [Setup-Thierry.md](Setup-Thierry.md)). By hand: next free address (`10.42.2.22`, …), its public key as a `[Peer]` in `wg0.conf`,
applied with `wg syncconf wg0 <(wg-quick strip wg0)`, and the line in `devices.real.csv` (the ingest
reloads it by itself). The person must agree in writing first. On an iPhone: On-Demand on for
cellular, and for Wi-Fi except the study WiFi; iCloud Private Relay off.

**Check:** `sudo wg show wg0` shows a recent handshake, new files appear in
`/var/lib/tapcap/vpn/ready`, and `journalctl -u tapingest` ingests them.
