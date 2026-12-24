import pytest
from recheck import discover, extract, moh

SHEET = """"","","17/7/2026","",""
"","NEGERI","NAMA_PENUH_FASILITI","ALAMAT","BANDAR"
"1","JOHOR","A HOME","1 JALAN A, 81200 JOHOR","JOHOR BAHRU"
"2","SELANGOR","B HOME","2 JALAN B,  48000 RAWANG SELANGOR","RAWANG"
"3","W.P. KUALA LUMPUR","C HOME","3 JALAN C, 55100 KUALA LUMPUR","KUALA LUMPUR"
"""


def test_nursing_home_sheet_keeps_selangor_and_kl():
    rows = moh.parse(SHEET)
    assert [r["name"] for r in rows] == ["B HOME", "C HOME"]
    assert rows[0]["address"] == "2 JALAN B, 48000 RAWANG SELANGOR"
    with pytest.raises(ValueError, match="layout"):
        moh.parse('"a","b"\n')


def row(name, register, kind="Kediaman", address="1 JALAN A, 48000, Selangor"):
    return {"name": name, "address": address, "phone": None, "kind": kind, "register": register}


def test_registers_are_joined_without_children_or_repeats(monkeypatch):
    lists = {
        discover.jkm.ELDERLY: [row("X HOME", "")],
        discover.jkm.MIXED: [row("RUMAH ANAK YATIM", ""), row("MIXED HOME", "", "Harian")],
    }
    monkeypatch.setattr(discover.jkm, "read", lambda category=discover.jkm.ELDERLY: lists[category])
    monkeypatch.setattr(discover.moh, "read", lambda: [row("X Home", "", address="1, JLN A, 48000 RAWANG")])
    rows = discover.read()
    found = discover.leads(rows, {}, {}, {}, discover.date(2026, 12, 24))
    assert sorted((x.name, x.register) for x in found) == [
        ("MIXED HOME", "JKM mixed"),
        ("X HOME", "JKM elderly"),
    ]
    mixed = next(x for x in found if x.name == "MIXED HOME")
    assert "may not be for older people" in mixed.note and mixed.why_first == ""
    monkeypatch.setattr(discover.moh, "read", lambda: None)
    assert discover.read() is None


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://m.facebook.com/place/?ref=x", ("facebook", "https://www.facebook.com/place")),
        (
            "https://www.facebook.com/profile.php?id=12&amp;sk=a",
            ("facebook", "https://www.facebook.com/profile.php?id=12"),
        ),
        ("https://www.linkedin.com/company/place/", ("linkedin", "https://www.linkedin.com/company/place")),
        ("https://www.facebook.com/sharer/sharer.php?u=x", None),
        ("https://www.instagram.com/p/abc/", None),
        ("https://www.linkedin.com/in/someone", None),
        ("https://notfacebook.com/place", None),
        ("https://facebook.com/", None),
        ("https://www.youtube.com/c/HomeName", ("youtube", "https://www.youtube.com/c/HomeName")),
        ("https://www.youtube.com/c/", None),
        ("https://www.instagram.com/ancora_themes", None),
    ],
)
def test_social_pages(url, expected):
    assert extract.social_page(url) == expected


def test_useful_pages_stay_on_the_site():
    page = """<a href="/contact">a</a><a href="https://www.x.example/contact/">b</a><a href="/pricing">c</a>
    <a href="/corporate/">d</a><a href="https://other.example/contact">e</a><a href="/price.pdf">f</a>
    <a href="https://evil-x.example/contact">g</a>"""
    assert extract.useful_pages(page, "https://x.example/") == [
        "https://x.example/contact",
        "https://x.example/pricing",
    ]


@pytest.mark.parametrize(
    ("address", "postcode", "outside"),
    [
        ("1 JALAN A, 48000 RAWANG, SELANGOR", "48000", False),
        ("TAMAN CHERAS PERDANA, 43200 BATU 9, CHERAS", "43200", False),
        ("JALAN BUNGA, 45200 SABAK BERNAM", "", True),
        ("JALAN BESAR, 4330 SERI KEMBANGAN", "", False),
    ],
)
def test_places_outside_the_app_area(address, postcode, outside):
    assert (discover.postcode(address), discover.outside(address)) == (postcode, outside)
    found = discover.leads(
        [row("X", "JKM elderly", address=address)], {}, {}, {}, discover.date(2026, 12, 24)
    )
    assert len(found) == (0 if outside else 1)
