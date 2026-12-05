# Background traffic on real devices: "in use" around the clock

Status 01.12.2026, 18:10: PR 47, 48, 50 and 51 are merged and deployed on the HP. The organisation
rule is **on for Thierry** (cutoff 10) and **on for Karla** (phone 6, MacBook 7), both checked against
their Screen Time (see "Thierry: Screen Time and switching on" and "Karla: Screen Time and switching
on"); the simulated people keep the packet rule. For both, the criteria's timing features come from
the in-use slots ("The criteria's timing features from the in-use slots"). Still missing: the
controlled app test; see "Steps on the HP" at the end.

## Problem

On the portal, Karla (`gw_karla_a`) shows almost 24 hours "in use" per day and no quiet window at
night. Thierry (`gw_thierry_a`) shows the same. The simulated people (Maria, Carl, Ben, …) are not
affected.

## How "in use" is decided today

`frontend/backend/cmn_frontend/observed.py` and `daily.py`:

1. The day is split into 288 five-minute slots.
2. Machine background is removed with a fixed list of about 30 host patterns
   (`BACKGROUND_HOST_PATTERNS` in `app_pcap_to_dsm5/app/metrics/common.py`): Windows Update and
   telemetry, Android/Chrome checks, Apple push, connectivity checks, time servers, certificate checks
   (OCSP/CRL).
3. A slot is "in use" when at least `CMN_ACTIVE_PACKETS` (default 50) packets are left.

The quiet window, time in use, use at night (00–06) and the hourly bars are all derived from these
slots.

The host list and the threshold were made for the scripted devices of the traffic runner. They are
silent between their blocks, so any threshold works for them. `observed.py` already noted that the
threshold "must be tuned on a real device".

## What the real data shows

### Almost every slot is over the threshold

| Day | Slots ≥ 50 packets | Shown as "in use" |
| --- | --- | --- |
| Karla, 29.11 | 278 of 288 | 23.2 h |
| Karla, 30.11 00–06h | every slot | |
| Thierry, 30.11 00–08h | every slot | |

Karla's night of 30.11, 02–06h: about 56,000 packets, of which the background filter removed about
1,500 (under 3 %). The quietest slot still had 23 packets, the typical slot about 270.

### What a real phone sends at night

Karla's iPhone, 30.11 02–06h, after the background filter:

| Source | Packets |
| --- | --- |
| Outlook app syncing (`*.outlook…cloud.microsoft`, `outlook.office365.com`) | ~35,000 |
| Other mailboxes (Gmail, Infomaniak, GMX, iCloud mail: IMAP/POP) | ~2,800 |
| Calendar and contacts (Google Calendar, iCloud CalDAV/contacts) | ~1,000 |
| Apple system services (app links, CDN, location, unnamed iCloud addresses) | ~6,000 |
| Instagram, Snapchat, WhatsApp keeping their connections alive | ~2,500 |

Thierry's iPhone, night of 30.11: a backup upload to Google storage (~375k packets), an upload to
Amazon S3 (~190k), App Store updates (~55k) and Spotify audio (~220k; this may have been real
listening).

None of these hosts are on the background list. Mail and cloud sync were left in on purpose, because
some features count mail and cloud use.

### Raising the packet threshold does not help

Share of slots that would count as "in use":

| Threshold (packets per slot) | Karla 29.11 (whole day) | Thierry night 30.11 |
| --- | --- | --- |
| 50 (now) | 97 % | 100 % |
| 500 | 62 % | 60 % |
| 2000 | 42 % | 29 % |

Background comes in large bursts (a mail sync, a backup, an update) that are bigger than much real
use. On 29.11 the slot with Karla's real phone use (05:30, 9,837 packets) had fewer packets than a
pure sync slot an hour earlier (04:45, 9,948 packets). No packet count separates the two.

## Checking against known use

The only ground truth so far comes from Karla:

- **29.11, around 05:26:** used the phone for about five minutes.
- **30.11, around 01:30:** did not use the phone.

| Slot | What it was | Packets | Different hostnames | Organisations (first version, see below) |
| --- | --- | --- | --- | --- |
| 29.11 04:45 | background | 9,948 | 17 | ≤ 5 |
| **29.11 05:30** | **Karla: claude.ai, WhatsApp, Google** | 9,837 | 45 | **10** |
| **29.11 05:35** | **Karla: Google search, Digitec/Galaxus** | 4,960 | 51 | **18** |
| 29.11 rest of 00–07h | background | | up to 29 | at most 5 |
| 30.11 01:25 | iOS housekeeping + Snapchat | 2,867 | 57 | **4** |
| 30.11 01:30 | iOS housekeeping + apps refreshing | 7,953 | 96 | **7** |
| 30.11 rest of 00–06h | background | | | at most 4 |

The 01:25–01:35 burst on 30.11 was iOS's overnight housekeeping while charging on WiFi. The gateway
log shows no reconnect or new WiFi lease at that time. It contained:

- Apple account and iCloud checks (`gsa`/`gsas.apple.com`, `setup.icloud.com`, `identity.ess.apple.com`)
- Find My, Game Center, software update check (`mesu`, `gdmf`)
- location services, Siri/Spotlight, Private Relay, WiFi calling
- background refreshes of Snapchat, WhatsApp, Bugsnag and a St. Gallen city app

Counting **different hostnames** fails: the burst reached 57 and 96 because of the many Apple service
names, more than the real use (45–51). Counting **organisations other than Apple, CDNs and sync**
separates the two on both nights.

These organisation counts were made with the first version of PR 47: DNS lookups counted, and the
phone and the MacBook were counted together. The reworked count (below) differs on both points; the
numbers were computed again on the HP on 01.12. (see "Results on the real data (01.12., reworked
count)"), and the cutoffs now come from each person's data (Karla 6, Thierry 10).

## Solution: count organisations instead of packets

For each person, day, device and 5-minute slot (`frontend/backend/cmn_frontend/orgs.py`):

1. Start from the same packets as today: the person's devices, after the existing background filter.
2. Give each packet its hostname from the DNS answers (as today, `ResolvedHost`). When that name is a
   CNAME target (`e1234.dscb.akamaiedge.net`), use the name the device looked up (`www.galaxus.ch`):
   the ingest keeps an answer's CNAME targets in `DNS_ANS_IPS`.
3. Leave out, **for this count only** (they stay in the data for all other features):
   - **Mail, calendar and contacts sync:** Outlook/Office 365 and Microsoft's sync servers, Exchange
     account discovery (`autodiscover`), `imap.`, `pop.`, `smtp.`, CalDAV/CardDAV (also iCloud's),
     Google Calendar.
   - **Operating system and infrastructure:** Apple and iCloud domains, content-delivery and DNS
     networks (`akamai`, `akadns`, `fastly`, `cloudfront`, `azureedge`, `msedge`, `one.one.one.one`),
     WiFi calling registration (`3gppnetwork.org`), certificate checks (`digicert`), public DNS
     resolvers (`quad9`, `dns.google`, ...), `.arpa`, `.apple`.
   - **This deployment's background**, kept apart so a new site knows what to replace: Swisscom's
     carrier WiFi (`pwlan.ch`, `ellb.ch`), the gateway's DuckDNS name (the phone's WireGuard app
     resolves it), the HSG integration service.
   - **Local names:** `*.local`, `*.lan`, `*.home`, `fritz.box`, single labels, IP addresses.
   - **The person's own background hosts**, learned from a calibration night (solution 3).
   - **Packets without a known hostname**, and **DNS lookups**: only traffic counts. A phone looks up
     many names it never connects to (prefetching, SDKs that give up).
4. Reduce the rest to organisations, i.e. the registered domain (`static03.galaxus.com` →
   `galaxus.com`; two-part suffixes such as `co.uk` stay whole). Microsoft 365's many domains count
   as one (see "Results on the real data").
5. Count the different organisations per device and slot. The person is in use in a slot when **any**
   device reaches **its** cutoff, so the background of a phone and a laptop never adds up, and a laptop
   left on at night can have a higher cutoff than the phone (`device_cutoffs`).
6. Optionally (`hostless`), a device is also in use from that many packets without a hostname: calls
   and games go to bare addresses (solution 1 below).

**Why it works.** When a person uses a website or an ad-funded app, it reaches many different companies:
the service itself plus its analytics, ads and CDNs. The phone's own maintenance is mostly Apple, plus a
few apps refreshing. Sync moves a lot of data, but always to the same few servers. **Where it fails:**
use of a single service (a chat, a call, a game, music) reaches one or two organisations; see the
evaluation below.

## Result on the real data (first version of PR 47)

Computed by Karla on the HP on 30.11 ~08:50 with the first version (DNS lookups counted, devices
counted together), in a separate container writing to a temporary folder (the portal's records were
not touched). Hourly bars: in-use slots per hour, `.` = none, `#` = all 12, `+` = 10–11.

**Karla**

| Day | Rule | Time in use | Use 00–06 | Went quiet | Back online | Quiet window | In use per hour (00 … 23) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 28.11 (from 18:14) | packets | 2.1 h | 0 min | – | – | – | `..................8...5#` |
| | organisations ≥ 8 | 0.3 h | 0 min | – | – | – | `..................3....1` |
| 29.11 | packets | 23.2 h | 355 min | – | – | – | `###+####+++#+###+##+####` |
| | organisations ≥ 8 | 7.9 h | 10 min | 23:10 | 05:30 | 6.3 h | `.....2..241.2###9+#8441.` |
| 30.11 (to 08:50) | packets | 8.6 h | 340 min | – | – | – | `++##++##+...............` |
| | organisations ≥ 8 | 1.3 h | 0 min | 22:25 | 06:30 | 8.1 h | `......14+...............` |

- The phone use at 05:26 on 29.11 shows as the two slots at 05:30–05:40 and ends the quiet window.
- The iOS burst at 01:25 on 30.11 no longer counts.

**Thierry**

| Day | Rule | Time in use | Use 00–06 | Went quiet | Back online | Quiet window | In use per hour (00 … 23) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 29.11 (from 13:28) | packets | 10.6 h | 0 min | – | – | – | `.............7##########` |
| | organisations ≥ 8 | 6.0 h | 0 min | – | – | – | `.............15415+7+#69` |
| 30.11 (to 08:50) | packets | 8.8 h | 360 min | – | – | – | `########+...............` |
| | organisations ≥ 8 | 2.7 h | 115 min | 00:55 | 05:00 | 4.1 h | `8652.2252...............` |

- Without ground truth from Thierry it was open whether 00:00–03:00 and 05:00–08:00 on 30.11 were
  real use (Spotify, chats) or background. His Screen Time answered it: use only between 00:00 and
  01:00, none from 01:00 to 07:00 (see "Thierry: Screen Time and switching on").

## Results on the real data (01.12., reworked count)

Run on the HP with the branch code in a separate container (all data read-only, results in a scratch
folder; the portal and its records untouched). Karla: 28.11. (from 18:14) to 01.12. (to 13:00), phone
on WiFi and VPN plus MacBook; Thierry: 29.11. to 01.12., phone on the VPN.

**What the runs changed in the code:**

- **Microsoft 365 counts once.** Thierry's phone reached 17 "organisations" in one night slot, 12 of
  them Microsoft domains (OneDrive, Outlook, SharePoint, Office, Azure, Skype, ...). Counting
  Microsoft's domains as one brings this to 9. Doing the same for Google, Meta, YouTube, Snapchat,
  TikTok and others was tried and dropped: on the scripted people it cut recall at cutoff 7 from 0.71
  to 0.49 (at night from 0.72 to 0.30), because ordinary web use loads several of their domains. The
  Microsoft family alone costs little (0.71 → 0.70), mainly studying in Microsoft 365 (0.40 → 0.24).
- **Exchange account discovery** (`autodiscover`) is mail sync; **public DNS resolvers** are
  infrastructure. Karla's phone reaches `dns.quad9.net`: some lookups go encrypted past the gateway's
  DNS, and their traffic then has no hostname.
- **Each device its own cutoff.** On 01.12. Karla's MacBook was on all night and reached 10
  organisations (Teams, Grammarly, SharePoint, GitHub, Claude, LinkedIn polling), her phone on the two
  nights before at most 5. One cutoff cannot fit both; see the calibration below.
- **Real people's records had no per-device counts:** the export took device names from the runner's
  `devices.csv`, which has no real devices. A whole-source profile now names its devices; addresses
  with the same name (a phone on WiFi and on the VPN) are one device.
- **The export crashed on the HP:** its image has pandas 3.1.1, which hands out read-only arrays (the
  laptop has 2.3.2). Fixed, and the whole backend suite (374 tests) also runs inside the HP image.

**Known use (Karla).** Her own statements: phone used around 05:26 on 29.11.; not used at 01:30 on
30.11. The rest of both nights (29.11. 00:00–05:25, 30.11. 00:00–06:00) is labelled idle as in the
analysis above; that is an assumption. 3 labelled use slots (the 05:25 one had no traffic at all: her
use began a few minutes later), 132 idle slots:

| Rule | False alarms (132 idle slots) | Use slots found |
| --- | --- | --- |
| packets ≥ 50 (today) | 132 | 3 |
| packets after the new lists ≥ 100 | 38 | 2 |
| packets after the new lists ≥ 500 | 9 | 2 |
| organisations ≥ 4 | 2 | 2 |
| organisations ≥ 5 | 1 | 2 |
| **organisations ≥ 6** | **0** | **2** |
| organisations ≥ 8 | 0 | 2 |
| ≥ 6 or one service ≥ 1000 packets | 3 | 2 |
| ≥ 6 or hostless ≥ 1000 packets | 1 | 2 |

Her two use slots reached 8 and 12 organisations, her idle nights at most 5 (the iOS burst at 01:30 on
30.11., 61,000 packets). The new lists alone do not fix the packet rule (38 false alarms at 100); the
"one busy service" hybrids fail on a real phone; `hostless ≥ 1000` adds one false alarm (the burst).

**Calibration.** Karla's phone, nights 29.11. and 30.11.: one learned host (`g.whatsapp.net`),
background at most 5, cutoff **6**, the same value the known use points to. One night alone is not
enough (29.11. alone gives 4, which the burst on 30.11. exceeds). Her MacBook was off on both nights;
calibrated alone on 01.12. 01:00–05:00 (`--device karla_laptop`, assuming she did not use it then): 15
learned hosts, background at most 7, cutoff **8**. Thierry's night of 30.11. reaches 9 (cutoff 10), but
it includes Wise, GMX, uniclubs.ch and Life360. His Screen Time later showed the phone lay untouched
from 01:00 to 07:00 on both nights, so this was background; his cutoff was then chosen with Screen
Time (10, see "Thierry: Screen Time and switching on"). *(Karla's MacBook was later
calibrated on another window, cutoff 7 instead of 8, see "Karla: Screen Time and switching on"; so the
organisation rows of Karla and Thierry below are not what the portal shows.)*

**What the portal would show** (portal code path: export into a scratch cache, then the timeline;
Karla with her calibration, Thierry on the default cutoff 8):

| Person, day | Rule | Time in use | Use 00–06 | Went quiet | Back online | Quiet window | In use per hour (00 … 23) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Karla 29.11. | packets | 23.2 h | 355 min | – | – | – | `###+####+++#+###+##+####` |
| | organisations | 7.0 h | 10 min | 23:10 | 05:30 | 6.3 h | `.....2...3..2###98+4522.` |
| Karla 30.11. | packets | 23.0 h | 340 min | – | – | – | `++##++####+++###+##++###` |
| | organisations | 5.6 h | 0 min | 22:35 | 06:30 | 7.9 h | `......14#+.21588.2..382.` |
| Karla 01.12. (to 13:00) | packets | 13.2 h | 345 min | – | – | – | `#+#++########6..........` |
| | organisations | 5.2 h | 5 min | 22:35 | 06:35 | 8.0 h | `...1..136####3..........` |
| Thierry 30.11. | packets | 23.9 h | 360 min | – | – | – | `#############+##########` |
| | organisations | 4.8 h | 40 min | 00:55 | 05:00 | 4.1 h | `511..114164454311213315.` |
| Thierry 01.12. (to 13:00) | packets | 13.5 h | 360 min | – | – | – | `#############6..........` |
| | organisations | 2.1 h | 50 min | 22:55 | 08:00 | 9.1 h | `73......222261..........` |

Karla's 10 minutes at night on 29.11. are her known phone use at 05:26. On 01.12., without the
MacBook's own cutoff, the same night showed 130 minutes of "use"; with it, 5. Thierry's night use
(40 and 50 min at cutoff 8) was partly real: his Screen Time shows 28 and 33 minutes between 00:00
and 01:00 and none after.

**Criteria filter (solution 4) on the real data:**

| Person, day | Night packets (00–06) | Active night minutes | Longest inactivity |
| --- | --- | --- | --- |
| Karla 29.11., without / with | 130,020 / 33,136 | 306 / 192 | 0.15 h / 0.15 h |
| Karla 30.11., without / with | 163,704 / 29,660 | 315 / 166 | 0.15 h / 0.18 h |
| Thierry 30.11., without / with | 1,065,484 / 1,004,995 | 301 / 284 | 0.10 h / 0.10 h |

The filter removes 75–82 % of Karla's night packets, but the longest inactivity stays at about ten
minutes: apps keeping their connections alive, CDN traffic and hostless packets are still there, and
the thesis sleep features count every packet. Thierry's night traffic is mostly uploads, music and
updates, which the filter does not touch. **So the filter alone does not give real people a night in
the criteria; it stays off.** That would need the sleep and timing features to read the "in use"
slots instead of packets, a change to the thesis code.

## Review of PR 47 (30.11) and what changed

The review (on the PR) found four bugs, several weak spots in the method and smaller points. All were
fixed before PR 47 was merged (01.12.):

| Finding | Fix |
| --- | --- |
| The day view's per-device chart still used the packet rule, so it contradicted "Time in use" | Counts per device in the day records (`orgs_devices`, `orgs_hostless_devices`); the chart and the "How is in use counted?" text follow the rule |
| Changing the lists did not recompute the records, so old and new counts were mixed | `orgs.py` is part of `code_version`, and every record carries `orgs_version`; a person is judged by the organisation rule only when all records carry the current one (else packets, reason `outdated`) |
| One day without traffic switched the whole person back to packets | Days without traffic need no counts; empty days get zero counts |
| The phone's and the MacBook's background added up | Counted per device; in use when any device reaches the cutoff |
| DNS lookups alone counted, CDN-labelled traffic did not | Only traffic counts, under the name the device looked up |
| Calls and games (bare addresses) are invisible | Optional `hostless` cutoff per person; a note on days where most traffic had no hostname |
| Cutoff fitted on 2 slots of one person; person-specific hosts in the global list | Per-person calibration night (solution 3); deployment hosts kept apart from the generic lists |
| "No persona" was the only test for "real person" | `Profile.in_use` per person: `rule`, `cutoff`, `exclude`, `hostless`, `criteria_filter`; editing the profile keeps it |
| Real people were compared with the personas' packet-rule reference | The in-use tracks are compared only with people counted by the same rule |
| The portal did not say which rule was used | `params.active_rule`, `active_rule_reason`; the day view explains the rule and why it falls back |
| Local names, IP literals and `duckdns.org` counted | Excluded |
| The person's own view leaked device names through the new counts | Renamed like the packet series ("Device 1") |
| `--force` was described as needed | Not needed: merging changes `daily.py` and `orgs.py`, so the next export recomputes every record anyway (on the laptop all simulated days, on the HP within the hour) |

**Second review (01.12., Karla):** the reworked count had four bugs, three of them for one phone
with two addresses under one name (WiFi and VPN, as in Karla's profile since 01.12.). Fixed:

| Finding | Fix |
| --- | --- |
| The calibration overwrote a two-address device's cutoff with the address that sorted last (a phone with background 5 got cutoff 2) | Devices are counted by name in the calibration: one count, one cutoff |
| The packet bins of the second address replaced the first one's (`activity.devices`) | Bins are added up per name |
| Renaming a device or adding an address did not recompute the records, so a device cutoff by name stopped matching | Every record carries `names_signature`; a changed name recomputes the days |
| A device with only DNS lookups in the calibration window (asleep) got cutoff 2 | It gets no cutoff of its own (`quiet_devices`) and keeps the person's. After the review the same applies to a device whose traffic was only its own learned pollers: asleep as well, so its background while awake is unknown (with cutoff 2, its next update check with 3 organisations would count as use) |
| Two addresses of one device were merged by the larger count, not by their different organisations | Counted on (name, slot, organisation): a phone switching networks within a slot reaches the organisations of both (`ALGO_VERSION` 5, so old counts are outdated) |
| `calibrate --save` stopped with a traceback when the profile check failed | Reported as "not saved: …" (exit code 1) |
| An unlabelled device with its own cutoff could get another "Device N" in the overview than in the day view | Devices with their own cutoff are numbered right after the profile's devices in both views |
| (Thierry, after the second review) The person's own view still received `in_use`: device names and the hosts learned on the calibration night (Teams, SharePoint, LinkedIn); a phone with two addresses was listed twice | `in_use` stays with clinicians and parents (the rule is in `observed.params`); the person's device list has one entry per device |

Tests: backend 384 passed (pandas 2.3.3 and 3.1.2), frontend 115 passed, `tsc` clean.

## The four solutions

### 1. Score every rule against known use (`inuse_eval.py`)

Features per device and slot are computed once where the captures are, then every candidate rule is
scored against labels: packets (today), packets after the new lists (the comparison PR 47 lacked),
organisations with and without DNS lookups, organisations with 3+ packets, and hybrids (organisations or
hostless traffic, organisations or one busy service, organisations or one service downloading). Per rule:
precision, recall, F1, the same at night, and recall per kind of use.

```bash
python -m cmn_frontend.inuse_eval features gw_karla_a --from 2026-11-24 --to 2026-11-30 --out karla-slots.csv
python -m cmn_frontend.inuse_eval score karla-slots.csv --screen-time karla-screentime.csv
```

Screen Time is the label source for real people: iOS keeps about a week of minutes per hour
(Settings > Screen Time > See All App & Website Activity > Day, swipe back day by day). One row per hour:
`date,hour,minutes` (template: `process/inuse/screentime.template.csv`).

**Result on the scripted people** (14 days, 03.–16.11., all three; 3,100 slots of scripted use, 8,996
idle). Scripted devices are silent between their blocks, so precision is the same for every rule here
(0.93–0.95, the rest is block timing slack); only **recall** says something, and it shows what the
organisation rule misses:

| Recall | packets ≥ 50 | orgs ≥ 8 | orgs ≥ 3 | orgs ≥ 8 or hostless ≥ 1000 | orgs ≥ 5 or hostless ≥ 1000 |
| --- | --- | --- | --- | --- | --- |
| all use | 0.89 | 0.68 | 0.80 | 0.77 | 0.86 |
| at night (00–06) | 0.82 | 0.68 | 0.80 | 0.71 | 0.82 |
| phone check (615 slots) | 0.97 | 0.94 | 0.97 | 0.94 | 0.97 |
| social feed (591) | 1.00 | 0.88 | 1.00 | 0.88 | 0.98 |
| video stream (552) | 0.47 | 0.46 | 0.47 | 0.46 | 0.47 |
| music (296) | 1.00 | 0.93 | 1.00 | 0.93 | 1.00 |
| messaging (182) | 0.88 | 0.18 | 0.86 | 0.24 | 0.81 |
| video call (128) | 1.00 | 0.04 | 0.05 | 1.00 | 1.00 |
| voice call (100) | 1.00 | 0.11 | 0.19 | 1.00 | 1.00 |
| studying (85) | 1.00 | 0.27 | 0.89 | 0.27 | 0.80 |
| gaming (68) | 1.00 | 0.19 | 0.21 | 1.00 | 1.00 |

- A cutoff of 8 misses most messaging, studying, calls and games: these reach one or two services.
- Calls and games go to addresses without a hostname: `hostless ≥ 1000` finds every one of their slots.
- The cutoff matters more than anything else: 5 instead of 8 (with `hostless`) brings recall from 0.68
  to 0.86. How low it can go depends on the person's night background: solution 3.
- Video streams buffer in bursts, so about half of their slots have no traffic at all; no network rule
  finds them.
- Counting DNS lookups or not makes no difference on the scripted devices (Android, Windows), nor on
  the two iPhones: Karla's scores are identical, and for Thierry lookups only raise the counts by
  about 2 (lookups ≥ 12 scores like traffic ≥ 10, F1 0.94 each). Traffic only stays.
- The scripted devices are browsers in containers. Their apps load more trackers than native apps, so
  real recall is likely lower; precision against real background needs the real data.

### 2. Controlled app test

One evening, about two hours: each kind of use for 10 minutes, with 10 untouched minutes in between
(the phone locked on the table), times noted to the second. Template with the order:
`process/inuse/apptest.template.csv` (WhatsApp chat and call, Spotify with the screen on and locked,
YouTube, Instagram, Safari news, iMessage, FaceTime, a phone call over WiFi calling, two one-minute
phone checks). Then, on the HP:

```bash
python -m cmn_frontend.inuse_eval features gw_thierry_a --from 2026-12-01 --to 2026-12-01 --out apptest-slots.csv
python -m cmn_frontend.inuse_eval score apptest-slots.csv --intervals apptest.csv
```

The report gives the recall per kind of use (which apps a rule misses) and the false alarms in the idle
stretches, for every rule. Tested on synthetic data only (`tests/test_inuse_eval.py`).

### 3. Calibration night (`calibrate.py`)

The person leaves their devices untouched for a night. Everything they reach then is background:

- hosts reached in at least 20 % of the slots become the person's own excluded hosts (as hosts, not
  organisations: a chat app's keep-alive host is learned, the hosts it uses when the person chats
  still count);
- each device's cutoff is the most organisations it reached in a slot after that, plus 1 (at least 2);
  the person's cutoff, for devices without their own, is the highest;
- devices without traffic that night are named (their background is unknown), and so are devices
  that reached no counted organisation beyond their learned hosts (asleep: only DNS lookups,
  hostless packets or their own pollers); neither gets a cutoff of its own. `--device` calibrates
  single devices on another night, and earlier per-device results are kept.

```bash
python -m cmn_frontend.calibrate karla --night 2026-11-29 --night 2026-11-30        # report only
python -m cmn_frontend.calibrate karla --night 2026-11-29 --night 2026-11-30 --save
python -m cmn_frontend.calibrate karla --night 2026-12-01 --device karla_laptop --save
```

(Examples of the call; the windows Karla's saved calibration really used are in "Karla: Screen Time and
switching on".) A laptop has to be calibrated awake but unused, not asleep: see there.

`--save` writes `Profile.in_use` (rule, cutoff, exclude, the calibration report); the next hourly export
recomputes the person's days (their `in_use_signature` changed), then the portal uses the rule. A
second calibration night makes the cutoff safer. A night in which the devices had traffic in under
half the slots is refused (phone off or away). On the scripted people this is what happens: after the
thesis filter their devices send nothing at night, so there is nothing to calibrate. Real phones are:
see "Results on the real data" for Karla's and Thierry's nights. Tested on synthetic data as well
(`tests/test_calibrate.py`), including saving, exporting and the portal using the result.

### 4. The criteria of real people without the phone's background (opt-in)

The thesis criteria (sleep and timing: longest inactivity, night packets, first activity) see the same
mail sync and iOS housekeeping as the "in use" view. With `criteria_filter` in a person's `in_use`, the
export removes for that person, before computing the criteria: mail/calendar sync, the operating
system's services and this deployment's background (`orgs.criteria_background_mask`). CDNs and
hostless traffic stay (they carry sites, streams and calls), and so does iCloud (C7_F8/C9_F8 count
cloud uploads on purpose). The evaluation's daily tables are not used for such a person, since they
were computed without the filter.

```bash
python -m cmn_frontend.inuse_eval criteria gw_karla_a --from 2026-11-29 --to 2026-11-30
```

Checked on the scripted people (gw_social_anxiety_a, 05.–06.11.): every criteria value is identical
with and without the filter (their devices send none of this background), so the evaluation's people
are unaffected even if it were switched on. On synthetic IMAP polling at night, night packets go from
150 to 0 (`tests/test_inuse_eval.py`). On the real data it removes most night packets but leaves
no night in the sleep features, so it stays off (see "Results on the real data").

## Thierry: Screen Time and switching on (01.12.)

Thierry's Screen Time (iPhone, hours read from the day charts of 29.11., 30.11. and 01.12.; the read
values add up to the shown day totals within a minute) against his slot features. 50 hours with both
network data and Screen Time: 29.11. from 14:00 (the VPN recording began at 13:28), 30.11., 01.12.
until 16:00. An hour counts as used from 1 minute of screen time; 36 hours had use, 14 none (10 of
them at night). Both nights, 01:00–07:00 had no use at all, after 28 and 33 minutes between 00:00
and 01:00.

| Rule | False alarms (14 hours without use) | Missed hours (of 36 with use) | Error per hour |
| --- | --- | --- | --- |
| packets ≥ 50 (today) | 14 | 0 | 50.0 min |
| packets after the new lists ≥ 500 | 12 | 0 | 19.3 min |
| organisations ≥ 8 (the default) | 6 | 1 | 6.6 min |
| **organisations ≥ 10** | **2** | **2** | **5.4 min** |
| organisations ≥ 12 | 2 | 7 | 5.5 min |
| ≥ 10 or hostless ≥ 1000 packets | 5 | 1 | 6.3 min |

At 10 the two "false alarms" are one slot at 05:00 on 30.11. and 08:xx on 30.11., which had 0.3
minutes of use; the two misses are uses of 1–2 minutes. `hostless` only adds false alarms for him.

**Calibration** on both untouched nights (01:00–07:00): one learned host (`g.whatsapp.net`),
background at most 11, so the calibration proposes 12 (the night of 01.12. alone: 9). The 11 is a
single slot, 05:00 on 30.11.: iOS refreshing Instagram, Facebook, LinkedIn, Life360, Snapchat,
uniclubs.ch, Google and Microsoft in the background, probably before the usual waking time. With
12, long uses are missed (23:00 on 29.11. with 54 minutes of use, YouTube and WhatsApp reaching few
organisations), and of the 28 minutes of use after midnight on 30.11. only 5 are found (at 10: 15).

**Decision:** cutoff 10 (Thierry, 01.12.), the calibration's learned host kept. The price: the
05:00 refresh on 30.11. counts as use, so that night shows "back online 05:00". Written to his
profile on the HP (backup `profiles.json.bak-before-thierry-inuse-20261201-1654`); `in_use.calibration`
keeps the calibration report and why 10 was chosen. What the portal shows since (17:00):

| Day | Before (packets) | Now (organisations ≥ 10) | Screen Time |
| --- | --- | --- | --- |
| 30.11. | 23.9 h in use, 360 min 00–06, no quiet window | 3.8 h, 20 min, quiet 23:50–05:00 | 3 h 1 min, 28 min 00–01 |
| 01.12. (to 17:00) | 16.8 h, 360 min, none | 2.2 h, 25 min, quiet 22:55–08:55 | 1 h 49 min (to 16:32), 33 min 00–01 |

The calibration's rule (most background plus 1) protects against every false alarm seen on the
calibration nights, so one rare burst can push it too high; where Screen Time is available, it is
the better guide for the cutoff.

## Karla: Screen Time and switching on (01.12.)

Karla's Screen Time for 23.11. to 01.12., iPhone and MacBook separately (18 screenshots; the hourly
bars were measured in the images and add up to the shown day totals within a minute). Her captures
begin on 28.11. at 18:10, so 28.11. from 19:00 to 01.12. until 16:00 can be compared; the days before
have no traffic. An hour counts as used from 1 minute. Only hours in which the device had traffic are
judged: phone 66 hours (36 used, 30 not, 17 of these at night), MacBook 28 hours (11 used, 17 not, 6 of
these at night).

**What it confirms.** Neither device was used between 01:00 and 05:00 on 29.11., 30.11. and 01.12.
(the calibration nights), and the phone was used for 4 minutes at 05:xx on 29.11. (the known 05:26).

**MacBook: a sleeping night is the wrong calibration.** On Sunday 29.11. 15:00–20:15 the MacBook was on
but not used (Screen Time 0, confirmed by Karla), and still reached up to 21 organisations per slot:
WhatsApp, Spotify, Grammarly, GitHub, Microsoft, Claude and others polling. An awake MacBook polls
services a sleeping one does not, so three windows were compared (report only):

| MacBook calibrated on | Learned hosts | Cutoff | Used hours found (of 11) | False alarms (17 hours without use) | Time in the used hours (Screen Time 7.2 h) |
| --- | --- | --- | --- | --- | --- |
| night 30.11. 22:00 – 01.12. 08:00 | 16 | 9 | 11 | 6 (all on Sunday) | 8.5 h |
| night and Sunday together | 26 | 16 | 10 | 0 | 5.8 h |
| **Sunday 29.11. 15:00–20:15** | **43** | **7** | **10** | **0** | **7.8 h** |

Together, the night dilutes the Sunday pollers below the 20 % of slots, so fewer are learned and the
cutoff has to rise to 16. The Sunday window is the calibration in use. On Sunday itself, 0 false alarms
is true by construction; the night of 30.11.–01.12. is an independent check: the MacBook stayed at 4
organisations or fewer. The one missed hour is 01.12. 13:xx (27 minutes of use).

**Phone.** Calibrated on the untouched hours of three nights (29.11. 00:00–05:00, 29.11. 23:00 – 30.11.
06:00, 30.11. 23:00 – 01.12. 06:00). Alone this gives cutoff 7 (one slot at 03:xx on 01.12. reached 6).
Learned hosts apply to the whole person, so with the MacBook's 43 hosts left out as well the background
is at most 5 and the cutoff is **6**. Against Screen Time, with those hosts left out:

| Phone rule | False alarms (30 hours without use) | of these, hours with 0 minutes | Missed hours (of 36) | Error per hour | Time in use (Screen Time 9.7 h) |
| --- | --- | --- | --- | --- | --- |
| packets ≥ 50 (before) | 30 | 23 | 0 | 47.3 min | 61.7 h |
| organisations ≥ 5 | 5 | 1 | 1 | 5.7 min | 13.9 h |
| **organisations ≥ 6** | **4** | **0** | **4** | **4.8 min** | **11.4 h** |
| organisations ≥ 7 | 4 | 0 | 5 | 4.7 min | 10.2 h |
| organisations ≥ 8 (the default) | 4 | 0 | 8 | 5.1 min | 7.8 h |

The 4 "false alarms" at 6 are hours with 0.2–0.4 minutes of use. The 4 missed hours have 7–12 minutes
of use. On the idle night hours the packet rule showed 960 minutes of use, the new rule 0 (partly by
construction, since the nights are the calibration; the hours by day are independent of it).

**Saved** to her profile on the HP on 01.12. at 17:04 (backup
`profiles.json.bak-before-karla-calibration-20261201-1702`; only her `in_use` changed): rule `orgs`,
`device_cutoffs` `karla_phone` 6 and `karla_laptop` 7, 43 own hosts, 7 for any other device. The MacBook
has to be saved first, so that the phone's calibration leaves its hosts out:

```bash
python -m cmn_frontend.calibrate karla --window "2026-11-29 15:00" "2026-11-29 20:15" --device karla_laptop --save
python -m cmn_frontend.calibrate karla --window "2026-11-29 00:00" "2026-11-29 05:00" \
    --window "2026-11-29 23:00" "2026-11-30 06:00" --window "2026-11-30 23:00" "2026-12-01 06:00" \
    --device karla_phone --save
```

`in_use.calibration` holds only the last of the two reports (the phone's); the MacBook's window is
documented here. The hourly export of 17:10 recomputed all her days without errors (finished 17:16). Read
afterwards with the portal's own code, all data read-only: the rule is active (reason `ok`), and all four
days carry the current settings. The pages themselves were not checked; the quiet windows, read live later (Thierry): 23:10–05:30
(29.11.), 22:25–06:30 (30.11.), 22:35–06:35 (01.12.):

| Day | Before (packets) | Now (organisations) | Use 00–06 before / now | Screen Time phone / MacBook | In use per hour (00 … 23) |
| --- | --- | --- | --- | --- | --- |
| 28.11. (from 18:10) | 2.1 h | 0.3 h | 0 / 0 min | – | `..................3....1` |
| 29.11. | 23.2 h | 4.0 h | 355 / 10 min | 2 h 2 min / 1 h 39 min | `.....2...3..2#72257.411.` |
| 30.11. | 23.0 h | 5.3 h | 340 / 0 min | 3 h 5 min / 7 h 48 min | `......14#+.21587.2..282.` |
| 01.12. (to about 17:10; packets to 16:45) | 16.2 h | 5.6 h | 345 / 0 min | 4 h 22 min (to 16:34) / 5 h 49 min (to 16:08) | `......126####5122.......` |

One slot of 29.11. comes from an unnamed device, 10.42.0.138, seen in one 5-minute file at 13:00. The
MacBook's fixed address 10.42.0.22 starts in the same file, so it is most likely the MacBook on a
temporary address (not confirmed); without it the day has 3.9 h.

The 10 minutes on 29.11. are the known use at 05:26. The phone and MacBook overlap, so their Screen
Times do not add up to the person's time in use. Much of the MacBook's use is missing on the portal
because it was not on the gateway's network then: 12 further used hours had no traffic from it.

Since the criteria's timing features come from the in-use slots (18:00), her longest inactivity
looks short (29.11. 4.1 h, 30.11. 2.6 h, 01.12. 1.7 h) although her nights were quiet: the thesis measures it as the
longest gap *between two packets of the same calendar day*. When nothing is in use after midnight,
the night starts at 00:00 without a packet before it, and the gap until her first use is not
counted. The scripted people have the same property (median 7–8 h only because they often have
night blocks after midnight), so the criteria of real and simulated people are computed the same
way; a measure across midnight would change the thesis definition for everyone.
**Changed 05.12. for everyone (profiles/thesis-alignment.md B14):** since sleep onset and wake (C4_F1, C4_F2)
cross midnight, one definition for everyone pointed the other way; the longest inactivity now also runs from
22:00 the day before, for the real and the simulated people alike (from 00:00 when the day before is not known).
The night checks C4_F5 are not in the real people's C4 for the same background (review of PR 76).

**Open:** on 01.12. around 11:50 the MacBook reached 272 organisations in one slot; that is a program,
not browsing. The slots around it are in use anyway.

## The criteria's timing features from the in-use slots (01.12.)

The organisation rule fixed the portal's first layer (quiet window, time in use, night use), but the
thesis criteria behind the second layer still measured sleep and timing from every packet: for a
real phone the night was always "active" (Karla's longest inactivity about 9 minutes, Thierry's
about 6), on the same page as a quiet window from 23:10 to 05:30. The criteria filter (solution 4)
did not change that.

For a person with the organisation rule and a cutoff of their own (`in_use`), the export now
computes the criteria a second time, on the packets of each device in the slots where that device
was in use (`daily.in_use_rows`), and takes the **timing features** from there
(`daily.TIMING_FEATURES`). A timing feature measures when and how much the devices were active,
from all traffic: activity per minute or hour, idle gaps, sessions over all packets, the first
activity, night against day. That is all of C4 (sleep: onset, waking, onset variability, duration,
micro-sessions and gaps at night, daytime idle, night/day bytes) and the timing features of C1
(longest inactivity, active night minutes, late-night share, night/day ratios, IS/IV, minute and
hourly variability), C5 (short sessions, session variability), C6 (midday idle, active sessions,
idle ratio, upload per active hour, request rhythm, first activity and its delay) and C8 (DNS
bursts, notification micro-sessions). Features about **what** was used (sites, chats, searches,
uploads, DHCP) stay on all traffic. The thesis code is unchanged; the simulated people never have
`in_use`, so their records and the evaluation do not change. `"timing_from_use": false` in a
person's `in_use` switches it off; a changed cutoff recomputes the days.

Thierry's real days (HP, scratch container, his cutoff 10):

| | 30.11., all traffic | 30.11., in use | 01.12., all traffic | 01.12., in use | Screen Time |
| --- | --- | --- | --- | --- | --- |
| Longest inactivity | 0.1 h | 4.1 h | 0.1 h | 7.9 h | none 01:00–07:00 |
| Active minutes 00–06 | 301 | 19 | 298 | 24 | 28 and 33 (00–01) |
| Sleep onset (minutes after 22:00) | 419 | 175 (00:55) | – | – | last use before 01:00 |
| First activity of the day | 04:02 | 05:02 | 04:02 | 08:56 | 07:xx |
| Daytime idle 08–18 | 17 % | 76 % | 19 % | 80 % | |
| Different sites (content) | 224 | 224 | 194 | 194 | |

The criterion scores move less, since three days are hardly a baseline yet: C1 on 30.11. from 0.19 to
0.06, C8 on 29.11. from 0.34 to 0.16, C4 on 30.11. from 0.72 to 0.65 (he did use the phone until
almost 01:00). On 30.11. the iOS refresh at 05:00 ends the night in both layers: first activity
05:02 instead of about 07:00.


## Laptop night rule (05.12.)

On the night of 01./02.12. Karla's MacBook counted as in use at 01:00, 02:05 and 03:45 while she was
asleep: open browser tabs (LinkedIn, MediaMarkt, Vivenu, Galaxus) refreshing about once an hour reached
7 to 9 organisations, just enough for the laptop's cutoff of 7. The Sunday calibration could not learn
them, since those tabs were not open then. Details, alternatives and Thierry's review:
[LaptopNightRule.md](LaptopNightRule.md).

**The rule (opt-in per profile, `in_use.night_isolated_devices`):** for the listed devices, a slot in
use between 00:00 and 06:00 counts only when the slot right before or after it, on the same device, is
in use too. Neighbours are looked up over the whole day (05:55 stays when 06:00 is in use), never in the
day before. It runs per device after the hostless packets, in the portal (`observed._orgs_active`, the
day view in `DayDetail.tsx`) and in the export (`daily.active_slots`) alike, and is a candidate in
`inuse_eval.py` ("orgs >= k, lone night slots dropped", applied only to the devices named with
`--night-devices`, or to the only device in the features; otherwise not scored).

On Karla's records it would drop all three slots on 02.12. and the lone 04:00 slot on 03.12., and keep
the real use just after midnight on 03.12. Against the MacBook's Screen Time for 02.–04.12. (49 hours
with traffic): false alarms 14 → 10, all 4 between 00:00 and 06:00 gone, nothing missed; the rest are
lone refreshes in the early morning and evening, outside the window (LaptopNightRule.md). Not switched
on yet.

`inuse_eval.features` did not pass `--exclude` on (a person's calibrated hosts were counted anyway);
fixed on 05.12., its counts now match the portal's day records.


## Limitations

- **Single-service use stays the main weakness.** Even with `hostless`, messaging, studying and short
  posts reach few organisations; a person's calibrated cutoff decides how much of it is found.
- **Apple's own apps never count as use** (iMessage, FaceTime, Apple Music, App Store, iCloud Photos);
  the controlled test measures how much this matters.
- **Streams buffer:** half of the video-stream slots have no traffic, for every rule.
- **Little ground truth:** Screen Time of two people over about three days (Thierry 50 hours; Karla's
  phone 66 and MacBook 28 hours, one Sunday as the MacBook's calibration). The same days set and check
  the cutoffs in part; a new week would be an independent check, and would show whether Thierry's iOS
  refresh at 05:00 recurs.
- **Learned hosts are per person, not per device:** the MacBook's pollers (43 hosts, e.g. Teams, WhatsApp,
  Spotify, Grammarly, Claude) no longer count on the phone either. No used hour of Karla's phone was lost
  by it at cutoff 6, but very light use of only these services can be missed on both devices.
- **A calibration window has to match how the device is left:** a sleeping laptop says nothing about an
  awake, unused one (see Karla's MacBook).
- **Use outside the gateway's network is invisible**, e.g. 12 used hours of Karla's MacBook.
- **Encrypted DNS** (Karla's phone reaches Quad9) hides hostnames; such traffic only counts with
  `hostless`.
- **The thesis sleep and timing criteria of real people** are only as good as the in-use slots
  (see above): a background burst counted as use ends the night, and single-app use below the cutoff
  is missed there as well. People without their own cutoff still get them from all traffic.

## Steps on the HP

All read-only for the portal until the last step. Settings for the commands as in
`frontend/deploy/portal-export-real` (`CMN_PROCESSED`, `CMN_HOME`, ...), e.g. in a separate container.

Done on 01.12. in `/tmp/pr47-eval` on the HP (`run.sh`: the portal image, the branch code mounted
read-only over it, all data read-only, `--network none`): features for both, scores against Karla's
known use, calibration reports and runs, export and portal values, criteria comparison, and the backend
tests inside the image. Still to do:

1. **Screen Time:** Thierry and Karla: done (see above). Karla's MacBook window and VPN address: done.
2. **Scores:** `inuse_eval features` for the Screen Time days, then `inuse_eval score --screen-time`.
   Thierry: done, cutoff 10. Karla: done, phone 6, MacBook 7.
3. **Controlled test** (one evening, `apptest.template.csv`), then `inuse_eval score --intervals`.
4. **Calibration:** done for both (Karla: phone 6 on three untouched nights with the MacBook's hosts
   left out, MacBook 7 on Sunday 29.11. 15:00–20:15, on but unused: a laptop is calibrated the way it is
   left; Thierry: 30.11. and 01.12., proposed 12, cutoff 10 chosen with his Screen Time). For a new
   person: their devices untouched (a laptop awake but unused), `calibrate --window ... --device ...`,
   then `--save` once the report looks right (needs `CMN_HOME` writable). `hostless` stays off: for
   Thierry it only added false alarms.
5. **Criteria:** the filter stays off; the timing features come from the in-use slots for everybody
   with their own cutoff (deployed 01.12., 18:00: Thierry and Karla).
6. **Switch on:** merged and deployed on 01.12. (the previous images are kept as
   `cmn-portal-v3:pre-pr47`, `pre-pr50` and `pre-pr51`); on for Thierry (16:54) and for Karla (saved
   17:04, applied by the export of 17:10; backup `profiles.json.bak-before-karla-calibration-20261201-1702`).
   `CMN_ACTIVE_ORGS` stays unset: it is only the default for real people without their own setting.

**Switching off** for a person: set their `in_use` to `{"rule": "packets"}` (or restore the profile
backup) and run the export (`sudo systemctl start cmn-portal-export.service`).
