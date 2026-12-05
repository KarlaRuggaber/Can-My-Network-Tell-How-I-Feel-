# Laptop night rule

Status 05.12.2026: reviewed by Thierry on 04.12. (PR 73), his points and answers are worked in below.
Plan steps 1 to 5 are done in PR 73 (setting, shared rule in portal, day view and export, candidate in
`inuse_eval.py`, tests, and the check against the MacBook's Screen Time, see below). Not switched on for
anyone yet: step 6 (switch on for Karla on the HP) is still open.
Background: [BackgroundTraffic.md](BackgroundTraffic.md) (organisation rule, calibration, Screen Time checks).

## The problem

Karla was asleep on the night of 01./02.12., but the portal shows use on Wednesday 02.12. at 01, 02
and 03 o'clock (three light cells in "Day and night", 15 minutes of "use at night").

Her day record on the HP (`/var/lib/cmn-portal/cache/gw_karla_a/2026-12-02.json`) shows where it comes
from. Her profile uses the organisation rule with device cutoffs `karla_laptop: 7`, `karla_phone: 6`
(a slot counts when a device reaches *at least* its cutoff). Between 00:00 and 06:00 there was traffic
in almost every slot, but only three slots reached a cutoff, all three on the laptop:

| Slot | Laptop organisations | Slot before / after | Top organisations in the slot (both devices) |
| --- | --- | --- | --- |
| 01:00 | 7 | 1 / 0 | Microsoft, LinkedIn, mediamarkt.ch, vivenu.com, galaxus.ch |
| 02:05 | 7 | 2 / 1 | LinkedIn, mediamarkt.ch, vivenu.com, googleapis.com, Microsoft |
| 03:45 | 9 | 0 / 3 | googleapis.com, LinkedIn, Microsoft, mediamarkt.ch, vivenu.com |

The phone never reached 6 that night. Even the Instagram burst at 03:05 (about 2,200 packets from
fbcdn.net) touched only 5 organisations, so the phone side works as intended.

## Why it happens

The same few sites (LinkedIn, MediaMarkt, Vivenu, Galaxus) come back roughly every hour, and in
between the laptop sits at 1 to 4 organisations per slot. That looks like open browser tabs reloading
themselves or their ads and trackers on a MacBook that did not really go to sleep. Each such page
pulls in its own analytics and ad domains, so one refresh reaches 7 to 9 organisations, just enough
for the laptop's cutoff of 7.

The calibration (Sunday 29.11. 15:00–20:15 for the MacBook) learned the pollers that were running
then. These tabs were not open on that day, so their hosts are not in Karla's `exclude` list, and a
new calibration would only learn whatever tabs happen to be open on that day.

What these slots affect:

- "Use at night", time in use and the heatmap cells.
- On the export side, the criteria's timing features and the day's sites, which are also taken from
  the in-use slots (`daily.active_slots`).
- **The quiet window, but only between 05:00 and 06:00.** A use of up to 15 minutes between 00:00 and
  05:00 does not end the window (`BRIEF_USE_MIN`, `BRIEF_UNTIL_HOUR`), so the slots on 02.12. leave it
  at 00:00 → 06:10. A lone laptop slot between 05:00 and 06:00 does end it today: "back online" then
  comes too early, and with it the "Shorter quiet window" flag and the later-mornings track. None of
  Karla's nights so far had such a slot, but the rule has to handle it (see below).

## The rule

> For the devices listed in a person's profile, a slot between 00:00 and 06:00 in which the device
> was in use counts only if the slot right before or right after it, on the same device, was also in
> use. Neighbours are looked up over the whole day, only slots inside 00:00–06:00 are dropped, and
> nothing is looked up across midnight.

- **Opt-in per profile and per device**, like `device_cutoffs`: a new list in `in_use`,
  `"night_isolated_devices": ["karla_laptop"]`. Nobody else's data changes until it is switched on
  for them.
- **Laptops only.** A quick look at the phone at 3 am really is a single 5-minute slot, and the rule
  would hide it. Real laptop use at night almost never fits in one slot.
- **Night only (00:00–06:00).** The window "use at night" and the quiet window already use. During the
  day nothing changes, so short laptop use in the daytime still counts.
- **Same device, next slot only.** A phone check right next to a laptop refresh says nothing about the
  laptop, and hourly refreshes are far apart either way.
- **Neighbours over the whole day.** A session from 05:55 to 06:05 keeps its 05:55 slot because 06:00
  is in use; the same at 00:00 with 00:05.
- **No look across midnight.** The export does not have the previous day's record, and portal and
  export must agree. A slot at 00:00 whose only neighbour is 23:55 the day before is dropped: at most
  5 minutes lost.
- **After the hostless packets, per device.** "In use" for a device is its organisation count *or*
  (when `hostless` is set) its packets without a hostname. The rule runs on that result, per device, so
  a lone laptop slot is dropped whichever of the two made it count, while a real call or game on the
  laptop at night lasts several slots and stays. This needs the per-device hostless counts in the
  portal too (see the plan).
- **Applied when the slots are read**, not when traffic is counted (`orgs.py` stays as it is), so the
  stored organisation counts stay the same.

## Why this rule and not another

| Option | Scope | Why not (or why) |
| --- | --- | --- |
| Close the tabs / let the laptop sleep | Karla only | Fine in practice, but the data should not depend on it. |
| New calibration night with tabs open | Karla only | Learns only the tabs open on that night; next week's tabs come back. Possible as an extra. |
| Raise the laptop cutoff | Karla only | The false slots reach 9, so it would have to be 10, which also hides real short laptop use. |
| Detect hosts that repeat on a schedule | General | Complex, and with a few nights of data easy to fit to Karla's tabs. |
| **Isolated night slots on listed devices don't count** | **General, opt-in** | One sentence to explain, no learned lists, matches every false slot seen so far. |

## Effect on Karla's data (computed from her day records, read only)

Laptop slots at or over 7 between 00:00 and 06:00, and which of them are isolated (neither neighbour
at or over 7):

| Day | Laptop slots at or over 7 at night | Isolated (would no longer count) |
| --- | --- | --- |
| 29.11., 30.11., 01.12. | none | none |
| 02.12. | 01:00 (7), 02:05 (7), 03:45 (9) | all three |
| 03.12. | 00:15 (17), 00:20 (19), 00:25 (16), 04:00 (7) | 04:00 only |
| 04.12. | none | none |

So 02.12. would show no use at night, and on 03.12. the real use just after midnight (three slots in a
row, WhatsApp, Snapchat, the HSG login) stays, while the lone 04:00 slot (Google, Anthropic,
apollo.io, coda.io: tabs again) goes. The phone's slots are untouched, e.g. 04.12. 01:10 (7
organisations), which only Karla can say was real or not.

The quiet window does not change on any of these days: all dropped slots lie before 05:00, where the
window already ignores them. Neither Karla nor Thierry has `hostless` set today.

## Check against Screen Time (05.12.)

Karla's MacBook Screen Time for 02.–04.12. (hourly bars read from the screenshots; they add up to the
shown day totals: 6 h 51, 5 h 49, 9 h 17). The MacBook shows no use at all between 01:00 and 08:00 on
any of the three days, and 7 minutes at 00:xx on 03.12.

Features from `inuse_eval features gw_karla_a --from 2026-12-02 --to 2026-12-04 --devices 10.42.0.22
--exclude <her 43 calibrated hosts>`, in a separate container on the HP (branch code mounted read-only,
all data read-only, no network, `/tmp/night-eval`). The laptop is not on the VPN, so only the 49 hours in
which it had traffic at home are judged (11 of them used, 18 of them between 00:00 and 06:00, 1 of those
used). An hour counts as used from 1 minute of Screen Time.

**Bug found on the way:** `inuse_eval.features` accepted `--exclude` but never passed it to
`slot_features`, so a person's calibrated hosts were counted anyway (on 02.12. about 5 organisations
more per slot than the portal). Fixed in this PR with a test; after the fix the evaluation's counts
match the portal's day record slot for slot (02.12., 00:00–06:00).

| Laptop rule | False alarms (hours) | of these 00–06 | Missed (hours) | Minutes in use on these hours (Screen Time 335) |
| --- | --- | --- | --- | --- |
| organisations ≥ 7 (today) | 14 | 4 | 0 | 480 |
| **≥ 7, laptop night rule** | **10** | **0** | **0** | **460** |
| ≥ 8 | 5 | 1 | 1 | 405 |
| ≥ 8, laptop night rule | 4 | 0 | 1 | 400 |
| ≥ 7, lone slots dropped all day (not implemented) | 4 | 0 | 2 | 380 |

- **The night rule does what it should:** all 4 night false alarms go (02.12. 01, 02, 03 o'clock,
  03.12. 04 o'clock), and the real use at 00:xx on 03.12. stays. Nothing is missed.
- **What it leaves:** 10 false-alarm hours outside 00:00–06:00, in the early morning (06:10, and 07:xx
  on all three days, before Karla starts using the MacBook at 08:00) and in the evening (17:55–22:45).
  Most of these are lone slots too, so the same tabs are refreshing while the laptop lies unused, just
  outside the window.
- **Raising the cutoff to 8** removes most of them but misses an hour of real use (and fits these
  three days only).
- **Dropping lone laptop slots all day** would take the false alarms from 10 to 4, but misses 2 hours
  of real use and is a different rule from the one agreed. A question for Thierry, not part of this PR.

Caveat: three days, one laptop, read by eye from the bars. The 06:00–08:00 slots matter for the quiet
window ("back online"), so the morning is the part worth a second look.

## Implementation plan

1. **Profile setting** (`profiles.py`): accept `in_use.night_isolated_devices`, a list of device
   names or IPs, and validate it in `validate_in_use`.
2. **One shared helper** (e.g. `orgs.drop_isolated_night(active, bin_min)`): takes one device's
   final in-use slots for one day (list of bools, after hostless) and returns them without the slots
   inside 00:00–06:00 whose neighbours (looked up over the whole day, same device) are both not in use.
   Used in both places that build in-use slots, so the portal and the export can never disagree:
   - `daily.active_slots`: already per device with per-device hostless (`orgs_hostless_devices`);
     apply the helper to each listed device's slots before returning them.
   - `observed._orgs_active`: today it combines the devices first and adds hostless afterwards from
     `orgs_hostless`, the busiest device's count. When the list is set, build each device's slots
     like `daily.active_slots` does (its organisations or its own `orgs_hostless_devices`), apply the
     helper to the listed devices, then combine. For unlisted devices this gives the same result as
     today, because `orgs_hostless` is the per-slot maximum over the devices. `orgs_status` reports
     "missing" when the list is set and a day has no `orgs_devices`, or (with `hostless`) no
     `orgs_hostless_devices`.
3. **Wiring**: `api.in_use_rule` passes the list on, `observed.build` takes it as a parameter, and
   `daily.InUseOptions` gets the field and includes it in `signature()`, so switching it on
   recomputes the person's days through `in_use_signature` (no manual re-export).
4. **Tests**:
   - an isolated night slot on a listed device is dropped; two slots in a row stay;
   - daytime slots and unlisted devices (the phone) are unchanged;
   - edges: 05:55 with 06:00 in use stays, 00:00 with 00:05 in use stays, a lone 00:00 is dropped,
     a lone 05:55 is dropped;
   - **quiet window**: a lone laptop slot at 05:30 ends the window today; with the rule, "back
     online" moves to the next real use;
   - **hostless**: a lone night slot that counts only through the laptop's hostless packets is dropped
     in both `observed` and `daily.active_slots`, and both give the same slots;
   - `daily.active_slots` gives the same slots as `observed` in general;
   - profile validation.
5. **Check against known use before switching on** (`inuse_eval.py score`):
   - The evaluation has one row per device and slot *with traffic*. The neighbour check therefore
     looks up `(date, device, slot ± 1)` for each row instead of taking the next row, and a missing
     row counts as not in use.
   - Each candidate rule there uses one cutoff for all devices, so the MacBook is scored on its own
     (`--devices` with its address only) with the cutoff 7, with and without the rule. With several
     devices in the features, `--night-devices` names the ones the rule is for (as in the portal, a
     phone's lone night slots then stay); without it the rule is not scored.
   - Karla's existing Screen Time covers 23.11.–01.12. only, so for the new nights she sends the
     MacBook's Screen Time for 02.–04.12. (hourly bars, as in `process/inuse/`).
6. **Switch on for Karla** on the HP: back up `profiles.json`, add the list, let the days recompute,
   check 02.12. and 03.12. in the portal.
7. **Document** it as a short section in `BackgroundTraffic.md` (rule, reason, result).

## Second review (Thierry, 05.12.)

Four minor points on the implementation, all fixed:

- **A listed device that matches nothing was ignored silently.** The day records name a device by the
  profile's name for it, any other device by its IP. Entries are now resolved to those keys
  (`profiles.resolve_devices`: stripped, deduplicated, an IP of a named device becomes its name), saving
  a profile with an entry that matches no device fails, and a hand-edited entry that matches nothing is
  ignored with a warning instead of becoming an extra "Device 3".
- **`inuse_eval` applied the rule to every device.** It now applies to the devices named with
  `--night-devices` (or the only device in the features); with several devices and none named, the
  rule is not scored instead of dropping a phone's real night checks.
- **Device numbering in the day view came from the active rule**, the other views from the profile. All
  views now use `api.in_use_device_keys`.
- **The explanation always named a laptop.** For other devices it now says "a device left on at night".

## Third review (Thierry, 05.12.)

One blocking point and four smaller ones, all fixed:

- **Renaming or removing the laptop in the profile form failed** (422), because the form keeps the
  old in_use and the new check rejected the old name. The listed devices now follow their address
  (`profiles.carry_in_use`): a renamed laptop keeps the rule, a removed one leaves the list.
- **Any IP passed.** With a device list, only its names and addresses count; a typo such as `.23` for
  `.22` is rejected.
- **A profile without a device list** (all devices of a source, named by `devices.csv` in the export)
  takes names and IPs as they are, instead of rejecting every name.
- **The warning for a bad hand-edited entry** comes once per profile, not on every overview load.
- **`inuse_eval --night-devices`** stops with an error when a name is not in the features (they name
  devices by IP), instead of quietly scoring the plain cutoff.

## Fourth review (Thierry, 05.12.)

Two carry-over cases and two smaller points, all fixed:

- **A profile that gets its first device list** in the form kept its `devices.csv` names and failed
  again (422). Its entries are now matched against the new list; the ones that don't match are left out.
- **A device with two addresses under one name** (WiFi and VPN) lost the rule when one address was
  removed. Each name now follows all of its addresses and stays while any of them is in the profile.
- **Bare IPs are strict only for a profile that picks its devices** (`all_devices` off). A profile that
  takes all devices of its source but lists some can still name an unlisted device by its IP.
- **A dropped device is reported:** the log line names the profile, and the save response returns
  `night_isolated_dropped`, so the form can show it.

## Fifth review (Thierry, 05.12.)

- **A new address under the same name** (a new DHCP lease) turned the rule off. When none of a
  device's old addresses is left, it now keeps the rule if a device with the same name is still listed.
- **The form names dropped devices:** after saving, the message says which devices the rule no longer
  applies to, and that adding them again does not switch it back on (`savedMessage`).
- **Switching a profile to picking its devices** silently lost an entry for an unlisted IP. The old
  entries are now read with the old profile's `all_devices`, so such an entry is reported as dropped
  (or follows the address under its name when the new list picks it).

## Approval (Thierry, 05.12.) and two last notes

Approved at 765bb83. Fixed before merging:

- **Clearing a profile's device list** kept the old names on the night list, although the export then
  names devices itself (devices.csv for the source, else by IP). A listed device is now carried over to
  those keys (`karla_laptop` becomes `10.42.0.22`; real people are not in devices.csv, so it's the IP).
- The profile form's doc comment is back on the component (`savedMessage` had ended up between them).

## Decisions (Thierry's review, 04.12.)

| Question | Decision |
| --- | --- |
| Neighbour on the same device or any device? | Same device. |
| Night window | 00:00–06:00, as "use at night" and the quiet window. |
| How close is a neighbour | The next slot only (5 minutes). |
| Across midnight | No. The export has no previous day's record, portal and export must match; at most 5 minutes lost at 00:00. |
| Neighbours outside the window | Looked up over the whole day; only slots inside 00:00–06:00 are dropped. |
| Before or after hostless | After, per device (see the rule). |

Still open: whether Thierry's laptop shows the same pattern at night and should get the setting too.
