# Background traffic on real devices: "in use" around the clock

Status 30.11.2026: analysed; a fix was proposed in PR 47 (branch `portal-active-orgs`), reviewed, and
reworked after the review (branch `portal-active-orgs-review`). Everything is **off by default** and not
deployed; the portal still uses the packet rule. What is still missing is the check against real use
(Screen Time, a controlled app test, a calibration night): see "Steps on the HP" at the end.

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
phone and the MacBook were counted together. The reworked count (below) differs on both points, so the
numbers and the cutoff of 8 have to be computed again on the HP.

## Solution: count organisations instead of packets

For each person, day, device and 5-minute slot (`frontend/backend/cmn_frontend/orgs.py`):

1. Start from the same packets as today: the person's devices, after the existing background filter.
2. Give each packet its hostname from the DNS answers (as today, `ResolvedHost`). When that name is a
   CNAME target (`e1234.dscb.akamaiedge.net`), use the name the device looked up (`www.galaxus.ch`):
   the ingest keeps an answer's CNAME targets in `DNS_ANS_IPS`.
3. Leave out, **for this count only** (they stay in the data for all other features):
   - **Mail, calendar and contacts sync:** Outlook/Office 365 and Microsoft's sync servers, `imap.`,
     `pop.`, `smtp.`, CalDAV/CardDAV (also iCloud's), Google Calendar.
   - **Operating system and infrastructure:** Apple and iCloud domains, content-delivery and DNS
     networks (`akamai`, `akadns`, `fastly`, `cloudfront`, `azureedge`, `msedge`, `one.one.one.one`),
     WiFi calling registration (`3gppnetwork.org`), certificate checks (`digicert`), `.arpa`, `.apple`.
   - **This deployment's background**, kept apart so a new site knows what to replace: Swisscom's
     carrier WiFi (`pwlan.ch`, `ellb.ch`), the gateway's DuckDNS name (the phone's WireGuard app
     resolves it), the HSG integration service.
   - **Local names:** `*.local`, `*.lan`, `*.home`, `fritz.box`, single labels, IP addresses.
   - **The person's own background hosts**, learned from a calibration night (solution 3).
   - **Packets without a known hostname**, and **DNS lookups**: only traffic counts. A phone looks up
     many names it never connects to (prefetching, SDKs that give up).
4. Reduce the rest to organisations, i.e. the registered domain (`static03.galaxus.com` →
   `galaxus.com`; two-part suffixes such as `co.uk` stay whole).
5. Count the different organisations per device and slot. The person is in use in a slot when **any**
   device reaches the cutoff, so the background of a phone and a laptop never adds up.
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

- Without ground truth from Thierry it is open whether 00:00–03:00 and 05:00–08:00 on 30.11 were
  real use (Spotify, chats) or background.

## Review of PR 47 (30.11) and what changed

The review (on the PR) found four bugs, several weak spots in the method and smaller points. All are
fixed on `portal-active-orgs-review`:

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
- Counting DNS lookups or not makes no difference on the scripted devices (Android, Windows); on an
  iPhone it may, which the HP run will show.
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
- the cutoff is the most organisations any device reached in a slot after that, plus 1 (at least 2).

```bash
python -m cmn_frontend.calibrate karla --night 2026-11-30                 # 01:00-05:00, report only
python -m cmn_frontend.calibrate karla --window "2026-11-29 23:30" "2026-11-30 05:00" --save
```

`--save` writes `Profile.in_use` (rule, cutoff, exclude, the calibration report); the next hourly export
recomputes the person's days (their `in_use_signature` changed), then the portal uses the rule. A
second calibration night makes the cutoff safer. A night in which the devices had traffic in under
half the slots is refused (phone off or away). On the scripted people this is what happens: after the
thesis filter their devices send nothing at night, so there is nothing to calibrate. Real phones are.
Tested on synthetic data (`tests/test_calibrate.py`), including saving, exporting and the portal
using the result.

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
150 to 0 (`tests/test_inuse_eval.py`). The effect on Karla's and Thierry's criteria needs the HP run.

## Limitations

- **Single-service use stays the main weakness.** Even with `hostless`, messaging, studying and short
  posts reach few organisations; a person's calibrated cutoff decides how much of it is found.
- **Apple's own apps never count as use** (iMessage, FaceTime, Apple Music, App Store, iCloud Photos);
  the controlled test measures how much this matters.
- **Streams buffer:** half of the video-stream slots have no traffic, for every rule.
- **The real data has not been re-run** with the reworked count. The numbers in "Result on the real
  data" (first version) and the cutoff of 8 are therefore placeholders until the steps below are done.

## Steps on the HP

All read-only for the portal until the last step. Settings for the commands as in
`frontend/deploy/portal-export-real` (`CMN_PROCESSED`, `CMN_HOME`, ...), e.g. in a separate container.

1. **Screen Time:** Karla and Thierry each note minutes per hour for the last 7 days
   (`process/inuse/screentime.template.csv`), especially nights and mornings.
2. **Features and scores:** `inuse_eval features` for both for those days, then `inuse_eval score
   --screen-time`. This picks the rule family and shows the night recall at different cutoffs.
3. **Controlled test** (one evening, `apptest.template.csv`), then `inuse_eval score --intervals`.
4. **Calibration night** for each person (phone untouched, charging), `calibrate --night`, then with
   `--save` once the report looks right (needs `CMN_HOME` writable). Add `"hostless": 1000` to the
   person's `in_use` if step 2 or 3 shows it helps without false alarms at night.
5. **Criteria:** `inuse_eval criteria` for a few days; switch `criteria_filter` on per person only
   if the sleep criteria then match Screen Time better.
6. **Switch on:** merge, rebuild the portal image; the hourly export recomputes the records. The
   calibrated people use the organisation rule from their profile; `CMN_ACTIVE_ORGS` is only the
   default for real people without one.

**Switching off:** set the person's `in_use` to `{"rule": "packets"}` (or remove it and unset
`CMN_ACTIVE_ORGS`). **Not deployed so far:** nothing of this has reached the portal.
