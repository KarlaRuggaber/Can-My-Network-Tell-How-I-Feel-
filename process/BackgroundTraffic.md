# Background traffic on real devices: "in use" around the clock

Status 30.11.2026: analysed, and a fix is implemented on the branch `portal-active-orgs` for review.
The fix is **off by default** and not deployed; the portal still uses the packet rule.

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

| Slot | What it was | Packets | Different hostnames | Organisations (see below) |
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

## Solution: count organisations instead of packets

For each person, day and 5-minute slot:

1. Start from the same packets as today: all the person's devices, after the existing background
   filter.
2. Give each packet its hostname from the DNS answers (as today, `ResolvedHost`).
3. Leave out three groups of hostnames **for this count only** (they stay in the data for all other
   features):
   - **Mail, calendar and contacts sync:**
     - Outlook/Office 365 and Microsoft's sync servers (`*.tm.svc.cloud.microsoft`)
     - `imap.`, `pop.`, `smtp.`
     - CalDAV/CardDAV (also iCloud's), Google Calendar
     - `integration.unisg.ch`
   - **Operating system and infrastructure:**
     - Apple and iCloud domains (`apple.com`, `icloud.com`, `icloud-content.com`, `aaplimg.com`,
       `apple-dns.net`, App Store/iTunes, Apple News, …)
     - content-delivery and DNS networks (`akamai`, `akadns`, `fastly`, `cloudfront`, `azureedge`,
       `msedge`, `one.one.one.one`)
     - WiFi calling and the carrier's WiFi (`3gppnetwork.org`, `pwlan.ch`, `ellb.ch`)
     - certificate checks (`digicert`)
     - `.arpa` and Apple's own top-level domain `.apple`
   - **Packets without a known hostname.**
4. Reduce the rest to organisations, i.e. the registered domain (`static03.galaxus.com` →
   `galaxus.com`).
5. Count the different organisations in the slot.
6. The slot is "in use" when the count reaches the cutoff `CMN_ACTIVE_ORGS`, proposed **8**.

The quiet window, time in use, night use and hourly bars are then derived from these slots as
before.

**Why it works.** When a person really uses the phone, the app or website reaches many different
companies: the service itself plus its analytics, ads and CDNs. The phone's own maintenance is mostly
Apple, plus a few apps refreshing. Sync moves a lot of data, but always to the same few servers.

### Implementation (branch `portal-active-orgs`)

| File | Change |
| --- | --- |
| `frontend/backend/cmn_frontend/orgs.py` (new) | The exclusion lists and the count per slot |
| `frontend/backend/cmn_frontend/daily.py` | The export stores the counts in each day record (`activity.orgs`, 288 numbers), next to the packet counts |
| `frontend/backend/cmn_frontend/observed.py` | Setting `CMN_ACTIVE_ORGS` (default 0 = off); `build(..., active_orgs=)` picks the rule; the rule used is reported in `params.active_rule` |
| `frontend/backend/cmn_frontend/api.py` | `orgs_cutoff()`: the cutoff only for people without a scripted persona |
| `frontend/backend/tests/test_orgs.py` (new) | Exclusions, counting, both rules, scope |
| `frontend/README.md`, `frontend/web/src/api.ts` | Setting documented, API type extended |

Safeguards:

- **Off by default.** Without `CMN_ACTIVE_ORGS`, nothing changes for anyone.
- **Only real people.** People with a scripted persona (the simulated runs) always keep the packet
  rule, so the evaluation results do not change.
- **One rule per person.** The organisation rule is used only when every day record of the person
  has the counts. Otherwise the person stays on the packet rule, so old and new days are never mixed.
- **Only layer 1 of the portal** (what the network saw). The DSM criteria features compute their own
  activity and are unchanged. Whether they have the same problem has not been checked yet.

### Result on the real data

Computed on the HP on 30.11 ~08:50 with the branch code, in a separate container writing to a
temporary folder (the portal's records were not touched). Hourly bars: in-use slots per hour, `.` =
none, `#` = all 12, `+` = 10–11.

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

## Limitations

- **Single-app use can fall below the cutoff.** Chatting only on WhatsApp reaches 2–3 organisations,
  and the same goes for only listening to Spotify or reading one app without ads. Karla's 05:30 slot
  reached 10 partly because claude.ai loads analytics services (Datadog, Sentry, Sift). This is the
  main weakness.
- **Apple's own apps never count as use:** iMessage, FaceTime, Apple Music, Apple News, App Store,
  iCloud Photos. Websites in Safari still count through their own domain.
- **Background with many organisations would count as use.** An app refreshing in the background
  with several ad and analytics services can come close. The 01:30 burst reached 7, only one below
  the cutoff.
- **The cutoff of 8 comes from two of Karla's nights.** The margin is small (real use 10 vs.
  background 7).
- **Not yet checked:** Karla's MacBook (counted together with her phone; hardly active on these two
  nights) and Thierry's phone (no ground truth).

## Deploying, switching off, removing

**If approved:**

1. Merge `portal-active-orgs` into `main`, then on the HP `sudo git -C /opt/can-my-network pull`
   and update the portal's copy and image (`frontend/deploy/deploy-gateway.sh` from the laptop).
2. Recompute the real people's day records once, so every day has the counts:
   `sudo portal-export-real --force` on the HP, after installing the updated script to
   `/usr/local/bin` (afterwards the hourly timer keeps them up to date).
3. Add `CMN_ACTIVE_ORGS: "8"` to the portal's `environment` in `frontend/deploy/docker-compose.yml`
   and restart the portal.

**Switching off later:** remove `CMN_ACTIVE_ORGS` (or set `0`) and restart the portal. The counts
stay in the day records but are not used.

**If not approved:** close the pull request and delete the branch. Nothing of it has reached the
portal.

## Next steps

1. Thierry reviews the pull request. He also says when he used his phone in the night of 30.11.
2. Karla notes roughly when she uses her phone and MacBook for two to three days, especially at
   night and in the morning, to tune the cutoff and check how much single-app use is missed.
3. Check whether the DSM criteria features (sleep and timing) are affected by the same background
   traffic.
