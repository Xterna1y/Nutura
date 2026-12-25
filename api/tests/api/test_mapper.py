import pytest

from app.core import codes
from app.domain.mapper.interpret import interpret, parse_number


@pytest.mark.parametrize(
    ("question", "said", "expected", "band"),
    [
        ("A3", "ten km", ["KM_10"], "read_back"),
        ("A3", "um, about 5 kilometres", ["KM_5"], "read_back"),
        ("A3", "fifteen", ["KM_10"], "ask"),
        ("A5", "around one thousand ringgit", ["RM500_1500"], "read_back"),
        ("A5", "RM2,000", ["RM1500_3000"], "read_back"),
        ("B2", "she is seventy eight", ["A75_PLUS"], "read_back"),
        ("B4", "yes", ["YES"], "read_back"),
        ("B4", "I'm not sure", ["NOT_SURE"], "read_back"),
        ("B3", "she can't walk alone", ["WALKS_ALONE"], "ask"),
        ("B6", "not at all", ["NOT_AT_ALL"], "read_back"),
        ("B9", "Mandarin and Hokkien", ["MANDARIN", "HOKKIEN"], "read_back"),
        ("A1", "day care", ["DAY_CARE"], "read_back"),
        ("B12", "modrate", ["MIDDLE"], "any"),
        ("B4", "the weather is nice", [], "fail"),
        ("B4", "", [], "fail"),
    ],
)
def test_interpret(question, said, expected, band):
    got = interpret(codes.question(question), said)
    assert got["option_codes"] == expected, got
    c = got["confidence"]
    assert {"read_back": c >= 0.85, "ask": 0.6 <= c < 0.85, "fail": c < 0.6, "any": c >= 0.6}[band], got


def test_ask_offers_an_alternative():
    assert interpret(codes.question("A3"), "fifteen")["alternatives"] == ["KM_20"]


def test_commands():
    assert interpret(codes.question("B4"), "Repeat, please")["command"] == "REPEAT"
    assert interpret(codes.question("B4"), "go back")["command"] == "BACK"


def test_every_label_maps_to_its_own_option():
    for q in codes.questions():
        for o in q["options"] if q["voice"] else []:
            got = interpret(q, o["label"]["en"])
            assert got["option_codes"] == [o["code"]], (q["id"], o["code"], got)


def test_numbers():
    assert parse_number("one thousand five hundred") == 1500
    assert parse_number("two hundred and fifty") == 250
    assert parse_number("no number here") is None


@pytest.mark.parametrize(
    ("question", "said", "expected", "band"),
    [
        # Malay
        ("A1", "saya cari jagaan harian", ["DAY_CARE"], "read_back"),
        ("A1", "klinik memori dan fisioterapi", ["MEMORY_CLINIC", "REHAB"], "read_back"),
        ("A3", "sepuluh kilometer", ["KM_10"], "read_back"),
        ("A3", "dalam dua puluh km lah", ["KM_20"], "read_back"),
        ("A3", "lima belas kilometer", ["KM_10"], "ask"),
        ("A3", "tak kisah", ["ANY"], "read_back"),
        ("A5", "seribu ringgit", ["RM500_1500"], "read_back"),
        ("A5", "dua ribu lima ratus", ["RM1500_3000"], "read_back"),
        ("A5", "2 ribu", ["RM1500_3000"], "read_back"),
        ("A5", "lebih kurang lapan ratus", ["RM500_1500"], "read_back"),
        ("A6", "hujung minggu je", ["WEEKEND"], "read_back"),
        ("A6", "isnin sampai jumaat", ["WEEKDAY_DAY"], "read_back"),
        ("B10", "doktor dah sahkan", ["YES"], "read_back"),
        ("B10", "dah disahkan", ["YES"], "read_back"),
        ("B2", "umur dia tujuh puluh lapan", ["A75_PLUS"], "read_back"),
        ("B3", "dia guna tongkat", ["NEEDS_HELP_OR_AID"], "read_back"),
        ("B3", "dia tak boleh jalan sendiri", ["WALKS_ALONE"], "ask"),
        ("B4", "ya, dia ada jatuh", ["YES"], "read_back"),
        ("B4", "tak pernah jatuh", ["NO"], "read_back"),
        ("B4", "tak tahu", ["NOT_SURE"], "read_back"),
        ("B5", "kadang-kadang", ["SOMETIMES"], "read_back"),
        ("B9", "Melayu dan Inggeris", ["MALAY", "ENGLISH"], "read_back"),
        ("B12", "tahap awal", ["EARLY"], "read_back"),
        # Mixed
        ("A1", "I nak cari day care", ["DAY_CARE"], "read_back"),
        ("A5", "around lima ratus ringgit", ["RM500_1500"], "read_back"),
        ("B3", "she pakai wheelchair", ["WHEELCHAIR"], "read_back"),
        ("B4", "not sure lah", ["NOT_SURE"], "read_back"),
        ("B7", "sikit help je", ["SOME"], "read_back"),
        # "Tidak" also means "not", so on its own inside a sentence it is checked, not assumed.
        ("B4", "tidak", ["NO"], "read_back"),
        ("B4", "tidak ingat sangat", ["NO"], "ask"),
        # No answer in it
        ("B4", "cuaca hari ini panas", [], "fail"),
    ],
)
def test_interpret_malay_and_mixed(question, said, expected, band):
    test_interpret(question, said, expected, band)


@pytest.mark.parametrize(
    ("question", "said", "expected", "band"),
    [
        ("B2", "she is under 60", ["U60"], "read_back"),
        ("B2", "umur bawah enam puluh", ["U60"], "read_back"),
        ("A5", "less than 500", ["U500"], "read_back"),
        ("A5", "lebih daripada tiga ribu", ["O3000"], "read_back"),
        ("A5", "3000 ke atas", ["O3000"], "read_back"),
        ("A5", "not more than 500", ["RM500_1500"], "read_back"),
        ("A5", "tak lebih tiga ribu", ["RM1500_3000"], "read_back"),
        ("A3", "less than 10 km", ["KM_10"], "read_back"),
        ("A3", "more than 10 km", ["KM_10"], "ask"),
        ("A5", "about 1500 to 3000", ["RM1500_3000"], "read_back"),
        ("A5", "dalam seribu lima ratus hingga tiga ribu", ["RM1500_3000"], "read_back"),
        ("A3", "5 to 10 km", ["KM_5"], "ask"),
    ],
)
def test_limits_and_ranges(question, said, expected, band):
    test_interpret(question, said, expected, band)


def test_malay_commands():
    assert interpret(codes.question("B4"), "Tolong ulang")["command"] == "REPEAT"
    assert interpret(codes.question("B4"), "tak faham")["command"] == "REPEAT"
    assert interpret(codes.question("B4"), "soalan sebelum")["command"] == "BACK"


def test_every_malay_label_and_phrase_maps_to_its_own_option():
    for q in codes.questions():
        for o in q["options"] if q["voice"] else []:
            for said in (o["label"]["ms"], *o["phrases"]):
                got = interpret(q, said)
                assert got["option_codes"] == [o["code"]], (q["id"], o["code"], said, got)
                assert got["confidence"] >= 0.85, (q["id"], o["code"], said, got)


@pytest.mark.parametrize(
    ("said", "number"),
    [
        ("lapan", 8),
        ("sepuluh", 10),
        ("sebelas", 11),
        ("lima belas", 15),
        ("tujuh puluh lapan", 78),
        ("seratus dua puluh", 120),
        ("seribu lima ratus", 1500),
        ("dua ribu", 2000),
        ("1 ribu 500", 1500),
        ("1.5 ribu", 1500),
        ("rm2000", 2000),
        ("20km", 20),
    ],
)
def test_malay_and_mixed_numbers(said, number):
    assert parse_number(said) == number
