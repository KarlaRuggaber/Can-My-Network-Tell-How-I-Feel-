"""'In use' for real devices from the different organisations per 5-minute slot (orgs.py), behind
CMN_ACTIVE_ORGS and for real people only (process/BackgroundTraffic.md)."""

from datetime import date

import pandas as pd

from cmn_frontend import observed as ob
from cmn_frontend import orgs
from cmn_frontend.api import orgs_cutoff
from cmn_frontend.daily import activity_bins
from cmn_frontend.profiles import Profile

BINS = ob.BINS_PER_DAY


def test_sync_and_infrastructure_do_not_count():
    for host in ["atm2.outlook.mira.tm.svc.cloud.microsoft", "outlook.office365.com", "imap.gmail.com",
                 "pop.gmx.net", "caldav.gmx.net", "p185-caldav.icloud.com", "calendar.google.com",
                 "gsa.apple.com", "gateway.icloud.com", "edge-090.usbos2.icloud-content.com",
                 "mask.apple-dns.net", "init.push-apple.com.akadns.net", "a1845.dscg2.akamai.net",
                 "h3.apis.apple.map.fastly.net", "ses.node.mnc001.mcc228.pub.3gppnetwork.org",
                 "_dns.resolver.arpa", "token.safebrowsing.apple", "one.one.one.one", None, "", "localhost"]:
        assert orgs.counted_organisation(host) is None, host


def test_sites_count_as_their_organisation():
    assert orgs.counted_organisation("static03.galaxus.com") == "galaxus.com"
    assert orgs.counted_organisation("Claude.AI.") == "claude.ai"
    assert orgs.counted_organisation("mail.google.com") == "google.com"      # Gmail on the web is use
    assert orgs.counted_organisation("www.bbc.co.uk") == "bbc.co.uk"
    assert orgs.counted_organisation("chat.cdn.whatsapp.net") == "whatsapp.net"


def _packets(rows):
    ts = pd.to_datetime([f"2026-11-29 {t}" for t, _ in rows])
    return pd.DataFrame({"Timestamp": ts, "ResolvedHost": [h for _, h in rows],
                         "Source IP": "10.42.0.21", "Destination IP": "1.2.3.4"})


def test_per_slot_counts_different_organisations():
    df = _packets([
        ("05:30:01", "claude.ai"), ("05:30:02", "claude.ai"), ("05:31:00", "www.google.com"),
        ("05:31:10", "t1.gstatic.com"), ("05:32:00", "t2.gstatic.com"),      # same organisation
        ("05:33:00", "imap.gmail.com"), ("05:33:30", "gsa.apple.com"), ("05:34:00", None),
        ("05:35:00", "chat.cdn.whatsapp.net"),
    ])
    counts = orgs.per_slot(df, date(2026, 11, 29), 5, BINS)
    slot = (5 * 60 + 30) // 5
    assert counts[slot] == 3 and counts[slot + 1] == 1 and sum(counts) == 4
    # the packet bins are unchanged, the counts come along
    bins = activity_bins(df, date(2026, 11, 29), {})
    assert bins["total"][slot] == 8 and bins["orgs"] == counts


def test_no_counts_without_hostnames():
    df = _packets([("05:30:01", "claude.ai")]).drop(columns=["ResolvedHost"])
    assert orgs.per_slot(df, date(2026, 11, 29), 5, BINS) is None
    assert "orgs" not in activity_bins(df, date(2026, 11, 29), {})


def _night_of_syncing(with_orgs=True):
    """Two days: packets in every slot (background syncing), real use only 07:00-08:00 and
    19:00-22:00 (many organisations), 2 organisations otherwise."""
    days, acts = [], []
    for i in range(2):
        total = [300] * BINS
        org = [2] * BINS
        for b in list(range(7 * 12, 8 * 12)) + list(range(19 * 12, 22 * 12)):
            org[b] = 15
        days.append({"date": f"2026-11-{29 + i}", "phase": "baseline", "complete": True,
                     "packets_kept": 1000, "metrics": {}})
        acts.append({"total": total, **({"orgs": org} if with_orgs else {})})
    return days, acts


def test_packet_rule_by_default_sees_use_around_the_clock():
    days, acts = _night_of_syncing()
    out = ob.build(days, acts, {})
    assert out["params"]["active_rule"] == "packets" and out["params"]["active_orgs"] is None
    assert days[1]["observed"]["online_hours"] == 24 and days[1]["observed"]["quiet_start"] is None


def test_organisation_rule_finds_the_night():
    days, acts = _night_of_syncing()
    out = ob.build(days, acts, {}, active_orgs=8)
    assert out["params"]["active_rule"] == "orgs" and out["params"]["active_orgs"] == 8
    o = days[1]["observed"]
    assert o["online_hours"] == 4 and o["night_minutes"] == 0
    assert (o["quiet_start"], o["quiet_end"]) == (-120, 7 * 60)      # 22:00 the day before to 07:00


def test_never_two_rules_for_one_person():
    days, acts = _night_of_syncing()
    acts[0].pop("orgs")                                  # an old record without the counts
    out = ob.build(days, acts, {}, active_orgs=8)
    assert out["params"]["active_rule"] == "packets"
    assert days[1]["observed"]["online_hours"] == 24


def test_only_real_people_and_only_when_switched_on(monkeypatch):
    real = Profile.from_json({"id": "karla", "name": "Karla", "source": "gw_karla_a"})
    scripted = Profile.from_json({"id": "maria", "name": "Maria", "source": "gw_insomnia_a", "persona": "insomnia"})
    monkeypatch.delenv("CMN_ACTIVE_ORGS", raising=False)
    assert orgs_cutoff(real) == 0 and orgs_cutoff(scripted) == 0
    monkeypatch.setenv("CMN_ACTIVE_ORGS", "8")
    assert orgs_cutoff(real) == 8 and orgs_cutoff(scripted) == 0
    monkeypatch.setenv("CMN_ACTIVE_ORGS", "nonsense")
    assert orgs_cutoff(real) == 0
