import pytest

from app.core import codes
from app.domain.mapper.interpret import interpret, parse_number


@pytest.mark.parametrize(
    ("question", "said", "expected", "band"),
    [
        ("Q2", "ten km", ["KM_10"], "read_back"),
        ("Q2", "um, about 5 kilometres", ["KM_5"], "read_back"),
        ("Q2", "fifteen", ["KM_10"], "ask"),
        ("Q3", "around one thousand ringgit", ["RM500_1500"], "read_back"),
        ("Q3", "RM2,000", ["RM1500_3000"], "read_back"),
        ("Q19", "three thousand", ["RM5000_OR_LESS"], "read_back"),
        ("Q19", "RM4,000", ["RM5000_OR_LESS"], "read_back"),
        ("Q19", "seven thousand", ["RM5001_10000"], "read_back"),
        ("Q19", "twelve thousand", ["OVER_RM10000"], "read_back"),
        ("Q19", "more than ten thousand a month", ["OVER_RM10000"], "read_back"),
        ("Q6", "she is seventy eight", ["A75_PLUS"], "read_back"),
        ("Q8", "yes", ["YES"], "read_back"),
        ("Q8", "I'm not sure", ["NOT_SURE"], "read_back"),
        ("Q7", "she can't walk alone", ["WALKS_ALONE"], "ask"),
        ("Q10", "not at all", ["NOT_AT_ALL"], "read_back"),
        ("Q13", "Mandarin and Hokkien", ["MANDARIN", "HOKKIEN"], "read_back"),
        ("Q1", "day care", ["DAY_CARE"], "read_back"),
        ("Q16", "modrate", ["MIDDLE"], "any"),
        ("Q8", "the weather is nice", [], "fail"),
        ("Q8", "", [], "fail"),
    ],
)
def test_interpret(question, said, expected, band):
    got = interpret(codes.question(question), said)
    assert got["option_codes"] == expected, got
    c = got["confidence"]
    assert {"read_back": c >= 0.85, "ask": 0.6 <= c < 0.85, "fail": c < 0.6, "any": c >= 0.6}[band], got


def test_ask_offers_an_alternative():
    assert interpret(codes.question("Q2"), "fifteen")["alternatives"] == ["KM_20"]


def test_commands():
    assert interpret(codes.question("Q8"), "Repeat, please")["command"] == "REPEAT"
    assert interpret(codes.question("Q8"), "go back")["command"] == "BACK"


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
        ("Q1", "saya cari jagaan harian", ["DAY_CARE"], "read_back"),
        ("Q1", "klinik memori dan fisioterapi", ["MEMORY_CLINIC", "REHAB"], "read_back"),
        ("Q2", "sepuluh kilometer", ["KM_10"], "read_back"),
        ("Q2", "dalam dua puluh km lah", ["KM_20"], "read_back"),
        ("Q2", "lima belas kilometer", ["KM_10"], "ask"),
        ("Q2", "tak kisah", ["ANY"], "read_back"),
        ("Q3", "seribu ringgit", ["RM500_1500"], "read_back"),
        ("Q3", "dua ribu lima ratus", ["RM1500_3000"], "read_back"),
        ("Q3", "2 ribu", ["RM1500_3000"], "read_back"),
        ("Q3", "lebih kurang lapan ratus", ["RM500_1500"], "read_back"),
        ("Q4", "hujung minggu je", ["WEEKEND"], "read_back"),
        ("Q4", "isnin sampai jumaat", ["WEEKDAY_DAY"], "read_back"),
        ("Q14", "doktor dah sahkan", ["YES"], "read_back"),
        ("Q14", "dah disahkan", ["YES"], "read_back"),
        ("Q6", "umur dia tujuh puluh lapan", ["A75_PLUS"], "read_back"),
        ("Q7", "dia guna tongkat", ["NEEDS_HELP_OR_AID"], "read_back"),
        ("Q7", "dia tak boleh jalan sendiri", ["WALKS_ALONE"], "ask"),
        ("Q8", "ya, dia ada jatuh", ["YES"], "read_back"),
        ("Q8", "tak pernah jatuh", ["NO"], "read_back"),
        ("Q8", "tak tahu", ["NOT_SURE"], "read_back"),
        ("Q9", "kadang-kadang", ["SOMETIMES"], "read_back"),
        ("Q13", "Melayu dan Inggeris", ["MALAY", "ENGLISH"], "read_back"),
        ("Q16", "tahap awal", ["EARLY"], "read_back"),
        # Mixed
        ("Q1", "I nak cari day care", ["DAY_CARE"], "read_back"),
        ("Q3", "around lima ratus ringgit", ["RM500_1500"], "read_back"),
        ("Q7", "she pakai wheelchair", ["WHEELCHAIR"], "read_back"),
        ("Q8", "not sure lah", ["NOT_SURE"], "read_back"),
        ("Q11", "sikit help je", ["SOME"], "read_back"),
        # "Tidak" also means "not", so on its own inside a sentence it is checked, not assumed.
        ("Q8", "tidak", ["NO"], "read_back"),
        ("Q8", "tidak ingat sangat", ["NO"], "ask"),
        # No answer in it
        ("Q8", "cuaca hari ini panas", [], "fail"),
    ],
)
def test_interpret_malay_and_mixed(question, said, expected, band):
    test_interpret(question, said, expected, band)


@pytest.mark.parametrize(
    ("question", "said", "expected", "band"),
    [
        ("Q6", "she is under 60", ["U60"], "read_back"),
        ("Q6", "umur bawah enam puluh", ["U60"], "read_back"),
        ("Q3", "less than 500", ["U500"], "read_back"),
        ("Q3", "lebih daripada tiga ribu", ["O3000"], "read_back"),
        ("Q3", "3000 ke atas", ["O3000"], "read_back"),
        ("Q3", "not more than 500", ["RM500_1500"], "read_back"),
        ("Q3", "tak lebih tiga ribu", ["RM1500_3000"], "read_back"),
        ("Q2", "less than 10 km", ["KM_10"], "read_back"),
        ("Q2", "more than 10 km", ["KM_10"], "ask"),
        ("Q3", "about 1500 to 3000", ["RM1500_3000"], "read_back"),
        ("Q3", "dalam seribu lima ratus hingga tiga ribu", ["RM1500_3000"], "read_back"),
        ("Q2", "5 to 10 km", ["KM_5"], "ask"),
    ],
)
def test_limits_and_ranges(question, said, expected, band):
    test_interpret(question, said, expected, band)


def test_malay_commands():
    assert interpret(codes.question("Q8"), "Tolong ulang")["command"] == "REPEAT"
    assert interpret(codes.question("Q8"), "tak faham")["command"] == "REPEAT"
    assert interpret(codes.question("Q8"), "soalan sebelum")["command"] == "BACK"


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
