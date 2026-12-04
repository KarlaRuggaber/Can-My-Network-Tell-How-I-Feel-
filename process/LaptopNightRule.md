# Laptop night rule (proposal, not implemented)

Status 04.12.2026: an idea for Thierry to review. Nothing in the code or on the HP has been changed.
Background: [BackgroundTraffic.md](BackgroundTraffic.md) (organisation rule, calibration, Screen Time checks).

## The problem

Karla was asleep on the night of 01./02.12., but the portal shows use on Wednesday 02.12. at 01, 02
and 03 o'clock (three light cells in "Day and night", 15 minutes of "use at night").

Her day record on the HP (`/var/lib/cmn-portal/cache/gw_karla_a/2026-12-02.json`) shows where it comes
from. Her profile uses the organisation rule with device cutoffs `karla_laptop: 7`, `karla_phone: 6`.
Between 00:00 and 06:00 there was traffic in almost every slot, but only three slots reached a cutoff,
all three on the laptop:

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

The quiet window is not affected on 02.12. (00:00 → 06:10): a use of up to 15 minutes before 05:00
does not end it (`BRIEF_USE_MIN`). What is affected: "use at night", time in use and the heatmap
cells, and on the export side the criteria's timing features and the day's sites, which are also
taken from the in-use slots (`daily.active_slots`).

## The proposed rule

> For the devices listed in a person's profile, a slot between 00:00 and 06:00 in which the device
> reached its cutoff counts as use only if the slot right before or right after it (same device) also
> reached the cutoff.

- **Opt-in per profile and per device**, like `device_cutoffs`: a new list in `in_use`, e.g.
  `"night_isolated_devices": ["karla_laptop"]`. Nobody else's data changes until it is switched on
  for them.
- **Laptops only.** A quick look at the phone at 3 am really is a single 5-minute slot, and the rule
  would hide it. Real laptop use at night almost never fits in one slot.
- **Night only.** During the day nothing changes, so short laptop use in the daytime still counts.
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

Laptop slots over 7 between 00:00 and 06:00, and which of them are isolated (no neighbour over 7):

| Day | Laptop slots over 7 at night | Isolated (would no longer count) |
| --- | --- | --- |
| 29.11., 30.11., 01.12. | none | none |
| 02.12. | 01:00 (7), 02:05 (7), 03:45 (9) | all three |
| 03.12. | 00:15 (17), 00:20 (19), 00:25 (16), 04:00 (7) | 04:00 only |
| 04.12. | none | none |

So 02.12. would show no use at night, and on 03.12. the real use just after midnight (three slots in a
row, WhatsApp, Snapchat, the HSG login) stays, while the lone 04:00 slot (Google, Anthropic,
apollo.io, coda.io: tabs again) goes. The phone's slots are untouched, e.g. 04.12. 01:10 (7
organisations), which only Karla can say was real or not.

## Implementation plan

1. **Profile setting** (`profiles.py`): accept `in_use.night_isolated_devices`, a list of device
   names or IPs, and validate it in `validate_in_use`.
2. **One shared helper** (e.g. `orgs.drop_isolated_night(active, bin_min)`): takes one device's
   slots (list of bools) and returns them without the isolated slots between 00:00 and 06:00. Used in
   both places that build in-use slots, so the portal and the export can never disagree:
   - `observed._orgs_active`: apply it per listed device before the devices are combined. This needs
     per-device counts, so `orgs_status` should report "missing" when the list is set and a day has
     no `orgs_devices` (as it already does for `device_cutoffs`).
   - `daily.active_slots`: same, per device.
3. **Wiring**: `api.in_use_rule` passes the list on, `observed.build` takes it as a parameter, and
   `daily.InUseOptions` gets the field and includes it in `signature()`, so switching it on
   recomputes the person's days through `in_use_signature` (no manual re-export).
4. **Tests**:
   - an isolated night slot on a listed device is dropped; two slots in a row stay;
   - daytime slots and unlisted devices (the phone) are unchanged;
   - the 00:00 and 05:55 edges;
   - `daily.active_slots` gives the same slots as `observed`;
   - profile validation.
5. **Check against known use before switching on**: add the rule as a candidate in
   `inuse_eval.py score`. Karla's existing Screen Time covers 23.11.–01.12. only, so for these nights
   she sends the MacBook's Screen Time for 02.–04.12. (hourly bars, as in `process/inuse/`).
6. **Switch on for Karla** on the HP: back up `profiles.json`, add the list, let the days recompute,
   check 02.12. and 03.12. in the portal.
7. **Document** it as a short section in `BackgroundTraffic.md` (rule, reason, result).

## Open questions for Thierry

- **Neighbour on the same device or any device?** Same device is proposed: a phone check right next to
  a laptop refresh says nothing about the laptop.
- **Night window:** 00:00–06:00 (as "use at night") or 22:00–06:00 (the night lines in the heatmap)?
- **How close is a neighbour:** the next slot only (5 minutes), or within 10 minutes?
- **Across midnight:** should 00:00 look at 23:55 of the day before? That needs the previous day's
  record. Proposed: no, only neighbours within the same day.
- **Your laptop too?** Does yours show the same pattern at night?
