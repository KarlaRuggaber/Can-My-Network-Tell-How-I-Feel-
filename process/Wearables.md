# Wearables: WHOOP sleep next to the network signals

Status: **proposal, nothing built yet.** For Thierry's review first (he wears a WHOOP).

From the TODO of the expert call on 03.12. ([TODO_0312.md](TODO_0312.md), "Data sources": extend sources to
fitness trackers), and related to "Sleep: can the quiet window show wake-ups during the night / time to fall
asleep" (Detail tab / UI).

## Contents

1. [Why](#1-why)
2. [What WHOOP offers](#2-what-whoop-offers)
3. [Step 1: the WHOOP app](#3-step-1-the-whoop-app-thierry-about-15-minutes)
4. [Step 2: connecting a person](#4-step-2-connecting-a-person)
5. [Step 3: fetching every hour](#5-step-3-fetching-every-hour-hp)
6. [Step 4: in the portal](#6-step-4-in-the-portal)
7. [Step 5: for the thesis](#7-step-5-for-the-thesis)
8. [Privacy and consent](#8-privacy-and-consent)
9. [Tests](#9-tests)
10. [Effort](#10-effort-rough)
11. [Apple Health (later)](#11-apple-health-later-not-part-of-this-plan)
12. [Open questions](#12-open-questions)
13. [Sources](#13-sources)

---

## 1. Why

- **Checks the proxy.** The portal calls the quiet window "devices quiet at night" because the network cannot tell
  asleep from away or switched off. With a wearable we can compare, night by night, when the devices went quiet with
  when the person actually slept. That says how good the network's sleep proxy is, which the thesis report needs.
- **Waking at night and time to fall asleep.** The clinicians asked whether the portal could replace pen-and-paper
  sleep protocols. The network cannot see these; the wearable can.
- **Outside the thesis scoring.** The thesis logic (metrics, membership, likelihoods, gate) stays as it is. WHOOP is a
  second source shown next to the network data and labelled as such.

## 2. What WHOOP offers

- **API:** the official developer API **v2** (since July 2025; v1 webhooks are no longer published). It uses
  **OAuth 2.0** with the authorization-code flow, with a separate scope per data type.
- **Data:** sleep, recovery (HRV, resting heart rate, SpO2, skin temperature), cycles (daily strain), workouts and body
  measurements.
- **Lists:** at most 25 entries per page, newest first, with a token for the next page.
- **Webhooks:** there are webhooks for sleep, workouts and recovery, but they need an address that is reachable from
  the internet. Our portal is reachable only in the tailnet, and Tailscale Funnel is ruled out (the clinical portal
  would be public; see Notifications.md). So we **fetch the data every hour** instead.
- **Member limit:** a new app starts on the **Sandbox** tier: up to **10 members** may connect, without review. That
  is enough for us.

## 3. Step 1: the WHOOP app (Thierry, about 15 minutes)

1. Create a developer account at developer.whoop.com and a new app, e.g. "Meanwhile (research prototype)".
2. **Scopes:** only what is needed: sleep, recovery, cycles, and the scope that gives a refresh token, so the
   connection keeps working. Check the exact scope names in WHOOP's docs.
3. **Redirect URL:** `https://cmn-gateway.tail24b64c.ts.net/api/wearables/whoop/callback`
4. **Secrets:** client ID and client secret go into a new settings file on the HP, `/etc/default/cmn-wearables`
   (root, mode 600), typed there by whoever creates them. The container reads it through `env_file`, as it does
   `/etc/default/cmn-notify` (Notifications.md, section 7). Never in git or chat.

## 4. Step 2: connecting a person

- **Where:**
  - in the person's own "My week": they connect it themselves, which is clearest for consent;
  - optionally in the care plan, under "Data sources", for a clinician with the person present.
- **Flow:**
  1. "Connect WHOOP" leads to WHOOP's login page.
  2. The WHOOP account owner logs in and agrees to the scopes.
  3. WHOOP sends the browser back to the portal's callback, which swaps the code for tokens.
  - The way back only works on a device in the tailnet, which is fine for Thierry.
- **Security:**
  - a signed `state` ties the connection to the person and the login that started it;
  - tokens are stored in `<home>/wearables/tokens.json`, owner-only and never in git.
- **Disconnect:** deletes the tokens and all stored WHOOP data of that person. If WHOOP has no API call to revoke
  access, the member also removes the app in the WHOOP app.

## 5. Step 3: fetching every hour (HP)

- **Timer:** `cmn-wearables.timer` at **:20**, after the network export (:10) and before the notifications (:25). It
  runs `docker exec cmn-portal-v3 python -m cmn_frontend.wearables sync`, the same pattern as `portal-notify`.
- **Each run, per connected person:**
  1. Refresh the token if needed, and store the new refresh token.
  2. Fetch the new sleep, recovery and cycle entries since the last run, page by page. The first run goes back about
     60 days.
  3. Skip naps; only the main sleep of a night counts.
  4. On "too many requests" (429), wait and try again, or fetch the rest in the next run.
- **Storage:** one file per person and night, `<home>/wearables/<person>/<date>.json`, with:
  - **sleep:** asleep from–to, time in bed, total sleep, time awake, number of disturbances, sleep efficiency, sleep
    stages;
  - **recovery:** recovery score, HRV, resting heart rate, SpO2, skin temperature;
  - **strain:** the day's strain.
- **Assigning nights:** a night goes to the same date the portal uses for its quiet window, using WHOOP's time-zone
  offset of each entry. The portal's exact convention is checked in the quiet-window code before building.

## 6. Step 4: in the portal

1. **"Devices quiet at night" chart:**
   - next to the quiet bar, a second, thin bar **"asleep (WHOOP)"** per night;
   - the tooltip gives e.g. "asleep 00:40–07:10 (6.1 h), awake 35 min, 4 disturbances, in bed from 00:15".
   - This makes the gap between "devices quiet" and "asleep" visible at a glance, the most important point for
     clinicians. It also covers time to fall asleep and waking at night, the sleep-protocol request from the call.
2. **Day by day (later, phase 2):** rows such as "Sleep (WHOOP)" and "HRV / recovery", with the usual range from the
   person's own weeks like the other measures. No flags at first.
3. **Who sees what:**
   - **the person:** their own sleep, in their words;
   - **clinicians:** everything;
   - **parents:** open (sleep yes, HRV and recovery no?).
4. **Assistant:** gets the WHOOP sleep per night, marked "from WHOOP", for clinicians and the person. It then goes
   to Anthropic like the rest of the data; the local model avoids that. The consent text has to say so.
5. **About the data:** new lines on what WHOOP adds and what it does not. "Asleep" is the wearable's estimate, not a
   sleep lab's.

## 7. Step 5: for the thesis

- An evaluation script, e.g. `evaluation/wearable_compare.py`, for Thierry's nights. It compares the quiet window
  with WHOOP's sleep onset and wake time:
  - the average difference in minutes;
  - how often the two lie within 30 minutes of each other;
  - the nights with the biggest gaps, and why (devices left on, phone in bed).
- **Result:** a short validation paragraph in the report on how good the network proxy for sleep is. It is a single
  person, so it is a case study, not a validation study.

## 8. Privacy and consent

- **Sensitive health data from a third party:**
  - minimal scopes;
  - the data stays on the HP;
  - the client secret and tokens are owner-only and never in git.
- **Consent:** WHOOP's own consent screen covers sharing with our app. The portal's onboarding needs a sentence too:
  what is fetched, who sees it, and how to disconnect.
- **Personas:** the scripted personas have no wearable data. The feature only shows up for real people who connected
  an account.

## 9. Tests

- **Backend, without network:**
  - recorded example responses from WHOOP;
  - token refresh, paging and 429 handling;
  - skipping naps;
  - assigning nights across midnight and time zones;
  - disconnect deletes everything;
  - only the right logins may connect.
- **Frontend:**
  - the connect button and its states;
  - the second bar in the quiet chart;
  - the tooltip text.
- **For real:** connect Thierry's account, let the first sync run, and compare a few nights by hand with the WHOOP app.

## 10. Effort (rough)

| Part | Time |
|---|---|
| WHOOP app and settings file (Thierry) | 15 min |
| Connect flow and token storage | ½ day |
| Hourly sync, storage, timer | ½–1 day |
| Quiet-chart overlay, person view, About the data | ½ day |
| Assistant context | ¼ day |
| Evaluation script and paragraph | ½ day |
| **Total** | **about 2½–3 days** |

## 11. Apple Health (later, not part of this plan)

### The difference from WHOOP

WHOOP keeps the data in its cloud and offers an official API, so the HP can fetch it. Apple Health keeps everything
on the iPhone and has **no web API**: only an app running on the iPhone can read the data and send it. So instead of
the HP fetching, **the phone has to send**.

**One condition:** for sleep, Apple Health needs an Apple Watch (or another tracker that writes into Health). An
iPhone alone records hardly any sleep.

### Options

1. **"Health Auto Export" app (recommended, if it should run continuously)**
   - **How:** an iOS app that reads Apple Health. Its automations (paid Premium subscription) send the data as JSON to
     an address we choose, on a schedule.
   - **Our side:** a new endpoint, e.g. `POST /api/wearables/apple`, with one secret token per person (stored like
     the WHOOP tokens, owner-only).
   - **Reaching it:** the phone must reach the portal, through the Tailscale app or through the study VPN that some
     phones already have (MobileDataVPN.md).
   - **Limits:**
     - iOS decides when apps may run in the background, so the data arrives irregularly, at the latest when the app
       is opened.
     - How it authenticates (a custom header, or a token in the URL) and its exact JSON format are not confirmed
       from its docs; that needs a test export first.
   - **Data:** sleep stages (from an Apple Watch), resting heart rate, HRV, steps and more.
2. **One-off upload of the Health export (for a demo or a backfill)**
   - **How:** in the Health app, "Export All Health Data" gives a ZIP with one large XML file. The portal reads it
     once, through an upload in "My week", streaming the XML rather than loading it whole.
   - **For:** no subscription and no extra app; it covers the full history.
   - **Against:** manual only, large files, and the export cannot be limited to a date range.
3. **An aggregator such as Terra or Thryve**
   - **How:** their own app collects Apple Health, WHOOP, Garmin and others, and we get one API for all.
   - **Against:** paid, and the health data goes through another company. More than a prototype needs.
4. **Our own iOS app with HealthKit**
   - The cleanest technically, but far too much work before the presentation.

### What stays the same as for WHOOP

- **Storage:** one file per person and night on the HP. Written for both sources from the start (a `source` field:
  `whoop`, `apple`), so the rest of the portal does not care where a night came from.
- **Display:** the "asleep" bar next to the quiet window and its tooltip, labelled "(Apple Watch)" instead of
  "(WHOOP)".
- **Thesis:** the comparison script (section 7) works on both.
- **Privacy:** consent, owner-only storage, and a disconnect that deletes everything (here: the person's token and
  their stored nights).

### Effort

About **one more day** on top of WHOOP, with option 1: the endpoint, per-person tokens, the JSON mapping after a test
export, and tests. Option 2 (the upload) would be about another day.

## 12. Open questions

1. **Who connects:** only the person themselves, or also a clinician with the person present?
2. **Parents:** should they see the WHOOP sleep? And HRV and recovery?
3. **Assistant:** may it get the WHOOP data, which then goes to Anthropic?
4. **Phase 1:** only the sleep overlay in the quiet chart, with recovery and strain later? (Recommended.)
5. **Apple Health:** add it after WHOOP with "Health Auto Export" (section 11), and does anyone in the study wear an
   Apple Watch?

## 13. Sources

- [WHOOP developer: OAuth](https://developer.whoop.com/docs/developing/oauth)
- [WHOOP API reference](https://developer.whoop.com/api/)
- [WHOOP webhooks](https://developer.whoop.com/docs/developing/webhooks/)
- [WHOOP v1 → v2 migration](https://developer.whoop.com/docs/developing/v1-v2-migration)
- [WHOOP app approval and tiers](https://developer.whoop.com/docs/developing/app-approval)
- [WHOOP getting started](https://developer.whoop.com/docs/developing/getting-started)
- [Terra: WHOOP API access and limits 2026](https://tryterra.co/blog/whoop-api-data-access-permissions-limitations-2026)
- [Thryve: WHOOP API overview](https://www.thryve.health/blog/whoop-api-data-access-integration)
- [Hookdeck: WHOOP webhooks guide](https://hookdeck.com/webhooks/platforms/guide-to-whoop-webhooks-features-and-best-practices.md)
- [Open Humans wiki: Apple Health](https://Wiki.Openhumans.org/wiki/Apple_Health)
- [Health Auto Export (App Store)](https://apps.apple.com/app/id1115567069)
- [Health Auto Export wiki](https://github.com/Lybron/health-auto-export/wiki)
