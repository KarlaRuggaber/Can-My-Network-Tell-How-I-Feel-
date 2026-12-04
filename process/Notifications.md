# Notifications for clinicians when a new flag comes up

Status: **email built on 04.12.** (branch `email-notifications`; not deployed yet). The proposal was
reviewed by Thierry on 03.12. (PR 59). What differs from the proposal and how to install it on the HP:
[section 7](#7-built-0412). Section 3 (web push) and section 4 (messengers) stay as background for
the choice.

From the feedback call on 03.12. ([TODO_0312.md](TODO_0312.md), "Notifications"): clinicians want to
hear when a flag shows up instead of opening the portal to check. Outpatient clinicians have 30–40
patients, so one message per flag would be too much. A daily digest is probably better.

## Decided (03.12.)

Karla:

- **Clinicians only.** Users with `professional = true`. Parents and the person get nothing for now.
  - `professional` also covers researchers (`users.py`), so they get notifications too unless they
    switch them off. That is fine for us.
- **Names are optional.** By default a message names nobody ("2 people have new observations"). Each
  clinician can switch on first names, with a warning that email is not end-to-end encrypted.
- ~~Email is sent from a new Gmail account~~. Changed on 04.12. (Thierry): **email is sent through
  Resend from `notify.tsuhner.com`**, a subdomain of Thierry's domain (section 2).

From Thierry's review:

- **Channel:** A, email.
- **Crisis or self-harm sites:** an immediate message on the same day (07:00–21:00). This needs
  crisis sites evaluated on the running day too, see section 1.
- **Clinicians outside the tailnet:** messages stand on their own; the link is a bonus for those who
  have it.
- **Settings:** in a separate `<home>/notify.json`.
- **Demo:** `notify run --demo` plus the "Send test message" button.
- **On by default** for professionals. Nothing is sent before they enter an email address.

Nothing open: Thierry holds the Resend login.

## Contents

1. [The part all channels share](#1-the-part-all-channels-share)
2. [Option A: email (Resend SMTP)](#2-option-a-email-resend-smtp)
3. [Option B: web push](#3-option-b-web-push)
4. [Option C: a messenger (Telegram, with alternatives)](#4-option-c-a-messenger-telegram-with-alternatives)
5. [Comparison and recommendation](#5-comparison-and-recommendation)
6. [Review (03.12.): what changed](#6-review-0312-what-changed)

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

**A flag is new for a clinician when** all of these hold:

- it is a risk flag (`kind == "risk"`);
- it is open **for this clinician**: no seen mark up to its newest day **set by this clinician**;
- its newest day was not yet notified to this clinician.

Change flags are never notified; they stay in the portal.

**Seen marks count only when the clinician set them.** `notes.mark_seen` keeps one mark per person
and flag, and any multi user may set it, parents included (`api.py`, `PUT .../flags/{id}/seen`). If
any mark counted, a parent marking a flag as seen before the digest would stop the clinician's
message. So for notifications a mark counts only if its `by` field is the clinician's username. The
portal itself stays as it is.

A notification never knows more than the portal shows that clinician:

- **Same view as the portal.** The flags come from the same `build_timeline` call with
  `help_sites=site_categories(settings)`, as in `profile_attention(..., professional=True)`.
- **Only the clinician's people.** It covers every profile for which `user.can_see(profile.id)` is
  true. A login with `--profiles all` stores `["*"]`, so the code never walks `user.profiles` itself.
- **No personas.** Profiles with `p.persona` (Ben, Maria, Carl) are left out of real notifications:
  their data is fixed and their flags stay open for good. `--demo` covers them.

### Crisis sites on the running day

The `sensitive_sites` flag in the portal is built from complete days only (`observed.py`,
`d["complete"]`). A day is complete only once the next day has data (`api.py`, `"complete": i + 1 <
len(records)`). Without a change, a visit on Monday at 14:00 would become a flag after midnight at
the earliest, and the "immediate" message would go out at 07:00 the next morning.

So for the immediate message `notify.py` also looks at **the newest, incomplete day record**. That is
usually today's, or yesterday's while today has no data yet; so messages say "new", never "today":

- **Why a partial day is enough:** a visit to a crisis or self-harm site is a fact, not a deviation
  from a range, so it needs no complete day.
- **What counts:** the same as in the clinician's portal: the crisis group from the day's `sites`
  (`api.shown_site_visits` with the clinician's site categories). The criterion values themselves
  are not needed.
- **Latency:**
  - up to about 1 h 15 (export at :10, notify at :25);
  - up to about 2 h 15 for a hostname that only the classifier (at :40) puts into the crisis group;
  - the quiet hours (07:00–21:00) still hold.
- **Never twice:** the newest day notified is today. When the day completes and the portal's
  `sensitive_sites` flag appears with the same newest day, it is already recorded, so no second
  message goes out.
- **Not repeated in the digest:** the digest lists only what was not notified yet. A crisis flag sent
  at 14:25 does not appear again in the next morning's digest. A new day with a visit is new again
  and gets its own message.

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
  - `python -m cmn_frontend.notify seed`: records everything that is open now as already notified,
    without sending (see "First run").
- **State: `<home>/notify_state.json`**
  - Per clinician:
    - `notified`: `{profile: {flag_id: newest_day_notified}}`;
    - `last_digest`: the date of the last digest sent.
  - `sent`: a short log (when, to whom, how many, digest or immediate). It never holds message text
    and keeps only the last 30 days.
  - Separate from "seen": being notified does not mark a flag as seen, and marking it as seen does
    not stop the next new day from being notified.
- **Settings per clinician** in `<home>/notify.json`:
  - on/off, **on by default** for professionals;
  - email address (nothing is sent without one);
  - digest hour, immediate crisis message on/off (default on);
  - names on/off (default off).
- **Portal UI:** a "Notifications" section in Settings, for professionals only. It has the fields
  above and a "Send test message" button.

### When something is sent

1. **Daily digest:**
   - Once a day, only if something is new.
   - Due from the clinician's **digest hour** if `last_digest` is not today; sent by the first run
     at or after that hour.
   - The timer runs at :25, so the digest hour is offered in full hours and the Settings section
     says so: "Digest at 7 → arrives about 07:25".
   - If the HP was off at that hour, the next run that day sends it. A day that passed without a
     run gets no digest of its own; its flags come in the next one.
2. **Immediate message:**
   - Only for crisis or self-harm sites (section "Crisis sites on the running day"), and only
     between 07:00 and 21:00 (settable).
   - One that comes up at night goes out with the first run after 07:00.
3. **Never twice:** a sent `(person, flag, newest day)` is recorded right after a successful send.
   If sending fails, the next run tries again.

### First run

The state starts empty. Without a seed, the first run would send every flag that is open today, for
every person.

- `notify seed` is part of the install (section 2, step 5).
- A clinician added later starts with a seed of their own, done when they first save their email
  address.

### What a message says

The body says what is new on its own; the subject repeats it for the inbox list (changed on 04.12.
after the first demo digest, whose body only had the footer). The footer is set off as a signature
(`-- `).

Digest, default (no names):

```
Subject: Meanwhile: 2 people have new observations (1 needs a look)

2 people have new observations since the last email.
1 of them needs a look.

Open the person list (in the tailnet): https://cmn-gateway.tail24b64c.ts.net/

-- 
Meanwhile is not watched around the clock and is not an emergency service.
You get this because notifications are on for your login. Change them under Settings → Notifications.
```

Digest with names on:

```
Subject: Meanwhile: new observations for Ben, Maria

New observations since the last email:

Ben: 2 new
Maria: crisis or self-harm sites, 1 more new
…
```

Immediate (crisis or self-harm sites), no names; with names on, "Maria" instead of "1 person":

```
Subject: Meanwhile: 1 person needs a look

1 person needs a look: new visits to crisis or self-harm sites.

This email comes right away (07:00–21:00) instead of waiting for the daily digest.
…
```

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
  - Built differently (section 7): the container reads the file itself (`env_file` in
    `docker-compose.yml`), so that "Send test message" in the portal can send too. The proposal
    was to pass the secrets with `docker exec -e NAME`, which only passes **exported** variables;
    with that, the script would have had to read the file between `set -a` and `set +a`.
  - So the Resend key is in the portal process's environment. `docker inspect cmn-portal-v3` shows
    it, which only root and members of the `docker` group can run on the HP. That is needed for the
    test button and fine for us.
  - Committed: `frontend/deploy/notify.env.example` with empty values.
- Installing the timer needs sudo on the HP (copy script and units, `systemctl enable --now
  cmn-notify.timer`).

### A limit that holds for every option: the link

**The portal is only reachable inside our tailnet** (Tailscale Serve on the HP). Tailscale Funnel
would make it reachable from the internet, but then a clinical portal would be public; that is the
reason against it. A link in any notification works only on a device that is in the tailnet.

**Decided:** messages stand on their own. A clinician learns from the message that something is new,
and looks at the portal with us, or on a device in the tailnet.

### Tests (same for every channel)

- **New-flag detection:**
  - a new day reopens a seen flag and is notified;
  - the same newest day is never notified twice;
  - change flags are never notified.
- **Seen marks:**
  - a mark by a parent does not stop the clinician's notification;
  - a mark by the clinician does.
- **Crisis sites on the running day:**
  - a crisis visit today is notified the same day;
  - it is not sent again once the day completes;
  - it is not repeated in the next digest.
- **First run:**
  - `seed` sends nothing and records what is open;
  - the run after it sends nothing for those flags.
- **Who gets what:**
  - only professionals get messages;
  - a clinician never gets a person they can't see; `["*"]` covers everyone;
  - personas never appear in a real notification, only with `--demo`;
  - nothing is sent without an email address.
- **Message text:**
  - no name in the text unless names are on;
  - never a metric value or a site.
- **Timing:**
  - the digest goes out once per day, from the digest hour on (also at 08:25 if 07:25 was missed),
    and not again the same day;
  - quiet hours: a night-time crisis flag goes out with the first run after 07:00.
- **Failures:** a failed send leaves the state unchanged.
- **The log:** `sent` keeps only the last 30 days.
- **The channel itself:** each channel's class is tested with the network call mocked.

---

## 2. Option A: email (Resend SMTP)

Changed on 04.12. (Thierry's addendum on PR 59): we send through **Resend** from a subdomain of
Thierry's own domain (DNS at Cloudflare), not through a new Gmail account. With SPF, DKIM and DMARC on
our own domain, clinic mail filters trust the messages much more than mail from a fresh Gmail
address. No Gmail account is tied to someone's phone number, and Google can't lock it. A first try
with Gmail also stopped at the app password: Google could not confirm the identity on a new account.

### How it works

`notify.py` sends through Resend's SMTP server with Python's standard library (`smtplib`,
`email.message.EmailMessage`).

- **Server:** `smtp.resend.com`, port 465 with implicit TLS (`smtplib.SMTP_SSL`). With any other
  port, e.g. 587, it uses STARTTLS.
- **Login:** the user name is `resend`; the password is an API key that may only send, and only
  from our subdomain.
- **No new Python package** is needed.

### Setup, step by step

**Steps 1–6 were done on 04.12.** Thierry did steps 1–4 and 6; step 5 was checked on the HP.

1. **Resend account.**
   - Sign up with an email address; no phone number is needed.
   - **Done:** Thierry holds the login.
2. **Sending subdomain.**
   - A subdomain keeps a bad sending reputation away from the main domain.
   - **Done:** **`notify.tsuhner.com`**, verified in Resend, region Ireland (`eu-west-1`).
3. **DNS** (Cloudflare). **Done**, and checked from outside:
   - **DKIM:** `resend._domainkey.notify`.
   - **Sending records:** `send.notify` and `rsend.notify`. They are CNAMEs to Resend, with SPF and
     the bounce MX behind them; Resend uses CNAMEs here instead of its own MX and SPF records, with
     the same effect.
   - **DMARC:** `_dmarc.notify` with `v=DMARC1; p=none;`.
   - **For a new domain:** in Resend, "Sign in to Cloudflare" sets the records (Domain Connect). By
     hand, enter only the part before the domain in Cloudflare, with proxy status "DNS only".
4. **API key** with "Sending access", restricted to `notify.tsuhner.com`.
   - Resend shows it once. Whoever creates it types it straight into the file on the HP (step 6);
     it is never in git or chat.
   - **Done** (Thierry).
5. **Check that the HP can reach Resend:**
   ```
   openssl s_client -connect smtp.resend.com:465 -quiet
   ```
   **Checked:** the TLS connection works.
6. **Settings on the HP** (sudo): file `/etc/default/cmn-notify`, root, mode 600. The template is
   `frontend/deploy/notify.env.example`.
   ```
   SMTP_HOST=smtp.resend.com
   SMTP_PORT=465
   SMTP_USER=resend
   SMTP_PASSWORD=<API key, typed on the HP>
   MAIL_FROM="Meanwhile <meanwhile@notify.tsuhner.com>"
   MAIL_REPLY_TO=<a real address, or empty>
   CMN_PORTAL_URL=https://cmn-gateway.tail24b64c.ts.net/
   CMN_NOTIFY_DAY=7-21
   ```
   **Done** (Thierry). The last two lines are optional: without `CMN_PORTAL_URL` the emails have no
   link, and without `CMN_NOTIFY_DAY` immediate messages go out from 07:00 to 21:00.
   Then install the script and timer (section 7).
7. **In the portal:** each clinician enters their email address under Settings → Notifications
   (notifications are on by default), picks a digest hour and clicks "Send test message". They
   should also check their spam folder the first time.

### Replies

There is no mailbox behind the sender. Either:

- set `MAIL_REPLY_TO` to a real address (the emails then carry a `Reply-To`); or
- forward an address on the main domain with Cloudflare Email Routing and use that.

### Costs and limits

- **Cost:** the free plan, 3,000 emails a month and at most 100 a day. We send at most one digest
  per clinician per day, plus the immediate crisis messages.
- **Spam:** much less likely than from a fresh Gmail address, because of SPF, DKIM and DMARC on our
  own domain. The test message shows it early.
- **Junk at GMX (04.12.):** the test and demo emails landed in GMX's junk folder.
  - **In our hands:** the emails now carry `Date` and `Message-ID`, which `smtplib` doesn't add.
  - **Not in our hands:** a new sending domain has no reputation yet.
  - **What helps:** each recipient marks the first email as "not spam" and adds the sender to their
    address book; mailbox providers learn from that.
  - **Checked from the HP:** DKIM, SPF and DMARC are in DNS.

### Privacy

- **Not end-to-end encrypted.** Resend and the clinic's mail server can read the mail, and the mail
  stays in the clinician's mailbox.
- **Resend keeps the mails.** It is a US company and keeps the content and logs of sent mails.
- **Hence no names by default,** and never values, times or sites.
- **With names on:** a first name next to "crisis or self-harm sites" in an email is health
  information about a person. That is why the setting is off by default and shows a warning.
- **Real patients:** for a prototype with consenting test people this is acceptable; for real
  patients it would need the clinic's own mail server.

### Build effort

About one and a half days. The parts are `notify.py` with the running-day crisis check and the seed,
the email sender, the timer, the Settings section and the tests.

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
  whenever they tap a notification. Delivery itself goes through Apple, Google or Mozilla and works
  without the tailnet. A device that was in the tailnet once keeps getting messages, but can't
  open them.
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
   - The 15-minute expiry is checked against the message's own `date`, not the time of the run. A
     code sent at 10:05 is still valid when the run at 10:25 reads it.
   - "Send test message" right after connecting calls `getUpdates` itself, so it doesn't wait for
     the hourly run.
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

| | A: email (Resend) | B: web push | C: Telegram (Threema) |
|---|---|---|---|
| Clinician needs | an email address | the tailnet on the device; iPhone: home-screen app | a Telegram (Threema) account |
| Setup for us | Resend account, sending subdomain, DNS records, API key | VAPID keys, PWA, service worker | bot via BotFather (Gateway account) |
| New dependencies | none | `pywebpush`, service worker, manifest | none (Threema: their SDK or HTTPS API) |
| Encrypted end to end | no | yes (payload) | no (Threema: yes) |
| Arrives reliably | yes; spam folder at first | iPhone subscriptions can silently stop | yes |
| Cost | free | free | free (Threema: paid) |
| Build effort | ~1 day | ~2–2.5 days | ~1.5 days (+0.5 for Threema) |
| Works without the tailnet | message yes, link no | delivery yes; subscribing and opening no | message yes, link no |

**Recommendation: A (email) first. Chosen in the review (03.12.).**

- **Least for the clinicians to set up:** they only enter an address.
- **No new dependency.**
- **Suits a daily digest best.**

The shared part is the same for every option, so B or C can be added later as a second channel per
clinician without changing the detection logic. If the clinicians reject email for privacy reasons,
**Threema** is the step up, not web push: web push depends on the tailnet on every clinician device.

---

## 6. Review (03.12.): what changed

Thierry answered the six open questions (see "Decided" at the top) and found four places where the
proposal did not match the code. All are now in section 1:

1. **Same-day crisis messages need the running day.** The `sensitive_sites` flag uses complete days
   only, so an "immediate" message would have waited until the next morning. Crisis sites are now
   also evaluated on the newest, incomplete day, with no second message once the day completes.
2. **Seen marks are per person, not per login.** Only marks the clinician set themselves count for
   their notifications. A parent's mark no longer stops a clinician's message.
3. **The first run would have sent everything already open.** Fixed with `notify seed` at install,
   and personas are left out of real notifications.
4. **The digest needs a date per clinician.** Added `last_digest`, and the digest hour is offered in
   full hours (arrives at :25).

Smaller points, also worked in:

- `user.can_see()` instead of walking `user.profiles` (`["*"]`).
- Researchers are professionals too.
- `set -a` so that `docker exec -e` passes the secrets.
- The real reason against Funnel: the portal would be public.
- Web push delivery works without the tailnet.
- Telegram's code expiry is checked against the message date, and the test message reads
  `getUpdates` itself.
- The `sent` log is capped at 30 days.

Nothing open: Thierry holds the Resend login (the sender changed to Resend on 04.12., section 2).

---

## 7. Built (04.12.)

Only email (option A).

### Code

| What | Where |
|---|---|
| Detection, state, message, sending, command line | `frontend/backend/cmn_frontend/notify.py` |
| Settings and test message (professionals only) | `GET` / `PUT /api/notify`, `POST /api/notify/test` in `api.py` |
| Settings section | `frontend/web/src/components/NotificationSettings.tsx` (Settings, below the assistant) |
| Hourly run on the HP | `frontend/deploy/portal-notify`, `cmn-notify.service`, `cmn-notify.timer` (:25) |
| SMTP settings | `frontend/deploy/notify.env.example` → `/etc/default/cmn-notify` |
| Tests | `backend/tests/test_notify.py` (23), `web/src/components/NotificationSettings.test.tsx` (3) |

### Differences from the proposal

- **The container reads the SMTP settings itself.**
  - `docker-compose.yml` has `env_file: /etc/default/cmn-notify` (`required: false`), instead of
    `docker exec -e`.
  - The reason: "Send test message" runs in the portal process, not in the hourly `docker exec`, so
    the portal needs the settings too.
  - The `set -a` point from the review is therefore not needed.
  - After changing the file, recreate the container (step 4 below). `docker inspect` shows the
    values (the Resend key too), but only to root and the `docker` group.
  - `env_file` with `required: false` needs Docker Compose 2.24 or newer. The HP has 2.40 (checked
    on 04.12.).
- **The first run records automatically.** A clinician who has never had a run (no entry in
  `notify_state.json`) gets one that records what is open and sends nothing. This covers the
  install and clinicians added later without a separate seed step. `notify seed` still exists.
- **Digest hours:** 05:00–12:00 in Settings. Each arrives at :25.
- **"Send test message":** at most one a minute per login. It is not logged, so "Last notification"
  in Settings counts notifications only.
- **One broken person never stops the run** (Thierry's review of #60): a person whose timeline can't
  be built is skipped for that run, logged without data, and tried again in the next.

### Install on the HP (sudo, once)

Steps 1 and 2 are done (04.12.). Still to do once this is merged: steps 3–7.

1. **Resend:** account, sending subdomain, DNS records and API key (section 2, steps 1–4). The HP
   reaches `smtp.resend.com:465` (checked on 04.12.).
2. **Settings file:**
   ```
   sudo install -m 600 -o root -g root /opt/cmn-portal-v3/frontend/deploy/notify.env.example /etc/default/cmn-notify
   sudoedit /etc/default/cmn-notify
   ```
   Fill in `SMTP_PASSWORD` (the API key, typed on the HP), `MAIL_FROM` with the sending subdomain,
   and `MAIL_REPLY_TO` if replies should reach someone.
3. **Deploy the branch** as usual:
   ```
   GW_KEY=~/.ssh/minipc_ed25519 frontend/deploy/deploy-gateway.sh
   ```
   This rebuilds the container with the env file.
4. **After any later change to the file:**
   ```
   sudo docker compose -f /opt/cmn-portal-v3/frontend/deploy/docker-compose.yml up -d
   ```
5. **Script and timer:**
   ```
   sudo install -m 755 /opt/cmn-portal-v3/frontend/deploy/portal-notify /usr/local/bin/portal-notify
   sudo install -m 644 /opt/cmn-portal-v3/frontend/deploy/cmn-notify.service /opt/cmn-portal-v3/frontend/deploy/cmn-notify.timer /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo portal-notify --dry-run
   sudo systemctl enable --now cmn-notify.timer
   ```
   `portal-notify --dry-run` shows what would be sent without sending.
6. **In the portal:** each clinician enters their address under Settings → Notifications, saves,
   and clicks "Send test message". Their first hourly run records what is open and sends nothing.
7. **Demo for the clinicians:**
   ```
   sudo docker exec cmn-portal-v3 python -m cmn_frontend.notify run --demo --user <login>
   ```
   This sends one digest built from the personas' open flags.
