"""Live demo (demo_live.py, process/LiveDemo.md): feed lines, byte counts, who is a demo device, what each page gets."""

from __future__ import annotations

import json
import socket
import struct
import threading
import time

import pytest
from fastapi.testclient import TestClient

from cmn_frontend import demo_live as dl

KINDS = {"instagram.com": "social", "netflix.com": "streaming", "147.ch": "help"}


def clean(v: str) -> str | None:
    v = v.strip().lower().rstrip(".")
    if not v or v.endswith(".arpa") or v.startswith("_") or "." not in v:
        return None
    return v[4:] if v.startswith("www.") else v


def state(now: float = 1000.0, **kw) -> dl.State:
    return dl.State(lambda h: KINDS.get(h, "unknown"), clean, clock=lambda: now, **kw)


def feed(src: str, value: str, ts: float = 1000.0, typ: str = "sni", mac: str = "") -> dict:
    return {"ts": ts, "src": src, "mac": mac, "type": typ, "value": value}


def test_feed_lines_become_one_line_per_site_and_device():
    s = state()
    assert s.add_feed(feed("10.42.0.120", "www.instagram.com", 1000.0, "dns"))["kind"] == "social"
    assert s.add_feed(feed("10.42.0.120", "instagram.com", 1003.0, "sni")) is None   # the same site within 15 s
    assert s.add_feed(feed("10.42.0.120", "instagram.com", 1020.0)) is not None      # later again: a new line
    assert s.add_feed(feed("10.42.0.121", "netflix.com"))["kind"] == "streaming"
    assert s.add_feed(feed("10.42.0.120", "1.0.42.10.in-addr.arpa", typ="dns")) is None   # reverse lookup
    assert s.add_feed(feed("10.42.0.120", "iPhone", typ="hostname")) is None             # a device name, not a site
    assert [s.label(ip) for ip in ("10.42.0.120", "10.42.0.121")] == ["Device 1", "Device 2"]


def test_study_devices_the_gateway_and_other_networks_are_left_out(tmp_path):
    f = tmp_path / "devices.real.csv"
    f.write_text("# real devices\ndevice,role,mac,ip,dataset\nstudy_phone,phone,AA:BB:CC:00:00:01,10.42.0.50,gw_a\n"
                 "study_vpn,phone,,10.42.2.21,gw_a\n")
    ips, macs = dl.study_devices(f)
    assert ips == {"10.42.0.50", "10.42.2.21"} and macs == {"aa:bb:cc:00:00:01"}
    s = state(exclude_ips=ips, exclude_macs=macs)
    assert not s.is_demo("10.42.0.50")                     # a study device
    assert not s.is_demo("10.42.0.77", "aa:bb:cc:00:00:01")  # the same phone with another address
    assert not s.is_demo("10.42.0.1") and not s.is_demo("10.42.1.15") and not s.is_demo("192.168.0.5")
    assert s.is_demo("10.42.0.120")
    test = state(exclude_ips=ips - {"10.42.2.21"}, exclude_macs=macs, include_ips=frozenset({"10.42.2.21"}))
    assert test.is_demo("10.42.2.21")                      # Karla's VPN phone, named for the test


def test_bytes_per_device_and_second_down_and_up():
    s = state(now=1010.5)
    s.add_bytes(1009.2, "10.42.0.120", "142.250.1.1", 300)     # up
    s.add_bytes(1009.7, "142.250.1.1", "10.42.0.120", 1500)    # down
    s.add_bytes(1009.8, "10.42.1.15", "142.250.1.1", 999)      # a simulated device: not counted
    vol = s.volume("10.42.0.120")
    assert len(vol) == dl.VOLUME_S and vol[-1] == [1500, 300] and vol[0] == [0, 0]
    assert s.volumes() == {"Device 1": [1500, 300]}


def test_the_screen_names_a_site_only_where_the_visitor_switched_it_on():
    s = state()
    ev = s.add_feed(feed("10.42.0.120", "147.ch"))
    assert s.for_screen("10.42.0.120", ev) == {"device": "Device 1", "n": 1, "ts": 1000.0,
                                               "kind": "help (mental health)", "host": None}
    s.set_names("10.42.0.120", True)
    assert s.for_screen("10.42.0.120", ev)["host"] == "147.ch"      # sensitive sites like every other (PR 70)
    assert s.for_me(ev) == {"ts": 1000.0, "host": "147.ch", "kind": "help (mental health)"}


def test_delete_my_data_and_the_one_hour_window():
    s = state(now=5000.0)
    s.add_feed(feed("10.42.0.120", "instagram.com", 1000.0))
    s.add_feed(feed("10.42.0.120", "netflix.com", 4700.0))           # the first one is now older than an hour
    assert [e["host"] for e in s.me_snapshot("10.42.0.120")["events"]] == ["netflix.com"]
    told = []
    s.listeners.append(lambda what, data: told.append(what))
    s.delete("10.42.0.120")
    assert s.me_snapshot("10.42.0.120")["events"] == [] and told == ["deleted"]
    assert s.label("10.42.0.120") == "Device 1"                     # keeps its number; new traffic shows again


def ipv4(src: str, dst: str, length: int) -> bytes:
    return bytes([0x45, 0]) + struct.pack("!H", length) + bytes(8) + socket.inet_aton(src) + socket.inet_aton(dst)


def test_ip_header_reads_only_addresses_and_length():
    eth = bytes(12) + b"\x08\x00" + ipv4("10.42.0.120", "1.1.1.1", 1400) + b"payload never read"
    assert dl.ip_header(eth, dl.ARPHRD_ETHER) == ("10.42.0.120", "1.1.1.1", 1400)
    assert dl.ip_header(ipv4("10.42.2.21", "1.1.1.1", 80), 65534) == ("10.42.2.21", "1.1.1.1", 80)   # wg0: no Ethernet
    vlan = bytes(12) + b"\x81\x00" + b"\x00\x32" + b"\x08\x00" + ipv4("10.42.0.120", "1.1.1.1", 60)
    assert dl.ip_header(vlan, dl.ARPHRD_ETHER) == ("10.42.0.120", "1.1.1.1", 60)
    assert dl.ip_header(bytes(12) + b"\x08\x06" + bytes(28), dl.ARPHRD_ETHER) is None                 # ARP
    v6 = bytes([0x60, 0, 0, 0]) + struct.pack("!H", 100) + bytes(2) + socket.inet_pton(socket.AF_INET6, "fd00::1") \
        + socket.inet_pton(socket.AF_INET6, "2001:db8::1")
    assert dl.ip_header(v6, 65534) == ("fd00::1", "2001:db8::1", 140)


def test_follow_feed_reads_new_lines_only(tmp_path):
    f = tmp_path / "feed.ndjson"
    f.write_text(json.dumps(feed("10.42.0.120", "old.example.org")) + "\n")
    s = state()
    stop = threading.Event()
    t = threading.Thread(target=dl.follow_feed, args=(f, s, stop), daemon=True)
    t.start()
    time.sleep(0.3)
    with f.open("a") as out:
        out.write(json.dumps(feed("10.42.0.120", "instagram.com", time.time())) + "\nnot json\n")
    for _ in range(30):
        if s.devices.get("10.42.0.120") and s.devices["10.42.0.120"].events:
            break
        time.sleep(0.1)
    stop.set(); t.join(2)
    assert [e["host"] for e in s.devices["10.42.0.120"].events] == ["instagram.com"]   # not the old line


@pytest.fixture
def demo():
    s = state(now=time.time())
    s.add_feed(feed("10.42.0.120", "instagram.com", time.time()))
    s.add_feed(feed("10.42.0.121", "netflix.com", time.time()))
    return s, dl.create_app(s)


def test_the_visitor_page_shows_only_the_own_device(demo):
    s, app = demo
    phone = TestClient(app, client=("10.42.0.120", 50000))
    assert "What the router sees from your phone" in phone.get("/").text
    me = phone.get("/api/me").json()
    assert me["demo"] and me["device"] == "Device 1" and [e["host"] for e in me["events"]] == ["instagram.com"]
    assert phone.post("/api/me/names", json={"on": True}).json() == {"names": True} and s.devices["10.42.0.120"].names
    assert phone.post("/api/me/delete").json() == {"deleted": True} and not s.devices["10.42.0.120"].events
    assert s.devices["10.42.0.121"].events                                  # the other phone is untouched
    outside = TestClient(app, client=("192.168.0.5", 50000))
    assert outside.get("/api/me").json() == {"demo": False}
    assert outside.post("/api/me/delete").status_code == 403


def test_the_screen_is_only_for_the_hp_and_the_tailnet_and_names_nobody_by_default(demo):
    s, app = demo
    assert TestClient(app, client=("10.42.0.120", 50000)).get("/screen").status_code == 403   # a visitor
    assert TestClient(app, client=("10.42.0.120", 50000)).get("/api/screen").status_code == 403
    laptop = TestClient(app, client=("127.0.0.1", 50000))                   # through the SSH tunnel
    assert "Live: what the router sees" in laptop.get("/screen").text
    snap = laptop.get("/api/screen").json()
    assert [(e["device"], e["host"], e["kind"]) for e in snap["events"]] == [
        ("Device 1", None, "social"), ("Device 2", None, "streaming")]
    s.set_names("10.42.0.121", True)
    assert laptop.get("/api/screen").json()["events"][1]["host"] == "netflix.com"
    assert TestClient(app, client=("100.101.102.103", 50000)).get("/api/screen").status_code == 200   # tailnet
