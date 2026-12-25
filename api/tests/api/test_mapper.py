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
