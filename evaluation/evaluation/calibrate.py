"""Gateway config: the thesis's scoring logic with membership bands re-tuned on the baseline days only.

Implements profiles/thesis-alignment.md §4. The logic (metrics, membership, L_k, gate) stays the thesis's; only the
config changes:

- **Bands from baseline days only** (tier-0 phase, 26.10–08.11), never from the clinical phase.
- **One-sided bands** with the outer end open (a large finite number, as §4 asks), so a value far beyond the
  indicator point stays μ ≈ 1 instead of falling back to 0 (thesis-alignment B4).
- **Directions as the thesis defines them**, which fixes C1_F1 and C1_F7 (B9).
- **C4 with the thesis's metrics and weights** (C4_F2 .65, F4 .20, F7 .05, F8 .15). Until 05.12. C4_F2 was left out
  as an artifact (B3) and its weight went to C4_F1 and C4_F5; since the night window crosses midnight it measures
  the wake again.
- **C6 added** with the thesis's DEFAULT_CFG weights; **core = C1 + C2** (DSM-5, B2).
- C9 stays out of the gate (B8); the report shows it as a flag with the portal's rule (any measurable C9 metric
  above the person's baseline, mean + 2 SD), not §4's "any crisis-line hit is shown" (see compare.flag_line).
- Metrics without a usable band on the baseline days are left out and their weight goes to the rest of the
  criterion (see `band`).

Two rules for where μ rises (no tuning on clinical days, so both are reported):
- ``median-p90``: μ = 0 at the baseline median, 1 at the baseline's 90th percentile (in the worse direction).
- ``p90-sd``:     μ = 0 at the 90th percentile, 1 one standard deviation further (stricter).

Scope ``people`` gives the C4 the portal scores real people with (``fasl_config_people.json``, next to the thesis
config; the scripted personas keep the thesis config): C4 without C4_F2, the onset delay C4_F1 (.35) and the
nocturnal micro-sessions C4_F5 (.30) in its place, the other C4 weights as the thesis's (PEOPLE_C4, decided 05.12.).
On the corrected night window C4_F2 did not differ between the personas' baseline and clinical days, and as the thesis
scores it only later waking counts (B5). Its bands come from all personas' baseline days, the group the portal's
"typical range" is drawn from too.

Scope ``pooled`` gives one config from all personas' baseline days (one config, as the thesis has); ``per-dataset``
gives one config per persona from its own baseline (the deviation model, as in the portal).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

OPEN = 1e9  # open outer end; finite, because the app's loader is only known to accept numbers
RULES = ("median-p90", "p90-sd")

# criterion -> metric -> (weight, direction): +1 = higher is worse, -1 = lower is worse (the thesis's definition)
SPEC: dict[str, dict[str, tuple[float, int]]] = {
    "C1": {"F1_DistinctSocial": (0.25, -1), "F4_DownUpRatio": (0.20, 1), "F6_Fano": (0.10, 1),
           "F7_HourlyCV": (0.10, -1), "F8_NightDayRatioPkts": (0.35, 1)},
    "C2": {"C2_F1_UniqueSLD": (0.40, -1), "C2_F3_ChatSessionCount": (0.05, -1),
           "C2_F4_MeanUpstreamRateBps": (0.25, -1), "C2_F6_ProductivityHits": (0.30, -1)},
    "C4": {"C4_F2_WakeAfter0400Min": (0.65, 1), "C4_F4_SleepDurationZAbs30d": (0.20, 1),
           "C4_F7_DaytimeIdleRatio0818": (0.05, 1), "C4_F8_NightDayTrafficRatioBytes": (0.15, 1)},
    "C6": {"C6_F8_FirstActivityMin": (0.60, 1), "C6_F9_ActivationDelayVsBase28d": (0.40, 1)},
    "C8": {"C8_F2_DNSBurstRatePerHour": (0.40, 1), "C8_F4_RepeatedQueryRatio60m": (0.40, 1),
           "C8_F8_MedianIKSsec": (0.20, 1)},
}
# The C4 for real people (scope "people"); +1: higher is worse
PEOPLE_C4: dict[str, tuple[float, int]] = {
    "C4_F1_OnsetDelayFrom2200Min": (0.35, 1), "C4_F5_NocturnalMicroSessionCount0106": (0.30, 1),
    "C4_F4_SleepDurationZAbs30d": (0.20, 1), "C4_F7_DaytimeIdleRatio0818": (0.05, 1),
    "C4_F8_NightDayTrafficRatioBytes": (0.15, 1)}
GATE = {"M": 14, "N": 6, "theta": 0.6, "tau": 1.0, "core_symptoms": ["C1", "C2"]}


def _r(x: float) -> float:
    return float(f"{x:.6g}")


# where a metric's values can lie at most; a band that starts at or beyond the worse-side edge can never be reached
# (counts, rates, CVs and ratios can't go below 0; shares can't go above 1)
FLOOR_ZERO = ({m for ms in SPEC.values() for m in ms} | set(PEOPLE_C4)) - {"C4_F1_OnsetDelayFrom2200Min"}
CEILING_ONE = {"C4_F7_DaytimeIdleRatio0818", "C8_F4_RepeatedQueryRatio60m"}


def band(values: pd.Series, direction: int, rule: str, metric: str = "") -> dict | None:
    """Membership band for one metric from its baseline values.

    None when the band would be meaningless, so `build_config` drops the metric and rescales the weights: fewer
    than two finite values, a constant baseline, or a band that can't be reached because it starts at the metric's
    own edge (productivity hits whose baseline median is already 0, a share already at 1.0). Without spread on the
    worse side the full point lies one SD further out; it is clamped to the metric's range.
    """
    x = pd.to_numeric(values, errors="coerce").astype(float)
    x = x[np.isfinite(x)]          # ratio metrics are inf on a day with a zero denominator
    if len(x) < 2:
        return None
    sd = float(x.std())
    if not np.isfinite(sd) or sd == 0:
        return None
    if direction > 0:
        start = x.median() if rule == "median-p90" else x.quantile(0.9)
        full = x.quantile(0.9) if rule == "median-p90" else x.quantile(0.9) + sd
        if full <= start:
            full = start + sd
        if metric in CEILING_ONE:
            full = min(full, 1.0)
        if full <= start:
            return None
        return {"type": "tri", "lo": _r(start), "mid": _r(full), "hi": OPEN, "invert": False}
    start = x.median() if rule == "median-p90" else x.quantile(0.1)
    full = x.quantile(0.1) if rule == "median-p90" else x.quantile(0.1) - sd
    if full >= start:
        full = start - sd
    if metric in FLOOR_ZERO:
        full = max(full, 0.0)
    if full >= start:
        return None
    return {"type": "tri", "lo": -OPEN, "mid": _r(full), "hi": _r(start), "invert": False}


def build_config(baseline: pd.DataFrame, rule: str = "median-p90", source: str = "",
                 spec_by_crit: dict[str, dict[str, tuple[float, int]]] | None = None) -> dict:
    """Config from baseline days. A metric without a usable band on them (see `band`) is left out and the
    criterion's remaining weights are scaled back to the criterion's original weight sum. `spec_by_crit`: the criteria
    and metrics to calibrate (default SPEC)."""
    if rule not in RULES:
        raise ValueError(f"rule must be one of {RULES}")
    cfg: dict = dict(GATE)
    dropped: list[str] = []
    for crit, metrics in (spec_by_crit or SPEC).items():
        total = sum(w for w, _ in metrics.values())
        kept = {}
        for metric, (w, direction) in metrics.items():
            mf = band(baseline[metric], direction, rule, metric) if metric in baseline else None
            if mf is None:
                dropped.append(metric)
                continue
            kept[metric] = {"w": w, "bom": "", "mf": mf}
        kept_sum = sum(s["w"] for s in kept.values())
        for spec in kept.values():
            spec["w"] = _r(spec["w"] * total / kept_sum)
        cfg[crit] = kept
    for crit in ("C3", "C5", "C7", "C9"):
        cfg[crit] = {}
    cfg["_calibration"] = {
        "doc": "profiles/thesis-alignment.md §4; evaluation/evaluation/calibrate.py",
        "rule": rule, "source": source, "baseline_days": int(len(baseline)),
        "left_out": dropped,
        "note": "bands from baseline days only; C9 is reported as a flag outside the gate",
    }
    return cfg


def build_people(baseline: pd.DataFrame, rule: str = "median-p90", source: str = "") -> dict:
    """The criteria the portal scores real people with in place of the thesis config's (fasl.person_config): C4 only."""
    cfg = build_config(baseline, rule, source, {"C4": PEOPLE_C4})
    return {"C4": cfg["C4"], "_calibration": {**cfg["_calibration"],
            "note": "real people only (not the scripted personas): C4 without C4_F2, see calibrate.py scope people"}}


def baseline_days(eval_dir: Path, datasets: list[str]) -> dict[str, pd.DataFrame]:
    out = {}
    for ds in datasets:
        daily = pd.read_csv(eval_dir / f"{ds}.daily.csv")
        out[ds] = daily[daily["phase"] == "baseline"]
    return out


def write(cfg: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return path


def default_out(scope: str, rule: str) -> Path:
    """Pooled: the app's fasl_config_gateway.json (the comparison variant); per-dataset: evaluation/configs/own-<rule>/
    (the recommended variant). Both independent of the current folder."""
    from .daily import APP_DIR
    if scope == "pooled":
        return APP_DIR / "fasl_config_gateway.json"
    if scope == "people":
        return APP_DIR / "fasl_config_people.json"
    return Path(__file__).resolve().parent.parent / "configs" / f"own-{rule}"


def run(eval_dir: Path, datasets: list[str], out: Path, rule: str, scope: str) -> list[Path]:
    """pooled: `out` is the config file; per-dataset: `out` is a folder with <dataset>.json."""
    base = baseline_days(eval_dir, datasets)
    if scope in ("pooled", "people"):
        pooled = pd.concat(base.values(), ignore_index=True)
        build = build_config if scope == "pooled" else build_people
        return [write(build(pooled, rule, "pooled baseline: " + ", ".join(datasets)), out)]
    return [write(build_config(days, rule, f"own baseline: {ds}"), out / f"{ds}.json") for ds, days in base.items()]
