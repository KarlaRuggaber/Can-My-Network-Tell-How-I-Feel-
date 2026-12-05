"""Real people are scored with fasl_config_people.json's C4 (sleep onset, no C4_F2 or C4_F5) and C1 (new F1 band); the
scripted personas keep the thesis config, as their profiles follow the original thesis (05.12.)."""

import dataclasses
import json
from datetime import date

import pytest

from cmn_frontend import api, assistant, fasl
from cmn_frontend.export import export_dataset
from cmn_frontend.profiles import Profile, ProfileStore
from fixtures import DS, make_run

PEOPLE = {"C4": {"C4_F1_OnsetDelayFrom2200Min": {"w": 0.35, "bom": "", "mf": {"type": "tri", "lo": 100, "mid": 200,
                                                                              "hi": 1e9, "invert": False}}}}


def _cfg():
    return fasl.FaslConfig(M=14, N=6, theta=0.6, tau=1.0, core=["C1", "C2"],
                           criteria={"C1": {"F6_Fano": {"w": 1.0}}, "C4": {"C4_F2_WakeAfter0400Min": {"w": 0.65}}})


def test_person_config(tmp_path):
    path = tmp_path / "people.json"
    path.write_text(json.dumps(PEOPLE))
    cfg = _cfg()
    real = fasl.person_config(cfg, path, scripted=False)
    assert list(real.criteria["C4"]) == ["C4_F1_OnsetDelayFrom2200Min"] and real.criteria["C1"] == cfg.criteria["C1"]
    assert fasl.person_config(cfg, path, scripted=True) is cfg
    assert fasl.person_config(cfg, tmp_path / "missing.json", scripted=False) is cfg
    assert list(cfg.criteria["C4"]) == ["C4_F2_WakeAfter0400Min"]                     # not changed in place


def test_the_repository_file_is_c4_without_wake_and_night_checks_and_c1_with_a_new_f1_band():
    from cmn_frontend.settings import REPO_ROOT
    app = REPO_ROOT / "app_pcap_to_dsm5" / "app"
    raw = json.loads((app / "fasl_config_people.json").read_text())
    thesis = json.loads((app / "fasl_config.json").read_text())
    assert set(raw) == {"C1", "C4", "_calibration"}
    assert not {"C4_F2_WakeAfter0400Min", "C4_F5_NocturnalMicroSessionCount0106"} & set(raw["C4"])
    assert raw["C4"]["C4_F1_OnsetDelayFrom2200Min"]["w"] == 0.47
    assert set(raw["C1"]) == set(thesis["C1"])
    assert raw["C1"]["F1_DistinctSocial"]["mf"] != thesis["C1"]["F1_DistinctSocial"]["mf"]
    assert all(raw["C1"][m] == thesis["C1"][m] for m in raw["C1"] if m != "F1_DistinctSocial")


@pytest.fixture
def run(tmp_path):
    s = make_run(tmp_path)
    export_dataset(DS, s)
    people = tmp_path / "people.json"
    people.write_text(json.dumps(PEOPLE))
    s = dataclasses.replace(s, fasl_config_people=people)
    ProfileStore(s).upsert(Profile("real", "Real", DS, all_devices=True))
    ProfileStore(s).upsert(Profile("scripted", "Scripted", DS, all_devices=True, persona="gw_insomnia_a"))
    return s


def test_timeline_scores_real_people_with_their_c4(run):
    cfg = fasl.load_config(run.fasl_config)
    real = api.build_timeline(ProfileStore(run).get("real"), run, cfg)
    scripted = api.build_timeline(ProfileStore(run).get("scripted"), run, cfg)
    assert list(real["criteria"]["C4"]) == ["C4_F1_OnsetDelayFrom2200Min"]
    assert scripted["criteria"]["C4"] == cfg.criteria["C4"] and "C4_F2_WakeAfter0400Min" in scripted["criteria"]["C4"]
    day = next(d for d in real["days"] if d["date"] == date(2026, 11, 8).isoformat())
    assert set((day.get("parts") or {}).get("C4", {})) <= {"C4_F1_OnsetDelayFrom2200Min"}
    ctx = assistant.build_context(real, cfg, False, {})
    assert "C4_F2_WakeAfter0400Min" not in json.dumps(ctx.get("criteria", ctx))


def test_a_partly_recorded_day_does_not_score_the_network_count(run):
    cfg = fasl.load_config(run.fasl_config)
    real = api.build_timeline(ProfileStore(run).get("real"), run, cfg)
    scripted = api.build_timeline(ProfileStore(run).get("scripted"), run, cfg)
    day = lambda tl: next(d for d in tl["days"] if d["date"] == date(2026, 11, 8).isoformat())   # 08:00 to 23:00
    assert day(real)["parts"]["C1"]["F1_DistinctSocial"]["value"] is None             # real people: not scored
    assert day(scripted)["parts"]["C1"]["F1_DistinctSocial"]["value"] is not None     # the personas as before
    assert "F1_DistinctSocial" in day(real)["metrics"]                                 # still shown


def test_recorded_all_day():
    d = date(2026, 11, 8)
    assert api.recorded_all_day({"first_packet": "2026-11-08T00:02:00", "last_packet": "2026-11-08T23:58:00"}, d)
    assert not api.recorded_all_day({"first_packet": "2026-11-08T12:30:00", "last_packet": "2026-11-08T23:58:00"}, d)
    assert not api.recorded_all_day({"first_packet": "2026-11-08T00:02:00", "last_packet": "2026-11-08T15:00:00"}, d)
    assert not api.recorded_all_day({"first_packet": None, "last_packet": None}, d)
