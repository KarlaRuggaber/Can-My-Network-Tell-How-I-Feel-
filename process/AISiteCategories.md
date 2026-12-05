# Website categories from a language model

Status 01.12.2026: code and tests on branch `ai-site-categories`, not deployed. Judged on 250 new sites, with limits
set before: **no go for hostnames alone** (see "Result on the new sites"). No hostname from anybody's captures has been sent.

## Problem

The thesis decides with fixed lists what a website means (138 domains). One test person's captures (four days) reached 537
domains, 22 of them on a list. A Swiss self-help site (`selbsthilfeschweiz.ch`, an example that is in nobody's captures) is on none, while Reddit's ad tracker
counted as a self-harm forum (`C9_F4` counted every `reddit.com` packet; fixed on this branch, see below).

## What it does

1. **All sites of a day** (`sites.day_sites`, in the hourly export): visits, minutes and times per cleaned hostname. Not
   only the busiest: on 01.12. only 81 of 404 services ever appear in the assistant's top-5 lists.
2. **Fixed lists first** (`sites.list_category`). A list names a domain, not its hosts: for `alb.reddit.com` a stored
   answer "ads_tracking" wins over the list. Help sites stay help sites.
   Then **public lists as a local lookup** (`site_lists.py`; Curlie, OpenStreetMap Switzerland, Disconnect; 1.25 million sites
   in a 51 MB file built once, nothing is sent). They decide only when they agree; "other" is only used when the model cannot
   tell; for a subdomain of a listed site they are a hint, except for tracker domains.
3. **A model once per remaining hostname** (`site_classifier.py`): two questions, worded differently and in another order;
   where they differ or one is a guess, a third. Two votes without guessing decide; else "unknown".
   - **Usual kind with a flag** (team, 01.12.): a site that also offers something serious gets its usual kind and
     "may concern mental health", e.g. booking any doctor is "health". The model only states a fact (doctors of any field,
     any illness, counselling among others); the code sets the flag. Never on networks, search, streaming. It is no sign of
     harm and changes no score. Five sites on the thesis' lists are corrected accordingly (`sites.CORRECTIONS`).
   - **Second kind** ("also"): SRF is news and streaming. **Service**: content servers are shown as their service
     (`ytimg.com` as `youtube.com`), never as a help site or a site of another kind.
4. **Stored** with model, prompt version and date in `<home>/site_categories.json` (owner only, not in git) and never asked
   again, so results are reproducible.
5. **Shown to professionals only** (`users professional <name> on`): the assistant gets the sites by kind, and visits to
   help sites that are on no list are added to the mental-health visits.

It changes no score, no flag and not the "in use" count (trackers are part of why that works); since 05.12. the criteria
can use it as a variant, off by default (`CMN_CRITERIA_SITE_KINDS`, see "Site kinds in the criteria" below). There is no "harmful"
category: without labels nobody could say how often it is wrong.

## The false marker in the thesis metric (`C9_F4`)

Without page addresses `_fn_self_harm_forum_visits` counted every `reddit.com` packet as a self-harm forum visit, also Reddit's ad
tracker on other sites and ordinary browsing (up to 1.98 million a day for a simulated person with scripted Reddit use). The
fallback is removed: without page addresses the metric is not available (the gateway never sees them), with them it works as
before. The portal shows no value of it to any login or to the assistant, also not from records and evaluation tables stored
before (`observed.measurable`), and lists it as "No value" instead of "Always 0". The scores of the three simulated people (27 days
each) are identical with and without it, since C9 is not scored. The C9_F4 numbers in the evaluation tables are not valid.

## Privacy

- Demo: Claude (agreed with the supervisor). Real setting: a local model, `--provider local`; same code.
- Sent: cleaned hostnames only, shuffled and mixed over the named people. Never who, when, how often, device or address.
- Cleaned: local names and personal endpoints are dropped, company names (`tenant.sharepoint.com`) and machine-made parts
  cut. A name of a school or company stays a site: leave it out with `--skip <domain>`.
- Exactly the configured model answers: no other Claude model, and a local model never falls back to Claude.
- Nothing is sent without `--send`. Every named person must have agreed. Only their named devices count.

## Commands

```bash
python -m cmn_frontend.site_eval show                                      # test hosts, sends nothing
python -m cmn_frontend.site_eval run --send --repeat 2 --out result.json   # test with the portal's model
python -m cmn_frontend.site_classifier show <profile> --skip <domain>      # what would be sent, sends nothing
python -m cmn_frontend.site_classifier run <profile> --skip <domain> --send
```

## Test without labelling by hand (`site_eval.py`)

146 public hosts: 128 from the thesis lists, which the model does not see, and 18 from the sites of the simulated people
(`mixes.yaml`); optionally a sample of a public ad-blocking list and a second run. Limits, proposed before any run:

| Limit | At least |
| --- | --- |
| right, of the answers given | 90 % |
| help sites found | 80 % |
| right, of the sites called help | 95 % |
| ad-blocking list recognised | 80 % |
| same answer when asked again | 95 % |

The lists are not perfect truth: `fbcdn.net` is "social" there although it is a delivery network, and two crisis domains
look misspelled (`samiritans.org`, `be-friending.org`). These count as wrong or missed on purpose; nothing is taken out
after seeing results. The hosts are mostly well known, so the test says little about small, local sites.

## Results (01.12., prompt 0bd07cb6, each host asked twice)

| | Limit | Sonnet 5.5 | Haiku 5.5 |
| --- | --- | --- | --- |
| right, of the answers given | 90 % | **89 % (missed)**, 129 of 145 | **87 % (missed)**, 125 of 143 |
| help sites found | 80 % | 84 %, 27 of 32 | 81 %, 26 of 32 |
| right, of the sites called help | 95 % | 100 % | 100 % |
| same answer when asked again | 95 % | 95.2 % | **93.8 % (missed)** |
| ad-blocking list recognised | 80 % | not tested | not tested |
| cost, time for both runs | | $0.26, 2:16 min | $0.01, 1:41 min |

By the limits set before, this is **no go as it stands**; limits and prompt were not changed after seeing it.

- **Help:** no site was wrongly called help. The missed ones are mostly doctor booking and general health sites (doctolib,
  zocdoc, healthline, doktor.ch), called "health".
- **Other errors (Sonnet):** delivery domains called infrastructure (fbcdn, tiktokcdn, ytimg), work messengers and Xing
  called work_study, SRF and ORF called news. Many are arguable, but they count as errors.
- **Unstable answers** always change to or from "unknown", never from one category to another.
- 128 of the hosts are on lists, so in use the list would decide them. The 18 scripted ones are well known (17 right with
  Sonnet, 16 with Haiku). How well small unlisted sites and trackers are recognised is **not known** from this test.

### Second run: flag, second kind, service, third question (prompt 2cd5daea)

| | Limit | Sonnet 5.5 | Haiku 5.5 |
| --- | --- | --- | --- |
| right, of the answers given | 90 % | 95 %, 139 of 146 | 92 %, 133 of 145 |
| help sites found | 80 % | 27 of 27 | 24 of 27 |
| right, of the sites called help | 95 % | 100 % | 100 % |
| same category and flag when asked again | 95 % | 95.9 % | 95.9 % |
| flag found (no limit set yet) | | **1 of 5** | **1 of 5** |
| cost for both runs | | $0.41 | $0.02 |

- **Not a pass:** prompt and corrections were changed after seeing the first results on the same hosts. Five of Sonnet's 16
  first errors are gone only because the five sites were relabelled.
- **The flag did not work:** asked whether a site may concern mental health, Sonnet flagged `doctolib.de` but not
  `doctolib.at`. So the model now states a fact and the code sets the flag (third run).

### Third run: the flag from a stated fact (prompt 42470592)

| | Limit | Sonnet 5.5 | Haiku 5.5 |
| --- | --- | --- | --- |
| right, of the answers given | 90 % | 94 %, 136 of 145 | 92 %, 134 of 146 |
| help sites found | 80 % | 26 of 27 | 27 of 27 |
| right, of the sites called help | 95 % | 100 % | 100 % |
| same category and flag when asked again | 95 % | 97 % | 97 % |
| flag found / on other hosts | | **5 of 5 / 0** | **5 of 5 / 0** |
| cost for both runs | | $0.39 | $0.02 |

Both runs of both models gave the same flags. Still not a pass: same hosts, and only five expected flags (three of them
booking sites the rule was written for). Small differences to the second run (Sonnet 139 → 136 right) are within what
changes between two runs of the same prompt. All Claude runs so far cost $1.11.

## New test sites (fixed on 01.12. before any model was asked)

The 146 hosts above are the development set. Success is judged on **250 new hosts** (`site_testset.py`), drawn with a fixed
seed (20261201) from three public lists, so nobody picks or labels sites. sha256 of the set: `eba1ca8578c370b9`.

| Source | For | Hosts |
| --- | --- | --- |
| Curlie, a directory sorted by editors (DOI 10.6084/m9.figshare.19406693, April 2021, CC BY; 34,650 `.ch` sites) | help, hospitals, shops, newspapers, schools, games, radio and TV, other | 89 |
| OpenStreetMap Switzerland (01.12.2026, ODbL) | small local sites: psychotherapy, hospitals, pharmacies, dentists, schools, shops, newspapers | 81 |
| Disconnect tracker list (CC BY-NC-SA) | advertising and analytics | 80 |

40 should be help; 25 (hospitals of no one field) health with the flag; 15 health without it. Three rules were corrected after
looking at a first sample (clinics of one field, local TV, radio among newspapers); no single site was exchanged.

| Limit (agreed before the run) | |
| --- | --- |
| right, of the answers given | at least 85 % |
| help sites found | at least 70 % |
| right, of the sites called help | at least 95 % |
| flag found | at least 80 % |
| flag on sites that are neither health nor help | at most 3 % |
| ads and trackers found | at least 80 % |
| same answer when asked again | at least 95 % (as before) |

Two limits are lower than for the development set: small and unknown sites are harder, and "unknown" is a valid answer.
Known weak points of the truth: Curlie is from 2021 (dead sites), Claude may have seen it, and OpenStreetMap has mistakes
(e.g. an eye clinic as a general hospital). They count as errors all the same. Hostnames of practices can carry a person's
name: the set and the answers stay out of git, and only numbers are reported.

### Result on the new sites (01.12., prompt 42470592, set eba1ca8578c370b9, each host asked twice)

| | Limit | Sonnet 5.5 | Haiku 5.5 |
| --- | --- | --- | --- |
| right, of the answers given | ≥ 85 % | 85 %, 133 of 156 | **83 %**, 118 of 142 |
| help sites found | ≥ 70 % | **38 %**, 15 of 40 | **38 %**, 15 of 40 |
| right, of the sites called help | ≥ 95 % | **94 %**, 15 of 16 | 100 % |
| flag found | ≥ 80 % | **68 %**, 17 of 25 | **56 %**, 14 of 25 |
| flag on sites that are neither health nor help | ≤ 3 % | 0 % | 0 % |
| ads and trackers found | ≥ 80 % | **50 %** | **35 %** |
| same category and flag when asked again | ≥ 95 % | **92 %** | **91 %** |
| no answer possible ("unknown") | | 94 of 250 | 108 of 250 |
| cost of both runs | | $0.84 | $0.06 |

Sonnet misses 5 of 7 limits, Haiku 5 of 7 (bold: missed). **No go for hostnames alone.**

Why (looked at afterwards, so a description and not a test): the hostname itself decides. Of the help sites whose name says it
(psych, therap, seelsorge, beratung) 13 of 14 are found by either model, of the others 2 of 26: names of people, places or
brands. Hospitals with "spital", "klinik" or similar in the name: 12 of 12 flagged. Two models and three differently worded questions
fail on the same sites (they agree on 220 of 250), so this is missing information, not a matter of the prompt or model.
Where a help site is not found, it is "unknown" (Sonnet 17) or "health" (8, of these 6 with the flag).
Many ad domains have invented names. The safe direction holds: no flag outside health and help, one wrong "help" (Sonnet).
All Claude runs so far cost $2.01.

## Public lists before the model (01.12., no model asked)

Sites drawn from a list are always found in it, so the lists were checked against each other and on real hostnames:

| Check | Result |
| --- | --- |
| OpenStreetMap sites (3,276) looked up in Curlie: filed under a specific kind | 209 (6 %), of these 206 right |
| – help sites (83) | 2 in Curlie at all |
| – general hospitals that should have the flag (55) | 20 in Curlie, 12 flagged |
| Help sites on the thesis lists (27) in all three lists | 12 under a specific kind: 10 help, 2 health (1 with the flag) |
| Real sites of one test person (1,117): decided by lists | 1 % with the thesis lists, **35 %** with the public ones |
| – of the visits | 3 % → 14 % |
| – still to ask a model | 1,111 → **727** |
| – of the 390 decided | 380 ads and trackers |
| – no list says anything | 536 |

The lists are right almost always and know little: they solve the **trackers** (on real data a third of all hostnames, for free
and always the same) but hardly any small sites; `selbsthilfeschweiz.ch` is on none. Curlie also files four of the 146 development
sites differently (`143.ch` and `psychotherapie.ch` as health, `reddit.com` as news, `takeaway.com` as shopping); the thesis lists win
there. The directory is from April 2021: a domain that changed hands since is decided wrongly.

## First run on real sites (01.12., one test person, with their consent, Haiku 5.5)

718 cleaned hostnames that no list decides (two domains that name the school left out); no time, device or person was sent.
$0.09, 9:42 minutes, every host answered.

| | Hostnames | Visits |
| --- | --- | --- |
| decided by the thesis lists alone | 1 % | 3 % |
| + public lists | 35 % | 14 % |
| + model | **91 %** (1,013 of 1,117) | **95 %** |

About half of the hostnames are advertising or tracking, also Reddit's two. No help site and no flag, as nothing suggests there
should be one. There is no truth to compare with, so this shows coverage, not accuracy; the games, video and music found are the
apps at the top of the person's Screen Time.

**Found by looking at it, and fixed:** a "visit" was any traffic with gaps under 10 minutes, so a messenger's background traffic
counted as 518 minutes. For people with an organisation cutoff, sites now count only in the slots in which that device was in use,
without the person's own background hosts, and minutes are those with traffic. **Help and flagged sites stay counted at any time:**
reading one such site reaches too few organisations to count as use, and no app polls them.

Against the Screen Time of 8 app-days (the busiest host of the app; one day has captures beyond the screenshot), the mean error went
from 62 to 18 minutes per app-day:

| Minutes | mean error |
| --- | --- |
| all traffic, first to last | 62 |
| within use, first to last | 26 |
| **within use, minutes with traffic** | **18** |

They remain the minutes with traffic to a site during use, not the time spent on it: one host still shows 346 minutes on a day with
7.4 hours in use, an app that polls every minute while a device is used for something else. Services are still split over many
hostnames where the model named no service.

## Checked

- Backend 500 tests (pandas 2.3.3 and 3.1.2; 109 of them new), frontend 116 (1 new), thesis 92 without the ingest tests, `tsc` clean. No test talks to a model.
- Real data of one test person on the HP, read-only, nothing sent: 1,095 sites in four days, 1,089 not decided by a list. The busiest
  day (8.3 million packets) takes 1.9 s and at most 0.6 GB more memory.
- **Found on the way:** the day view (`/api/profiles/<id>/days/<day>`) sends `orgs_top` (PR 51) to every login, also
  parents and the person. Fixed on this branch and, on its own, on `fix-day-view-services`.

## Help sites by hand and new hostnames every hour (02.12.)

- Haiku filed `projuventute.ch` as "other" with the flag (two of three answers), although Pro Juventute runs 147.
  So the portal has its own list of help sites (`help_sites.py`, 34 sites, each checked by hand: the domain exists
  and is that organisation). They count like the thesis lists: in the visits per site group and as "help", whatever
  a model said. The thesis lists and metrics do not change. They are counted when a page is shown, from the sites
  of the day records, so a change to the list needs no recomputing and any domain form works (`mind.org.uk`). That
  also counts the thesis entries its two-label domain rule never matched (`mind.org.uk`, `headtohealth.gov.au`).
- After Karla's review: parents do not see helplines and counselling for young people and counselling on sexual or
  gender identity (`help_sites.PROFESSIONALS_ONLY`: a child may contact them because of the parents); clinicians see
  all. Sites on the thesis lists are counted here as well, joined with the export's visits, since a site served
  through a CNAME has the CDN's domain in the export. The counts are kept per person and day.
- Second review: the visits per site group are now counted from the day's sites alone, no longer joined with the
  export's, because those also hold 147.ch (Pro Juventute's helpline, on the thesis crisis list) and the doctor sites
  of `CORRECTIONS`. 147.ch is in `PROFESSIONALS_ONLY` too. These visits are counted before the signals of a day are
  built, so for parents a crisis or therapy value without a visible visit is no signal and no flag; the criterion
  values stay as the thesis computes them. The person list counts the flags per viewer (clinician or parent), and the
  classifier unit stops after 30 minutes.
- On the HP the classifier runs every hour after the export (`frontend/deploy/portal-site-classifier`), for the
  people who agreed only, with Anthropic's Haiku 5.5 whatever the assistant uses, at most 300 hostnames per run. First run on 02.12. (five people, Haiku 5.5, with the
  public lists): 1,680 hostnames, $0.19; 87 to 92 % of each person's hostnames then have a category.

## Next

1. For what no list and no name decides: perhaps the title of the homepage (one more request to the site, only with consent).
2. Test that on other new sites. 3. More people's sites, with their consent. 4. The same test with the
local model. 5. Review and deploy.

## Site kinds in the criteria (variant, 05.12.)

The thesis criteria know social and messaging sites only from `SOCIAL_SLDS` (23 domains, matched on the last two labels),
and work and study from `PRODUCTIVITY_SLDS`. Port 443 used to make every web page "chat" (thesis-alignment B13); without
it, `F1_DistinctSocial` is about 5 a day, and a network or messenger on no list is invisible to C1, C2, C5 and C7.

- **What it does:** with `CMN_CRITERIA_SITE_KINDS=1` the export gives each row the kind of its website
  (`sites.site_kinds`, column `metrics.common.SITE_KIND_COL`). A site of kind "social" then counts as a social network
  for `F1_DistinctSocial` (C1) and `F2_MeanSocialDurSec` (`common.social_site_mask`), next to the thesis list. Chat
  (`social_mask`, `chat_mask`) and productivity hits stay on the thesis lists. That is the result of the evaluation
  below; the first version also counted "social" as chat and "work_study" as productivity. Without the column the
  thesis code behaves as before.
- **Late answers:** the classifier runs an hour after the export. Each day record keeps the kinds of its sites
  (`site_kinds`); when one of them changes, that day is computed again. The days after it stay (review of PR 76):
  the kinds count only in F1 and F2, and no later day reads those from its history. Switching the variant on or off
  recomputes every day, and the evaluation's tables (computed without kinds) are not used.
- **Consent:** only the sites of people who agreed are sent to a model; other people's sites get a kind from the
  lists or from an answer that someone else's consent brought. Nothing of theirs is sent.
- **Evaluation:** `python -m evaluation daily --site-kinds HOME` does the same for the scripted personas (HOME holds
  `site_lists.sqlite` and, if there is one, `site_categories.json`). With the public lists alone it changes nothing:
  on 03.11. (insomnia persona) they know 4 social sites, all already on the thesis list, and 145 of the 271 sites stay
  unknown, among them TikTok's, Reddit's media and LinkedIn's hosts.

### Result with the model's answers (05.12.)

The three personas' 581 hostnames that no list decided (all 29 days, cleaned as for the portal, no time or device)
went to Haiku 5.5 through the portal's classifier on the HP: every host answered, $0.06. 83 social (52 of them content
servers of TikTok, Reddit, Instagram, Facebook, Discord, LinkedIn or walls.io), 27 work and study (Slack, Atlassian,
Asana, GitHub, Office, arXiv, Scholar), 103 unknown. The answers stay on the laptop (`~/cmn-data/site-lists`), not in
the portal's store. Recomputed 25.10.–22.11., compared with the run on the thesis lists (`~/cmn-data/eval-0512` and
`eval-kinds`):

- **Metrics:** 13 of 85 change for each persona, all on the social, chat or productivity masks. `F1_DistinctSocial`
  rises from about 5 to 11–15 a day, `C6_F5_PostChatCount` about 3.5-fold, `C2_F6_ProductivityHits` from 0 (insomnia)
  or a few thousand to 50,000–140,000, `C2_F4_MeanUpstreamRateBps` about 2.5-fold. The insomnia persona now has
  productivity hits at all (it had none: its work sites are on no thesis list).
- **What gets better:** MDD `C2_F6_ProductivityHits` goes down more clearly (Cliff's d −0.37 → −0.74),
  `C2_F3_ChatSessionCount` stays "down as expected" (−0.56 → −0.60).
- **What gets worse:** MDD `C2_F4_MeanUpstreamRateBps` was meant to fall (less posting) and now rises (−0.24 → +0.56,
  opposite). The social content servers count as chat, so watching more TikTok and Reddit video in the clinical phase
  sends more upstream bytes (acknowledgements, telemetry) inside "chat sessions". The same happens to SAD
  `C2_F7_SocialOutgoingShareUp` (opposite, +0.48 → +0.59) and `C2_F6` (now "up", expected unchanged).
- **Criteria (own baseline, median-p90, days L ≥ θ baseline → clinical):**

  | Persona | Criterion | Thesis lists | With site kinds |
  | --- | --- | --- | --- |
  | MDD (expected C2 present) | C2 | 2 → 5 | 2 → 0 |
  | MDD | C1 | 2 → 6, present | 1 → 6, present |
  | SAD (expected C2 elevated) | C2 | 3 → 6, present | 2 → 2 |
  | SAD | C1 | 0 → 1 | 1 → 1 |
  | Insomnia | all | unchanged | unchanged |

  Episodes: none in either run (MDD 2 of 9 present with the core, as before). Pooled baseline: MDD C2 3 → 3 becomes
  1 → 1; SAD C2 1 → 0 stays; the thesis config gives 0 days everywhere in both runs.
- **Why:** a site's kind is not the thesis's notion of chat. The thesis lists name places where people write; the
  kind "social" also covers the video and image servers of a network, where people mostly watch.

### Narrower: site kinds for the networks only (05.12.)

Second run: "social" counts only where the thesis asks how many networks and how long (`F1_DistinctSocial`,
`F2_MeanSocialDurSec`); chat on the thesis list. Recomputed (`~/cmn-data/eval-kinds-net`), with "work_study" still as
productivity: exactly 3 of 85 metrics differ from the thesis lists (F1, F2, `C2_F6_ProductivityHits`), every chat metric
is identical. Since only these columns differ, the two parts were separated by putting them into the thesis-list
tables one at a time (`eval-kinds-f1`, `eval-kinds-prod`; exact, no other column depends on them). Own baseline,
days L ≥ θ baseline → clinical:

| Persona | Criterion | Thesis lists | Broad (first run) | F1/F2 and productivity | F1/F2 only | Productivity only |
| --- | --- | --- | --- | --- | --- | --- |
| MDD | C2 | 2 → 5 | 2 → 0 | 2 → 4 | 2 → 5 | 2 → 4 |
| MDD | C1 | 2 → 6, present | 1 → 6, present | 1 → 6, present | 1 → 6, present | 2 → 6, present |
| SAD | C2 | 3 → 6, present | 2 → 2 | 2 → 3 | 3 → 6, present | 2 → 3 |
| SAD | C1 | 0 → 1 | 1 → 1 | 1 → 1 | 1 → 1 | 0 → 1 |
| Insomnia | C2 | 2 → 2 | 2 → 2 | 2 → 1 | 2 → 2 | 2 → 1 |

Pooled baseline the same picture: F1/F2 only leaves C2 as with the thesis lists (MDD 3 → 3), productivity costs it
(MDD 1 → 1). `F1_DistinctSocial` keeps its effect for MDD (d −0.71 → −0.70) at about 2.5 times the count (5 → 12–14
networks a day, more like a real person's). The work sites raise the productivity hits about 25-fold, and SAD's go up
in the clinical phase (d +0.34, expected unchanged; the persona studies more).

- **Result:** the site kinds no longer harm the criteria when they count for the networks only; they do not improve
  detection on the personas either (C1 ±1 baseline day, no episode changes). Productivity from the site kinds harms C2
  and is not used. The code is now this version (F1/F2 only).
- **Decision (05.12.):** on for the real people (`frontend/deploy/portal-export-real`), where networks on no thesis
  list (Bluesky, Threads and Discord's media, all classified "social" for the personas) would otherwise be invisible
  to F1. The simulated people keep the thesis lists: their records come from the evaluation tables, and the portal
  shows them as the thesis computes them. The code's default stays off.
