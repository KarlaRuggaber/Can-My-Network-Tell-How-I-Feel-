# Moving the gateway to the HP EliteDesk 800 G6 Mini

Status 28.11.2026: **done, the HP is the gateway since 28.11. 18:00.** What was actually done is in
Section 8; Sections 0 to 7 are the plan as written on 27.11.

The HP EliteDesk 800 G6 Mini (32 GB RAM, then Windows) replaces the Lenovo ThinkCentre M720q (8 GB RAM) as the gateway: capture, ingest, access
point, runner, portal and all computations (Streamlit app, portal export, evaluation, synthesizer,
local model) run on the HP from now on. The ThinkCentre stays untouched until the HP works, then it
is kept a while as a fallback and wiped.

## 0. What runs on the ThinkCentre today (inventory 27.11.2026, read-only)

| Area | What | Where it is described |
|---|---|---|
| OS | Ubuntu 26.04.1 LTS, user `kathy` | HardwareSetup.md §4 |
| Network | uplink WiFi `wlp2s0` (home WiFi, DHCP), `eno1` = 10.42.0.1/24 to the U7 Lite AP, `br-sim` 10.42.1.0/24, `br-peer` 10.43.0.0/24, `tailscale0` | HardwareSetup.md §6, §15, §16, §17; netplan `00-installer-config.yaml`, `60-tapgw.yaml`, `70-10g-wired.yaml` |
| Firewall / NAT | `/etc/nftables.conf` | `traffic-runner/gateway/nftables.conf` (+ `peer-vm/gateway/nftables-peer.patch.txt`) |
| DHCP / DNS | dnsmasq: `tapgw.conf`, `sim.conf`, `peer.conf`, `querylog.conf` (`bind-dynamic`); systemd-resolved stub off | HardwareSetup.md §6, §15; `traffic-runner/gateway/dnsmasq-sim.conf`, `peer-vm/gateway/dnsmasq-peer.conf` |
| Access point | UniFi OS Server (`uosserver.service`, installed as root), adopts the U7 Lite | HardwareSetup.md §7 |
| Capture | `tapcap@eno1`, `tapcap@br-sim` (Rust, `/usr/local/bin/tapcap`); **source only on the old box** (`~kathy/tapcap`) | HardwareSetup.md §8, §15; `traffic-runner/gateway/tapcap*` |
| Metadata feed | `tapfeed@eno1`, `tapfeed@br-sim` | `traffic-runner/gateway/tapfeed*` |
| Ingest | `tapingest.service`, state `/var/lib/tapingest` | `app_pcap_to_dsm5/ingest/` |
| Runner | Docker (`daemon.json` with `"iptables": false` **before** installing Docker), runner images, peer stack (Jitsi, game), scheduler units and timers (report, sample, watch) | `traffic-runner/README.md`, `peer-vm/README.md`, `scheduler/systemd/` |
| Portal | v1/v2/v3 containers, Whisper (`cmn-whisper`), `tailscale serve` | `frontend/deploy/`, `frontend/README.md` |
| Local model | Ollama (`ollama.service`) | `frontend/deploy/local-llm.md` |
| Remote access | Tailscale (Thierry's tailnet, name `minipc`, 100.124.37.62) | Deployment.md §8 |
| Data | 368 of 466 GB used: raw pcaps in `/var/lib/tapcap` (most of it), Parquet 2.5 GB, runner logs 3.5 MB, ingest state 35 MB, portal homes and caches < 5 MB | |

## 1. Decisions before starting

1. **Two network connections on the HP.** The gateway needs one interface to the internet and one to
   the access point. The HP Mini has one built-in Ethernet port (Intel); WiFi is an optional M.2
   card. Check in Windows before wiping (Section 2). Options:
   - WiFi card present: uplink over WiFi like today, Ethernet to the AP. Nothing to buy.
   - No WiFi card: a USB 3 to 2.5 GbE adapter (Realtek RTL8156, supported by Linux) as the second
     port; then the uplink can even be wired to the home router (faster and more stable than WiFi).
2. **Disk:** the raw pcaps are about 360 GB. If the HP disk is smaller than about 1 TB, decide what
   to move: Parquet, logs and states always; raw pcaps all, only the live run (25.10–22.11), or keep
   them on the ThinkCentre / an external disk.
3. **Names:** user `kathy` again (the scripts and units assume it); hostname e.g. `cmn-gateway`; in
   Tailscale the new box first gets its own name, at the switch-over it takes over the role of
   `minipc` (Section 6).
4. **Who runs sudo:** so far Claude works on the gateway without sudo and Karla runs every sudo
   command. For the setup of an empty box that is many commands; decide whether Claude may run sudo
   on the HP during the setup (not on the ThinkCentre).

## 2. Phase 0: check the HP under Windows (before wiping)

On the HP, in Windows:
- **Settings → System → About:** RAM (32 GB), processor.
- **Settings → System → Storage → Advanced storage settings → Disks & volumes:** disk size.
- **Device Manager → Network adapters:** is there a WiFi adapter (e.g. "Intel Wi-Fi 6 AX201")
  besides the Ethernet adapter ("Intel Ethernet Connection I219-LM")?
- Copy nothing from Windows: the disk is wiped.

## 3. Phase 1: install Ubuntu Server (Karla, at the HP)

Needed: a USB stick (at least 4 GB, will be erased), a monitor and keyboard for the HP, internet
during the installation (Ethernet cable to the home router is easiest).

1. **USB stick on the Mac:** download Ubuntu Server 26.04.1 LTS (amd64) from ubuntu.com and write it
   with balenaEtcher (free) to the stick.
2. **BIOS of the HP** (press **F10** right after switching on):
   - Advanced → Power-On Options → **After Power Loss: Power On** (the gateway must come back after a
     power cut by itself).
   - Secure Boot can stay on (Ubuntu supports it).
   - Save and exit (F10).
3. **Boot from the stick:** switch on, press **F9** (boot menu), choose the USB stick.
4. **Installer choices:**
   - Language English, keyboard Swiss German (or what you type with).
   - Type: **Ubuntu Server** (not minimized).
   - Network: the Ethernet port with DHCP is enough for now (WiFi comes later in netplan).
   - Storage: **use the entire disk, with LVM**. On the summary screen, the root volume (`ubuntu-lv`)
     often gets only part of the disk: edit it to use the whole free space.
   - Profile: name Karla, server name `cmn-gateway`, user name **`kathy`**, a strong password
     (keep it in your password manager).
   - **Install OpenSSH server: yes.** No snaps.
5. After the reboot, remove the stick, log in, and note the address: `ip -br addr`.

## 4. Phase 2: base setup (over SSH, then Tailscale)

From the laptop on the same home network: `ssh kathy@<address>`. Then:

1. Updates: `sudo apt update && sudo apt full-upgrade -y`, reboot.
2. Tailscale: install as in Deployment.md §8 (`--netfilter-mode=off --accept-dns=false`), log in with
   Karla's account (she is in the tailnet); new device name e.g. `cmn-gateway`.
3. SSH keys: Karla's key, and Claude's key restricted to Tailscale addresses
   (`from="100.64.0.0/10"`), like on the ThinkCentre.
4. Time (chrony), automatic security updates (`unattended-upgrades`), `ip_forward=1`.
5. Free port 53: `DNSStubListener=no` in `/etc/systemd/resolved.conf` (HardwareSetup.md §6).

## 5. Phase 3: rebuild the gateway (in this order)

Each step as on the ThinkCentre; the files are in the repo, the commands in HardwareSetup.md §14–17.

1. **Repo:** `git clone` to `/opt/can-my-network` (branch `main`, then `frontend-v3` for the portal).
2. **Netplan:** uplink (WiFi or wired, DHCP) + LAN port `10.42.0.1/24` with `ignore-carrier: true`.
   Interface names on the HP differ (e.g. `eno1` → maybe `eno1`/`enp0s31f6`): adapt every file that
   names an interface (netplan, nftables `define WAN/LAN`, dnsmasq `interface=`, the units
   `tapcap@<if>` / `tapfeed@<if>`).
3. **nftables** from `traffic-runner/gateway/nftables.conf` (+ peer patch, Tailscale lines);
   `nft -c` before loading.
4. **dnsmasq** (`tapgw.conf`, `sim.conf`, `peer.conf`, `querylog.conf`, `bind-dynamic`);
   check with `/usr/share/dnsmasq/systemd-helper checkconfig`.
5. **Docker:** `/etc/docker/daemon.json` (`"iptables": false`) **before** `apt install docker.io`;
   `bind-dynamic` also in `/etc/dnsmasq.d/ubuntu-fan` (HardwareSetup.md §16, problem 19).
6. **tapcap:** copy `~kathy/tapcap` from the ThinkCentre, `cargo build --release`, install to
   `/usr/local/bin`; units, tmpfiles (`/var/lib/tapcap`, `sim/`), `tapcap@<lan>` and `tapcap@br-sim`.
7. **tapfeed** (script, units, drop-ins).
8. **Ingest:** venv, `tapingest.service` (watch folders, devices files, filter flags; MAC-first
   version from PR #18).
9. **UniFi OS Server** as root; then the access point: in the old controller make a backup
   (Settings → System → Backups) and restore it on the new one, so SSID and password stay; or reset
   the AP and adopt it again.
10. **Runner and peer stack** (only if more runs are planned): images, `br-sim`, `peer-vm`, scheduler
    units and timers, ntfy topic.
11. **Portal:** `frontend/deploy/deploy-gateway.sh` with the new host (`GW_HOST`, key, host alias in
    `frontend/deploy/gateway.env`), Whisper, `tailscale serve`; Streamlit app (now enough memory).
12. **Ollama** with a model that fits next to everything else in 32 GB (a 27B model at 4 bit needs
    about 18 GB; while the runner runs, a smaller one is safer).

## 6. Phase 4: move the data and switch over

1. **Copy the data** from the ThinkCentre to the HP (both in the home network, `rsync` over the LAN,
   not over Tailscale: about 5 MB/s there, more than 20 h for the pcaps):
   - `processed_parquet/`, `/var/lib/traffic-executor/`, `/var/lib/tapingest/` (state db),
     `/var/lib/cmn-portal*/` (logins, people, care plans, caches), `/var/lib/tapcap/meta/`,
   - raw pcaps `/var/lib/tapcap/ready` and `sim/ready` (as decided in Section 1).
2. **Switch-over** (short downtime of the WiFi):
   - stop capture and ingest on the ThinkCentre, run a last `rsync`;
   - move the access point's cable (PoE injector) from the ThinkCentre to the HP's LAN port;
   - check: phone on the WiFi gets an address 10.42.0.x, has internet, new pcaps in `ready/`,
     new Parquet rows, portal reachable over the tailnet;
   - on the laptop: `~/.ssh/config` (`Host minipc` → new address), `frontend/deploy/_common.sh`
     defaults (`GW_HOST`, `GW_HOST_ALIAS`) or a `gateway.env`.
3. **Reboot test** on the HP: all services come back by themselves (as HardwareSetup.md §10).
4. **ThinkCentre:** switched off, kept as a fallback for about two weeks, then wiped (Tailscale
   device removed, home WiFi password, keys and sudo rule gone).

## 7. Afterwards

- HardwareSetup.md: an addendum "Move to the HP" with what was actually done and its problems;
  process.md entry.
- The mobile-data VPN (MobileDataVPN.md) is set up directly on the HP.

## 8. What was done (27.–28.11.2026)

**Install and base setup (27.11.).** Ubuntu Server 26.04 on the whole disk, user `kathy`, host
`cmn-gateway`, Tailscale `100.76.162.44` (`--netfilter-mode=off --accept-dns=false`). WAN is the WiFi
`wlp0s20f3` (home WiFi and the hotspot are both stored in netplan, so the HP connects without a
screen); LAN `eno1` 10.42.0.1/24 to the access point. Configuration was copied from the ThinkCentre:
dnsmasq, nftables (only `define WAN` differs), sysctl, Docker `"iptables": false`, the units of tapcap,
tapfeed, tapingest and the three report timers. tapcap was built from the source on the ThinkCentre.
Runner, peer stack, portal v3, Whisper, UniFi OS Server 5.1.42 and Ollama (`qwen3.5:4b`, context 32k)
were installed. A reboot test passed.

**Data (27.–28.11.).** `rsync` over the home WiFi, ThinkCentre to HP, about 4 MB/s (the ThinkCentre's
WiFi was the limit): 7 GB home pcaps and 288 GB simulation pcaps (about 20 h), Parquet 2.5 GB, ingest
state, runner logs, portal homes, the runner's Slack sessions, `/etc/traffic-report.env`, the
Streamlit secrets and the DHCP leases. Small data went to a staging folder (`/var/lib/cmn-migrate`)
first and was put in place at the switch-over.

**UniFi.** The console password of the old controller was unknown. The newest automatic backup of
the Network application (31.10., Network 10.6.109, `autobackup/*.unf` in the controller's volume) was
copied off the ThinkCentre. The HP controller was set up with a local account (no UI account, remote
access off) and the backup restored in Network → Control Plane → Backups. The access point, both
WLANs and the inform URL `http://10.42.0.1:8080/inform` came back; the AP was not re-adopted.

**Switch-over (28.11., about 17:50–18:05).** Stopped runner devices, ingest and timers on the
ThinkCentre; final `rsync`; data put in place on the HP (the HP's previous state is kept in
`/var/lib/cmn-hp-pre-switch/`); the AP cable moved from the ThinkCentre's `eno1` to the HP's `eno1`;
capture on the ThinkCentre stopped and the last pcaps copied; ingest, the three timers and the eight
runner devices enabled on the HP. Checks: AP got 10.42.0.184 from the HP and informs the new
controller, a phone on the study WiFi got 10.42.0.173 and had internet, simulated devices have
internet, ingest continued from the copied state (only new files ingested), portal healthy. A second
reboot test passed.

**Problems and fixes.**
- Blank UniFi page on `localhost:11444`: the old controller's login cookie for `localhost` (cookies
  ignore the port) confused the new one. A private window fixed it.
- The HP had also run the eight runner devices since its setup, so 1,163 simulation pcaps of its own
  were mixed into the copied folder. They were found by comparing file lists with the ThinkCentre and
  moved to `/var/lib/tapcap-hp-test/` (with 154 earlier test files), so nothing is counted twice.
- macOS metadata files (`._*`) had been copied into `/etc/systemd/system` with the unit files; inside
  drop-in folders systemd reads them as configuration. Removed; the effective units are identical to
  the ThinkCentre's.
- The tailnet name `minipc` (the portal link) could not be moved to the HP: the ThinkCentre's machine
  name is set in the admin console of Thierry's tailnet. Decision: the portal link is now
  `https://cmn-gateway.tail24b64c.ts.net`; the ThinkCentre's portal is stopped.

**Afterwards.** Deploy scripts point to the HP (`frontend/deploy/_common.sh`). The ThinkCentre stays
switched on but unused as a fallback (to go back: AP cable into its `eno1`, start tapcap, tapfeed,
tapingest, the timers, the runner devices and `cmn-portal-v3` there). Still open: the temporary sudo
rule on the HP, wiping the ThinkCentre after about two weeks. HardwareSetup.md §18 summarizes the
move.
