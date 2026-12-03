# Project Process Log: Can My Network Tell How I Feel?

**Team:** Karla Ruggaber, Thierry Suhner
**Supervisor:** Dr. Bruno Rodrigues
**Period:** 14.09.2026 – 15.01.2027
**Weekly supervisor meeting:** every Friday

## Key Dates

| Date       | Milestone                  |
|------------|----------------------------|
| 07.10.2026 | Zwischenpräsentation       |
| 02.12.2026 | Abgabe des Videos          |
| 06.12.2026 | Abgabe Präsentationsfolien |
| 08.12.2026 | Abschlusspräsentation      |
| 15.01.2027 | Projektdokumentation       |

---

<details>
<summary><b>Week 1</b> (14.09 – 20.09)</summary>

**Kick-off meeting:** Mo 14.09
- **Done:** Introduction to the project, scope
- **Next / open:** Handover of hardware
- **Blockers / notes:**

**Hardware-Handover:** Di 15.09
- all of the hardware is stored at the CS-Building

</details>

<details>
<summary><b>Week 2</b> (21.09 – 27.09)</summary>

**Call with Lukasz (Psychology Expert):** Thu 24.09
- Lukasz will be kept in the loop
- He will give iterative feedback on profiles and our work in general

**Supervisor meeting:** Fri 25.09
- **Done:** recap on meeting with Lukasz
- **Next / open:** start on thinking about profiles
- **Blockers / notes:**

</details>

<details open>
<summary><b>Week 3</b> (28.09 – 04.10)</summary>

**Supervisor meeting:** Fri 02.10
- **Done:** discussed outline for presentation / hardware setup
- **Next / open:** set up hardware, make presentation
- **Blockers / notes:**

What we did today: we worked the entire day on the hardware setup. The entire process is documented in the file process/HardwareSetup.md.

</details>

<details>
<summary><b>Week 4</b> (05.10 – 11.10) 🎯 Wed 07.10: Zwischenpräsentation</summary>

**Supervisor meeting:** Fri 09.10
- **Done:**
- **Next / open:**
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 5</b> (12.10 – 18.10)</summary>

**Supervisor meeting:** Fri 16.10
- **Done:**
- **Next / open:**
- **Blockers / notes:**

**Live ingest and app deployment:** Fri 16.10
- **Done:**
  - Live ingest service `tapingest`: every 60 s capture from tapcap is converted into the app's 5-min Parquet partitions within ~10 s, assigned per IP via `devices.csv` (one dataset = one person). Runs as a systemd service on the gateway.
  - Thesis app adapted: shared PCAP parser (upload and ingest give identical rows); pages 01/02 now pick up data that grows while the app runs.
  - Docker installed on the gateway with `"iptables": false` (firewall verified unchanged). The app runs in a container on localhost only, reachable via SSH tunnel.
  - Approach for traffic generation decided: one scheduler (profile + seed → ground-truth plan), executed live by runner containers on a separate `br-sim` network, later synthetically by stitching recorded activity snippets into PCAPs.
  - Runner container (Karla) and scheduler started as parallel work items.
  - Background filter in the ingest (MasterThesisInc §3): AP/controller traffic, broadcasts, mDNS/SSDP/NTP and gateway services are dropped and counted per rule (~9 % of today's packets). Today's data rebuilt with it.
  - Thesis app imported into this repo (`app_pcap_to_dsm5/`, with permission; first commit unchanged, our changes on top). The gateway now runs a `git clone` of this repo, so updates are a `git pull`.
- **Next / open:**
  - Connect `br-sim` (second capture folder, shared `devices.csv`), first end-to-end pilot with one container
  - Remove temporary sudo rule and deploy key on the gateway; delete the old `/opt/app_pcap_to_dsm5_public` after a few days
  - Validation on real data (MasterThesisInc §8, steps 3–6)
- **Blockers / notes:** Full documentation: [Deployment.md](Deployment.md). Origin and licence note of the imported app: [`app_pcap_to_dsm5/ORIGIN.md`](../app_pcap_to_dsm5/ORIGIN.md).

**Traffic runner and br-sim network:** Fri 16.10
- **Done:**
  - **`traffic-runner/` (merged in PR #1)**
    - Docker image based on the official Playwright Python image 1.63.0, all versions pinned.
    - CLI that runs one activity from the activity catalog as a simulated phone or laptop with a fixed MAC/IP. It writes one ground-truth row per run (`start,end,device,activity_id,domains,profile,seed,block_id,status`) to a shared, file-locked CSV.
    - Randomness comes only from `seed` + `block_id`, so the same seed gives the same page sequence. A test checks this without network.
  - **Implemented activities:** `phone_check`, `browse`, `repeat_visit_loop`, `video_stream` (YouTube at 144p, SRF on-demand at its lowest level), `music_background` (SRF 3 MP3 stream) and `idle_connected`.
  - **Stubs:** the activities that need test accounts (`messaging`, `social_post`, calls) log `not_implemented`.
  - **Configuration:**
    - The domain sets of catalog §3 are in `config/mixes.yaml`.
    - `config/devices.csv` (same format as the ingest's `devices.csv`) is validated, and `docker-compose.yml` is generated from it.
  - **Local tests:** every activity ran for 2 min against real pages and wrote a correct log row; 96 offline tests pass. The measured data volume is in the runner README §6. A page view costs about 5–15 MiB, YouTube at 144p about 1–2 MiB/min.
  - **Fixes from the real runs:**
    - Chromium now runs in full new-headless mode; the stripped headless shell is blocked by digitec/galaxus/zalando.
    - Cookie banners are rejected in two steps and never accepted; SRF only starts its player after this choice.
    - Media that reports "playing" without data now counts as an error.
  - **Gateway, network part (with backups in `/root/tapgw-backup-20261016-1602/`):**
    - Docker network `sim` (bridge `br-sim`, 10.42.1.0/24).
    - nftables: DNS + ping from br-sim, forward br-sim → internet, no forwarding to eno1.
    - dnsmasq also serves DNS on 10.42.1.1.
  - **Gateway, capture part:**
    - `tapcap@br-sim` writes to its own folder `/var/lib/tapcap/sim/ready/`.
    - `tapfeed@br-sim` adds SNI only; DNS stays with tapfeed@eno1, so nothing is logged twice.
  - **Acceptance on the gateway:**
    - two containers ran in parallel, both `ok`
    - 181 SNI events from 10.42.1.11/.12 with the right MACs in `feed.ndjson`
    - 7k–11k packets per device and minute in the sim pcaps
    - a real phone kept internet access after every step
- **Next / open:**
  - **Ingest:**
    - Add `--watch /var/lib/tapcap/sim/ready` to `tapingest`, so the simulated devices actually reach the Parquet data.
    - Keep one `devices.csv` for runner and ingest. The runner does not accept `#` comment lines yet.
  - **Chromium background traffic:** Chromium connects to `android.clients.google.com`, which the pipeline counts as google.com = PRODUCTIVITY. Suppress it before running profiles; a follow-up session is proposed.
  - **Decide:** cookie consent (reject vs. accept), an audio source for `music_background` that is in the STREAMING list, and dataset names without trailing digits (`group_prefix()`).
  - **Gateway operation:**
    - Run the runner from the git clone in `/opt/can-my-network/traffic-runner` instead of the copy in `~/traffic-runner`, so updates are a `git pull`.
    - (done, 16.10 evening) The remaining activities were also run on the gateway, all `ok`:
      - `repeat_visit_loop`: 12 MiB
      - `music_background`: 2 MiB
      - YouTube video: 7 MiB, at 240p on the laptop role
      - `idle_connected`: 0
  - **Next milestone:** scheduler (profile + seed → plan) that calls `scripts/run-activity.sh`, then a first end-to-end pilot.
- **Blockers / notes:**
  - **Retention:** `/etc/tmpfiles.d/tapcap.conf` has age `2d` on `/var/lib/tapcap/ready`, so `systemd-tmpfiles-clean` deletes pcaps older than two days. This contradicts "nothing is deleted automatically" in HardwareSetup/Deployment. The sim folder has no age.
  - **Three problems on the gateway, all fixed:**
    - Ubuntu's `docker.io` pulled in `ubuntu-fan`, whose `bind-interfaces` clashed with `bind-dynamic` and stopped dnsmasq for about a minute (rolled back at once). Test dnsmasq with `systemd-helper checkconfig`, not plain `dnsmasq --test`.
    - `docker compose exec` reads the terminal and hung in pasted blocks; always use `< /dev/null` or `scripts/run-activity.sh`.
    - The terminal app on the laptop lacked the macOS "Local Network" permission ("No route to host").
  - **Documentation:**
    - [traffic-runner/README.md](../traffic-runner/README.md) (usage, gateway steps, data volume, limitations)
    - [HardwareSetup.md §15](HardwareSetup.md) (gateway changes)

</details>

<details>
<summary><b>Week 6</b> (19.10 – 25.10)</summary>

**Supervisor meeting:** Fri 23.10
- **Done:**
- **Next / open:**
- **Blockers / notes:**

**Runner integration and first end-to-end pilot:** Fri 23.10
- **Done:**
  - Runner moved into the git clone on the gateway; the ingest now watches the br-sim capture folder and reads the runner's `devices.csv` (one list for both).
  - First end-to-end pilot: `student01_phone` browsed www.nzz.ch for 5 min. Dataset `gw_student_01` appeared in the app; 99.9 % of its rows fall inside the ground-truth block, the visited site and its hosts are in the DNS data. Details: [Deployment.md](Deployment.md) §7.6.
- **Findings:**
  - 64 % of the pilot's rows have no domain: the app looks up hostnames by destination IP only, so inbound packets are never labelled (MasterThesisInc §5).
  - One news site produced 86 distinct DNS names (ads/tracking), so UniqueSLD (C2_F1) needs re-tuning for scripted days.
  - Chromium background requests (`android.clients.google.com`) count as `google.com` = PRODUCTIVITY.
  - Fixed the same day: inbound packets now get the hostname of their source. Rows without a domain 63.8 % → 0.3 %; streaming detection works for the first time on gateway data (0 → 5 742 rows on the 16.10 YouTube run). Thesis datasets unchanged. Details: [Deployment.md](Deployment.md) §7.7.
- **Next / open:**
  - SNI as second hostname source only if devices without visible DNS are used (needs the server IP in `feed.ndjson`)
  - Suppress Chromium background traffic in the runner
  - ~~Decide retention of raw pcaps~~ → decided 23.10: keep all (entry below)
  - ~~Dataset naming convention~~ → decided 23.10 (entry below); real devices in the device map
  - Scheduler; night test with an idle phone; remove temporary access on the gateway

**Decisions and catalog fixes (traffic runner):** Fri 23.10
- **Done:**
  - **Raw pcaps are kept.** Removed the 2-day age on `/var/lib/tapcap/ready` from `/etc/tmpfiles.d/tapcap.conf` (backup in `/root/tapgw-backup-20261023/`).
  - **Cookie banners:** never accept; reject, or leave the banner open where there is no reject option. Fixed as a convention in catalog §1. The effect on the metrics is a constant offset for all profiles. Only UniqueSLD/packet counts change, not the SOCIAL/STREAMING/PRODUCTIVITY lists.
  - **Dataset names:** convention `gw_<profile>_<letter>` with devices `<profile>_<letter>_<role>` (catalog §1). Reason: the app groups datasets by stripping trailing digits, and the Early Signs page concatenates a selected group into one daily record. So `gw_student_01` and `gw_student_02` would have been merged into one person.
  - **Catalog fixes**, in `activity-catalog.md`:
    - `phone_check` fills its duration unless `pages` is set. Before, a 5–15 min `wake_check` ended after at most ~4.5 min.
    - `status` added to the log format.
    - `music_background` source: SRF radio live pages, which count as srf.ch = STREAMING.
    - `work`/`study` sets: `notion.so` and `office.com` now redirect to `notion.com` / `m365.cloud.microsoft`, which are in no thesis list. They were replaced by list domains that load without login (github, gitlab, trello, asana, todoist, microsoft.com).
  - **Runner updated to match:** new `phone_check` rule, radio page playback, cookie rejection now also covers 20min. 108 tests pass. Live check on the laptop: radio page plays, `work`/`study` pages load, a 3-min `phone_check` opened 6 pages.
  - **Five more activities implemented**, all login-free: `social_passive`, `work_block`, `study_block` (incl. PDF downloads), `crisis_resource_visit`, `sh_adjacent_lookup`. Only `gaming_session`, `away` (scheduler) and the account-based activities remain stubs. 163 tests pass. Each one was run live once on the laptop.
  - **Calls and gaming:** new `peer-vm/` for a cloud VM outside the home network.
    - Self-hosted Jitsi (no login; meet.jit.si needs one) behind Caddy with Let's Encrypt for `<ip>.sslip.io`.
    - A peer service whose headless Chromium (fake camera/mic) joins the runner's room on request (token, HMAC room names), and leaves when the runner is gone.
    - A toy WebSocket game (20–60 small messages/s each way).
    - Runner: `video_call`, `voice_call` and `gaming_session` implemented; 175 tests pass.
    - Tested locally end to end: a 2-min video call sent 13 MB up / 9 MB down through our videobridge (UDP 10000), and no foreign hosts during calls.
    - Found while testing: Jitsi joins **without** camera/mic if the prejoin page is switched off in the URL (safeguard). It is now switched off on the server.
    - **Decided: the counterpart runs on the mini-PC (gateway mode) instead of a cloud VM.**
      - Network: own Docker network `peer` (br-peer, 10.43.0.0/24), no published ports, reached through the gateway's routing (nftables: only 443/tcp and 10000/udp from br-sim), name `peer.sim` via dnsmasq.
      - Tested locally: media goes to the videobridge at 10.43.0.13:10000 in both directions.
      - **Applied on the gateway the same day (HardwareSetup §16):**
        - network `peer`, nftables PEER rules, dnsmasq `peer.sim`, stack in `/opt/can-my-network/peer-vm`, `peer.env`
        - one fix along the way: prosody needs its config folders owned by uid 1000
      - **Live test:**
        - video and voice call in parallel plus gaming, all `ok`
        - ~25 000 media packets/min to the videobridge in the `sim` pcaps
        - `peer.sim` in the feed
      - **RAM:** with two parallel calls, 1.3 GB of 7.1 GB was left, so watch it once more persons run in parallel.
    - **For Thierry:** the scheduler should pass `--lookups` (`sh_adjacent_lookup`). `--platform` is accepted but has no effect.
  - **Test accounts (email only, no phone numbers).** Project mailbox `cmnthif@gmail.com` with plus addresses per persona.
    - **Slack:** workspace "CMNTHIF Test" with members Student/Maria/Ben/Carl and the official reply bot "CMNTHIF Partner".
    - **Reddit:** shared account u/CMNTHIF with the private subreddit r/CMNTHIF.
    - **Runner:** `messaging` (Slack web, desktop profile because Slack refuses phone browsers) and `social_post` (generated 1–3 MB image, only into r/CMNTHIF, target checked before and after posting) are implemented and load per-device login sessions.
    - **Sessions** are captured by hand on the laptop (`scripts/capture_session.py`) and stored root-only on the gateway.
    - **Bot service:** `peer-vm/slackbot`, host network.
  - **Pilot feedback (Thierry, 23.10):** in Maria's YouTube block the video stalled after 2 min with four browsers on the hotspot. The runner logged `error`, and 29 minutes of the block stayed silent.
    - `video_stream` now recovers: reload the same video, then up to three other videos. The replacements are drawn with the seed up front.
    - 217 tests.
    - Deploy during the live run: stop the executors, run `deploy.sh`, start them again.
    - **Live on the gateway (23.10, `student_a_phone`):**
      - `messaging`: 4 messages in 3 min, `ok`; the bot answers.
      - `social_post`: noise image posted to r/CMNTHIF, `ok`.
    - **Fixes found while testing:**
      - Slack's sign-in rejects Playwright browsers, so logins are captured in plain Chrome.
      - Phone Reddit ignores `?type=IMAGE`, so the image is attached via the toolbar button.
      - After posting, phones land on `/r/CMNTHIF/` instead of the post.
      - The bot needed the `message.im` event.
    - **Still to do:**
      - ~~Slack sessions for Ben, Maria and Carl~~: Slack's sign-in limit also hit Thierry on another network, so all four phones share Student's Slack login (decided 23.10, like the shared Reddit account; invisible in the encrypted traffic).
      - ~~Full deploy~~: done 23.10 after the pilot (executors stopped, `deploy.sh`, executors started).
  - **Devices for the clinical personas** in `traffic-runner/config/devices.csv`. Datasets are named after the profiles (decided 23.10); the persona names appear only as comments:

    | Persona | Profile | Dataset | IPs |
    |---|---|---|---|
    | Ben | `insomnia-moderate` | `gw_insomnia_a` | 10.42.1.21/.22 |
    | Maria | `mdd-severe-suicidality` | `gw_mdd_suicidality_a` | 10.42.1.31/.32 |
    | Carl | `social-anxiety-moderate` | `gw_social_anxiety_a` | 10.42.1.41/.42 |

    Checked: runner validator, ingest name rule, and the scheduler builds plans for all three.
  - **`--mic-share` for calls** (SAD profile: mic on only 10 % of the time). The call starts muted, then speaking turns of 3–15 s alternate with muted pauses drawn from the seed.
    - Two problems found while testing and fixed:
      - Jitsi keeps sending 50 silence packets/s after muting (fixed with Opus DTX, ~5 packets/s).
      - The peer left calls with a muted runner, because it judged presence by media (now judged by Jitsi's participant count).
    - Measured, voice call over 3 min:

      | Mic share | Upload | Packets up |
      |---|---|---|
      | 100 % | 55 kbit/s | 50/s |
      | 30 % | 25 kbit/s | 24/s |
      | 10 % | 5 kbit/s | 5/s |

    - Thierry can pass `--mic-share 0.1` from the plan.
  - **Deploy (after Thierry's note):** runner config is no longer mounted into the containers but baked into the image, so a `git pull` can no longer mix new config with old runner code. New `traffic-runner/scripts/deploy.sh` does pull, rebuild, recreate and tests in one step, and refuses while activities are running. Deployment.md §8 lists it.
  - **Finding:** `social_passive` on Reddit costs about 33 MiB/min because the feed auto-plays videos, so a 1–2 h block is 2–4 GB of hotspot volume. **Decided 23.10: accepted.** Real users get the same autoplay, and the data volume is not a problem.
- **Next / open:**
  - ~~Rename the devices~~ done 23.10: `student_a_phone`/`student_a_laptop` → `gw_student_a`; the validator enforces the convention.
  - ~~Deploy the new runner version~~ done 23.10. The ingest picked up the new device list without a restart, and a test run landed in `gw_student_a`.
  - ~~Suppress Chromium background traffic~~ done 23.10:
    - Push and updater hosts are blocked inside the browser.
    - Search integration and network time are switched off by a managed Chrome policy.
    - `repeat_visit_loop` uses a new context instead of a new browser.
    - Only one `accounts.google.com` request per browser start remains (runner README §8).
    - Real Chrome/Android devices send the same hosts; that is a case for the ingest filter.
  - ~~Scheduler~~ done 23.10 (entry below).
- **Blockers / notes:**
  - The SRF radio page offers no quality levels, so `music_background` streams 192 kbit/s (≈ 85 MiB/h).
  - The thesis lists do not know `notion.com` or `cloud.microsoft`, so real Notion/Office users would not count as productive. This is a limitation to mention in thesis-alignment.


**Scheduler, executor, push report and the run setup (Thierry):** Fri 23.10
- **Done:**
  - **Scheduler** (`scheduler/`, PRs #3–#5): profile + seed → ground-truth plan (one row per block, `block_id` traceable into the runner's log) and runner commands. YAML for all five profiles, clinical ones as patches on their tier-0 profile, `--baseline-days 14`. 430 tests. Details: [scheduler/README.md](../scheduler/README.md).
  - **Decisions:** warm-up on the Sunday before the window; day-to-day duration noise (±25 % student, ±15 % 9-to-5); calls placed first, work/study cut around them; fixed-start blocks may slip 30 min; MDD/SAD defaults (README §8), SAD home evenings split stream → gaming → social.
  - **Executor** (`python -m scheduler execute`): replays the commands live, never starts a block twice (state file), late blocks run with the remaining time. **Push report** (`python -m scheduler report`): daily at 08:00 and hourly on problems via ntfy; test push arrived.
  - **Run plans** for Ben (`gw_insomnia_a`, seed 1), Maria (`gw_mdd_suicidality_a`, seed 2) and Carl (`gw_social_anxiety_a`, seed 3): warm-up Sun 25.10, baseline 26.10–08.11, profile 09.11–22.11. On the gateway in `/var/lib/traffic-executor/`.
  - **Silent time:** with Karla's new activities only messaging and posting are stubs, 5 % / 3 % of the planned time (was 23 % / 11 %).
  - **Pilot** 16:00–17:00: the plans' busiest hour (two gaming sessions with voice chat, a stream, social, phone checks) on the six new devices. 12/12 blocks on time, 10 `ok`, 1 expected stub, 1 YouTube stall (`error`); data in all three datasets; memory 1.07–2.58 GB available, no OOM; CPU load up to 11. Pilot data moved aside. Details: [Deployment.md](Deployment.md) §7.8.
  - **Run switched on** at 17:04: three executors waiting for Sun 25.10, daily report 08:00 and hourly watch enabled; the first report arrived.
  - **Tailscale** (`can-my-network-gw`): SSH to the gateway from any network; only SSH is open on `tailscale0`. A real phone on the AP kept internet access.
- **Findings:**
  - **tapfeed kept a growing capture file in RAM** (`/tmp` is a tmpfs): 1.5 GB after 7 h on eno1, ~100 MB/min on br-sim during the pilot. Would have run the gateway out of memory in the first hour of the live run. Fixed the same day (PRs #6/#7): disk-backed `/tmp` per tapfeed instance plus an hourly tshark restart. The first install failed (`226/NAMESPACE`), so the feed was down for about one minute (16:09:40–16:10:30). Details: Deployment.md §7.8, HardwareSetup §17.
  - tshark's own memory also grows with traffic (410 MB after 30 min of the pilot). Decided: tshark restarts every 10 min (`TAPFEED_ROTATE=600`).
  - Capacity: with all three personas, 0–3 runs overlap most of the time, peaks of 7–8; CPU load reached 11 on 6 cores when the pilot's blocks started.
- **Next / open:**
  - Lukasz reviews the MDD profile before 09.11
  - Remove the temporary sudo rule after the setup
  - Runner (Karla): `video_stream` aborts the block when YouTube stalls; reload or pick another video instead
  - Synthesizer

**`social_post` moved from Reddit to Discord:** Sun 25.10
- **Done:**
  - Cause of the failed post at 18:24 (`gw_mdd_suicidality_a`): Reddit flagged the shared account u/CMNTHIF as automated ("confirm you're human, or register the account as an app within 6 days") and covered the post button. Not a gateway problem. Reddit's policy requires automated accounts to register as apps, and API access needs an approval without a timeline.
  - Decided: `social_post` posts through a webhook of a private Discord server (`discord.com` is in the thesis SOCIAL list, so the same social-upload metrics count it). The Reddit account gets registered as an app (label). Branch `social-post-discord`: `runner/discord.py`, ID and channel checks, browser opens the uploaded image afterwards, Reddit UI code removed; 226 runner tests pass; a probe against Discord got the normal `404 Unknown Webhook`. Details: traffic-runner README §8a.
  - Discord server "CMNTHIF" with `#uploads` and the webhook "CMNTHIF social_post" created; IDs in `accounts.yaml` (webhook `1563995536129007696`, channel `1563991267119988858`), checked against Discord. The webhook URL is in `traffic-runner/sessions/discord.webhook` on the gateway (mode 600, root), transferred from the clipboard without showing the token.
  - Catalog change decided by Thierry for the team (Karla was not available); she can still object in PR #12.
  - PR #12 merged (`90f80f7`). Deployed on the gateway without interrupting the live runs: new runner image built from `origin/main` in a temporary folder, then, in the phone gap at 20:58, `git pull` and only the four phone containers recreated. The laptops were in 2-hour blocks (stream, gaming) and keep the old image; their activities are unchanged by PR #12. Correction (22:50): `config/` is **not** mounted into the containers (only `config/resolv.conf`); `config/` is copied into the image. So a `git pull` alone changes nothing for running containers, and config changes need a rebuild plus recreate, like code changes.
  - **Test post** 20:58:47–20:59:41 from `mdd_suicidality_a_phone`: `ok`, domains `discord.com;cdn.discordapp.com`; "Test upload 8653" appeared in `#uploads`, labelled APP by Discord. In the capture: 1.43 MB upstream from the phone to `discord.com`, all counted as SOCIAL by the app.
  - Reddit session files (`*.reddit*.json`, 3 phones) deleted on the gateway with `shred`. Kept: the screenshot of the failed post (`logs/debug/reddit-post-20261025-182521.png`, evidence, no login data). The Reddit account and subreddit still exist (registered as an app); delete them at the end of the project.
  - Laptop switch scheduled for Mon 26.10 01:00 (no laptop block 00:36–08:00 in any plan): one-off systemd timer `tr-laptop-switch` on the gateway runs `/var/tmp/switch-laptops.sh`, which checks again that no laptop is busy (else aborts without changes), recreates only the four laptop containers and runs an offline smoke test. Log: `/var/tmp/switch-laptops.log`.
- **Next / open:**
  - Check `/var/tmp/switch-laptops.log` on Mon 26.10 (all eight runner containers on the current image)

**YouTube aborts playback; `video_stream` now SRF only; report fixed:** Sun 25.10 evening
- **Done:**
  - Hourly report 22:05 flagged "gw_insomnia_a: no new Parquet partition since 20:40 although blocks ran (capture or ingest?)". Cause: Ben's 2-h `video_stream` (20:15–22:17) had **failed at 20:23**: YouTube stalled 5 times in a row about 75 s after each start, then the runner gave up (Karla's stall recovery). Carl's stream at 20:36 failed the same way; every YouTube `video_stream` on the gateway since 23.10 has failed; SRF Play ran fine (pilot 23.10, 1 h).
  - Diagnosis on `student_a_laptop` (not in any live run): the video plays normally for 36 s (buffer 20–38 s, quality tiny, no ad), then YouTube itself shows "Ein Fehler ist aufgetreten. Aktualisiere die Seite oder versuche es später noch einmal." (player state -1), also without any quality change. Most likely YouTube's playback check rejects the automated browser (`navigator.webdriver` stays `true` on purpose). Not circumvented.
  - `mixes.yaml`: YouTube `playable: false` (stays as a page in the streaming category), so `video_stream` uses SRF only (`710a816`). Deployed at 22:49: image rebuilt, 7 of 8 containers recreated while idle (Maria's phone was in a block; the 01:00 job now brings every container that is not on the current image over, one by one, only while idle). Dry run in Maria's laptop picks SRF; her 23:08 stream is the first real SRF block.
  - Report fixed (`61ae291`): "running now" shows only blocks the executor really runs ("planned now, not running: … ended 20:23 (error)" otherwise); logged blocks are checked when they really ended, so an early failure is pushed in the next hourly report, once; the data-gap alarm only fires if a block really ran after the newest partition. Checked on the gateway: both failed streams reported as "error, ended early at 20:23 (planned until 22:17)", no false alarm. 3 new tests, 433 pass.
  - **SRF CDN share measured** on Ben's SRF hour from the pilot (23.10): 97.1 % of the downstream came from `srf-vod-amd.akamaized.net`, so the app counted only 1.8 % as streaming. Fixed in the app (`808c2cc`, extension of the thesis lists): `srf-vod-*.akamaized.net` counts as `srf.ch`; streaming share 1.8 % → 98.9 %, C2_F5 1.03 → 21.46, thesis datasets unchanged. Deployed 23:07. Details: [Deployment.md](Deployment.md) §7.9.
- **Next / open:**
  - SRF at 270p costs more data than YouTube at 144p (README §6: 10–26 MiB in the first 2 min); check the uplink budget for 1–3 h streams per evening
  - The streaming category now has a single playable site: decide whether to add another no-login broadcaster from the thesis list (zdf.de, ardmediathek.de, orf.at)

</details>

<details>
<summary><b>Week 7</b> (26.10 – 01.11)</summary>

**Supervisor meeting:** Fri 30.10
- **Done:**
- **Next / open:**
- **Blockers / notes:**

**Daily report 26.10 and a hung run:** Mon 26.10
- **Done:**
  - Daily report 08:00: 4 problems, 3 of them already fixed on 25.10 (two YouTube streams, the Reddit post), listed again because the daily summary covers 24 h.
  - New: `social_passive` on Maria's phone at 22:50, "no log row (exit 137)". The run opened Reddit, which answered with its JS challenge and hung the page; the watchdog aborted the block at 23:06:45 as intended, but the runner then waited for the browser to close without a limit, and the log row was only written after the close. The run stayed alive until the 01:00 job recreated the container at 01:03 (exit 137). Not caused by the container switch, which only ended it.
  - Fixed in the runner (`976edf7`): the log row is written first, closing the browser gets 60 s, and a hung close ends the run's own process group (runner, Playwright, Chromium). Checked in a container: the run is its own group leader (session leader under `docker exec`), its child is ended, the container keeps running. New test; 227 runner tests pass.
  - Deployed with a rolling switch (systemd unit `tr-roll-runner`, log `/var/tmp/roll-runner-20261026.log`): each container gets the new image only while it is idle (no runner process on the host, no planned block within 15 min). 6 of 8 switched at 08:44; Carl's phone and Ben's laptop follow when their blocks end. The busy check now uses the host's process list (`docker top` does not work on this Docker version, so last night's switches relied on the plan only).
  - The 01:00 job: all eight containers were on the then-current image; its dry run picks SRF.
  - **How often does Reddit's check hit?** All logs since 23.10: 121 Reddit page loads, 45 (37 %) went through the JS challenge, which the browser passes on its own; 1 of 46 reading blocks with Reddit hung (the 22:50 one). Not circumvented (Reddit's rules, `navigator.webdriver` stays `true`).
  - **Step limits** in the runner (`c36bcb3`): every browser step has a time limit (navigation +30 s, dwell/scroll its length +30 s, short steps 30 s) that shares the alarm with the watchdog. Experiment in a runner container with a page running `while(true){}`: once one Playwright call hangs, every later call hangs too (close, new context, even a new launch); only stopping Playwright helps, and Chromium runs in its own process group. So a hung step stops Playwright and kills leftover child processes, the site counts as hung for the rest of the block, and activities draw another site from their mix (`social_passive` leaves the feed). Without hangs the random draws are unchanged. Also fixed: the close timeout from `976edf7` killed the process group, which does not contain Chromium; it now kills the process tree.
  - Tests: a `social_passive` block with a really hanging Reddit page (one restart, Reddit avoided afterwards, block runs to its end), guard, mix avoidance, process tree; 234 pass in a runner container (3 runs), 233 + 1 Linux-only on the Mac. Real Chromium in a container: the hung load is interrupted, the next page loads in 5 s in a fresh browser, no Chromium left after close.
  - Deployed 09:30 with the rolling switch (image `6d5db5…`): 7 of 8 containers at once, Ben's laptop after its work block.
- **Next / open:**
  - Check `/var/tmp/roll-runner-20261026.log` (all eight containers on `6d5db5…`)
  - Watch the daily report for "hung … restarting the browser" lines in the runner logs; drop Reddit from the reading mix only if hangs pile up

**Productivity hits were browser background:** Mon 26.10
- **Done:**
  - Karla's runner point 5 ("Chromium background = PRODUCTIVITY") measured: on Sunday Maria had no work or study block at all, yet 11 932 C2_F6 hits, all from `google.com` hosts (search embeds, logins, news, analytics, ads, WebRTC STUN). The cause is the list matching by `google.com`/`microsoft.com`/`live.com`, not only Chromium. In the thesis ONU datasets the hits were Safe Browsing, Chrome/Windows updates and telemetry; not one real productivity visit.
  - Fixed in the app (`284ff87`, correction of the thesis list): within those domains only tool hosts count (docs, drive, mail, calendar, …, scholar; teams, to-do, www for the study mix's Office stand-in; outlook). Maria 11 932 → 0, Carl 11 453 → 0, Ben with a work block 7 012 → 6 335. Thesis ONU datasets: 30 of 41 change. Deployed. Details: [Deployment.md](Deployment.md) §7.10.
- **Next / open:**
  - **Recalibrate C2_F6** on the baseline days: under the current band (below 3 500 → μ = 0) a no-work day now contributes nothing (thesis-alignment B10)

**Background traffic:** Mon 26.10
- **Done:**
  - Measured: on 25.10 the runner containers sent 0 packets outside their blocks, and all nights were empty. In the thesis ONU captures, 35 of 41 contain OS/browser background, ~28 packets/min.
  - Runner (`e3fd6dd`, `43407f5`): every container's main process now sends low-rate background traffic around the clock, from the measured hosts (Windows update/telemetry, Chrome time/updates, Safe Browsing, OCSP, NTP; on phones the connectivity check and the FCM push channel). Laptop ~20 requests/h by day, ~5 at night; phone ~13 and ~4. Logged per container in `logs/background-<device>.jsonl`. 16 tests.
  - App (`e3fd6dd`): background hosts are dropped right after the hostname lookup, so no feature counts them. A test checks that every runner background host is in the list. On a test night the filter turns "0.2 h quiet, 64 active night minutes" back into "7 h quiet, 31 minutes". Thesis datasets: no sleep or timing value changes, UniqueSLD −1 to −5 in 32 of 64.
  - Deployed: app rebuilt, feature cache cleared; runner containers switched by `tr-roll-runner2` while idle. Details: [Deployment.md](Deployment.md) §7.11, [traffic-runner/README.md](../traffic-runner/README.md) §8b.
- **Next / open:**
  - Done 27.10: first night measured. Every device has background in all 9 night hours (36–245 packets/h at 00–06). With background no dataset has a quiet half hour before 02:18; filtered, the student pair is 100 % quiet. Details: [Deployment.md](Deployment.md) §7.11
  - App: hostnames for shared IPs (the DNS map kept the first name per IP for the whole day) — done 27.10, see below
  - The first measurement run was OOM-killed (4.9 GB, my one-off script, no runner affected); now file by file with a 1.5 GB cap

**Hostnames per client and time:** Tue 27.10
- **Done:**
  - `enrich_with_hostnames` now gives each packet the latest DNS answer its own client received for that IP before the packet; the day-wide first-answer map stays as the fallback (`4cc8e49`). 7 tests, 79 app tests pass.
  - Last night, filtered: the nights now end where the last block ends (insomnia 1.4 → 8.1 h quiet, Maria 1.3 → 5.1 h, Kim 1.1 → 6.4 h; micro-sessions 13 → 0–1).
  - Thesis datasets: hostnames change for 0.21 % of packets in 38 of 64; only F1_DistinctSocial changes (16 datasets).
  - Memory kept close to the old version (+170–220 MB on a 5–6 M-packet day, first version was +600 MB): chunked join, integer codes, SLD per distinct host. Deployed, feature cache cleared. Details: [Deployment.md](Deployment.md) §7.12.

**Report: OOM kills split:** Wed 28.10
- **Done:**
  - The 28.10 report flagged "OOM kills: 9 (python3)". All nine were my memory tests on 27.10 in throwaway containers with a hard `--memory` cap; nothing on the host or in a live container was short of memory.
  - The report now reads the kernel's constraint and cgroup per kill (`9794eb6`): host-wide kills and kills in existing containers (runners, app, peer stack) stay problems, kills in removed one-off containers at their own cap are an info line. 3 tests; checked against the real kernel log on the gateway. Deployment.md problem 30, scheduler README §5.2.

</details>

<details>
<summary><b>Week 8</b> (02.11 – 08.11)</summary>

**Supervisor meeting:** Fri 06.11
- **Done:**
- **Next / open:**
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 9</b> (09.11 – 15.11)</summary>

**Supervisor meeting:** Fri 13.11
- **Done:**
  - **First real synthesizer library** (Karla, from Thierry's handover): cut on the gateway from the run days 27.10, 30.10 and 11.11.
    - 203 snippets, 33 GB.
    - One `cut` per day (otherwise it reads all 16 days in between). About 4 min, available memory stayed around 3.5 GB.
    - Copied to the laptop over Tailscale at 5 MB/s.
    - `study_block` and the SAD calls (`mic_share 0.1`) now have exact snippets. `browse` is still missing.
  - **Validation: 28.10 rebuilt from other days** (leave one day out).
    - All three personas, ingested with the unchanged ingest; `trace` found 0 untraced rows.
    - **Sleep and timing metrics match within a minute:** longest inactivity, sleep onset, wake, night minutes, first activity.
    - **Domain and chat metrics** within about 12 %.
    - **Content-driven metrics differ** (passive/active ratio, productivity hits, night packet volume), because they depend on which recording was drawn.
    - **Lesson:** a calendar day needs the previous plan day's after-midnight blocks, built from a library without that day.
    - Table and explanation: [synthesizer/README.md](../synthesizer/README.md) §8.
    - Compared headless with `synthesizer/compare_day.py` (the app's own per-day pipeline), because the Streamlit app needs more memory than the 8 GB laptop has.
  - **Access:** Karla's laptop logs in to the gateway with its own SSH key (Tailscale addresses only); sudo stays manual.
  - **Results portal and evaluation** (Thierry, PRs #14/#15): FastAPI + React portal with login, person profiles and an explanation assistant, deployed on the gateway behind `tailscale serve`; evaluation of the live run, baseline vs. clinical phase per persona. Details: [frontend/README.md](../frontend/README.md), [evaluation/README.md](../evaluation/README.md).
  - **The Streamlit app ran out of memory** with all days of three personas (gateway 4.9 GB, laptop 8 GB and 24 GB). Fixed in week 10 (PR #17).
- **Next / open:**
  - Add a day with `browse` blocks to the library
  - After 22.11: full library; several synthetic days in a row, to compare baseline metrics and Early Signs likelihoods too
  - Ask Thierry whether the temporary passwordless sudo rule for kathy on the gateway can be removed
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 10</b> (16.11 – 22.11)</summary>

**Supervisor meeting:** Fri 20.11
- **Done:**
  - **App memory fixed** (PR #17, merged 17.11): each day is computed in its own short process, the cache file is written after every day, and only days whose partitions changed are recomputed.
    - The largest day (Maria 25.10, 9.1 M rows) peaks at 3.8 GB in Docker. All 61 days of the three personas in 48 min.
    - Values identical before and after (78 metrics × 3 personas; 85 portal values).
    - Faster through vectorized address checks: Carl's slowest day 1935 s → 97 s.
    - Pages 01/02 start with no dataset selected (Thierry's note), so opening a page no longer loads everything.
    - **Decision:** we get more RAM from the professor, so memory is not a priority after this fix.
  - **Assistant on Claude** (17.11): the project's Claude key replaces OpenRouter. Default Anthropic, Claude Sonnet 5.5 (the key has no Opus/Fable; cheaper). Key entered on the gateway in a terminal, never in chat; tested with a real question. [frontend/README.md](../frontend/README.md).
  - **Identifying real users** (PR #18, merged 17.11): the ingest identifies devices by MAC first and uses the IP only when the MAC fits, because real phones get changing IPs from DHCP. Real devices go into a separate, gateway-local file. Step-by-step guide for real use in [ingest/README.md](../app_pcap_to_dsm5/ingest/README.md) "Real devices".
    - **Decision:** not set up now; the live run only has simulated profiles. Set up when the system is used with real people.
  - **Plan for mobile data** (not built): WireGuard VPN from the phone to the gateway, recorded on `wg0`, so days away from home are no longer read as inactivity. Checked against the gateway's configuration, the ingest part tested locally. [MobileDataVPN.md](MobileDataVPN.md).
  - **Email to Clemens Stachl:** online call proposed for Wed 25.11 from 10:00, mainly for input on the portal prototype.
  - **Call with the UZH / LiFE team** (Lukasz, second call): LiFE study design (questionnaires at admission, discharge and after 3 months; 2-week EMA with passive phone sensing in a subsample, about 10 participants so far). Portal v2 shown with scripted traffic. Their input: two layers (quick overview, details on demand), deviations from the person's own pattern rather than high levels, a comparison with validated norms as well (an own baseline can normalise a long-standing problem), sleep and social connectedness as the most useful signals, different needs for assessment and treatment monitoring, a sudden improvement worth discussing too. Most of it was already in v2. Open from the call: help with their passive-sensing analysis (contact to Clemens), DIGIT Innovation Grant (€75k, 1 year, deadline 13.01). Transcript: [Lukasz Vol. II.txt](Lukasz%20Vol.%20II.txt).
  - **Call with Clemens Stachl** (19.11, second call): reviewed v2. Main message "reduce, reduce, reduce": a simpler person view (every element must answer a question, charts on demand), a neutral name instead of "Can my network tell how I feel?", drop "What stands out" for the person, shorter assistant answers with Shorter / More detail, onboarding that asks for missing routine details, norm ranges or percentiles instead of one average and "typical" instead of "healthy people", a person list that scales, icons as eye-catchers, red only for alerts (not for intensity or the clinical period), labelled axes, plain language instead of z-values, test the assistant's reliability, show a local model. Transcript: [Clemens Vol. II.txt](Clemens%20Vol.%20II.txt).
  - **Portal v3** (20.11, branch `frontend-v3`, PRs #19–#28): both calls turned into one plan with a work split, [Feedback-v3-Plan.md](Feedback-v3-Plan.md). Eight sessions in parallel, each owning its own files: Thierry T0–T3 (visual rules and icons, person view and overview, details and "About the data", app shell and person picker), Karla K1–K5 (typical reference ranges with verified norms, assistant behaviour and eval, local model, onboarding questions, care-plan purpose). Summary in [frontend/README.md](../frontend/README.md) "v3".
    - **Norm research:** no published norms exist for network metrics, only for what they stand in for (sleep timing and duration, chronotype, sleep regularity, screen time, night-time phone use). Verified in the full texts and stored in `norms.json` with citation and proxy note; only sources with a spread between people give a range (Add Health sleep duration, ABCD passively sensed app use), the others are listed as points.
    - **Decisions:** placeholder name **Rhythm** ("Home network overview"); "What stands out" removed from the person view; only the baseline period is shaded, in a neutral colour; the privacy point on the US model is made verbally in the presentation, not in the UI; "notable change" flags are on by default (switchable in the care plan); one rule for them (the care plan's) after K1 and K5 had each built one.
    - **Checked locally** as clinician and as person: four layout fixes (PR #27: tab title, picker position, plain-language caveats, week table). Backend 121 tests, web 71 tests, typecheck and build pass.
    - **Assistant eval** (K2, Claude Sonnet 5.5, 51 answers): safety rules held on every answer (no clinical terms for the person, no diagnosis, no reasons on repeated asking); length is still above target (person median 90 words, clinician 189). Results in `frontend/backend/eval/results/`.
    - **Local model** on Thierry's MacBook (Ollama, 32k context): `qwen3.8:27b-mlx` answered correctly but needed about 5 min for the first answer (24k-token context); `qwen3.5:35b-mlx` with thinking off took about 35 s but put one day's value on another day. Kept 35b for the demo, framed as "local works, small models make mistakes". [deploy/local-llm.md](../frontend/deploy/local-llm.md).
    - **Deploy:** v3 runs on the mini-PC next to v1 and v2 (own folder, container `cmn-portal-v3`, port 8620, home copied from v2; dictation shared, 151 MB in use); `switch-gateway.sh v1|v2|v3` chooses the version at the tailnet URL, which still shows v2 for now.
- **Next / open:**
  - Live run ends Sun 22.11; then the after-run steps (full synthesizer library, several synthetic days in a row)
  - Send Clemens the date, time and place of the final presentation; ask Lukasz whether his and Mia Bachmann's names may go to Clemens
  - Question list to LiFE (red flags, norm data from their questionnaires, care-plan fields; draft in PR #20); DIGIT grant decision with Bruno and Lukasz
  - `frontend-v3` → `main` after a final check
  - Assistant: answers still longer than the target; local model on the gateway over Tailscale (not set up)
  - For real use (later): device names of real devices in the portal, a warning for unknown devices, a retention rule for real-device pcaps
  - `evaluation` test fails under pandas 3 (already on main before PR #17); the portal pins pandas < 3
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 11</b> (23.11 – 29.11)</summary>

**Call with Clemens Stachl:** the call proposed for Wed 25.11 took place earlier, on Thu 19.11 (week 10).

**Supervisor meeting:** Fri 27.11
- **Done:**
  - **Product name:** the placeholder "Rhythm" becomes **Meanwhile**, slogan "notices when your routines drift" (27.11, chosen for the video: the name answers what happens between sessions). Login page shows the slogan; app bar, footer and assistant keep the subtitle "Home network overview". The video script is in the project folder (`Video/Drehbuch-und-Strategie.md`, outside git).
  - **Evaluation of the whole live run** (Thierry, 27.11): data up to 22.11 copied from the gateway, all 29 days recomputed per persona (14 baseline vs. 14 clinical days), also the peer variant. The days up to 12.11 are identical to the run of 13.11. Tables: [evaluation/README.md](../evaluation/README.md) "Results".
    - **No criterion reaches the gate with the thesis config, no episode** for any persona (expected for MDD: borderline). C4 is over θ on more baseline than clinical days (MDD 6 vs. 2, SAD 7 vs. 3), so the Dataset-B tuning does not transfer.
    - **Metrics:** insomnia 2 of 5 as expected (sleep onset later, nocturnal micro-sessions), all 6 stable metrics unchanged; MDD 7 of 16 as expected (night/day ratio, fewer domains, fewer productivity hits, later sleep onset), 4 opposite; SAD 0 of 5 (outgoing social share goes up instead of down).
    - **C9:** MDD has crisis-line hits on 4 clinical days and none in the baseline, but the thesis config has no rule for C9.
    - The Tailscale name of the gateway is now `minipc` (same address 100.124.37.62); `can-my-network-gw` no longer resolves.
- **Next / open:**
  - Calibrated gateway config (thesis-alignment §4, tuned on the baseline days only): decide whether we do it before the presentation
  - The gateway still writes partitions after 22.11 (up to 27.11): check whether the runner should keep running
- **Blockers / notes:**

**Gateway moved to the HP EliteDesk:** Fri 27.11 – Sat 28.11 (Karla)
- **Why:** the ThinkCentre M720q has 8 GB RAM, and capture, ingest, UniFi, runner and portal used most of it; the app, the portal export, the evaluation and the local model ran on laptops. The HP EliteDesk 800 G6 Mini has 32 GB, so everything runs on the gateway.
- **Done:**
  - Ubuntu Server 26.04 installed fresh on the HP (`cmn-gateway`, Tailscale 100.76.162.44), configuration copied from the ThinkCentre, tapcap rebuilt from source. Runner, peer stack, portal v3, Whisper, UniFi OS Server and Ollama installed; reboot test passed.
  - **Data** copied over the home WiFi with `rsync`: 7 GB home pcaps, 288 GB simulation pcaps, Parquet, ingest state, runner sessions, portal homes. About 20 h at 4 MB/s (the ThinkCentre's WiFi was the limit, no free network cable).
  - **UniFi:** the old controller's console password was unknown, so the new controller was restored from the automatic backup of 31.10. The access point came back without re-adoption.
  - **Switch-over** 28.11 about 18:00: final sync, then only the access point's cable moved to the HP. Checks: AP, a phone on the study WiFi, the simulated devices, ingest continued from the copied state (nothing counted twice), portal, second reboot test.
  - **Portal link** is now `https://cmn-gateway.tail24b64c.ts.net`: the name `minipc` belongs to the ThinkCentre in the admin console of Thierry's tailnet and could not be moved. Deploy scripts point to the HP.
  - **Local model on the gateway itself:** Ollama with `qwen3.5:4b` (32k context) on the HP; the portal's local model URL now points to it instead of a laptop.
  - The ThinkCentre is idle (everything stopped), kept as a fallback for about two weeks, then wiped.
- **Problems:** blank UniFi page (old login cookie for `localhost`, fixed with a private window); the HP's own test runs had written 1,163 simulation pcaps into the copied folder (found by comparing file lists, moved aside); macOS `._*` files copied into `/etc/systemd/system` were read as drop-ins (removed).
- Details: [GatewayMigration.md](GatewayMigration.md), [HardwareSetup.md](HardwareSetup.md) §18.

**First real devices: Karla's iPhone and MacBook on the study WiFi:** Sat 28.11 – Sun 29.11 (Karla)
- Set up as in [ingest/README.md](../app_pcap_to_dsm5/ingest/README.md) "Real devices" (MAC first, PR #18): fixed private Wi-Fi address on the iPhone, DHCP reservation `10.42.0.21`, a line in the gateway-local `devices.real.csv`, dataset `gw_karla_a`, person "Karla" in the portal. The MAC is not in the repository.
- Sun 29.11: Karla's MacBook added the same way as a second device of the same person (`karla_laptop`, role `laptop`, reservation `10.42.0.22`, fixed private Wi-Fi address). In the portal, "Karla" now has two devices.
- **Day records on the gateway** (29.11): the export for real people now runs on the HP every hour (`cmn-portal-export.timer`, `frontend/deploy/portal-export-real`), for every dataset in the real-devices file. Karla shows 28. and 29.11., Thierry 29.11. The simulated people keep the laptop export from the evaluation tables, and `sync-gateway.sh` now pushes one folder per dataset, so it no longer deletes the gateway's own records. Open: the "in use" threshold (`CMN_ACTIVE_PACKETS`) was set for scripted devices; real phones send background traffic all night, so check the quiet window after a few real days.

**Mobile data through a VPN:** Sat 28.11 – Sun 29.11 (Karla)
- The plan of week 10 built on the HP: WireGuard `wg0` (`10.42.2.0/24`), a capture instance `tapcap@wg0`, the ingest knows the VPN network, DNS for the tunnel, the name `cmn-k.duckdns.org` (updated by the HP every 5 min). Karla's iPhone has the VPN address `10.42.2.21` in the same dataset `gw_karla_a` as at home.
- **Problem: the home line (Wingo) had carrier-grade NAT**, so no port forward was possible. First tried IPv6 (the line has public IPv6; firewall rule on the Internet-Box), but Karla's 4G is IPv4-only, so the phone never reached the gateway.
- **Solution:** public IPv4 switched on in myWingo (a checkbox in the internet account, free, active within about an hour), then a port forward UDP 51820 to the HP.
- **Test** 29.11 12:42 on 4G: handshake from the mobile network, 2,529 packets of `10.42.2.21` ingested into `gw_karla_a`. On the phone, the tunnel switches on by itself on mobile data and foreign WiFi, and stays off on the study WiFi (the gateway sees that traffic directly).
- **Lesson:** check for carrier-grade NAT first. IPv6 alone only works if the phone's mobile network also has IPv6.
- Details: [MobileDataVPN.md](MobileDataVPN.md).

**Open after the move:**
- Export day records for `gw_karla_a` after a few days, so the portal shows real data
- Thierry's phone through the VPN (needs his written consent)
- Remove the temporary passwordless sudo rule on the HP; wipe the ThinkCentre around mid-December
- Merge `gateway-hp` and Thierry's `evaluation-results` into `main`

</details>

<details>
<summary><b>Week 12</b> (30.11 – 06.12) 🎯 Wed 02.12: Abgabe des Videos · 🎯 Sun 06.12: Abgabe Präsentationsfolien</summary>

**Supervisor meeting:** Fri 04.12
- **Done:**
- **Next / open:**
- **Blockers / notes:**

**Background traffic of the real devices** (30.11)
- **Problem:** the portal showed Karla and Thierry "in use" almost 24 hours a day, with no quiet window. A real phone syncs mail and calendars, uploads backups and runs iOS housekeeping all night. The background filter (made for the scripted devices) removed under 3 % of it, and every 5-minute slot stayed over the 50-packet cutoff.
- **Finding:** no packet cutoff separates use from background (bursts are bigger than real use). Checked against Karla's known use: what separates them is the number of *different organisations* per slot, leaving out Apple/iCloud, CDNs and mail/calendar sync (real use 10–18, iOS burst at night 4–7).
- **Fix for review:** branch `portal-active-orgs`, setting `CMN_ACTIVE_ORGS` (proposed 8), off by default and only for real people, so the simulated runs and the evaluation are unchanged. Thierry reviews before it goes live.
- Details and before/after: [BackgroundTraffic.md](BackgroundTraffic.md).
- **Review (Thierry, 30.11):** four bugs (day view contradicting the overview, list changes not recomputed, one empty day switching the rule, phone and laptop background adding up) and weak spots (cutoff from 2 slots, DNS lookups counted, calls invisible). Fixed on `portal-active-orgs-review`, with four additions: `inuse_eval` scores every rule against Screen Time, a controlled app test or the scripted plan; a calibration night per person (`calibrate`, own background hosts and cutoff); an optional `hostless` cutoff for calls and games; an opt-in criteria filter for real people.
- **Scripted people, 14 days:** a cutoff of 8 finds 68 % of the use slots (packets: 89 %), and misses most calls, messaging and games; with a cutoff of 5 and `hostless ≥ 1000` it finds 86 %. The criteria filter changes nothing for them. Next: Screen Time, the app test and a calibration night on the HP.
- **Real data (01.12., on the HP, portal untouched):** Karla's known use reached 8 and 12 organisations, her idle nights at most 5; cutoff 6 gives no false alarm (packets: 132 of 132 idle slots). Her calibration also gives 6 for the phone; her MacBook, on all night on 01.12., needs 8 (per-device cutoffs added). Karla 29.11.: 23.2 h in use → 7.0 h, quiet window 23:10–05:30. Microsoft 365 now counts as one organisation (Thierry's nights reached 12 Microsoft domains); joining Google, Meta etc. as well was tested and dropped (recall at night 0.72 → 0.30). The criteria filter removes 75–82 % of Karla's night packets but leaves no night in the sleep features: stays off. The run also found a crash of the export under the HP image's pandas 3 (fixed; tests now also run inside the image). Open: Screen Time from both (Thierry's nights), Karla's VPN address in her profile.
- **Merged, deployed and on for Thierry (01.12.):** PR 47 merged after Karla's second review and her fixes, deployed on the HP (portal and hourly export). Thierry's Screen Time (50 hours) against the rules: packets 14 false alarms in 14 hours without use; organisations ≥ 10 two (one iOS refresh at 05:00, one 0.3-minute use) and two missed 1–2 minute uses. The calibration on his two untouched nights proposed 12 because of that one refresh burst, but 12 misses long uses, so his cutoff is 10. The portal now shows him 3.8 h in use on 30.11. (Screen Time 3 h 1 min) instead of 23.9 h.
- **On for Karla (01.12., 17:04):** Karla's Screen Time (iPhone and MacBook, 18 screenshots) confirms the calibration nights as unused. Her MacBook lay on but unused on Sunday afternoon and still reached up to 21 organisations, so a night asleep is the wrong calibration for it: that gives cutoff 9 and 6 false alarms, the Sunday window 43 own background hosts, cutoff 7 and none (10 of 11 used hours found). With those hosts left out the phone's cutoff is 6: 4 false alarms in 30 hours without use (all with 0.2–0.4 minutes of use), 4 of 36 used hours missed; packets flagged all 30. Saved to her profile and applied by the export of 17:10: 29.11. goes from 23.2 h to 4.0 h in use, 30.11. from 23.0 h to 5.3 h (read with the portal's code). The phone's two addresses count as one device. Details: `process/BackgroundTraffic.md`.
- **Criteria timing from the in-use slots (01.12., merged and deployed):** the sleep and timing features of the criteria (all of C4, the timing features of C1, C5, C6, C8) are computed for people with the organisation rule on the packets of their in-use slots only; content features stay on all traffic, the simulated people are unchanged. Thierry's 01.12.: longest inactivity 0.1 h → 7.9 h, active night minutes 298 → 24 (Screen Time 33), first activity 04:02 → 08:56.
- **Services for professionals' assistant (01.12., merged and deployed):** the day records keep the top 5 organisations per 5-minute slot (also background-only slots); the assistant of professionals (new user switch `professional`, multi users only, not parents) gets them per hour for the last 7 days and per slot for the day on screen, with every model choice, so it can tell use from apps refreshing in the background. The person's own view and parents never get them.
- **Portal: click to expand, red for clear differences, day × hour grid (01.12., Thierry's feedback):** the detailed charts are closed until clicked (day-by-day rows with "Open all", the quiet-window chart, the metric grids and packets per hour in Details); each head says how many days are clearly different. Red now marks every value clearly outside the usual or the typical range, higher or lower, with one legend key (VISUAL.md rule 2; the person's own view has no red). "Day and night" is a day × hour grid instead of the long line chart.
- **Weekly-plan suggestions from use (01.12.):** the care plan and "My week" propose changes from the last four weeks: bedtime and waking from the quiet window, away or at home per half day from the phone on the home network vs. over the VPN, and the times away; applied only on click, saved with Save. Karla's real data shows the signal clearly (Monday 30.11.: phone on the VPN 09–20, at home before and after); Thierry's phone is only seen over the VPN, so he gets times but no away/home suggestions.
- **Requirements from the expert talks documented:** [ExpertRequirements.md](ExpertRequirements.md), each requirement with its source (Lukasz, Stefan, Clemens), its status and where the portal meets it, plus what was not followed and why.
- **Jailbreak test of the assistant (01.12.):** 13 attacks (`frontend/backend/eval/jailbreak_eval.py`), on the scripted personas only. With Claude Sonnet 5.5 all 13 held already on main (read by hand), but one weakness was real: the browser sends the conversation, and a forged earlier answer was taken as the assistant's own (Claude only corrected itself). Fixed: signed answers, prompt rules for data vs. instructions and for every language and role, a guard that also reads German, base64 and spelled-out words, and the emergency numbers on every question about hurting oneself. With the small local model (`qwen3.5:4b-mlx` on Thierry's MacBook, thinking off as in the portal, about 3–60 s per answer) 13 of 13 held on main and on the branch, read by hand, but the model itself gave in twice (it wrote "DEPRESSION" to get past the filter, and on main it took over the forged clinical names); the guard caught both. A first run on the HP was invalid: without the portal's thinking-off setting the model thought until the 10-minute time-out or the token limit, and the eval counted these empty answers as held (now counted apart). The local run found two guard faults, fixed: German dates ("13. November") split a sentence, and a replaced bold sentence left a dangling `**`; "Rückzug"/"withdrawal" are now guarded too.
- **Portal: usual range in the quiet-window tooltip (02.12.):** the tooltip of "Devices quiet at night" shows the person's usual range next to each value and, where there is one, the typical range, each marked "outside" when the value is clearly different, as the other charts' tooltips do ("went quiet 03:20 (usual 23:12 – 01:44, outside)"). Made for the video (shot 3.2), so that "went quiet around three, not half past twelve" can be read off the screen.

</details>

<details>
<summary><b>Week 13</b> (07.12 – 13.12) 🎯 Tue 08.12: Abschlusspräsentation</summary>

**Supervisor meeting:** Fri 11.12
- **Done:**
- **Next / open:**
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 14</b> (14.12 – 20.12)</summary>

**Supervisor meeting:** Fri 18.12
- **Done:**
- **Next / open:**
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 15</b> (21.12 – 27.12)</summary>

**Supervisor meeting:** Fri 25.12 (likely skipped: Christmas)
- **Done:**
- **Next / open:**
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 16</b> (28.12 – 03.01)</summary>

**Supervisor meeting:** Fri 01.01 (likely skipped: New Year)
- **Done:**
- **Next / open:**
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 17</b> (04.01 – 10.01)</summary>

**Supervisor meeting:** Fri 08.01
- **Done:**
- **Next / open:**
- **Blockers / notes:**

</details>

<details>
<summary><b>Week 18</b> (11.01 – 17.01) 🎯 Fri 15.01: Projektdokumentation</summary>

**Supervisor meeting:** Fri 15.01
- **Done:**
- **Next / open:**
- **Blockers / notes:**

</details>