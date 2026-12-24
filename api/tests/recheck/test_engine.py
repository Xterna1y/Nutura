import csv
from datetime import datetime

import pytest
from recheck import demo, engine
from recheck.fetch import Page
from recheck.status import ACTIVE, LIKELY_CLOSED, UNSURE

OWN, GROUP = "https://x.example/branch", "https://x.example/group"
SERVICE = {
    "key": "x", "provider": "X Care", "name_en": "X Care PJ", "phone": "+60300000001", "whatsapp": "",
    "postcode": "46000", "cost_min": "80", "cost_max": "", "verification_status": "unverified",
}  # fmt: skip
GOOD = "<h1>X Care</h1> 03-0000 0001 RM80, 46000 Petaling Jaya, 9am to 5pm"


def check(*days, **source):
    """Each day is {url: html or outcome}. Returns the last day's result."""
    source = {"sign_date": datetime(2026, 12, 1).date(), "sign_covers": "service", **source}
    s = {"x": engine.Source("x", (OWN,), source.pop("group", ()), **source)}
    snaps = []
    for i, day in enumerate(days):
        pages = {
            u: Page(u, v, "test") if v in ("failed", "gone", "not_checked") else Page(u, "ok", html=v)
            for u, v in day.items()
        }
        when = datetime(2026, 12, 2 + 7 * i)
        snaps.append(engine.snapshot({"x": SERVICE}, s, pages, None, when))
    return engine.assess({"x": SERVICE}, s, snaps, when.date())[0]


def test_new_number_is_proposed_and_stays_proposed():
    new = GOOD.replace("0001", "0002")
    for days in ([GOOD, new], [GOOD, new, new]):
        (change,) = check(*({OWN: d} for d in days)).changes
        assert (change["field"], change["old"], change["new"]) == ("phone", "+60300000001", "+60300000002")
        assert change["accept"] == "" and change["found_on"] > "2026-12-08"


def test_two_new_numbers_are_not_chosen_between():
    (change,) = check({OWN: GOOD}, {OWN: GOOD.replace("0001", "0002 / 03-0000 0003")}).changes
    assert change["new"] == ""
    assert "+60300000002, +60300000003" in change["reason"]


def test_number_from_a_group_page_is_branch_unclear():
    old, new = {OWN: GOOD, GROUP: "X Care"}, {OWN: "X Care RM80 46000 PETALING", GROUP: "X Care 03-0000 0009"}
    (change,) = check(old, new, group=(GROUP,)).changes
    assert change["new"] == ""
    assert "branch unclear: +60300000009" in change["reason"]


def test_unread_page_never_proposes_a_change():
    r = check({OWN: GOOD}, {OWN: "failed"})
    assert r.changes == [] and r.service[0] == ACTIVE
    assert any("could not be checked" in x for x in r.look)


@pytest.mark.parametrize(
    ("branch", "words"), [("same", "conflict"), ("unclear", "branch unclear"), ("other", "")]
)
def test_facebook_number_respects_the_branch(branch, words):
    look = " ".join(check({OWN: GOOD}, fb_phone="012-703 2336", fb_branch=branch).look)
    assert words in look if words else look == ""


def test_organisation_sign_does_not_prove_the_service():
    r = check({OWN: GOOD}, sign_covers="business")
    assert (r.service[0], r.business[0]) == (UNSURE, ACTIVE)


def test_removed_service_page_is_not_a_closed_company():
    days = [{OWN: GOOD, GROUP: "X Care"}] + [{OWN: "gone", GROUP: "X Care"}] * 3
    r = check(*days, group=(GROUP,))
    assert r.service[0] == UNSURE and "other pages work" in r.service[1]


def test_page_taken_over_by_someone_else():
    assert check({OWN: GOOD}, {OWN: "<h1>Best casino</h1>"}).service[0] == UNSURE


def test_a_page_that_never_showed_the_name_is_not_a_takeover():
    assert check({OWN: "a page"}, {OWN: "a page"}).service[0] == ACTIVE


def test_changed_hours_are_reported():
    assert any(
        "17:00" in x and "18:00" in x for x in check({OWN: GOOD}, {OWN: GOOD.replace("5pm", "6pm")}).look
    )


def test_demo_replay(tmp_path):
    runs = demo.replay(tmp_path)
    last = {r.key: r for r in runs[-1][1]}
    assert {k: r.service[0] for k, r in last.items()} == {
        "demo-steady": ACTIVE,
        "demo-moved-phone": ACTIVE,
        "demo-flaky": ACTIVE,
        "demo-vanished": LIKELY_CLOSED,
    }
    assert [c["new"] for r in last.values() for c in r.changes] == ["+60300000099"]
    assert {r.key: r.service[0] for r in runs[1][1]}["demo-vanished"] == ACTIVE  # one failure
    assert len(engine.load_history(tmp_path)) == 4


def test_source_list_is_valid():
    assert len(engine.load_sources()) == 20


def test_apply_writes_only_accepted_changes(tmp_path):
    original = demo.FOLDER / "services.csv"
    before = original.read_bytes()
    changes, out = tmp_path / "c.csv", tmp_path / "out.csv"

    def mark(accept, old="+60300000012", new="+60300000099", name="phone"):
        with open(changes, "w", newline="") as f:
            w = csv.DictWriter(f, engine.CHANGE_COLUMNS, restval="")
            w.writeheader()
            w.writerow({"accept": accept, "key": "demo-moved-phone", "field": name, "old": old, "new": new})

    for bad in ({"old": "+60311111111"}, {"new": ""}, {"name": "verification_status"}):
        mark("yes", **bad)
        with pytest.raises(ValueError):
            engine.apply_changes(original, changes, out)
        assert not out.exists()
    mark("")
    assert engine.apply_changes(original, changes, out) == 0
    assert out.read_bytes() == before
    out.unlink()
    mark("yes")
    assert engine.apply_changes(original, changes, out) == 1
    assert engine.load_services(out)["demo-moved-phone"]["phone"] == "+60300000099"
    with pytest.raises(ValueError, match="already exists"):
        engine.apply_changes(original, changes, out)
    assert original.read_bytes() == before
