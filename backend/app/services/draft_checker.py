import re
import unicodedata

REQUIRED = ("avg_hr",)
KEYWORDS = {
    "avg_hr": r"\b(average|mean)\b", "min_hr": r"\b(lowest|minimum)\b",
    "max_hr": r"\b(highest|maximum)\b", "total_beats": r"\b(total|analysed|analyzed)\b",
    "duration_min": r"\b(duration|lasted|lasts)\b", "sv_count": r"\bsupraventricular\b",
    "v_count": r"\bventricular\b", "longest_rr_s": r"\blongest\b",
}
HR_UNIT = r"\s*(beats per minute|bpm)\b"
UNIT = {"avg_hr": HR_UNIT, "min_hr": HR_UNIT, "max_hr": HR_UNIT,
        "longest_rr_s": r"\s*seconds?\b", "duration_min": r"\s*minutes?\b"}
BANNED = (r"\b(confirmed|diagnos\w*|normal\w*|abnormal\w*|healthy|recommend\w*|treatment|prescri\w*|"
          r"urgent\w*|no|none|nil|not|without|absent|free of|regular|irregular\w*|stable|unstable|"
          r"fibrillation|flutter|tachycardia|bradycardia|arrhythmia|infarction|isch[a]?emia|block|risk|safe)\b")
NUMBER_WORDS = (r"\b(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
                r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|"
                r"ninety|hundred|thousand|million|dozen|couple|once|twice|thrice|half|quarter|single|pair|"
                r"multiple|several|few|many|numerous|frequent|occasional|rare)\b")
# Only these words may appear around the placeholders. Anything else is rejected.
ALLOWED_WORDS = frozenset(
    "a an the and of in for at with to was were is are had has there this recording ecg heart rate "
    "average mean lowest minimum highest maximum total analysed analyzed beats beat per minute minutes "
    "bpm seconds second duration lasted lasts longest interval gap between rr r possible flagged "
    "annotated supraventricular ventricular premature detected recorded observed".split())
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


def check_draft(text):
    """Return a list of problems. An empty list means the draft may be used."""
    if not isinstance(text, str) or not text.strip():
        return ["empty"]
    problems = []
    if len(text) > 1200:
        problems.append("too long")
    if text.strip()[0] in "{[" and not PLACEHOLDER.match(text.strip()):
        problems.append("looks like JSON")
    if any(ch.isalpha() and not ch.isascii() for ch in text):
        problems.append("not English")
    if "```" in text or re.search(r"(?m)^\s*([#*|>]|- )", text):
        problems.append("markdown")
    if any(unicodedata.category(ch).startswith("N") for ch in text):
        problems.append("contains a digit")
    names = PLACEHOLDER.findall(text)
    for name in names:
        if name not in KEYWORDS:
            problems.append(f"unknown placeholder {name}")
    for name in REQUIRED:
        if name not in names:
            problems.append(f"missing placeholder {name}")
    if any(ch in PLACEHOLDER.sub("", text) for ch in "{}"):
        problems.append("stray brace")
    plain = PLACEHOLDER.sub(" ", text).lower()
    if re.search(BANNED, plain):
        problems.append("banned wording")
    if set(re.findall(r"[a-z]+", plain)) - ALLOWED_WORDS:
        problems.append("unexpected word")
    if re.search(NUMBER_WORDS, plain):
        problems.append("number word")
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        found = PLACEHOLDER.findall(sentence)
        words = PLACEHOLDER.sub(" ", sentence).lower()
        if words.strip(" .!?") and not found:
            problems.append("sentence without a value")
        if len(found) > 1:
            problems.append("two placeholders in one sentence")
        for name in found:
            if name not in KEYWORDS:
                continue
            if not re.search(KEYWORDS[name], words):
                problems.append(f"{name} without its keyword")
            if any(k != name and re.search(p, words) for k, p in KEYWORDS.items()):
                problems.append(f"{name} beside another measure's keyword")
            if name in UNIT and not re.search(r"\{" + name + r"\}" + UNIT[name], sentence.lower()):
                problems.append(f"{name} has the wrong unit")
            if name.endswith("_count") and not re.search(r"\b(possible|flagged|annotated)\b", words):
                problems.append(f"{name} stated as fact")
    return problems


def fill(text, values):
    if check_draft(text):
        raise ValueError("draft rejected")
    if any(values.get(name) is None for name in PLACEHOLDER.findall(text)):
        raise ValueError("value not available")
    return PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), text)
