"""Daily metrics per dataset, computed with the unchanged metric code of the thesis app.

Mirrors compute_all_daily() and _load_day_dataframe_cached() of
app/pages/01_Early_Signs_Overview.py, but processes one day at a time and keeps only the
resulting metric row, so memory stays at roughly one day of packets (~1-2 GB) instead of the
Streamlit app's cache of every day's DataFrame.
"""

from __future__ import annotations

import functools
import gc
import importlib
import ipaddress
import math
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from . import orgs

# Columns the metric code reads; the rest of a partition (e.g. Capture File) is not loaded.
_ACTIVITY_BIN_MIN = 5


@dataclass
class MetricCode:
    """Handles to the thesis app's metric code, imported from app_dir."""
    compute_daily_base_record: Callable[[pd.DataFrame], dict]
    enrich_with_hostnames: Callable[[pd.DataFrame], pd.DataFrame]
    drop_background: Callable[[pd.DataFrame], pd.DataFrame]
    criteria: tuple[Any, ...]
    labels: dict[str, str]          # dist_col -> label from the criterion definitions
    criterion_of: dict[str, str]    # dist_col -> "C1".."C9"
    site_groups: dict[str, frozenset] = field(default_factory=dict)   # group -> site domains (SLD)


def _memoize_is_private_ip(modules: list[Any]) -> None:
    """Cache metrics.common.is_private_ip, a pure function of the IP string.

    The metric code calls it per packet inside row-wise DataFrame.apply (is_outbound/is_inbound),
    which is ~85 % of the run time on a busy day, while a day has only a few hundred distinct IPs.
    Results are unchanged (tests/test_export_api.py::test_ip_cache_does_not_change_results); the
    metric code itself is not modified, only the function object in the loaded modules is swapped.
    Disable with CMN_NO_IP_CACHE=1.
    """
    common = next(m for m in modules if m.__name__ == "metrics.common")
    original = getattr(common.is_private_ip, "__wrapped_original__", common.is_private_ip)
    cached_fn = functools.lru_cache(maxsize=1 << 16)(original)

    def is_private_ip(ip_str):
        try:
            return cached_fn(ip_str)
        except TypeError:  # unhashable input: fall back to the original
            return original(ip_str)

    is_private_ip.__wrapped_original__ = original  # type: ignore[attr-defined]
    for m in modules:
        if getattr(m, "is_private_ip", None) in (original, common.is_private_ip):
            m.is_private_ip = is_private_ip


def _restore_is_private_ip(modules: list[Any]) -> None:
    for m in modules:
        f = getattr(m, "is_private_ip", None)
        if f is not None and hasattr(f, "__wrapped_original__"):
            m.is_private_ip = f.__wrapped_original__


def load_metric_code(app_dir: Path, ip_cache: bool | None = None) -> MetricCode:
    app_dir = Path(app_dir).resolve()
    if str(app_dir) not in sys.path:
        sys.path.insert(0, str(app_dir))
    base = importlib.import_module("metrics.base_features")
    common = importlib.import_module("metrics.common")
    criteria, labels, criterion_of = [], {}, {}
    modules: list[Any] = [common, base]
    for i in range(1, 10):
        mod = importlib.import_module(f"metrics.criterion{i}")
        modules.append(mod)
        criteria.append(getattr(mod, f"Criterion{i}")())
        for d in getattr(mod, f"C{i}_DEFS", []):
            labels[d.dist_col] = d.label
            criterion_of[d.dist_col] = f"C{i}"
    if ip_cache is None:
        ip_cache = os.environ.get("CMN_NO_IP_CACHE", "") not in ("1", "true", "yes")
    (_memoize_is_private_ip if ip_cache else _restore_is_private_ip)(modules)
    return MetricCode(
        compute_daily_base_record=base.compute_daily_base_record,
        enrich_with_hostnames=common.enrich_with_hostnames,
        drop_background=common.drop_background,
        criteria=tuple(criteria),
        labels=labels,
        criterion_of=criterion_of,
        site_groups={"crisis": frozenset(getattr(common, "CRISIS_SLDS", ())),
                     "therapy": frozenset(getattr(common, "THERAPY_SLDS", ())),
                     "mental_health": frozenset(getattr(common, "MENTAL_HEALTH_SLDS", ()))},
    )


def read_partitions(files: list[Path]) -> pd.DataFrame:
    frames = []
    for fp in files:
        try:
            frames.append(pd.read_parquet(fp))
        except Exception:
            continue  # same as the page: unreadable partitions are skipped
    if not frames:
        return pd.DataFrame(columns=["Timestamp"])
    return pd.concat(frames, ignore_index=True)


@dataclass(frozen=True)
class InUseOptions:
    """A person's settings for the day records (profiles.Profile.in_use): their own hosts that do
    not count towards "in use" (calibration night), and whether the criteria of a real person are
    computed without the phone's sync and housekeeping (orgs.criteria_background_mask)."""
    exclude: tuple[str, ...] = ()
    criteria_filter: bool = False

    @classmethod
    def of(cls, in_use: dict[str, Any] | None) -> "InUseOptions":
        in_use = in_use or {}
        return cls(tuple(sorted(str(h) for h in in_use.get("exclude") or [])),
                   bool(in_use.get("criteria_filter")))

    def signature(self) -> str:
        """Stored with the day record; a new calibration or filter setting recomputes the days."""
        return f"{orgs.signature(self.exclude)}{'-cf' if self.criteria_filter else ''}"


NO_OPTIONS = InUseOptions()


def prepare_day(df: pd.DataFrame, day: date, code: MetricCode,
                options: InUseOptions = NO_OPTIONS) -> pd.DataFrame:
    """Timestamp normalisation, day filter, hostname enrichment, background removal (as the page).

    With options.criteria_filter (real people, opt-in), the phone's mail/calendar sync and operating
    system services are removed as well, so the timing and sleep criteria see the person's use."""
    if df.empty:
        return df
    df = df.copy()
    if "Timestamp" not in df.columns and {"Date", "Hour"}.issubset(df.columns):
        df["Timestamp"] = pd.to_datetime(df["Date"].astype(str)) + pd.to_timedelta(df["Hour"], unit="h")
    df["Timestamp"] = pd.to_datetime(df["Timestamp"], errors="coerce")
    start = pd.Timestamp(day)
    df = df[(df["Timestamp"] >= start) & (df["Timestamp"] < start + pd.Timedelta(days=1))].copy()
    df["Date"] = df["Timestamp"].dt.date
    df["Hour"] = df["Timestamp"].dt.hour
    df = code.drop_background(code.enrich_with_hostnames(df))
    if options.criteria_filter and not df.empty:
        df = df.loc[~orgs.criteria_background_mask(df, options.exclude)]
    df = df.dropna(subset=["Timestamp"]).sort_values("Timestamp")
    return df


def compute_metric_row(df_day: pd.DataFrame, day: date, history: pd.DataFrame,
                       code: MetricCode) -> dict[str, Any]:
    """One ALL_DAILY row: base record plus every criterion metric (dist_col -> value)."""
    today = code.compute_daily_base_record(df_day)
    today["Date"] = pd.Timestamp(day).normalize()
    aux_ctx = {
        "today_row": today,
        "ALL_DAILY": history,
        "IS_val": today.get("IS"),
        "IV_val": today.get("IV"),
        "nd_ratio": today.get("ND_Ratio"),
        "n_total_packets_today": today.get("n_total_packets_today"),
        "n_night_packets_today": today.get("n_night_packets_today"),
        "night_pkts_today": today.get("night_pkts_today"),
        "day_pkts_today": today.get("day_pkts_today"),
        "down_bytes_today": today.get("down_bytes_today"),
        "up_bytes_today": today.get("up_bytes_today"),
    }
    for crit in code.criteria:
        try:
            metrics = crit.compute(df_day, today, aux_ctx, history)
        except Exception:
            continue
        for m in metrics or []:
            if m.get("dist_col"):
                today[m["dist_col"]] = m.get("value")
    return today


def activity_bins(df_day: pd.DataFrame, day: date, ip_to_device: dict[str, str],
                  options: InUseOptions = NO_OPTIONS) -> dict[str, Any]:
    """Packets per 5-minute bin over the day, total and per simulated device (by local IP), and the
    different organisations per bin, for the busiest device ("orgs") and per named device
    ("orgs_devices"), see orgs.activity_orgs (left out when the data has no hostnames)."""
    n_bins = 24 * 60 // _ACTIVITY_BIN_MIN
    out: dict[str, Any] = {"bin_minutes": _ACTIVITY_BIN_MIN, "total": [0] * n_bins, "devices": {}}
    org_fields = orgs.activity_orgs(df_day, day, _ACTIVITY_BIN_MIN, n_bins, ip_to_device, options.exclude)
    if org_fields is not None:
        out.update(org_fields)
    if df_day.empty:
        return out
    minute = (df_day["Timestamp"] - pd.Timestamp(day)).dt.total_seconds() // 60
    b = (minute // _ACTIVITY_BIN_MIN).clip(0, n_bins - 1).astype(int)
    out["total"] = np.bincount(b, minlength=n_bins).astype(int).tolist()
    for col in ("Source IP", "Destination IP"):
        if col not in df_day.columns:
            return out
    # per device name: addresses with the same name (a phone on WiFi and on the VPN) are one device
    by_name: dict[str, list[str]] = {}
    for ip, dev in ip_to_device.items():
        by_name.setdefault(dev, []).append(ip)
    for dev, ips in by_name.items():
        mask = df_day["Source IP"].isin(ips) | df_day["Destination IP"].isin(ips)
        if mask.any():
            out["devices"][dev] = np.bincount(b[mask], minlength=n_bins).astype(int).tolist()
    return out


VISIT_GAP_MIN = 10     # a new visit starts after 10 minutes without traffic to the same kind of site


def site_visits(df_day: pd.DataFrame, day: date, groups: dict[str, frozenset]) -> dict[str, Any]:
    """Visits per site group (crisis lines, therapy booking, mental-health information) on this day.

    The thesis metrics count packets to these domains, which says little to a clinician (one page
    load is hundreds of packets). Here the packets to a group's domains are joined into visits: a new
    visit starts after VISIT_GAP_MIN minutes without such traffic. Per group: number of visits, their
    start times (HH:MM) and the minutes spent (at least 1 per visit). Hostnames only, never content.
    """
    out: dict[str, Any] = {}
    if df_day.empty or "SLD" not in df_day.columns:
        return out
    for name, slds in groups.items():
        if not slds:
            continue
        ts = df_day.loc[df_day["SLD"].isin(slds), "Timestamp"].sort_values()
        if ts.empty:
            continue
        gaps = ts.diff().dt.total_seconds().fillna(float("inf")) > VISIT_GAP_MIN * 60
        visit_id = gaps.cumsum()
        starts, minutes = [], 0
        for _, t in ts.groupby(visit_id):
            starts.append(t.iloc[0].strftime("%H:%M"))
            minutes += max(1, int(round((t.iloc[-1] - t.iloc[0]).total_seconds() / 60)))
        out[name] = {"visits": len(starts), "starts": starts, "minutes": minutes}
    return out


def local_ip_counts(df_day: pd.DataFrame) -> dict[str, int]:
    """Packets per local (private) IP address, for choosing a person's devices."""
    if df_day.empty or "Source IP" not in df_day.columns or "Destination IP" not in df_day.columns:
        return {}
    vc = pd.concat([df_day["Source IP"], df_day["Destination IP"]], ignore_index=True).astype(str).value_counts()
    out = {}
    for ip, n in vc.items():
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if a.is_private and not (a.is_loopback or a.is_multicast or a.is_link_local or a.is_unspecified):
            out[ip] = int(n)
    return out


def filter_devices(df_day: pd.DataFrame, ips: list[str] | None) -> pd.DataFrame:
    """Only the packets to or from one person's devices (None: all traffic of the source)."""
    if not ips or df_day.empty:
        return df_day
    keep = df_day["Source IP"].isin(ips) | df_day["Destination IP"].isin(ips)
    return df_day[keep].copy()


def json_safe(row: dict[str, Any]) -> dict[str, Any]:
    """Scalar metric values only; NaN/inf -> None, timestamps -> ISO strings."""
    out: dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, (pd.Timestamp, datetime, date)):
            out[k] = pd.Timestamp(v).isoformat()
        elif isinstance(v, (bool, np.bool_)):
            out[k] = bool(v)
        elif isinstance(v, (int, np.integer)):
            out[k] = int(v)
        elif isinstance(v, (float, np.floating)):
            f = float(v)
            out[k] = f if math.isfinite(f) else None
        elif v is None or isinstance(v, str):
            out[k] = v
        # lists, dicts, Series: not part of the daily metric table
    return out


def compute_day(files: list[Path], day: date, history: pd.DataFrame, code: MetricCode,
                ip_to_device: dict[str, str], ips: list[str] | None = None,
                options: InUseOptions = NO_OPTIONS) -> dict[str, Any]:
    raw = read_partitions(files)
    n_raw = int(len(raw))
    df_day = prepare_day(raw, day, code, options)
    del raw
    local_ips = local_ip_counts(df_day)
    df_day = filter_devices(df_day, ips)
    if df_day.empty:
        row: dict[str, Any] = {"Date": pd.Timestamp(day)}
        bins = activity_bins(df_day, day, ip_to_device, options)
        first = last = None
    else:
        row = compute_metric_row(df_day, day, history, code)
        bins = activity_bins(df_day, day, ip_to_device, options)
        bins["site_visits"] = site_visits(df_day, day, code.site_groups)
        first = df_day["Timestamp"].iloc[0].isoformat()
        last = df_day["Timestamp"].iloc[-1].isoformat()
    n_kept = int(len(df_day))
    del df_day
    gc.collect()
    return {
        "metrics": json_safe(row),
        "activity": bins,
        "packets_raw": n_raw,
        "packets_kept": n_kept,
        "first_packet": first,
        "last_packet": last,
        "local_ips": local_ips,
    }


TRAFFIC_COLUMNS = ["Timestamp", "Date", "Hour", "Protocol", "Source IP", "Destination IP", "Source Port",
                   "Destination Port", "Length", "IsDNS", "DNS_QNAME", "DNS_ANS_IPS", "DNS_ANS_NAME"]


def read_traffic(files: list[Path]) -> pd.DataFrame:
    """The partitions with only the columns the traffic summary needs (less memory than all)."""
    frames = []
    for fp in files:
        try:
            frames.append(pd.read_parquet(fp, columns=TRAFFIC_COLUMNS))
        except Exception:
            try:
                frames.append(pd.read_parquet(fp))
            except Exception:
                continue
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["Timestamp"])


def activity_for_day(files: list[Path], day: date, code: MetricCode,
                     ip_to_device: dict[str, str], options: InUseOptions = NO_OPTIONS) -> dict[str, Any]:
    """Only the traffic summary of a day (for days whose metrics come from a daily table)."""
    raw = read_traffic(files)
    n_raw = int(len(raw))
    df_day = prepare_day(raw, day, code, options)
    del raw
    out = {
        "local_ips": local_ip_counts(df_day),
        "activity": {**activity_bins(df_day, day, ip_to_device, options),
                     "site_visits": site_visits(df_day, day, code.site_groups)},
        "packets_raw": n_raw,
        "packets_kept": int(len(df_day)),
        "first_packet": df_day["Timestamp"].iloc[0].isoformat() if len(df_day) else None,
        "last_packet": df_day["Timestamp"].iloc[-1].isoformat() if len(df_day) else None,
    }
    del df_day
    gc.collect()
    return out


def load_daily_table(path: Path) -> dict[date, dict[str, Any]]:
    """Daily metric rows of the evaluation (evaluation/daily.py: same compute_all_daily rows).

    Returns day -> JSON-safe metric row (Date as ISO timestamp, like compute_day's rows).
    Bookkeeping columns of the table (dataset, phase, profile) are dropped.
    """
    if not Path(path).is_file():
        return {}
    df = pd.read_csv(path)
    if "Date" not in df.columns:
        return {}
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.dropna(subset=["Date"])
    out = {}
    for row in df.drop(columns=[c for c in ("dataset", "phase", "profile") if c in df.columns]).to_dict("records"):
        out[row["Date"].date()] = json_safe(row)
    return out


def day_end(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time()) + timedelta(days=1)
