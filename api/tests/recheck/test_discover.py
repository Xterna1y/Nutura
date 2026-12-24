from datetime import date, datetime

from recheck import discover, engine

SERVICE = {"name_en": "Amazing Grace (Section 14)", "phone": "+60378651912", "whatsapp": "60123052299"}
SERVICES = {"ag": {**SERVICE, "postcode": "46100"}}
SOURCES = {"ag": engine.Source("ag", ("https://x.example",), (), jkm_name="AMAZING GRACE CARE CENTRE")}
DAY1, DAY2 = datetime(2026, 12, 24), datetime(2026, 12, 31)


def row(name, address, phone=None, kind="Kediaman"):
    return {"name": name, "address": address, "phone": phone, "kind": kind}


REGISTER = [
    row("AMAZING GRACE CARE CENTRE", "SEKSYEN 14, 46100, Selangor", "60123052299"),
    row("AMAZING GRACE (OLD NAME)", "SEKSYEN 14, 46100, Selangor", "60123052299"),
    row("AMAZING GRACE CARE CENTRE (2)", "101 JALAN SS 19/4, 47500, Selangor", "60123052299"),
    row("A HOME", "1 JALAN A, 46000, Selangor"),
    row("SUNNY DAY", "2 JALAN B, 46000, Selangor", kind="Harian"),
    row("PUSAT DEMENTIA C", "3 JALAN C, 46000, Selangor"),
]


def test_known_places_are_left_out_and_relevant_ones_come_first():
    found = discover.leads(REGISTER, SERVICES, SOURCES, {}, DAY1.date())
    names = [x.name for x in found]
    assert names == ["PUSAT DEMENTIA C", "SUNNY DAY", "A HOME", "AMAZING GRACE CARE CENTRE (2)"]
    assert "another branch" in found[-1].note
    assert found[2].note == ""  # a missing phone matches nobody


def test_later_runs_only_call_new_centres_new(tmp_path):
    found = discover.leads(REGISTER, SERVICES, SOURCES, {}, DAY1.date())
    discover.save(REGISTER, found, {}, tmp_path, DAY1)
    seen = discover.load_seen(tmp_path / "seen.json")
    later = discover.leads(
        [*REGISTER, row("Z NEW", "9 JALAN Z, 46000")], SERVICES, SOURCES, seen, DAY2.date()
    )
    assert [(x.name, x.first_seen) for x in later if x.new] == [("Z NEW", "2026-12-31")]
    assert {x.first_seen for x in later if not x.new} == {"2026-12-24"}
    text = discover.markdown(later, 7, False, date(2026, 12, 31))
    assert "1 are new since the last run" in text and "**Z NEW**" in text and "**A HOME**" not in text


def test_register_kind_is_read(saved):
    _, rows = discover.jkm.parse(saved("jkm_register"))
    assert {r["kind"] for r in rows} == {"Kediaman"}


def test_same_lot_under_another_name_is_pointed_out():
    register = [
        row(
            "AMAZING GRACE CARE CENTRE", "LOT 34810 & LOT 43096, 46100 PETALING JAYA, Selangor", "60123052299"
        ),
        row("DEMENTIA CARE CENTRE", "LOT 34810, 46100, Selangor", "60123896515"),
        row("ELSEWHERE", "LOT 34810, 47000, Selangor"),
    ]
    found = discover.leads(register, SERVICES, SOURCES, {}, DAY1.date())
    assert {x.name: "probably the same place" in x.note for x in found} == {
        "DEMENTIA CARE CENTRE": True,
        "ELSEWHERE": False,
    }
