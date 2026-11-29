# Connecting Thierry's iPhone to the gateway VPN

Goal: Thierry's iPhone sends all its traffic through the gateway (HP `cmn-gateway` at Karla's home),
wherever he is: mobile data, his own WiFi, any other WiFi. The gateway records it in the same way as for
the study WiFi, as the person `gw_thierry_a` in the portal. Karla's iPhone has worked this way since
29.11.2026 (background: [README.md](README.md), [process/MobileDataVPN.md](../process/MobileDataVPN.md)).

**Nothing has to be done at Karla's home.** The router is set up once for all phones. Thierry can do
his part anywhere, and Karla does the gateway part from her laptop over Tailscale.

## 0. Before starting

- **Consent.** Thierry agrees (in writing, a message is enough) that the gateway records his phone's
  traffic while the tunnel is on, also away from home. Recorded: every packet with its time, size, and
  the addresses and names of the services it goes to. Content inside HTTPS stays encrypted, but which
  apps and websites, when and how much is visible. Karla can delete his data on request.
- **Tailscale on the iPhone.** iOS runs only one VPN at a time. If the Tailscale app is set to connect
  by itself, switch that off (Tailscale app → Settings → "VPN On Demand" off), otherwise the two VPNs
  push each other out.
- **iCloud Private Relay off:** Settings → [his name] → iCloud → Private Relay → off. Otherwise Safari
  sends its traffic past the gateway's DNS.

## 1. The values

| What | Value |
| --- | --- |
| Device name (gateway) | `thierry_phone_vpn` |
| Person / dataset | `gw_thierry_a` |
| Tunnel address of the phone | `10.42.2.22` |
| Gateway's public key (not secret) | `/sZoPr2fyEgBQjbQRMATMNE1G3ikOSHFfjGtHIO3tyk=` |
| Endpoint | `cmn-k.duckdns.org:51820` |
| DNS | `10.42.2.1` |
| MTU | `1280` |

## 2. Thierry: create the tunnel on the iPhone (anywhere)

1. Install **WireGuard** from the App Store (publisher "WireGuard Development Team").
2. Open it → **+** (top right) → **Create from scratch**.
3. **Interface:**
   - Name: `cmn`
   - Tap **Generate keypair**. Both keys appear. The **private key never leaves the phone**.
   - Addresses: `10.42.2.22/32`
   - Listen port: leave empty
   - MTU: `1280`
   - DNS servers: `10.42.2.1`
4. **Add peer:**
   - Public key: `/sZoPr2fyEgBQjbQRMATMNE1G3ikOSHFfjGtHIO3tyk=`
   - Preshared key: leave empty
   - Endpoint: `cmn-k.duckdns.org:51820`
   - Allowed IPs: `0.0.0.0/0, ::/0`
   - Exclude private IPs: off
   - Persistent keepalive: leave empty
5. **Save** (top right). iOS asks to add a VPN configuration: **Allow** and confirm with Face ID or
   the code.
6. Open the tunnel `cmn` again, long-press the **public key** of the interface (not the peer's),
   **Copy**, and send it to Karla (WhatsApp, Signal or email is fine: a public key is not secret).
   **Leave the tunnel switched off** until Karla says it is registered.

## 3. Karla: register the phone on the gateway (anywhere, over Tailscale)

With the public key from Thierry, on Karla's laptop in the repository folder (or ask Claude to do it):

```bash
scp gateway-vpn/add-phone.sh hp:/tmp/add-phone.sh
```

First a dry run that changes nothing and shows what would be added:

```bash
ssh -t hp "sudo bash /tmp/add-phone.sh thierry_phone_vpn gw_thierry_a 10.42.2.22 'PUBLIC_KEY_FROM_THIERRY' --dry-run"
```

If it looks right, the same command without `--dry-run`. The script:

- adds a `[Peer]` with his key and `10.42.2.22/32` to `/etc/wireguard/wg0.conf` and applies it
  without interrupting Karla's phone;
- adds `thierry_phone_vpn,phone,,10.42.2.22,gw_thierry_a` to `/etc/tapingest/devices.real.csv` (the
  ingest picks it up by itself);
- keeps a backup of both files in `/root/add-phone-backup-<time>/`.

It refuses an address or key that is already used, a device that already exists, and anything that is
not a WireGuard public key. Then tell Thierry it is registered.

## 4. Test together (Thierry anywhere, Karla on her laptop)

1. Thierry: **Wi-Fi off** (so the test runs over mobile data), WireGuard app → switch `cmn` **on**.
2. Open a website, e.g. `example.com`.
3. In the WireGuard app, tap `cmn`: **Latest handshake** shows a time, **Data received** grows.
4. Karla checks on the gateway:

   ```bash
   ssh hp 'sudo wg show wg0'
   ```

   Thierry's peer shows a recent handshake and his mobile network's address as endpoint. Within two
   minutes, `gw_thierry_a` appears in `/opt/can-my-network/app_pcap_to_dsm5/app/processed_parquet/`.
5. Wi-Fi back on: websites still load (now through the tunnel over his WiFi).

## 5. Thierry: switch the tunnel on by itself

WireGuard app → `cmn` → **Edit** → **On-Demand Activation**:

- **Cellular:** on
- **Wi-Fi:** on, with **Except these SSIDs** → `Very anonymous surfing` (Karla's study WiFi, where the
  gateway sees the traffic directly; recording it twice would double his data)
- Save

From now on the tunnel switches on whenever the phone has internet. In the iOS status bar, a small
**VPN** sign shows that it is on.

## 6. Karla: add Thierry in the portal

Done on 29.11.2026, right after the test. For another person: as soon as the source has data,
portal → people settings → **+ Add a person**:

- Name `Thierry`
- Traffic source `gw_thierry_a (live)`
- Devices: "All devices of this source"

His day records are computed on the gateway every hour (`cmn-portal-export.timer`), as for Karla, so
his numbers appear within the hour. Usual ranges and flags need one to two weeks of his own days.

**What his data shows:** only traffic through the tunnel. He is never on the study WiFi, so there is no
"home" part. For a test that is fine, but his portal view is not like a real participant's.

## 7. Everyday use and problems

| Symptom | What to do |
| --- | --- |
| No internet, VPN sign on, no handshake in the app | Gateway or Karla's home line is offline (power cut, router restart). Switch the tunnel off for now and tell Karla. On-Demand switches it on again at the next network change, so set On-Demand off until it works |
| Handshake ok, some apps or sites hang | Tell Karla (MTU; both sides already use 1280) |
| Tailscale needed briefly | Switch `cmn` off, use Tailscale, then switch Tailscale off and `cmn` on again |
| Battery | WireGuard only sends when the phone does, so the extra use should be small. If it is noticeable, tell Karla |

**Stopping:** delete the tunnel in the app. Karla removes his `[Peer]` from `wg0.conf` (then
`wg syncconf wg0 <(wg-quick strip wg0)`) and his line from `devices.real.csv`, and deletes
`gw_thierry_a` if he wants his data gone.

## Android instead of iPhone

Same values. WireGuard app from the Play Store → **+** → **Create from scratch** → generate the key
pair in the app and send only the public key. For "always on": Settings → Network & internet → VPN →
WireGuard ⚙ → **Always-on VPN**. Leave "Block connections without VPN" off at first, so the phone still
has internet if the gateway is offline. Android has no per-WiFi exception, so do not use the study WiFi
while the tunnel is on.
