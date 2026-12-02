# Requirements from the expert talks

What the experts asked for, where it is written down, and how the portal (Meanwhile) meets it as of
01.12.2026. The requirements were collected in four talks with three experts and turned into the
portal step by step (v1 to v3); this page links each one to its source and to the part of the portal
that answers it.

## The experts and the talks

| Expert | Background | Talk | Notes and transcript |
|---|---|---|---|
| Lukasz Smigielski | Child and adolescent psychiatry, University of Zurich (LiFE study team); about two years on digital monitoring | Call on 24.09.2026 (LS1) | [Experts.md](../Experts.md), first section |
| Lukasz Smigielski and a LiFE researcher | The LiFE study (suicidality in adolescents, EMA app with a safety alert) | Second call ("Vol. II", week 10) (LS2) | [Lukasz Vol. II.txt](Lukasz%20Vol.%20II.txt) (summary and transcript, timestamps); [process.md](process.md) week 10 |
| Stefan | Clinical research interview for the project ("CareNet"), about 42 minutes, with Thierry and Karla | Interview on 16.10.2026 (ST) | [Experts.md](../Experts.md), "Experteninterview Stefan" (summary, recommendations, transcript with timestamps) |
| Prof. Clemens Stachl | Mobile sensing, measurement validity, interpretable models, ethics of behavioural data | Call on 19.11.2026, review of portal v2 (CS) | [Clemens Vol. II.txt](Clemens%20Vol.%20II.txt) (summary and transcript); [Feedback-v3-Plan.md](Feedback-v3-Plan.md); [process.md](process.md) weeks 10 and 11 |

The name of the LiFE researcher is spelled differently across the notes (transcription), so she is not
named here. Bruno Rodrigues (supervisor) also spoke in LS2; "Robin Z" in the code is a chart style, not
an expert. A first call with Clemens Stachl was prepared (call guide of 14.10.) but has no notes, so no
requirement is traced to it.

**Status:** **met**, **partly** (met in part, the gap is named), **open** (not built), **not followed**
(decided against, with the reason in the last section).

## 1. Clinical framing and ethics

| Requirement | Who, source | Status | In the portal |
|---|---|---|---|
| Never tell the person they are depressed: show a deviation and point to the care team | LS1; ST (Experts.md 30:01, 37:14); CS agreed with the person guardrail | met | "Research prototype, not a diagnostic tool" in the app bar, login, data label and onboarding. The assistant may not diagnose; the person's answers pass a clinical-term guard (English, German, encoded or spelled-out terms, since 01.12.) and point to the care team |
| Compare with the person's own baseline, not a population | LS1; ST ("person-mean centering", 32:28); LS2 | met | "Usual range" = mean ± 1 SD of the baseline days; a flag needs 3 of the last 7 days beyond 1.5 SD (`observed.py`) |
| Also compare with norms: an own baseline can hide a long-standing problem | LS2; CS (ranges or percentiles, not one mean) | met for clinicians and parents | "Typical range" P16–P84, pooled from other people or from published norms with citation and proxy note (`norms.py`). Limit: no published norms exist for network metrics, only proxies |
| Anchor to DSM-5 / ICD | LS1 | partly | DSM-5 criteria C1–C9 in Details (likelihoods, gate, episode); no ICD mapping |
| About two weeks as reference period, not a hard cutoff | LS1; ST (34:12) | met | Baseline = the first 14 days by default; gate: likelihood ≥ 60 % on ≥ 6 of 14 days, adjustable |
| Formal clinical frame: ethics approval, informed consent | LS1; ST (25:29) | partly | Logins only from the study team; onboarding says what is and is not measured. Consent is handled outside the portal |
| A defined response when suicidality is high (LiFE notifies its treatment team automatically; the ethics committee expects this) | LS2 (Lukasz Vol. II, 10:58) | partly | Crisis or self-harm sites: a flag that is always on, the only red icon, and an attention marker in the person list. No automatic notification |
| Be honest about blind spots | LS1; ST (37:14) | met | "About the data" tab: how observable each criterion is and what the network cannot see |
| Make clear that synthetic data are assumptions | ST (03:56, 09:16) | partly | Scripted expectations are marked as such for clinicians; "research prototype" label |

## 2. Signals

| Requirement | Who, source | Status | In the portal |
|---|---|---|---|
| Sleep: activity at night and its timing | LS1; ST (12:10); LS2 (sleep as the most useful readout) | met | Went quiet, back online, "Devices quiet at night", use 00–06, the day × hour grid ("Day and night") |
| Early waking (4–5 am) | LS1 | partly | Visible in "Back online" and the day × hour grid; earlier mornings are a "notable change", not a risk flag |
| Sleep regularity | LS2; CS (variability of sleep as a red flag) | met | "Irregular nights" flag (spread of the went-quiet time over 7 nights); it measures timing, not sleep duration |
| Suicidality from crisis or help sites | LS1; ST; LS2 | met | Crisis or self-harm flag (clinicians and parents only, cannot be switched off); C9 in Details |
| Social withdrawal: fewer contacts and communication apps | ST (05:03, 15:02); LS2 | met | Chat sessions and different sites, with flags for fewer of each |
| Anxiety (generalised, social) | LS1 | partly | Social-anxiety persona (Carl), no anxiety-specific flag |
| Rumination (the same content again and again) | LS1 | partly | Metric "same sites opened again and again" in Details, no flag |
| Many short sessions (fragmented use) | ST (12:10) | partly | Thesis metrics in Details only |
| Tell active use from background traffic | ST (14:20) | met | "In use" by organisations per 5 minutes with exclusions and per-device cutoffs, calibrated on real nights ([BackgroundTraffic.md](BackgroundTraffic.md)) |
| Weekdays and weekends differ | ST | met | Usual ranges per day type (away, at home, free); norms split by school day and free day |
| Leaving the home as a strong signal | ST (12:36–13:57); LS2 | partly | Away periods are left out of the ranges. Since 01.12. the phone on the home network vs. over the VPN (mobile data) shows away and at home; the portal uses it to **suggest changes to the weekly plan**, not yet as a signal of its own |
| Chatbot use, visitors' devices, fitness apps | ST (15:02, 23:45) | open | |
| Several areas abnormal at once as a strong signal | ST (35:45–36:38) | partly | DSM gate and episode in Details; the overview flags are per track |

## 3. Presentation and the assistant

| Requirement | Who, source | Status | In the portal |
|---|---|---|---|
| Flags with visible uncertainty instead of percentages | ST (Empfehlung 1) | partly | Flags say "n of the last 7 days", positions as percentiles, a "preliminary" gate; likelihoods only in Details |
| Two layers: a quick overview, details on demand | LS2; CS ("reduce, reduce, reduce") | met | Overview, Timeline, Details. Since 01.12. the detailed charts are closed until clicked (day-by-day rows, quiet-window chart, metric grids, packets per hour), with the number of clearly different days in each head |
| Every element answers a question; red only where it matters; legends and named axes | CS | met | [VISUAL.md](../frontend/VISUAL.md). Since 01.12. red marks every value clearly outside the usual or typical range, higher or lower, with one legend key (the person's own view has no red) |
| Plain-language explanation layer (LLM) | ST (18:32, 39:39) | met | The assistant: click a value to ask about it; "What contributed"; symbols only behind "Show model details" |
| A local, privacy-friendly model | ST (Empfehlung 2); CS | met | Settings → Assistant → local model (`llm.py`); measured as slower and less reliable |
| Short answers, with Shorter / More detail | CS | partly | Controls exist; median length is above the target (person 90 words, clinician 189) |
| Test the assistant's reliability | CS | met | `eval/assistant_eval.py` (40 questions) and, since 01.12., `eval/jailbreak_eval.py` (13 attacks: forged history, role play, encodings, German, prompt injection through the routine note, self-harm) |
| Icons as eye-catchers for busy clinicians | CS | met | `Icon.tsx`, flag tiles with icons |
| "Typical" instead of "healthy"; owls and larks are not abnormal; "later than x % of people" | CS | met | Wording rule 8 in VISUAL.md; percentiles in the tooltips |
| A neutral product name | CS | met | "Meanwhile" |
| Improvements should be discussable too | LS2; CS (flags in both directions) | met | "Notable change" flags, switchable in the care plan |
| Do not call quiet devices "sleep" | Takeaway of the Stefan interview (38:31: awake at night does not mean sleeping badly); CS review ([Feedback-v3-Plan.md](Feedback-v3-Plan.md), rule 8) | met | "Quiet window", "Devices quiet at night" |

## 4. Roles and privacy

| Requirement | Who, source | Status | In the portal |
|---|---|---|---|
| Separate views for clinicians and the person, careful with the person (no nocebo) | ST (Empfehlung 5) | met | The person never sees condition, criterion names, the typical range, the crisis flag or "What stands out"; no red in the person's view; assistant guardrail |
| The person sees what is and is not collected (App Store style) | CS (16:24) | met | Data label in "About the data" |
| A person list that scales to hundreds | CS | met | Person picker with search and an attention marker |

## 5. Workflow

| Requirement | Who, source | Status | In the portal |
|---|---|---|---|
| The clinician tells the system what to look for | LS1 | met | Care plan: focus, risks, sensitivity, own normal ranges |
| Assessment vs. treatment monitoring | LS2 | met | Care-plan purpose sets which comparison comes first |
| Trajectories to discuss with the person, with context notes | LS2 | met | Day × hour grid, Timeline, notes |
| Routine and away periods; ask for missing routine details | LS2; CS | met | Onboarding and "My week" with dictation and follow-up questions; since 01.12. **suggested changes from the last four weeks** (bedtime and waking from the quiet window, away or at home from the phone on the home network vs. the VPN, times away), applied only on click and saved by the user |
| A supplement to questionnaires, not a standalone tool | ST (38:06); LS2 | partly | Framed so; no link to questionnaires |

## 6. Validation

| Requirement | Who, source | Status | In the portal |
|---|---|---|---|
| Synthetic profiles first, few visible symptoms, baseline plus at least two weeks | LS1; ST (Empfehlungen 3, 4) | met | Three personas, 14 + 14 days, evaluation in process.md week 11 |
| A control profile with a healthy life event (new job) | ST (Empfehlung 4) | open | |
| Combined profiles; mild vs. severe | LS1 | open | |
| Clinical study (ethics, MDD inclusion, consent); predicting therapy response | LS1 | open | Outlook |
| Clinicians validate the assistant's descriptions | ST (18:32) | open | Automated evaluation only |

## Not followed or deferred, and why

- **Sequence models or ML instead of rules** (ST): not followed. The pipeline stays traceable, "keine Black Box" (Experts.md, Empfehlung 2).
- **EMA follow-up questions after events** (ST): outlook only, because of ethics, dropout and reactivity.
- **Suicidality as a profile of its own** (LS1): an overlay on the depression profile instead, since it usually occurs within a depressive episode ([ProfileStructure.md](../profiles/ProfileStructure.md)).
- **Rumination as a profile**: kept as a symptom dial.
- **High-functioning depression** (LS1): deferred until the core profiles are validated.
- **A notice in the portal that assistant data goes to Anthropic**: shown in Settings → Assistant ("Anthropic's Claude (USA)") and in the presentation, not on every page.
- **Clinician-steered monitoring** (LS1): built (care plan), but whether it biases the results was not discussed with the experts.
