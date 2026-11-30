"""Different organisations per 5-minute slot: the "in use" signal for real devices.

A real phone syncs mail, calendars and backups and runs its own housekeeping all night. These bursts
are large, so a packet count per slot cannot tell them from use (process/BackgroundTraffic.md).
What does tell them apart is how many *different organisations* a slot reaches: an app or website in
use pulls in the service itself plus its analytics, ads and CDNs, while background traffic goes to
the same few servers, mostly the operating system's own.

Per slot, after the thesis background filter (metrics.common.drop_background), this counts the
different registered domains ("organisations", e.g. galaxus.com for static03.galaxus.com), leaving
out three groups:

- mail, calendar and contacts sync (it runs around the clock),
- operating system and infrastructure: Apple and iCloud services, content-delivery and DNS networks,
  WiFi calling, certificate checks,
- packets without a known hostname.

These hosts stay in the data for every other feature; they only do not count towards "in use".
observed.py applies a cutoff (CMN_ACTIVE_ORGS) to the counts, for real people only.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

# Mail, calendar and contacts sync: polled all night by the phone's mail and calendar apps.
SYNC_HOST_PATTERNS = [
    r"\.tm\.svc\.cloud\.microsoft$",                  # Outlook app sync (atm2.outlook.mira.tm.svc…)
    r"^outlook\.(office365|office|live)\.com$",
    r"^(imap|pop|pop3|smtp)\d*\.",                    # any IMAP/POP/SMTP server
    r"(^|[.-])(caldav|carddav)[.-]",                  # caldav.gmx.net, p185-caldav.icloud.com
    r"^calendar\.google\.com$",
    r"^integration\.unisg\.ch$",                      # HSG integration service, polled every night
]

# Operating system and infrastructure, as organisations (registered domains).
INFRA_ORGS = frozenset({
    # Apple and iCloud: account, Find My, Game Center, software update, location, Siri, Private Relay
    "apple.com", "icloud.com", "icloud-content.com", "aaplimg.com", "apple-dns.net", "cdn-apple.com",
    "apple.news", "mzstatic.com", "apple-cloudkit.com", "apple-mapkit.com", "itunes-apple.com",
    # content-delivery and DNS networks (the site that uses them is counted by its own domain)
    "akadns.net", "akamai.net", "akamaiedge.net", "akamaihd.net", "akahost.net", "edgekey.net",
    "edgesuite.net", "fastly.net", "fastly-edge.com", "fastlylb.net", "cloudfront.net",
    "azureedge.net", "msedge.net", "trafficmanager.net", "one.one",   # one.one.one.one (1.1.1.1)
    # WiFi calling and the carrier's WiFi (Swisscom)
    "3gppnetwork.org", "pwlan.ch", "ellb.ch",
    # certificate checks
    "digicert.com",
})
INFRA_HOST_PATTERNS = [
    r"\.arpa$",          # DNS service discovery (_dns.resolver.arpa, service.arpa)
    r"\.apple$",         # Apple's own top-level domain (token.safebrowsing.apple)
]

_SYNC_RE = re.compile("|".join(f"(?:{p})" for p in SYNC_HOST_PATTERNS))
_INFRA_RE = re.compile("|".join(f"(?:{p})" for p in INFRA_HOST_PATTERNS))
_TWO_PART_SUFFIXES = {"co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "co.jp", "com.br", "co.nz"}


def organisation(host: str) -> str:
    """Registered domain of a hostname: 'static03.galaxus.com' -> 'galaxus.com' (a few two-part
    suffixes such as co.uk are kept whole)."""
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in _TWO_PART_SUFFIXES:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def counted_organisation(host: str | None) -> str | None:
    """The organisation a host counts as for "in use", or None when it does not count."""
    if not isinstance(host, str):
        return None
    h = host.strip().lower().rstrip(".")
    if not h or "." not in h or _SYNC_RE.search(h) or _INFRA_RE.search(h):
        return None
    org = organisation(h)
    return None if org in INFRA_ORGS else org


def per_slot(df_day: pd.DataFrame, day, bin_min: int, n_bins: int) -> list[int] | None:
    """Different counted organisations per slot of the day; None without hostnames in the data."""
    if "ResolvedHost" not in df_day.columns:
        return None
    if df_day.empty:
        return [0] * n_bins
    hosts = df_day["ResolvedHost"]
    verdict = {h: counted_organisation(h) for h in pd.unique(hosts.dropna())}
    org = hosts.map(verdict)
    keep = org.notna()
    if not keep.any():
        return [0] * n_bins
    minute = (df_day.loc[keep, "Timestamp"] - pd.Timestamp(day)).dt.total_seconds() // 60
    slot = (minute // bin_min).clip(0, n_bins - 1).astype(int)
    pairs = pd.DataFrame({"slot": slot.to_numpy(), "org": org[keep].to_numpy()}).drop_duplicates()
    counts = np.bincount(pairs["slot"].to_numpy(), minlength=n_bins)
    return counts.astype(int).tolist()
