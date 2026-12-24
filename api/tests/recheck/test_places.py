"""Matching services to Google places. The addresses are how Google Maps wrote them in December 2026."""

import pytest
from recheck import places


def place(name, address, phone="", status="OPERATIONAL"):
    return {
        "id": "id-1",
        "displayName": {"text": name},
        "formattedAddress": address,
        "internationalPhoneNumber": phone,
        "businessStatus": status,
    }


@pytest.mark.parametrize(
    ("name", "address", "phone", "found", "matched"),
    [
        (
            "Joyful Home Elderly Care Centre",
            "NO. 1, JALAN MAS 5, TAMAN MAS BATU 9, 43200 CHERAS, SELANGOR",
            "+60169287123",
            place("JOYFUL HOME FOR THE ELDERLY", "1, Jalan Mas 5, Taman Cheras Mas, 43200 Cheras, Selangor"),
            True,
        ),
        (
            "Pusat Jagaan Taman Eden",
            "LOT 2286, JALAN 5, TAMAN DESA ROS, 43000 KAJANG, SELANGOR",
            "+60125135278",
            place("Taman Eden", "Lot 2286, Jln 5, Taman Desa Ros, 43000 Kajang", "+60 12-513 5278"),
            True,
        ),
        (  # no road in Google's address, but the name and phone both match
            "LN Home Care Centre",
            "NO:46,JALAN BUNGA ROS,DI JALAN TELUK PULAI KLANG, 41100 TELOK PULAI, Selangor",
            "+60198888690",
            place("LN HOME CARE CENTER", "Bunga ros Kawasan 6, 41100 Klang, Selangor", "+60 19-888 8690"),
            True,
        ),
        (
            "SJMC Memory Clinic",
            "Subang Jaya Medical Centre, 1 Jalan SS12/1A, 47500 Subang Jaya, Selangor",
            "",
            place("Subang Jaya Medical Centre (SJMC)", "No. 1, Jalan SS 12/1A, Ss 12, 47500 Subang Jaya"),
            True,
        ),
        (  # another address
            "Wellness Elderly Home Care Centre",
            "NO. 1142 JALAN SK 8/6, 43300 SERI KEMBANGAN, SELANGOR",
            "+60183243691",
            place("Wellness Elderly Home Care", "245, Jalan SK 6/2, 43300 Seri Kembangan", "+60 18-241 4572"),
            False,
        ),
        (  # another branch, with the same name, phone and postcode
            "De Luxe Retirement Home Care Centre (3)",
            "NO. 37 JALAN SS 1/2, KAMPUNG TUNKU, 47300 PETALING JAYA",
            "+60122913336",
            place("De Luxe Retirement Home", "33, Jalan SS 3/39, 47300 Petaling Jaya", "+60 12-291 3336"),
            False,
        ),
        (  # another business at the same address
            "Aurora Home Care Centre",
            "57 JALAN RAYA BARAT, KAWASAN 1, 41100 KLANG, Selangor",
            "+60163383947",
            place("Kedai Runcit Home", "57, Jalan Raya Barat, Kawasan 1, 41100 Klang"),
            False,
        ),
    ],
)
def test_only_the_same_place_matches(name, address, phone, found, matched):
    assert bool(places.choose(name, address, [phone, None], [found]).place_id) is matched


def test_a_closed_place_is_reported():
    found = [place("Joyful Home", "1, Jalan Mas 5, 43200 Cheras", status="CLOSED_PERMANENTLY")]
    assert places.choose("Joyful", "1 Jalan Mas 5, 43200 Cheras", [], found).closed
