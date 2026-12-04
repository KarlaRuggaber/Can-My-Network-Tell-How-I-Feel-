# Live demo after the presentation: visitors see their own traffic as it happens

Status: **the live view (`demo-live`, §4) is built**, tested with recorded feed lines and live on the HP on 04.12.
with two phones over the VPN; the demo WiFi, the poster,
the wipe script and the rehearsal are still open.

Idea (Karla, 04.12.): after the presentation, people can stop by, join our WiFi and watch their data traffic come in
live on a screen. Decided so far: **the HP and the U7 Lite go to the venue** (option A; a travel router with a VPN back
to the HP at home was the alternative), and the screen shows **the traffic as it happens**, not a per-minute summary.

## Contents

1. [While the HP is away](#1-while-the-hp-is-away)
2. [What visitors see](#2-what-visitors-see)
3. [Network at the venue](#3-network-at-the-venue-karla-sudo-and-unifi-about-12-h)
4. [The live data path](#4-the-live-data-path-built-about-12-days)
5. [Consent, privacy, deletion](#5-consent-privacy-deletion-about-day)
6. [Rehearsal](#6-rehearsal-about-day-at-home-before-the-event)
7. [Effort](#7-effort)
8. [Open questions](#8-open-questions)

---

## 1. While the HP is away

Home capture pauses during the event:

- Karla's and Thierry's home study WiFi is gone, so their study data has a gap for that evening.
- The hourly notifications find nothing new.
- The WireGuard VPN for Karla's phone has no endpoint.

For one evening that is fine; the thesis notes it as a gap in the data.

## 2. What visitors see

The portal cannot show visitors anything useful: it needs weeks of data for a usual range and updates hourly. So the
demo gets a **live view of its own**.

### On the big screen (presenter laptop)

1. **A live stream of connections:** each new lookup or connection appears as a line within about a second, newest on
   top, e.g.
   ```
   14:32:05 | Device 3 | DNS → www.instagram.com | social
   14:32:06 | Device 3 | TLS → scontent-zrh1-1.cdninstagram.com | social
   14:32:07 | Device 1 | DNS → star-mini.c10r.facebook.com | social
   ```
   Each line shows the **full name as the phone asked for it** (decided 04.12.), and whether it came from a DNS
   look-up or from the start of an encrypted connection (TLS/QUIC). The shortened site name is only used to find the
   kind.
   Each device has its own colour, so you can watch a phone "wake up" when someone opens an app. Apps also talk in the
   background (push, sync), so lines appear even when nobody touches the phone: the network sees activity, not intent.
2. **Live data volume per device:** bytes per second down and up, updated every second, over the last 60 seconds.
   Start a video and the line jumps; put the phone away and it drops to background chatter.
3. **Optional: flying dots** from each device to "Internet", one per connection, sized by data volume.
4. **Next to it:** Maria's (scripted) portal, to show what the full analysis does over weeks.

### On the visitor's own phone (`http://10.42.0.1`, on the demo WiFi)

- The same live stream and volume, **only for their own device, with site names**.
- **"Show my sites on the big screen"**, **on by default** (decided 04.12., so the screen shows the real names). A
  visitor who switches it off is shown with site kinds only ("Device 3 | DNS → name hidden | social").
- **"What we don't see":** no pages, messages or search terms (the same lines as "About the data").
- **"Delete my data":** removes their device's data right away.

The page recognises the phone by its address on the demo network, so no login is needed. That is why it is served by
the HP directly on the WiFi side, not through Tailscale (through Tailscale every request has the same address).

## 3. Network at the venue (Karla, sudo and UniFi, about 1–2 h)

- **Hardware:** the HP, the U7 Lite with its PoE injector, an Ethernet cable between them, and two power outlets.
- **Internet for the HP:** a phone hotspot (already stored in netplan). The HP's only Ethernet port goes to the access
  point, so its internet has to come over WiFi. Eduroam would need an enterprise login on the HP.
- **A second WiFi on the U7 Lite:**
  - **"Meanwhile Demo"**, with a simple password printed on the poster;
  - on the same network as the study WiFi, so the HP's DHCP, DNS and capture need no changes;
  - with a **per-device bandwidth limit** of e.g. 2–5 Mbit/s, so videos don't use up the hotspot;
  - with **client isolation** turned on for this SSID (UniFi), so visitors cannot reach each other's devices
    (review of PR 70).
- **Firewall (sudo):**
  - **demo clients reach only DHCP, DNS and port 80 on the HP**, plus the internet through it. A demo client is
    every device that is not one of the known study devices (`devices.real.csv`), so no separate network is needed;
    SSH, the portal port and everything else on the HP stay closed to them;
  - **except the U7 Lite** (review of PR 70): it gets its address by DHCP, so it would count as a demo client and
    lose its controller on the HP (8080, 10001); then the demo SSID, isolation and bandwidth limit could not be
    changed at the venue. The rules exempt it by its MAC (`8c:30:66:4c:df:d1`, Deployment.md §3), the same MAC that
    tapingest and `demo-live` leave out (`DEMO_EXCLUDE_MACS`);
  - port 80 only during the demo.
  - **Cleaner alternative:** a separate VLAN and subnet for the demo SSID (e.g. `10.42.5.0/24` on `eno1.50`, its own
    DHCP range and firewall rules, capture and feed also on that interface). About 1–2 h more on the HP and in
    UniFi; worth it if the study phones should not share a network with visitors at all.

## 4. The live data path (built)

- **Sites:** the gateway's existing **tapfeed** (`/var/lib/tapcap/meta/feed.ndjson`, HardwareSetup.md §9) already
  writes every DNS lookup and every site name from encrypted connections (TLS and QUIC SNI), per device, within
  seconds. Nothing reads it yet.
- **Volume:** a raw packet socket on `eno1` and `wg0` (`CAP_NET_RAW`) that reads only the IP header of each packet
  and adds its length to the device's second, down and up. The 60-second capture files are too slow for this, and no
  firewall counters are needed.
- **New service `demo-live` on the HP:**
  - it follows the feed as it grows and counts bytes per device and second;
  - it keeps the last 60 minutes per device **in memory only**;
  - it sorts sites into kinds with the portal's existing lists and stored answers, with **no paid model calls** during
    the demo;
  - it leaves out the study devices (the known addresses in `devices.real.csv`);
  - it pushes each event and each second's volume to the pages as it happens (Server-Sent Events).
- **Two pages:** the big screen (anonymous tiles, full names by default, kinds only for phones that switched names
  off) and the visitor
  page (own device, with names, the toggle and "Delete my data").
- **Running it:** `frontend/deploy/cmn-demo-live.service` runs `frontend/deploy/demo-live` (the portal image with
  `python -m cmn_frontend.demo_live`), started before the demo and stopped after it, never at boot. Settings and the
  one-time steps (port 80 in nftables, `tapfeed@wg0` for a phone on the VPN, the screen through an SSH tunnel) are in
  `frontend/deploy/demo-live.env.example`.

## 5. Consent, privacy, deletion (about ½ day)

- **Poster with a QR code:**
  - what is recorded (site names, timing, amount; no content);
  - that **the names of the sites your phone contacts appear on the big screen**, under "Device n", not your name;
    you can switch that off at `http://10.42.0.1`, and "Delete my data" removes them;
  - that joining the demo WiFi means agreeing to this;
  - that nothing is kept after the event and it is not used for the research;
  - who to ask.
- **Ask the supervisor** whether the university wants a consent page before the internet works (a small captive
  portal, about 1 day more).
- **A wipe script after the event:**
  - deletes everything from the demo devices: the 60-second capture files, the feed lines, and their traffic in the
    `gw_unassigned` Parquet data;
  - writes a short log of what it deleted.
- **Sensitive sites** (e.g. crisis lines) are treated like every other site (review of PR 70): by name on the big
  screen unless the visitor switched names off, then by kind.

## 6. Rehearsal (about ½ day, at home, before the event)

- Hotspot as internet, 2–3 phones on the demo WiFi.
- Check:
  - a new site appears on screen in **under 2 seconds**;
  - the volume graph follows a video;
  - the big screen shows names by default, and only kinds once a phone switches them off;
  - "Delete my data";
  - from a demo phone (review of PR 70):
    - SSH and the portal port on the HP are closed;
    - a study phone on the study WiFi cannot be reached (traffic between two phones on the same AP never passes the
      HP's firewall, so only UniFi's client isolation stops it; check that it also separates the two SSIDs);
    - the U7 Lite still shows as online in the controller, and not as a device on the big screen;
  - the wipe script;
  - bandwidth and hotspot data use;
  - the study services pick up again at home afterwards.

## 7. Effort

| Part | Who | Time |
|---|---|---|
| Demo WiFi, bandwidth limit, client isolation, hotspot, firewall rules | Karla (UniFi, sudo) | 1–2 h (2–4 h with a separate VLAN) |
| `demo-live`: feed, byte counts, live push, two pages | built (code) | done |
| Flying dots (optional) | built (code) | ½ day |
| Poster, consent text, wipe script | Karla, with the code for the script | ½ day |
| Rehearsal at home | Karla + Thierry | ½ day |
| **Total** | | **about 3 days, 3½ with the dots** |

## 8. Open questions

1. **Internet at the venue:** whose hotspot, and how much data? Or is there a wired port or another WiFi?
2. **Visitors:** roughly how many devices at once? The hotspot is the bottleneck, not the U7 Lite.
3. **Consent:** is the poster with joining-means-consent enough, or is a consent page needed?
4. **Flying dots:** yes or no?
5. **Date of the presentation:** so the rehearsal lands before it.
