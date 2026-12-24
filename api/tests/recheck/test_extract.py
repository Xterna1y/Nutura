import pytest
from recheck import extract, jkm


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("+6012-323 3037", "60123233037"),
        ("011-6520 6848", "601165206848"),
        ("03-7956 2008", "60379562008"),
        ("+60 (3) 7956 2008", "60379562008"),
        ("1300 22 8822", "1300228822"),
        ("562008", None),
        ("012-34", None),
    ],
)
def test_phone(text, expected):
    assert extract.phone(text) == expected


def test_real_contact_page(saved):
    f = extract.facts(saved("neolee_contact"))
    assert f["phones"] == ["60123233037"]  # and not the number inside the script
    assert f["prices"] == []
    assert f["hours"] == ["10:00-18:00"]
    assert f["modified"] == "2026-11-21"


def test_opening_hours_that_say_closed_are_not_a_closure(saved):
    f = extract.facts(saved("adfm_daycare"))
    assert f["closed"] is None and f["paused"] is None
    assert f["phones"] == ["60173382008", "60379562008"]
    assert (f["prices"], f["postcodes"], f["hours"]) == ([70.0], ["46200"], ["08:00-17:00"])


def test_paused_notice_keeps_the_phrase_and_not_the_staff_name(saved):
    f = extract.facts(saved("adfm_network"))
    assert f["paused"] == "currently under maintenance"
    assert "Example" not in str(f)


def test_a_digit_from_the_next_number_is_not_swallowed():
    assert extract.facts("<p>03-7956 2008 5 beds</p>")["phones"] == ["60379562008"]


def test_whatsapp_links():
    page = '<a href="https://wa.me/+60123052299">a</a><a href="https://api.whatsapp.com/send?text=hi&amp;phone=60164286955">b</a>'
    assert extract.facts(page)["whatsapp"] == ["60123052299", "60164286955"]


def test_prices_and_closure_wording():
    f = extract.facts("<p>From RM1,723 or RM 49.50. We have permanently closed.</p>")
    assert f["prices"] == [49.5, 1723.0]
    assert f["closed"] == "permanently closed"


def test_wording_found_on_real_pages():
    f = extract.facts("<p>Rm180day</p><p>Isnin 08.00-13.00</p><p>8.30 pg-2.00 ptg</p><p>012-345 6789</p>")
    assert (f["prices"], f["phones"]) == ([180.0], [])
    assert f["hours"] == ["08:00-13:00", "08:30-14:00"]
    assert extract.facts("<p>RM10.00-15.00 or RM 10.00-15.00</p>")["hours"] == []
    assert extract.facts("<p>when the main caregiver is temporarily unavailable</p>")["paused"] is None


def test_register_matches_the_branch_and_not_only_the_name(saved):
    total, rows = jkm.parse(saved("jkm_register"))
    assert total == len(rows) == 2
    assert jkm.find(rows, "Amazing Grace Care Centre", "46100")["phone"] == "60123052299"
    assert jkm.find(rows, "Amazing Grace Care Centre", "47500") is None
    with pytest.raises(ValueError, match="layout"):
        jkm.parse("<html></html>")
