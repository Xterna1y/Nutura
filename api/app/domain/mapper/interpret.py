"""Maps a spoken answer to option codes (handover section 7). Owner: Yusri.

Confidence: 0.85 or more is read back, 0.60 to 0.85 asks "Did you mean A or B?",
below 0.60 is a failed attempt.
"""

import re
from difflib import SequenceMatcher
from typing import Any

FILLERS = (
    r"\b(um+|uh+|er+|erm|hmm+|well|like|please|maybe like|i think|about|around|more or less"
    r"|la|lah|eh|tolong|saya rasa|rasanya|lebih kurang|kurang lebih|kira kira)\b"
)
# Spoken Malay to the spelling used in options.json.
SPOKEN = {
    r"\b(tak|tk) ada\b|\btidak ada\b|\b(takde|takda|takdak)\b": "tiada",
    r"\b(tak|tk|x)\b": "tidak",
    r"\btau\b": "tahu",
    r"\bdah\b": "sudah",
}
COMMANDS = {
    "REPEAT": {"repeat", "repeat that", "say that again", "say again", "pardon", "i don't understand"}
    | {"ulang", "ulang semula", "ulang lagi", "cakap lagi sekali", "tidak faham"},
    "BACK": {"back", "go back", "previous", "previous question"}
    | {"balik", "kembali", "sebelum", "soalan sebelum", "soalan sebelumnya"},
}
NEGATIONS = {"not", "no", "never", "cannot", "can't", "don't", "doesn't", "isn't", "hasn't", "won't"}
NEGATIONS |= {"tidak", "tiada", "bukan", "belum", "jangan"}
# "Tidak" is both "no" and "not", so inside a sentence it is only a guess.
BARE_NO = {"tidak", "tiada", "bukan", "belum"}
UNITS = {
    w: n
    for n, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
        "sixteen seventeen eighteen nineteen".split()
    )
}
UNITS |= {
    w: n
    for n, w in enumerate("kosong satu dua tiga empat lima enam tujuh lapan sembilan sepuluh sebelas".split())
}
TENS = {w: n * 10 for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}

SCALES = {"hundred": 100, "ratus": 100, "thousand": 1000, "ribu": 1000}
BETWEEN = r"\b(?:to|hingga|sampai|ke)\b(?! (?:atas|bawah)\b)"
NOT_ABOVE = r"\b(?:not|no|tidak) (?:more than|over|lebih)\b"
BELOW = r"\b(?:under|below|less than|bawah|kurang)\b"
ABOVE = r"\b(?:over|above|more than|or more|lebih|ke atas)\b"

SURE, LIKELY, MAYBE = 1.0, 0.9, 0.7


def normalise(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)|[^\w\s'.]", " ", text)
    text = " ".join(re.sub(FILLERS, " ", " ".join(text.split())).split())
    for spoken, written in SPOKEN.items():
        text = re.sub(spoken, written, text)
    return text


def parse_number(text: str) -> float | None:
    """Reads the first number up to 999,999: digits, English or Malay words, or a mix ("2 ribu")."""
    total = current = 0.0
    seen = last_was_digits = False
    # "rm2000" and "20km" are split so the digits stand alone.
    for word in re.findall(r"\d+(?:\.\d+)?|[^\W\d]+", text):
        is_digits = word[0].isdigit()
        if is_digits:
            if last_was_digits:
                break
            current += float(word)
        elif word in UNITS:
            current += UNITS[word]
        elif word in TENS:
            current += TENS[word]
        elif word == "seratus":
            current += 100
        elif word == "seribu":
            total += 1000
        elif word == "belas" and seen:
            current += 10
        elif word == "puluh" and seen:
            current += current % 10 * 9  # 102 (seratus dua) becomes 120
        elif word in SCALES and seen:
            if SCALES[word] == 1000:
                total, current = total + current * 1000, 0.0
            else:
                current *= 100
        elif word == "and" and seen:
            continue
        elif seen:
            break
        else:
            continue
        seen, last_was_digits = True, is_digits
    return total + current if seen else None


def _result(
    codes: list[str], confidence: float, alternatives: list[str] | None = None, command: str | None = None
):
    return {
        "option_codes": codes,
        "confidence": round(confidence, 2),
        "alternatives": alternatives or [],
        "command": command,
    }


def _from_number(options: list[dict[str, Any]], number: float) -> dict[str, Any] | None:
    ranged = [o for o in options if "range" in o]
    for o in ranged:
        if o["range"][0] <= number <= o["range"][1]:
            return _result([o["code"]], LIKELY)
    # Between two options, such as 15 km: ask which one.
    below = [o for o in ranged if o["range"][1] < number]
    above = [o for o in ranged if o["range"][0] > number]
    near = [o["code"] for o in below[-1:] + above[:1]]
    return _result(near[:1], MAYBE, near[1:]) if near else None


def _from_spoken_number(options: list[dict[str, Any]], text: str) -> dict[str, Any] | None:
    """Reads "10 km", "under 60", "3000 ke atas" and "1500 to 3000"."""
    # The middle of a spoken range falls inside the option that covers it.
    ends = [parse_number(part) for part in re.split(BETWEEN, text, maxsplit=1)]
    if len(ends) == 2 and ends[0] is not None and ends[1] is not None:
        return _from_number(options, (ends[0] + ends[1]) / 2)
    number = parse_number(text)
    if number is None:
        return None
    if re.search(NOT_ABOVE, text):
        return _from_number(options, number)
    if re.search(BELOW, text):
        below = _from_number(options, number - 1)
        # "Under 10 km" is the 10 km option, because distances are limits.
        return below if below and below["confidence"] == LIKELY else _from_number(options, number)
    if re.search(ABOVE, text):
        return _from_number(options, number + 1)
    return _from_number(options, number)


def _phrases(option: dict[str, Any]) -> set[str]:
    """Both languages are always tried, because people mix them."""
    return {normalise(p) for p in (*option["label"].values(), *option["phrases"])}


def _phrase_hits(options: list[dict[str, Any]], text: str) -> list[tuple[int, int, str, float]]:
    """(start, end, code, confidence) for each phrase found as whole words."""
    hits = []
    for o in options:
        for phrase in _phrases(o):
            for m in re.finditer(rf"(?<![\w']){re.escape(phrase)}(?![\w'])", text):
                confidence = SURE if phrase == text else LIKELY
                if phrase in BARE_NO and phrase != text:
                    confidence = MAYBE
                before = text[: m.start()].split()[-3:]
                # "can't walk alone" must not be read as "walks alone".
                if NEGATIONS & set(before) and not NEGATIONS & set(phrase.split()):
                    confidence = MAYBE
                hits.append((m.start(), m.end(), o["code"], confidence))
    # Longer phrases win, so "not sure" is not also read as "no".
    hits.sort(key=lambda h: (h[0] - h[1], -h[3]))
    kept: list[tuple[int, int, str, float]] = []
    for h in hits:
        if all(h[1] <= k[0] or h[0] >= k[1] for k in kept):
            kept.append(h)
    return sorted(kept)


def interpret(question: dict[str, Any], transcript: str) -> dict[str, Any]:
    text = normalise(transcript)
    options = question["options"]
    multi = question["type"] == "multi"
    if not text:
        return _result([], 0.0)

    for command, phrases in COMMANDS.items():
        if text in phrases:
            return _result([], SURE, command=command)

    hits = _phrase_hits(options, text)
    whole = [h for h in hits if h[3] == SURE]
    has_ranges = any("range" in o for o in options)
    if not whole and has_ranges and (found := _from_spoken_number(options, text)):
        return found

    if hits:
        codes = list(dict.fromkeys(h[2] for h in hits))
        confidence = min(h[3] for h in hits)
        if multi:
            return _result(codes, confidence)
        if len(codes) == 1:
            others = [o["code"] for o in options if o["code"] not in (codes[0], "NOT_SURE", "NOT_DISCLOSED")]
            return _result(codes, confidence, others[:1] if confidence < 0.85 else [])
        return _result(codes[:1], MAYBE, codes[1:3])

    scored = sorted(
        (
            (
                max(SequenceMatcher(None, text, p).ratio() for p in _phrases(o)),
                o["code"],
            )
            for o in options
        ),
        reverse=True,
    )
    best, code = scored[0]
    # A sound-alike is never certain, so it stays below the read-back line unless almost exact.
    confidence = best if best >= 0.9 else best * 0.9
    if confidence < 0.6:
        return _result([], confidence)
    return _result([code], confidence, [c for s, c in scored[1:2] if s >= 0.6])
