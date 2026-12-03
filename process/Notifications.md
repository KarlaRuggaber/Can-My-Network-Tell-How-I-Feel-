# Notifications for clinicians when a new flag comes up

Status: **proposal, nothing built yet.** Thierry reviews this first; we pick a channel after that.

From the feedback call on 03.12. ([TODO_0312.md](TODO_0312.md), "Notifications"): clinicians want to
hear when a flag shows up instead of opening the portal to check. Outpatient clinicians have 30–40
patients, so one message per flag would be too much. A daily digest is probably better.

## Decided (Karla, 03.12.)

- **Clinicians only.** Users with `professional = true`. Parents and the person get nothing for now.
- **Names are optional.** By default a message names nobody ("2 people have new observations"). Each
  clinician can switch on first names, with a warning that the channel is not end-to-end encrypted.
- **Email is sent from a new Gmail account** made only for this, if we choose email.

Open: which channel (this document), and whether a crisis-site flag also gets an immediate message
besides the digest (proposed: yes, daytime only).

## Contents

1. [The part all channels share](#1-the-part-all-channels-share)
2. [Option A: email (Gmail SMTP)](#2-option-a-email-gmail-smtp)
3. [Option B: web push](#3-option-b-web-push)
4. [Option C: a messenger (Telegram, with alternatives)](#4-option-c-a-messenger-telegram-with-alternatives)
5. [Comparison and recommendation](#5-comparison-and-recommendation)
6. [Questions for the review](#6-questions-for-the-review)

---

## 1. The part all channels share

Only the last step differs between the options. Everything before it is the same code.

### What "new" means

The portal already has what is needed:

- **Flags.** Each person's timeline (`build_timeline` → `observed.flags`) has flags with a stable `id`:
  - risks against the person's own usual range: `<rule id>`;
  - risks against the typical range: `ref_<rule id>`;
  - changes: `change_<rule id>`;
  - crisis or self-harm sites: `sensitive_sites`.

  Each flag lists its `days`.
- **"Mark as seen".** These marks are kept per person in `notes.json` (`notes.seen`) with the last
  day seen. A flag is open again as soon as a new day joins it (`profiles.attention_summary`).
- **New data.** Real people's data arrives every hour: `cmn-portal-export.timer` runs at :10. The
  personas' data is fixed, so their flags never change on their own.

**A flag is new for a clinician when** it is a risk flag (`kind == "risk"`), it is open (not seen
up to its newest day), and its newest day was not yet notified to that clinician. Change flags are
never notified; they stay in the portal.

A notification never knows more than the portal shows that clinician:

- **Same view as the portal.** The flags come from the same `build_timeline` call with
  `help_sites=site_categories(settings)`, as in `profile_attention(..., professional=True)`.
- **Only the clinician's people.** It covers only the people the clinician's login may see
  (`user.profiles`).

### New code (same for every channel)

- **`frontend/backend/cmn_frontend/notify.py`**
  - `due(user, now)`: the new flags per person for one clinician, and whether a digest or an
    immediate message is due.
  - `compose(user, items, names: bool) -> Message`: subject and text, neutral by default.
  - `send(user, message)`: hands the message to the chosen channel (one small class per channel,
    section 2–4).
  - `python -m cmn_frontend.notify run [--dry-run] [--demo] [--user NAME]`: one pass over all
    clinicians.
    - `--dry-run`: prints what would be sent.
    - `--demo`: one digest from the personas' current open flags, so the clinicians can see what
      it looks like.
- **State: `<home>/notify_state.json`**
  - `{user: {profile: {flag_id: newest_day_notified}}, "sent": [...]}`, where `sent` is a short log
    (when, to whom, how many, which channel). It never holds message text.
  - Separate from "seen": being notified does not mark a flag as seen, and marking it as seen does
    not stop the next new day from being notified.
- **Settings per clinician** (next to the login in `users.json`, or a separate
  `<home>/notify.json`):
  - on/off, digest time (default 07:30), immediate crisis message on/off;
  - names on/off (default off);
  - the channel's address: email address, push subscription or messenger chat id.
- **Portal UI:** a "Notifications" section in Settings, for professionals only. It has the fields
  above and a "Send test message" button.

### When something is sent

1. **Daily digest:** once a day at the clinician's chosen time, and only if something is new.
2. **Immediate message:** only for a new `sensitive_sites` flag, and only between 07:00 and 21:00
   (settable). One that comes up at night goes out at 07:00.
3. **Never twice:** a sent `(person, flag, newest day)` is recorded right after a successful send.
   If sending fails, the next run tries again.

### What a message says

Default, no names:

> **Meanwhile: 2 people have new observations (1 needs a look today)**
> Open the person list: https://cmn-gateway.tail24b64c.ts.net/
> Meanwhile is not watched around the clock and is not an emergency service.

With names on:

> **Meanwhile: new observations for Ben, Maria**
> Ben: 2 new · Maria: crisis or self-harm sites
> Open the person list: …

Never in a message, whatever the settings:

- metric values or times;
- site names or domains;
- the flag's explanation text.

Those stay in the portal.

### Trigger on the HP (same pattern as the site classifier)

- `frontend/deploy/portal-notify` → `/usr/local/bin/portal-notify`. It reads
  `/etc/default/cmn-notify` and runs
  `docker exec [-e SECRET...] cmn-portal-v3 timeout 5m python -m cmn_frontend.notify run`.
- `frontend/deploy/cmn-notify.service` + `cmn-notify.timer`: hourly at **:25**, after the export
  (:10). `Type=oneshot`, `TimeoutStartSec=10min`, `Persistent=true`.
- **Secrets:**
  - Secrets (SMTP password, bot token, VAPID private key) live only in `/etc/default/cmn-notify`,
    owned by root with mode `600`. Each of us types them on the HP ourselves; they never go into
    git, chat or the container image.
  - They reach the container through `docker exec -e NAME` (name only, value from the
    environment), so they don't show in the process list.
  - Committed: `frontend/deploy/notify.env.example` with empty values.
- Installing the timer needs sudo on the HP (copy script and units, `systemctl enable --now
  cmn-notify.timer`).

### A limit that holds for every option: the link

**The portal is only reachable inside our tailnet.** Deployment.md says not to enable Tailscale
Funnel, because it would publish the gateway's services. A link in any notification works only on a
device that is in the tailnet.

So for the clinicians either:

- they join the tailnet (Tailscale app, invited as users or with the machine shared to them); or
- the message stands on its own and they look at the portal together with us, as in the calls.

This needs deciding whatever the channel.

### Tests (same for every channel)

- **New-flag detection:**
  - a new day reopens a seen flag and is notified;
  - the same newest day is never notified twice;
  - change flags are never notified.
- **Who gets what:**
  - only professionals get messages;
  - a clinician never gets a person outside `user.profiles`.
- **Message text:**
  - no name in the text unless names are on;
  - never a metric value or a site.
- **Timing:**
  - digest time and quiet hours;
  - a night-time crisis flag goes out at 07:00.
- **Failures:** a failed send leaves the state unchanged.
- **The channel itself:** each channel's class is tested with the network call mocked.

---

## 2. Option A: email (Gmail SMTP)

### How it works

`notify.py` sends through Gmail's SMTP server with Python's standard library (`smtplib`,
`email.message.EmailMessage`): `smtp.gmail.com`, port 587 with STARTTLS, or port 465 with SSL. It
signs in as the new Gmail account with an **app password**, not the account's real password. No new
Python package is needed.

### Setup, step by step

1. **Create the Gmail account.**
   - Pick a neutral name with no person in it, e.g. `meanwhile.portal.<something>@gmail.com`.
   - Google asks for a phone number to verify it; one of us uses theirs.
   - Write down who owns the account and where the recovery options point (not in git).
2. **Turn on 2-Step Verification:** Google Account → Security → 2-Step Verification. App passwords
   exist only with 2-Step Verification on.
3. **Create an app password:**
   - Go to Google Account → Security → 2-Step Verification → App passwords, and name it e.g.
     "meanwhile HP".
   - Google shows a 16-character password once. Whoever creates it types it straight into the file
     on the HP (step 5); it is never pasted anywhere else.
4. **Check that the HP can reach Gmail.** Home ISPs sometimes block outgoing mail ports, so before
   building, on the HP:
   ```
   openssl s_client -starttls smtp -connect smtp.gmail.com:587 -quiet
   ```
   It should answer with `250` lines. If 587 is blocked, try 465 (`openssl s_client -connect
   smtp.gmail.com:465`).
5. **Settings on the HP** (sudo):
   - File `/etc/default/cmn-notify`, root, mode 600:
     ```
     CHANNEL=email
     SMTP_HOST=smtp.gmail.com
     SMTP_PORT=587
     SMTP_USER=meanwhile.portal.<something>@gmail.com
     SMTP_PASSWORD=<app password, typed on the HP>
     MAIL_FROM="Meanwhile <meanwhile.portal.<something>@gmail.com>"
     ```
   - Install the script and timer (section 1).
6. **In the portal:** each clinician enters their email address under Settings → Notifications and
   clicks "Send test message". They should also check their spam folder the first time.

### Costs and limits

- **Cost:** free.
- **Volume:** Gmail limits how much a free account may send per day to a few hundred recipients. We
  send at most one digest and a few immediate messages per clinician per day.
- **Spam:** a clinic's mail filter may put mail from a new Gmail address into spam. The test message
  shows this early.
- **Account risk:** Google may lock a new account that suddenly sends from a server. Sending little
  and steadily keeps the risk low; if it happens, the account owner unlocks it with their phone.

### Privacy

- **Not end-to-end encrypted.** Gmail and the clinic's mail server can read the mail, and the mail
  stays in both mailboxes.
- **Hence no names by default,** and never values or sites.
- **With names on:** a first name next to "crisis or self-harm sites" in an email is health
  information about a person. That is why the setting is off by default and shows a warning.
- **Where it travels:** Google stores the mail outside Switzerland. For a prototype with consenting
  test people that is acceptable; for real patients it would need the clinic's own mail server.

### Build effort

About one day: `notify.py`, the email sender, the timer, the Settings section and the tests.

---

## 3. Option B: web push

### How it works

The portal becomes an installable web app (a PWA) that can show system notifications, even when no
portal tab is open:

1. **Service worker.** The portal registers a small script, `sw.js`, that the browser keeps running
   in the background.
2. **Subscription.** In Settings → Notifications, the clinician clicks "Turn on notifications". The
   browser asks for permission and returns a **subscription**: a URL at the browser maker's push
   service plus two keys.
3. **Storage.** The portal stores the subscription for that user on the HP. One user can have
   several, e.g. phone and laptop.
4. **Sending.**
   - `notify.py` encrypts the message for that subscription and sends it to the push service URL.
     The payload is encrypted (RFC 8291), so the push service can't read it.
   - The requests are signed with our **VAPID** key pair, which proves the messages come from our
     server.
5. **Delivery.** The push service (Apple, Google or Mozilla) delivers the message to the device. The
   service worker shows it as a notification; tapping it opens the portal.

### Setup, step by step

1. **VAPID keys:** generate once on the HP:
   ```
   docker exec cmn-portal-v3 python -m cmn_frontend.notify vapid-keys
   ```
   - The new command prints a public and a private key.
   - The private key goes into `/etc/default/cmn-notify` (`VAPID_PRIVATE_KEY=...`). The public key
     is sent to the browser and is not secret.
   - Also set `VAPID_SUBJECT=mailto:<project address>`, the contact the push services may use.
2. **Python package:** add `pywebpush` to `requirements.txt`. It encrypts and signs the messages and
   brings `cryptography`, `http_ece` and `py-vapid`. The container image is rebuilt on the next
   deploy.
3. **Frontend:**
   - `web/public/manifest.webmanifest`: name, icons (192 and 512 px), `display: standalone`,
     `start_url`.
   - Linked from `index.html`, together with `<meta name="apple-mobile-web-app-capable">` for
     iPhones.
   - `web/public/sw.js`: handles `push` (show the notification) and `notificationclick` (open or
     focus the portal).
   - In Settings:
     - The "Turn on notifications" button calls `Notification.requestPermission()` and
       `registration.pushManager.subscribe({userVisibleOnly: true, applicationServerKey})`, then
       sends the subscription to the API.
     - The permission request must come from a click; browsers block it otherwise.
4. **API:**
   - `POST /api/notify/subscriptions` and `DELETE /api/notify/subscriptions/{id}`, for
     professionals only.
   - Subscriptions are stored per user in `<home>/notify.json`.
   - A subscription the push service rejects as gone (HTTP 404 or 410) is deleted.
5. **HTTPS:** required. It is there already (`tailscale serve` with a `ts.net` certificate).
6. **On each clinician's device:**
   - **iPhone/iPad (iOS 16.4 or later):** open the portal in Safari, then Share → "Add to Home
     Screen". Open it from the home screen and turn notifications on there. In a normal Safari tab
     push does not work on iOS.
   - **Android (Chrome):** turn it on in the browser. Installing the app is optional.
   - **Desktop (Chrome, Edge, Firefox, Safari):** turn it on in the browser. Notifications come
     while the browser runs.
   - **All devices:** the device must be in our tailnet (the Tailscale app, signed in) to open the
     portal at all.

### Costs and limits

- **Cost:** free. The push services cost nothing at our volume.
- **Tailnet needed for setup.** The clinician must reach the portal once to subscribe, and again
  whenever they tap a notification. Without the tailnet, this option does not work at all for them.
- **Fragile on iPhones.**
  - Home-screen app only.
  - Clearing Safari's website data, or not opening the app for a long time, can drop the
    subscription without telling anyone.
  - We can't see that from the server. The clinician just stops getting messages, so the Settings
    section should show "last delivered".
- **More moving parts than email:**
  - a service worker (which caches, so updating it needs care);
  - a manifest and icons;
  - key handling;
  - testing on three platforms.

### Privacy

- **Message content.** The payload is encrypted end to end between our server and the device. The
  push service sees only that a message arrived, its size and its time, not its text.
- **Lock screen.** The notification shows on the lock screen, so the no-names default matters here
  too.
- **Stored data.** A subscription URL identifies a browser on a device; it is stored only on the HP.

### Build effort

About two to two and a half days:

- the shared part: one day;
- the PWA, service worker, subscription API and Settings: one day;
- testing on iPhone, Android and desktop: half a day.

---

## 4. Option C: a messenger (Telegram, with alternatives)

### Which messenger

| Messenger | How a server sends | Encrypted end to end? | Fit |
|---|---|---|---|
| **Telegram** | Official Bot API: one HTTPS call | **No.** Bot chats are cloud chats; Telegram can read them | Easiest to set up; privacy is the weak point |
| **Threema** (Swiss) | Threema Gateway, paid credits | Yes ("end-to-end" mode) | Best privacy fit for Swiss clinicians; paid, needs an account at Threema |
| **Signal** | No official API; only `signal-cli` (unofficial) with its own phone number | Yes | Unofficial and brittle; needs a SIM or number just for the bot |
| **WhatsApp** | WhatsApp Business Cloud API (Meta) | To WhatsApp's servers, not under our control | Business verification, message templates approved by Meta, paid per conversation: too much for a prototype |

The details below are for **Telegram**, as the realistic option for a prototype. Threema Gateway
would be the choice for real use; it works the same way, with a paid ID instead of a free bot.

### How it works (Telegram)

1. **The bot.** We create a bot with Telegram's `@BotFather`. It gives us a **bot token**, which is
   the bot's password.
2. **Linking.**
   - In Settings → Notifications, the clinician clicks "Connect Telegram". The portal shows a link
     `https://t.me/<bot name>?start=<one-time code>`; the code expires after 15 minutes.
   - The clinician opens it and presses Start in Telegram, which sends `/start <code>` to the bot.
3. **Chat id.**
   - `notify.py` reads new bot messages each run (`getUpdates`; no webhook, so nothing on the HP has
     to be reachable from outside).
   - It matches the code to the clinician and stores their **chat id**. Messages to the bot without
     a valid code are ignored.
4. **Sending.** `POST https://api.telegram.org/bot<token>/sendMessage` with the chat id and the
   text. That needs no extra library: `urllib` from the standard library, or `httpx` if it's already
   in the image.
5. **Unlinking.** "Disconnect" in Settings deletes the chat id. If the clinician blocks the bot,
   Telegram answers `403` and we delete the chat id ourselves.

### Setup, step by step

1. **Create the bot.** One of us opens `@BotFather` in Telegram, sends `/newbot`, and picks a name
   and a username ending in `bot`, e.g. `meanwhile_portal_bot`.
   - BotFather replies with the token. The creator types it straight into the file on the HP
     (step 3); it is never pasted anywhere else.
2. **Tighten the bot.** In BotFather:
   - `/setjoingroups` → Disable, so the bot can't be added to groups.
   - `/setprivacy` → Enable.
   - Set a short description: "Notifications from the Meanwhile research prototype."
3. **Settings on the HP** (sudo), in `/etc/default/cmn-notify`:
   ```
   CHANNEL=telegram
   TELEGRAM_BOT_TOKEN=<token, typed on the HP>
   TELEGRAM_BOT_NAME=meanwhile_portal_bot
   ```
4. **Check that the HP can reach Telegram:**
   ```
   curl -s https://api.telegram.org/bot<token>/getMe
   ```
   It should return `"ok":true`. Run it by hand on the HP and keep it out of shell history (start
   the line with a space).
5. **In the portal:** each clinician clicks "Connect Telegram", presses Start in Telegram, then
   "Send test message".

### Costs and limits

- **Cost:** Telegram is free. Threema Gateway costs money per message.
- **Accounts:** each clinician needs a Telegram account (a phone number) and has to accept it for
  work messages.
- **Rate limits:** Telegram limits bots to about 30 messages per second, far above our need.
- **Link still needs the tailnet:** the link in the message still opens the portal only in the
  tailnet.

### Privacy

- **Telegram can read the messages.** Bot chats are not end-to-end encrypted; they are stored on
  Telegram's servers (outside Switzerland) and stay in the clinician's chat history.
- **Names in a messenger are risky.** With names on, health information about a named person sits
  in a consumer messenger. The warning in Settings would have to be stronger than for email.
- **Threema would fix this,** and Threema is a Swiss company, which is easier to justify towards
  clinicians.

### Build effort

About one and a half days:

- the shared part: one day;
- the bot, linking flow, Settings and tests: half a day.

For Threema, add the Gateway account setup and payment, about half a day more.

---

## 5. Comparison and recommendation

| | A: email (Gmail) | B: web push | C: Telegram (Threema) |
|---|---|---|---|
| Clinician needs | an email address | the tailnet on the device; iPhone: home-screen app | a Telegram (Threema) account |
| Setup for us | Gmail account, 2-Step Verification, app password | VAPID keys, PWA, service worker | bot via BotFather (Gateway account) |
| New dependencies | none | `pywebpush`, service worker, manifest | none (Threema: their SDK or HTTPS API) |
| Encrypted end to end | no | yes (payload) | no (Threema: yes) |
| Arrives reliably | yes; spam folder at first | iPhone subscriptions can silently stop | yes |
| Cost | free | free | free (Threema: paid) |
| Build effort | ~1 day | ~2–2.5 days | ~1.5 days (+0.5 for Threema) |
| Works without the tailnet | message yes, link no | no | message yes, link no |

**Recommendation: A (email) first.**

- **Least for the clinicians to set up:** they only enter an address.
- **No new dependency.**
- **Suits a daily digest best.**

The shared part is the same for every option, so B or C can be added later as a second channel per
clinician without changing the detection logic. If the clinicians reject email for privacy reasons,
**Threema** is the step up, not web push: web push depends on the tailnet on every clinician device.

---

## 6. Questions for the review

1. **Channel:** A, B or C?
2. **Immediate message:** an immediate message for a new crisis or self-harm site flag (07:00–21:00),
   or the digest only?
3. **Clinicians outside the tailnet:** add them to the tailnet (which devices, invited as users?), or
   messages that stand on their own?
4. **Where settings live:** `users.json` (next to the login) or a separate `notify.json`? Separate
   keeps the login file small and makes a reset easy.
5. **Who owns the Gmail account** (or bot), and where its recovery options point.
6. **Demo:** is `notify run --demo` (one digest from the personas' open flags) enough for the
   presentation, or should Settings have a button for it?
