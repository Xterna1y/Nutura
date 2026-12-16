"""Maps a spoken answer to option codes (handover section 7). Owner: Yusri.

Confidence: 0.85 or more is read back, 0.60 to 0.85 asks "Did you mean A or B?",
below 0.60 is a failed attempt.
"""

import re
from difflib import SequenceMatcher
from typing import Any

FILLERS = r"\b(um+|uh+|er+|erm|hmm+|well|like|please|maybe like|i think|lah|about|around)\b"
COMMANDS = {
    "REPEAT": {"repeat", "repeat that", "say that again", "say again", "pardon"},
    "BACK": {"back", "go back", "previous", "previous question"},
}
NEGATIONS = {"not", "no", "never", "cannot", "can't", "don't", "doesn't", "isn't", "hasn't", "won't"}
UNITS = {
    w: n
    for n, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
        "sixteen seventeen eighteen nineteen".split()
    )
}
TENS = {w: n * 10 for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}

SURE, LIKELY, MAYBE = 1.0, 0.9, 0.7


def normalise(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"[^\w\s']", " ", text)
    return " ".join(re.sub(FILLERS, " ", text).split())


def parse_number(text: str) -> float | None:
    """Reads the first number, in digits or in English words up to 999,999."""
    if m := re.search(r"\d+(?:\.\d+)?", text):
        return float(m.group())
    total = current = 0
    seen = False
    for word in text.split():
        if word in UNITS:
            current += UNITS[word]
        elif word in TENS:
            current += TENS[word]
        elif word == "hundred" and seen:
            current *= 100
        elif word == "thousand" and seen:
            total, current = total + current * 1000, 0
        elif word == "and" and seen:
            continue
        elif seen:
            break
        else:
            continue
        seen = True
    return float(total + current) if seen else None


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


def _phrase_hits(options: list[dict[str, Any]], text: str) -> list[tuple[int, int, str, float]]:
    """(start, end, code, confidence) for each phrase found as whole words."""
    hits = []
    for o in options:
        for phrase in {normalise(p) for p in (o["label"]["en"], *o["phrases"])}:
            for m in re.finditer(rf"(?<![\w']){re.escape(phrase)}(?![\w'])", text):
                confidence = SURE if phrase == text else LIKELY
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
    if not whole and has_ranges and (number := parse_number(text)) is not None:
        if found := _from_number(options, number):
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
                max(
                    SequenceMatcher(None, text, normalise(p)).ratio()
                    for p in (o["label"]["en"], *o["phrases"])
                ),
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
