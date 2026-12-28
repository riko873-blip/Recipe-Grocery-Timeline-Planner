"""Turn pasted instructions into chart steps, using fixed rules.

Each step has one `feeds`: the step that needs its result, or None when it goes
straight to the table. By default a step feeds the one after it. Three cases run
in parallel instead: heating the oven, anything that starts "Meanwhile", and
parts of a recipe with their own ingredients ("Pita" and "Hummus").
"""

import re
from collections import Counter

HANDS, OVEN, WAIT = "hands", "oven", "wait"

# verb: (kind, minutes to assume when the recipe gives none)
VERBS = {
    "preheat": (OVEN, 15), "bake": (OVEN, 30), "roast": (OVEN, 40), "broil": (OVEN, 5),
    "simmer": (WAIT, 15), "boil": (WAIT, 10), "rest": (WAIT, 10), "chill": (WAIT, 60),
    "refrigerate": (WAIT, 60), "marinate": (WAIT, 60), "cool": (WAIT, 15),
    "rise": (WAIT, 60), "proof": (WAIT, 60), "soak": (WAIT, 30), "stand": (WAIT, 10),
    "sit": (WAIT, 10), "freeze": (WAIT, 120), "steam": (WAIT, 10), "braise": (WAIT, 90),
    "steep": (WAIT, 5), "poach": (WAIT, 10), "microwave": (WAIT, 2),
    "cook": (HANDS, 8), "saute": (HANDS, 6), "sauté": (HANDS, 6), "fry": (HANDS, 8),
    "stir-fry": (HANDS, 5), "sear": (HANDS, 6), "brown": (HANDS, 8), "grill": (HANDS, 10),
    "toast": (HANDS, 4), "caramelize": (HANDS, 25), "heat": (HANDS, 3), "warm": (HANDS, 3),
    "melt": (HANDS, 2), "reduce": (WAIT, 8), "thicken": (HANDS, 4), "deglaze": (HANDS, 2),
    "chop": (HANDS, 5), "cut": (HANDS, 5), "slice": (HANDS, 4), "dice": (HANDS, 5),
    "mince": (HANDS, 3), "peel": (HANDS, 5), "grate": (HANDS, 4), "shred": (HANDS, 5),
    "trim": (HANDS, 4), "halve": (HANDS, 2), "quarter": (HANDS, 3), "zest": (HANDS, 2),
    "juice": (HANDS, 2), "crush": (HANDS, 2), "mash": (HANDS, 4), "carve": (HANDS, 5),
    "mix": (HANDS, 3), "stir": (HANDS, 2), "whisk": (HANDS, 3), "combine": (HANDS, 3),
    "beat": (HANDS, 4), "cream": (HANDS, 4), "blend": (HANDS, 3), "puree": (HANDS, 3),
    "process": (HANDS, 3), "pulse": (HANDS, 2), "fold": (HANDS, 2), "knead": (HANDS, 10),
    "toss": (HANDS, 2), "add": (HANDS, 2), "pour": (HANDS, 1), "place": (HANDS, 2),
    "put": (HANDS, 2), "arrange": (HANDS, 3), "spread": (HANDS, 3), "layer": (HANDS, 5),
    "transfer": (HANDS, 2), "return": (HANDS, 1), "remove": (HANDS, 1), "drain": (HANDS, 2),
    "rinse": (HANDS, 2), "strain": (HANDS, 2), "pat": (HANDS, 2), "dry": (HANDS, 2),
    "season": (HANDS, 2), "sprinkle": (HANDS, 1), "rub": (HANDS, 5), "coat": (HANDS, 4),
    "brush": (HANDS, 2), "drizzle": (HANDS, 1), "dredge": (HANDS, 5), "dip": (HANDS, 5),
    "grease": (HANDS, 2), "line": (HANDS, 2), "roll": (HANDS, 8), "shape": (HANDS, 8),
    "form": (HANDS, 8), "divide": (HANDS, 3), "stuff": (HANDS, 8), "fill": (HANDS, 5),
    "assemble": (HANDS, 5), "top": (HANDS, 2), "garnish": (HANDS, 1), "scatter": (HANDS, 1),
    "spoon": (HANDS, 2), "ladle": (HANDS, 2), "scrape": (HANDS, 1), "flip": (HANDS, 1),
    "turn": (HANDS, 1), "cover": (HANDS, 1), "uncover": (HANDS, 1), "wrap": (HANDS, 3),
    "bring": (WAIT, 10), "prepare": (HANDS, 5), "make": (HANDS, 5), "crack": (HANDS, 1),
    "squeeze": (HANDS, 3), "discard": (HANDS, 1), "taste": (HANDS, 1), "adjust": (HANDS, 1),
    "serve": (HANDS, 2), "set": (HANDS, 1), "work": (HANDS, 3), "press": (HANDS, 3),
    "tie": (HANDS, 2), "score": (HANDS, 2), "prick": (HANDS, 1), "dissolve": (HANDS, 2),
    "fluff": (HANDS, 1), "smash": (HANDS, 3), "tear": (HANDS, 2), "thread": (HANDS, 8),
    "scoop": (HANDS, 3), "sift": (HANDS, 2), "load": (HANDS, 1), "spin": (HANDS, 1),
    "clean": (HANDS, 8), "scrub": (HANDS, 3), "wash": (HANDS, 3), "shingle": (HANDS, 10),
    "stretch": (HANDS, 5), "flatten": (HANDS, 3), "separate": (HANDS, 3), "frost": (HANDS, 10),
    "decorate": (HANDS, 10), "pipe": (HANDS, 8), "pit": (HANDS, 5), "dust": (HANDS, 1),
    "baste": (HANDS, 2), "skim": (HANDS, 1), "swirl": (HANDS, 1), "core": (HANDS, 3),
    "break": (HANDS, 2), "wilt": (HANDS, 4), "skewer": (HANDS, 8), "repeat": (HANDS, 5), "plate": (HANDS, 2), "dot": (HANDS, 1),
}  # fmt: skip

# Verbs too vague to name a box when a better one follows ("Add beans and simmer").
VAGUE = {"add", "place", "put", "transfer", "return", "remove", "set", "cover", "uncover",
         "pour", "bring", "turn", "taste", "adjust", "scrape", "make", "work", "stir",
         "discard", "pat"}  # fmt: skip
# Verbs that read well with an ingredient after them: "Chop onion".
TAKES_OBJECT = {"add", "chop", "cut", "slice", "dice", "mince", "peel", "grate", "shred", "trim",
                "halve", "zest", "juice", "crush", "mash", "melt", "heat", "warm", "cook", "saute",
                "sauté", "fry", "sear", "brown", "toast", "drain", "rinse", "soak", "pour",
                "clean", "scrub", "wash", "shingle", "pit", "core", "pat", "whisk", "beat", "caramelize", "marinate"}  # fmt: skip
# Words that look like verbs but are not, judged by the word before them.
NOT_VERB_AFTER = {
    "combine": r"to",  # "pulse to combine"
    "heat": r"(?:medium|high|low|medium-high|medium-low|the|from|to|of|gentle|moderate|residual)",
    "boil": r"(?:a|rolling|full|the|gentle)",
    "simmer": r"(?:a|the|gentle|low|bare)",
    "*": r"(?:the|a|an|each|your|this|that|of|paper|baking|cooking|frying|roasting|per|"
    r"serving|is|are|been|if|with|no|to\s+your|on|in)",
}
# Also nouns or adjectives ("lemon juice", "ice cream", "golden brown"), so these
# only count at the start of a clause.
CLAUSE_ONLY = {"cream", "juice", "brown", "top", "press", "plate", "dry", "line", "dip", "form",
               "score", "stuff", "process", "quarter", "dot", "work", "tie", "shape", "coat",
               "layer", "crack", "warm", "set", "turn", "return", "zest", "fold", "roll",
               "grill", "pit", "core", "clean", "pipe", "dust", "break", "separate", "load", "toast", "slice", "cut", "thread", "steam", "taste"}  # fmt: skip
CLAUSE_START = re.compile(r"(?:^|[,:;(.]|\b(?:and|then|or|to|also|now|next|gently|lightly|evenly|quickly|slowly|carefully|finely|thinly|just|you|well))$")
NOT_VERB_BEFORE = {
    "stand": r"mixer", "rest": r"of\b", "stir": r"fry", "cooking": r"spray",
    "baking": r"(?:sheet|dish|pan|tray|powder|soda)", "roasting": r"(?:pan|tin|dish)",
    "top": r"(?:of|rack|with a lid)", "cream": r"(?:cheese|of)", "juice": r"(?:of|from)",
    "cool": r"(?:water|place|,? dry)", "roast": r"(?:chicken|beef|pork|is|in|on|from)\b", "steam": r"(?:escape|to escape)",
    "dry": r"(?:ingredients|mixture|ingredient|rub|skillet|pan|bowl)", "press": r"cook",
}  # fmt: skip

# "until you're ready to poach" and "see how to clean them" don't ask for it now.
NOT_AN_ORDER = re.compile(r"\b(?:ready|time|easy|easier|enough|able|how) to$")

NUM = r"(?:\d+\s*[½¼¾⅓⅔⅛]|\d+\s+\d/\d|\d+/\d+|\d+(?:\.\d+)?|[½¼¾⅓⅔⅛])"
WORD_NUM = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15,
    "twenty": 20, "thirty": 30, "forty": 40, "forty-five": 45, "sixty": 60,
}  # fmt: skip
NUM_ANY = rf"(?:{NUM}|\b(?:{'|'.join(sorted(WORD_NUM, key=len, reverse=True))})\b)"
UNIT = r"(?:hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?)\b\.?"
TIME = re.compile(
    rf"(?P<low>{NUM_ANY})(?:\s*(?:-|–|—|to|or)\s*(?P<high>{NUM_ANY}))?[\s-]*(?P<unit>{UNIT})"
    rf"(?:\s*(?:and|,)?\s*(?P<extra>{NUM_ANY})\s*(?P<extra_unit>(?:minutes?|mins?|m)\b))?",
    re.I,
)
FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": 0.125}
# A time after one of these is not how long the step takes.
NOT_DURATION_BEFORE = re.compile(
    r"\b(?:every|after|halfway|last|final|first|within|or up to|and up to|for up to|before|"
    r"other|remaining|in advance|ahead)\s+(?:the\s+)?(?:last\s+|first\s+)?(?:about\s+)?$",
    re.I,
)
NOT_DURATION_AFTER = re.compile(r"^\s*(?:before|ahead|in advance)", re.I)
RESTING = re.compile(r"\b(?:rest|cool|stand|sit|chill|refrigerate|marinate|soak|rise)\b", re.I)
TEMP = re.compile(
    r"(\d{3})\s*(?:°|º|˚|degrees?|deg\.?)?\s*(F|C|fahrenheit|celsius)\b|(\d{3})\s*(?:°|º|˚|degrees?)",
    re.I,
)
PARALLEL = re.compile(
    r"^(?:in the )?(?:meanwhile|meantime|at the same time)\b[,:]?\s*(?:while\b[^,]*,\s*)?"
    r"|^(?:while|as)\s+[^,]{3,70},\s*(?:you can\s+)?",
    re.I,
)
STORAGE = re.compile(
    r"\b(?:store|leftovers?|keeps? (?:for|in|well)|airtight|make[- ]ahead|up to \d+ (?:days|months|weeks))\b",
    re.I,
)
NUMBERING = re.compile(r"^\s*(?:step\s*\d+\s*[:.)-]?|\d+\s*[.):]\s*|\(\d+\)|[-*•▢☐□–]\s)\s*", re.I)
SERVE_ONLY = re.compile(r"^(?:to serve\b|serve\b|enjoy\b|dig in\b)", re.I)

MEANWHILE_IT = re.compile(r"\bwhile\b.{3,50}\b(?:is|are)\s+(?:bak|cook|simmer|rest|ris|boil|chill|cool|roast|fry)\w*ing\b", re.I)
ON_THE_STOVE = {"cook", "saute", "sauté", "fry", "stir-fry", "sear", "brown", "toast", "wilt", "caramelize", "melt"}

ADDED_PREHEAT = re.compile(r"Heat the oven to \d+°F(?:, with the steel or stone inside)?\.")

DRY = {"flour", "sugar", "powder", "soda", "salt", "cocoa", "cinnamon", "nutmeg", "oats",
       "cornstarch", "cornmeal", "ginger", "cloves", "allspice", "yeast", "starch",
       "paprika", "cumin", "pepper"}  # fmt: skip
WET = {"milk", "buttermilk", "egg", "oil", "butter", "vanilla", "extract", "water", "yogurt",
       "honey", "syrup", "cream", "juice", "vinegar", "sauce", "broth", "stock"}  # fmt: skip
CUTTING = {
    "chopped": "chop", "minced": "mince", "diced": "dice", "sliced": "slice",
    "grated": "grate", "peeled": "peel", "cubed": "cube", "shredded": "shred",
    "zested": "zest", "juiced": "juice", "crushed": "crush", "julienned": "julienne",
    "halved": "halve", "quartered": "quarter", "trimmed": "trim", "cut": "cut",
}  # fmt: skip
# Words that say little about which ingredient is meant.
GENERIC = {"fresh", "large", "small", "medium", "whole", "ground", "dried", "extra", "virgin",
           "kosher", "sea", "black", "white", "red", "green", "yellow", "all-purpose", "plain",
           "unsalted", "salted", "low-sodium", "boneless", "skinless", "raw", "ripe", "hot",
           "cold", "warm", "boiling", "frozen", "canned", "of", "and", "or", "the", "a", "fine",
           "light", "dark", "heavy", "sweet", "powder", "sauce", "seed", "leaf", "piece",
           "juice", "extract", "paste", "stock", "broth", "granulated", "freshly", "finely",
           "coarse", "breast", "thigh", "bone-in", "skin-on", "long", "grain"}  # fmt: skip
# These are fine as the last word of a name even though they are generic elsewhere.
HEADS = {"sauce", "juice", "extract", "paste", "stock", "broth", "breast", "thigh", "powder"}


def _number(text: str) -> float:
    text = text.strip().lower()
    if text in WORD_NUM:
        return WORD_NUM[text]
    total = 0.0
    for part in re.findall(r"\d+/\d+|\d+(?:\.\d+)?|[½¼¾⅓⅔⅛]", text):
        if "/" in part:
            top, bottom = part.split("/")
            total += float(top) / float(bottom) if float(bottom) else 0
        else:
            total += FRACTIONS.get(part) or float(part)
    return total


def _to_minutes(value: float, unit: str) -> float:
    unit = unit.lower()
    if unit.startswith("h"):
        return value * 60
    return value / 60 if unit.startswith("s") else value


def find_minutes(text: str) -> tuple[int | None, int]:
    """Return (minutes, position of the time). Ranges use the longer time."""
    prepared = re.sub(r"\bhalf an hour\b", "30 minutes", text, flags=re.I)
    prepared = re.sub(r"(\d)\s*(?:,\s*)?(?:and |or |but )?(?:up to|no more than)\s+(\d+)(?=\s*(?:hour|hr|min))", r"\1 to \2", prepared, flags=re.I)
    prepared = re.sub(r"\ban hour and a half\b", "90 minutes", prepared, flags=re.I)
    longest, added, position, ended = 0.0, 0.0, -1, 0
    for match in TIME.finditer(prepared):
        before, after = prepared[: match.start()], prepared[match.end() :]
        if NOT_DURATION_BEFORE.search(before):
            continue
        # "30 minutes before serving" is a deadline; "rest 10 minutes before slicing" is not.
        if NOT_DURATION_AFTER.match(after) and not RESTING.search(before):
            continue
        # "1 hour, or overnight (or 6 hours)": the first choice counts.
        if position >= 0 and re.search(r"\bor\s+(?:for\s+)?$", before, re.I):
            continue
        low, high = _number(match["low"]), _number(match["high"] or match["low"])
        # "4 to 24 hours" is a window you may use, not a cooking time.
        minutes = _to_minutes(low if high >= 3 * low else high, match["unit"])
        if match["extra"]:
            minutes += _number(match["extra"])
        if re.match(r"\s*(?:per|on each|each|a)\s+side|\s*on (?:both|each) sides?", after, re.I):
            minutes *= 2
        if position >= 0 and (
            re.search(r"\bthen\b", prepared[ended : match.start()], re.I) or
            re.match(r"\s*(?:more|longer|additional)\b", after, re.I)
            or re.search(r"\b(?:another|additional)\s+(?:about\s+)?$", before, re.I)
        ):
            added += minutes
        else:
            longest = max(longest, minutes)
        if position < 0:
            position = match.start()
        ended = match.end()
    if position < 0 and (night := re.search(r"\bovernight\b", prepared, re.I)):
        return 480, night.start()
    if position < 0 or not longest:
        return None, -1
    return max(1, round(longest + added)), position


def find_oven_temp(text: str) -> int | None:
    """Return the oven temperature in °F, ignoring food and oil temperatures."""
    if re.search(r"\boil (?:to|reaches|registers)\b|thermometer reads|internal", text, re.I):
        text = re.split(r"\boil (?:to|reaches)|thermometer|internal", text, flags=re.I)[0]
    found = []
    for match in TEMP.finditer(text):
        value = int(match[1] or match[3])
        if (match[2] or "f").lower().startswith("c"):
            if 100 <= value <= 290:
                found.append((1, round((value * 9 / 5 + 32) / 25) * 25))
        elif 200 <= value <= 550:
            found.append((0, value))
        elif not match[2] and 100 <= value < 200:
            continue
    return min(found)[1] if found else None


def _verbs(text: str) -> list[tuple[int, str]]:
    """Cooking verbs in the text, in order, skipping words used as nouns."""
    lower, found = text.lower(), []
    for match in re.finditer(r"[a-zé]+(?:-[a-z]+)?", lower):
        word = match.group()
        base = word if word in VERBS else None
        if base is None and word.endswith("ing") and re.search(r"\b(?:keep|continue|start|begin)\s+$", lower[: match.start()]):
            base = next((v for v in (word[:-3], word[:-3] + "e", word[:-4]) if v in VERBS), None)
        if base is None:
            continue
        before, after = lower[: match.start()].rstrip(" "), lower[match.end() :].lstrip(" ")
        blocked = NOT_VERB_AFTER.get(base)
        if blocked and re.search(rf"\b{blocked}$", before):
            continue
        if NOT_AN_ORDER.search(before):
            continue
        if re.search(rf"\b{NOT_VERB_AFTER['*']}$", before):
            continue
        if base in CLAUSE_ONLY and not CLAUSE_START.search(before):
            continue
        if base in NOT_VERB_BEFORE and re.match(NOT_VERB_BEFORE[base], after):
            continue
        found.append((match.start(), base))
    return found


def _sentences(line: str) -> list[str]:
    line = re.sub(r"\b(approx|min|mins|hr|hrs|oz|lb|lbs|tbsp|tsp|deg|no)\.", r"\1", line, flags=re.I)
    parts = re.split(r"(?<=[.!?;])\s+(?=[A-Z(])|;\s+", line)
    result = []
    for part in parts:
        # "Sauté 5 minutes, then add stock and simmer 20 minutes" is two steps.
        pieces = re.split(r",?\s+(?:and\s+)?then,?\s+|,\s+and\s+(?=(?:bake|roast|simmer|chill|refrigerate|let)\b)", part)
        merged = pieces[:1]
        for piece in pieces[1:]:
            if _verbs(piece[:40]) and _verbs(merged[-1]):
                merged[-1] = merged[-1].rstrip(" ,") + "."
                merged.append(piece[0].upper() + piece[1:])
            else:
                merged[-1] += ", then " + piece
        result += merged
    # A bracketed remark, or "(See note.)", belongs to the sentence before it.
    joined: list[str] = []
    for part in (p.strip() for p in result):
        if part and joined and part.startswith("("):
            joined[-1] += " " + part
        elif part:
            joined.append(part)
    return joined


def _classify(text: str) -> dict:
    minutes, position = find_minutes(text)
    verbs = _verbs(text)
    kinds = [v for _, v in verbs]
    heats_pan = re.search(r"\bpreheat\b[^.]*\b(?:oil|butter|skillet|pan|pot|griddle|grill|wok)\b", text, re.I) and not re.search(r"\boven\b", text, re.I)
    if heats_pan and position < 0:
        return {"verb": "heat", "kind": HANDS, "minutes": 3, "estimated": True, "preheat": False}
    if "preheat" in kinds and not heats_pan or re.search(r"\bheat (?:the |your )?(?:oven|broiler)\b", text, re.I):
        # The rest of the sentence ("and line a tray") rarely changes the time.
        return {
            "verb": "preheat", "kind": OVEN, "minutes": minutes or 15,
            "estimated": minutes is None, "preheat": True,
        }  # fmt: skip
    verb = None
    if position >= 0:
        # The verb closest before the time is the one being timed.
        before = [v for at, v in verbs if at < position]
        strong = [v for v in before if v not in VAGUE]
        verb = (strong or before or kinds or [None])[-1 if (strong or before) else 0]
    elif verbs:
        slow = [v for v in kinds if VERBS[v][0] != HANDS and v not in VAGUE]
        strong = [v for v in kinds if v not in VAGUE]
        verb = (slow or strong or kinds)[0]
        if verb == "reduce" and re.search(r"\breduce (?:the )?(?:heat|oven|temperature)", text, re.I):
            verb = next((v for v in kinds if v != "reduce" and v not in VAGUE), "adjust")
    boil = re.search(r"\bbring\b.*\b(boil|simmer)\b", text, re.I)
    if boil and (verb in (None, "bring", "stir", "add") or position < 0 and verb not in ("simmer",)):
        verb = "bring"
    kind, guess = VERBS.get(verb, (HANDS, 3))
    in_oven = re.search(r"\b(?:in|into|to) (?:the )?(?:\w+ )?oven\b", text, re.I)
    if in_oven and kind != WAIT and (minutes or 0) > 3 and not re.search(r"\bremove\b", text, re.I):
        kind = OVEN
    if verb == "roast" and re.search(r"\b(?:skillet|saucepan|grill)\b", text, re.I) and not in_oven:
        kind = HANDS
    if verb == "cook" and minutes and (
        minutes >= 20 or re.search(r"\b(?:cover(?:ed)?|slow cooker|pressure|package|al dente|crock)\b", text, re.I)
    ):
        kind = WAIT
    if verb == "cook" and not minutes and re.search(r"\bpackage\b", text, re.I):
        kind, guess = WAIT, 15
    if kind == WAIT and re.search(r"stirring (?:constantly|continuously|often|frequently)", text, re.I) and (minutes or guess) <= 30:
        kind = HANDS
    if verb is None and re.search(r"\blet (?:it|them|the)?\b|\bset aside\b", text, re.I) and minutes:
        verb, kind = "rest", WAIT
    if verb == "set" and minutes and kind == HANDS:
        verb, kind = "rest", WAIT
    return {"verb": verb, "kind": kind, "minutes": minutes or guess, "estimated": minutes is None, "preheat": False}


def _singular(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("ves") and word not in ("olives", "cloves", "chives", "endives"):
        return word[:-3] + "f"
    if re.search(r"(?:toes|shes|ches|sses|xes)$", word):
        return word[:-2]
    return word[:-1] if word.endswith("s") and not word.endswith(("ss", "us")) else word


# Short names used in instructions, and spellings that vary.
SAME_WORD = {"mayo": "mayonnaise", "parm": "parmesan", "chile": "chili", "chilli": "chili",
             "yoghurt": "yogurt", "garbanzo": "chickpea", "chickpeas": "chickpea",
             "veg": "vegetable", "veggie": "vegetable"}  # fmt: skip


def _words(text: str) -> list[str]:
    return [SAME_WORD.get(_singular(w), _singular(w)) for w in re.findall(r"[a-zéñû]+(?:-[a-zé]+)*", text.lower())]


def _keys(name: str) -> list[tuple[str, ...]]:
    """Ways a recipe may refer to an ingredient, most specific first."""
    words = _words(name)
    if not words:
        return []
    keys = [tuple(words[i:]) for i in range(len(words))]
    keys = [k for k in keys if len(k) > 1 or k[0] not in GENERIC or k[0] in HEADS]
    # "chicken thighs" is often just "chicken"; "parsley leaves" just "parsley".
    keys += [(w,) for w in words[:-1] if w not in GENERIC and (w,) not in keys]
    return keys


def _find(words: list, key: tuple[str, ...]) -> int:
    size = len(key)
    return next((i for i in range(len(words) - size + 1) if tuple(words[i : i + size]) == key), -1)


def match_ingredients(texts: list[str], ingredients: list[dict], *, own: bool = False, groups: bool = True) -> list[list[str]]:
    """For each text, the ids of the ingredients first used there.

    `own` means the ingredients belong to just these texts, so "add ingredients"
    takes them all. `groups` allows phrases such as "the dry ingredients".
    """
    used: list[list[str]] = [[] for _ in texts]
    words = [_words(t) for t in texts]
    entries = []
    for item in ingredients:
        for name in item.get("names") or [item["name"]]:
            entries.append((item, _keys(name)))
    # Longest names first, blanking what they match, so "chicken broth" is never
    # taken for "chicken".
    # A word two ingredients share ("cheese") says less than one that only fits one.
    shared = Counter(w for _, keys in entries for w in {k[0] for k in keys if len(k) == 1})
    names = [tuple(_words(" ".join(item.get("names") or [item["name"]]))) for item, _ in entries]
    twins: dict[int, list[int]] = {}  # the same ingredient listed more than once
    for n, name in enumerate(names):
        twins.setdefault(names.index(name), []).append(n)
    queue = sorted(
        (
            (len(key), -rank - (10 if len(key) == 1 and shared[key[0]] > len(twins[n]) else 0), n, key)
            for n, (_, keys) in enumerate(entries)
            if n in twins
            for rank, key in enumerate(keys)
        ),
        key=lambda q: (-q[0], -q[1], q[2]),
    )
    where: dict[int, list[int]] = {}
    for size, _, n, key in queue:
        if n in where:
            continue
        if key == ("pepper",) and "bell" not in entries[n][0]["name"].lower():
            # Black pepper is never "peppers".
            hits = [i for i, t in enumerate(texts) if re.search(r"\bpepper\b", t, re.I) and _find(words[i], key) >= 0]
        else:
            hits = [i for i, w in enumerate(words) if _find(w, key) >= 0]
        if not hits:
            continue
        # Salt listed twice: the first line goes to its first mention, the second to the next.
        for turn, twin in enumerate(twins[n]):
            where[twin] = hits[min(turn, len(hits) - 1) :] if len(twins[n]) > 1 else hits
        # Two ingredients that share a name ("oil") both keep the match.
        if size > 1:
            for i in hits:
                while (at := _find(words[i], key)) >= 0:
                    words[i][at : at + size] = [None] * size
    first: dict[str, int] = {}
    for n, hits in where.items():
        item = entries[n][0]
        first[item["id"]] = min(hits[0], first.get(item["id"], hits[0]))
        if len(hits) > 1:
            again = re.compile(r"\b(?:remaining|reserved|rest of|other half)\b", re.I)
            for i in hits[1:]:
                if ("divided" in item["raw"].lower() or again.search(texts[i])) and item["id"] not in used[i]:
                    used[i].append(item["id"])
    for ident, i in first.items():
        if ident not in used[i]:
            used[i].append(ident)

    def leftovers():
        return [x for x in ingredients if x["id"] not in first]

    def claim(items, i):
        for item in items:
            first[item["id"]] = i
            used[i].append(item["id"])

    for i, text in enumerate(texts if groups else []):
        lower = text.lower()
        if own and re.search(r"\b(?:add|mix|combine|place|put) (?:all )?(?:of )?(?:the )?ingredients\b", lower):
            for item in ingredients:
                if first.get(item["id"], len(texts)) > i:
                    for ids in used:
                        if item["id"] in ids:
                            ids.remove(item["id"])
                    claim([item], i)
        for section in {x["section"] for x in leftovers() if x.get("section")}:
            key = _singular(section.split()[-1])
            if re.search(rf"\b{re.escape(key)}s? ingredients|ingredients for (?:the )?{re.escape(key)}", lower):
                claim([x for x in leftovers() if x.get("section") == section], i)
        for label, group in (("dry", DRY), ("wet", WET)):
            if re.search(rf"\b{label} ingredients\b", lower):
                claim([x for x in leftovers() if set(_words(x["name"])) & group], i)
        if re.search(r"\b(?:add|mix|combine|place|put) (?:the )?ingredients\b|\b(?:all|remaining|rest of) (?:of )?(?:the )?(?:\w+ )?ingredients\b|\bcombine (?:the )?ingredients\b|\beverything\b", lower):
            claim(leftovers(), i)
        if re.search(r"\bseason(?:ing)?\b", lower):
            claim([x for x in leftovers() if set(_words(x["name"])) & {"salt", "pepper", "seasoning"}], i)
    order = {x["id"]: n for n, x in enumerate(ingredients)}
    return [sorted(u, key=order.get) for u in used]


# Where the thing being cooked stops: "Slice potatoes | thinly", "Grease the dish | with butter".
OBJECT_ENDS = {"in", "into", "on", "onto", "with", "until", "to", "for", "from", "over", "at", "by", "using", "then",
               "while", "if", "so", "as", "all", "both", "well", "again", "once", "together", "through", "when", "that",
               "is", "are", "about", "along", "under", "between", "per", "every", "just", "side", "down", "up", "out", "off",
               "aside", "around", "before", "after", "against", "lengthwise", "crosswise", "very", "overnight"}  # fmt: skip
OBJECT_SKIPS = {"the", "a", "an", "each", "your", "any", "some", "of", "remaining", "rest", "half", "excess", "fresh", "large",
                "small", "whole", "hot", "warm", "cold", "raw", "dry", "more", "other", "entire",
                "one", "two", "three", "four", "six", "eight"}  # fmt: skip
NO_OBJECT = {"ingredient", "it", "them", "everything", "this", "these", "they", "minute", "hour", "time", "heat", "high", "low",
             "medium", "covered", "uncovered", "slightly", "thing", "constantly", "you", "need", "occasionally"}  # fmt: skip


def _object(verb: str, text: str) -> str:
    """What the verb is done to, in the recipe's words: "out pitas", "baking dish". "" if unclear."""
    found = re.search(rf"\b{verb}\s+(?P<way>(?:out|off|up)\s+)?(?:as much\s+)?(?P<rest>[^.;:()]*)", text, re.I)
    if not found:
        return ""
    words: list[str] = []
    tokens = re.findall(r"[^\s,]+|,", found["rest"].lower())
    for n, token in enumerate(tokens):
        if token in (",", "and", "or", "&"):
            following = tokens[n + 1] if n + 1 < len(tokens) else ""
            if following not in VERBS:
                return ""  # "Mix butter and garlic": naming one of them would mislead
            break
        if token in OBJECT_ENDS:
            break
        if words and token.endswith(("ly", "ing")):
            break
        if token in OBJECT_SKIPS or token.endswith(("ed", "ly")) or re.search(r"[\d½¼¾⅓⅔⅛]", token):
            continue
        words.append(token)
    if not words or any(_singular(w) in NO_OBJECT for w in words):
        return ""
    name = " ".join(words[-2:])
    return (found["way"] or "") + (name if len(name) <= 20 else words[-1])


def _title(step: dict, by_id: dict) -> str:
    verb, text = step["verb"], step["text"]
    if step["preheat"]:
        return "Heat oven"
    if re.search(r"\bkeep (?:\w+ )?warm\b", text, re.I) and verb in VAGUE:
        return "Keep warm"
    # "To poach the artichokes, bring a pan of water to a boil" says what the step is for.
    aim = re.match(r"to (?P<verb>[a-zé-]+)\s[^,.]*,", text, re.I)
    if aim and aim["verb"].lower() in VERBS and (thing := _object(aim["verb"], aim.group().rstrip(","))):
        return f"{aim['verb'].capitalize()} {thing}"
    if verb == "bring":
        return "Bring to a simmer" if re.search(r"\bto a (?:\w+ )?simmer", text, re.I) else "Bring to a boil"
    if verb is None:
        words = text.split()
        return " ".join(words[:3]).rstrip(".,;:") if words else "Step"
    label = "Sauté" if verb == "saute" else verb.capitalize()
    if verb == "repeat":
        return label
    if thing := _object(verb, text):
        return f"{label} {thing}"
    if verb in TAKES_OBJECT:
        names = [by_id[i]["names"][0].lower() for i in step["ingredients"]]
        if verb in ON_THE_STOVE - {"melt"}:  # oil and salt go in with whatever is really being cooked
            names = [n for n in names if not set(_words(n)) & {"oil", "salt", "pepper", "butter", "water"} or "bell" in n]
        names = [" ".join(w for w in n.split() if w not in OBJECT_SKIPS) or n for n in names]
        if len(names) == 1:
            label += " " + (names[0] if len(names[0]) <= 14 else names[0].split()[-1])
        elif len(names) == 2 and len(" and ".join(names)) <= 22:
            label += " " + " and ".join(names)
    return label


ORDINALS = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth"]


def _tell_apart(steps: list[dict], by_id: dict) -> None:
    """Steps of one part that share a name get different ones."""
    groups: dict[tuple, list[dict]] = {}
    for step in steps:
        groups.setdefault((step["part"], step["title"]), []).append(step)
    for (_, title), same in groups.items():
        if len(same) < 2:
            continue
        ways = ["uncovered" if re.search(r"\buncover", s["text"], re.I) else "covered" if re.search(r"\bcover", s["text"], re.I) else "" for s in same]
        # "Cook chicken thighs", when what goes in first is different each time.
        main = [next((by_id[i]["names"][0].lower() for i in s["ingredients"] if not set(_words(by_id[i]["name"])) & (DRY | WET)), "") for s in same]
        if title.lower() in ON_THE_STOVE and all(main) and len(set(main)) == len(main):
            for step, name in zip(same, main):
                step["title"] = f"{title} {name if len(name) <= 20 else ' '.join(name.split()[-2:])}"
            continue
        for n, step in enumerate(same):
            if title in ("Rise", "Rest", "Proof", "Chill") and n < len(ORDINALS):
                step["title"] = f"{ORDINALS[n]} {title.lower()}"
            elif all(ways) and len(set(ways)) == len(ways):
                step["title"] = f"{title} {ways[n]}"
            else:
                step["title"] = f"{title} ({n + 1} of {len(same)})"


def _count_batches(steps: list[dict]) -> None:
    """Six pitas baked one after another take six times as long as one."""
    for number, step in enumerate(steps):
        if step["estimated"] or not re.search(r"\bone (?:at a time|by one)\b|\bthe next \w+ while\b", step["text"], re.I):
            continue
        before = " ".join(s["text"] for s in steps[:number] if s["part"] == step["part"])
        made = re.findall(rf"\binto (\d+|{'|'.join(WORD_NUM)})\b[^.]{{0,30}}\b(?:pieces|balls|portions|rounds)\b", before, re.I)
        count = int(_number(made[-1])) if made else 1
        if 2 <= count <= 24:
            step["text"] += f" (About {step['minutes']} min each, {count} in all.)"
            step["minutes"] *= count
            step["estimated"] = True


def _prep_step(ingredients: list[dict], texts: list[str]) -> dict | None:
    """Recipes hide knife work in the ingredient list ("1 onion, diced")."""
    everything = " ".join(texts).lower()
    jobs, ids = [], []
    for item in ingredients:
        # A grocery you buy ready prepared has no comma: "1 can crushed tomatoes".
        if item["size"] or any(a["unit"] in ("can", "jar", "package", "bag") for a in item["amounts"]):
            continue
        verbs = [CUTTING[w] for w in re.findall(r"[a-z]+", item["prep"].lower()) if w in CUTTING]
        verbs = [v for v in verbs if not re.search(rf"\b{v}\b[^.]*\b{re.escape(_words(item['name'])[-1] if _words(item['name']) else '')}", everything)]
        if verbs:
            jobs.append(f"{verbs[-1]} {item['name'].lower()}")
            ids.append(item["id"])
    if not jobs:
        return None
    text = ", ".join(jobs)
    return {
        "text": text[0].upper() + text[1:] + ".", "verb": "prep", "kind": HANDS,
        "minutes": min(25, 1 + 2 * len(jobs)), "estimated": True, "preheat": False,
        "line": -1, "parallel": False, "title": "Prep", "ingredients": ids,
    }  # fmt: skip


def _section_key(text: str) -> str:
    words = [w for w in _words(text) if w not in ("for", "the", "to", "make", "a", "and", "of")]
    return " ".join(words)


def _is_heading(line: str) -> bool:
    """"Make the Filling" or "TO BAKE" on its own line is a heading, not a step."""
    if line.endswith(":"):
        return len(line) <= 42
    words = line.split()
    return len(words) <= 5 and line[-1] not in ".!)" and words[-1][0].isupper() and not find_minutes(line)[0]


def _match_by_part(drafts: list[dict], ingredients: list[dict], parts: set[str]) -> list[list[str]]:
    """Match each part of the recipe with its own ingredients, then try what is left anywhere."""
    used: list[list[str]] = [[] for _ in drafts]
    for part in {d["part"] for d in drafts}:
        where = [n for n, d in enumerate(drafts) if d["part"] == part]
        own = [x for x in ingredients if (_section_key(x["section"]) if _section_key(x["section"]) in parts else "") == part]
        for n, found in zip(where, match_ingredients([drafts[n]["text"] for n in where], own, own=bool(part))):
            used[n] = found
    done = {i for u in used for i in u}
    rest = [x for x in ingredients if x["id"] not in done]
    if len(parts) and rest:
        for n, found in enumerate(match_ingredients([d["text"] for d in drafts], rest, groups=False)):
            used[n] += found
    return used


def parse_steps(text: str, ingredients: list[dict]) -> list[dict]:
    drafts: list[dict] = []
    text = text.replace("℉", "°F").replace("℃", "°C")
    sections = {_section_key(x["section"]) for x in ingredients if x.get("section")}
    part, parts, names = "", set(), {"": ""}
    for number, raw in enumerate(text.splitlines()):
        line = NUMBERING.sub("", raw).strip()
        if not line or re.fullmatch(r"(?:(?:instructions|directions|method|preparation|steps?)\b.{0,3}|\d+)", line, re.I):
            continue
        if re.match(r"\*[A-Za-z]", line):  # a footnote
            continue
        if _is_heading(line):
            key = _section_key(line)
            if key in sections:
                part = key
                parts.add(key)
                names[part] = re.sub(r"^(?:for|to make|make)\s+(?:the\s+)?", "", line.rstrip(": "), flags=re.I).capitalize()
            elif part:
                part = ""  # "Assembly" brings the parts together again
            continue
        for sentence in _sentences(line):
            parallel = PARALLEL.match(sentence)
            # "While whisking, add the oil" is not a second job.
            if parallel and re.match(r"(?:while|as)\s+\w+ing\b", sentence, re.I):
                parallel = None
            body = sentence[parallel.end() :] if parallel else sentence
            info = _classify(body)
            is_note = bool(STORAGE.search(body)) or (info["verb"] is None and info["estimated"])
            is_serve = bool(SERVE_ONLY.match(body))
            draft = {**info, "text": sentence, "line": number, "parallel": bool(parallel), "note": is_note, "serve": is_serve, "part": part}
            drafts.append(draft)

    uses = _match_by_part(drafts, ingredients, parts)
    steps: list[dict] = []
    for draft, used in zip(drafts, uses):
        draft["ingredients"] = used
        last = steps[-1] if steps and steps[-1]["part"] == draft["part"] else None
        absorb = last and not (last["preheat"] and used) and (draft["note"] or draft["serve"]) and (not used or draft["note"] and draft["verb"] is None)
        both_hands = last and not draft["parallel"] and draft["kind"] == last["kind"] == HANDS and not draft["preheat"]
        same_line = last and last["line"] == draft["line"]
        # Short untimed jobs written together become one box.
        quick = both_hands and same_line and draft["estimated"] and last["estimated"]
        # "Add everything to the mixer. Mix for 2 minutes." is one job too.
        loaded = both_hands and same_line and not draft["estimated"] and draft["minutes"] < 10 and last["estimated"] and last["verb"] in VAGUE | {None, "heat", "combine"}
        # "Repeat until the potatoes are used up", or going on with the same job in the next line.
        repeat = last and draft["verb"] == "repeat" and draft["estimated"] and not used and not last["preheat"]
        again = both_hands and draft["verb"] == last["verb"] is not None and draft["minutes"] < 10 and not used
        # "Taste for seasoning."
        tiny = both_hands and draft["estimated"] and draft["minutes"] <= 1 and not used
        # "Roll out the next one while this one is baking."
        aside = last and same_line and draft["estimated"] and not used and not draft["parallel"] and last["kind"] != HANDS and MEANWHILE_IT.search(draft["text"])
        # "Reduce heat to low." or "Flip." has no life of its own.
        trailing = last and draft["estimated"] and not used and draft["verb"] in VAGUE - {"bring"} and same_line and not draft["parallel"] and not last["preheat"]
        if absorb or aside or trailing and not (loaded or again):
            last["text"] += " " + draft["text"]
            last["ingredients"] += [i for i in used if i not in last["ingredients"]]
        elif quick or loaded or repeat or again or tiny:
            last["text"] += " " + draft["text"]
            last["ingredients"] += [i for i in used if i not in last["ingredients"]]
            more = last["minutes"] if repeat and not last["estimated"] else draft["minutes"]
            guessed = last["estimated"] and draft["estimated"]
            last["minutes"] = min(20, last["minutes"] + more) if guessed else last["minutes"] + more
            last["estimated"] = last["estimated"] or draft["estimated"]
            strong = draft["verb"] not in VAGUE | {None, "repeat"}
            better = strong and len(used) >= len(last["ingredients"]) - len(used)
            if last["verb"] in VAGUE | {None, "heat"} and (better or loaded) or last["verb"] in ("heat", "combine") and (loaded or draft["verb"] in ON_THE_STOVE):
                last["verb"] = draft["verb"] or last["verb"]
        elif not steps and draft["note"] and not used:
            continue
        else:
            steps.append(draft)

    by_id = {x["id"]: x for x in ingredients}
    temp = None
    for step in steps:
        found = find_oven_temp(step["text"]) if step["kind"] == OVEN or re.search(r"\boven\b", step["text"], re.I) else None
        temp = found or temp
        step["temp"] = temp if step["kind"] == OVEN and step["verb"] != "broil" else None
        step["title"] = _title(step, by_id)
    _count_batches(steps)

    steps = _add_unwritten(steps, ingredients, parts)
    for number, step in enumerate(steps):
        step["id"] = f"s{number + 1}"
    _connect_parts(steps)
    _tell_apart(steps, by_id)
    for step in steps:
        step["part"] = names[step["part"]]
    keep = ("id", "part", "title", "text", "kind", "minutes", "estimated", "temp", "preheat", "ingredients", "feeds")
    return [{k: s[k] for k in keep} for s in steps]


def instructions_from(steps: list[dict], ingredients: list[dict]) -> str:
    """The text a recipe's saved steps were read from, for reading it again.

    Jobs the app added are left out, since it will add them again. Headings aren't
    saved, so they are worked out from which section the ingredients came from.
    """
    sections = {x["id"]: x.get("section", "") for x in ingredients}
    written = [s for s in steps if s["text"].strip() and not (s["estimated"] and (s["title"] == "Prep" or ADDED_PREHEAT.fullmatch(s["text"])))]
    chains: list[list[dict]] = []
    joined = False  # whether the step before leads to this one
    for n, step in enumerate(written):
        if not joined:
            chains.append([])
        chains[-1].append(step)
        joined = step["preheat"] or n + 1 < len(written) and step["feeds"] == written[n + 1]["id"]
    lines, now = [], ""
    for chain in chains:
        used = {sections.get(i, "") for s in chain for i in s["ingredients"]}
        section = used.pop() if len(used) == 1 else now if not used else ""
        if section != now:
            lines.append(f"{section or 'To finish'}:")
            now = section
        lines += [s["text"].replace("\n", " ").strip() for s in chain]
    return "\n".join(lines)


def keep_times(new: list[dict], old: list[dict]) -> None:
    """Steps that read the same as before keep the times that were set for them."""
    set_before = {s["text"]: s for s in old if not s["estimated"]}
    for step in new:
        if before := set_before.get(step["text"]):
            step["minutes"], step["estimated"] = before["minutes"], False


def _add_unwritten(steps: list[dict], ingredients: list[dict], parts: set[str]) -> list[dict]:
    """Add the jobs recipes leave out: knife work, and heating the oven."""
    result = []
    for part in dict.fromkeys(s["part"] for s in steps):
        own = [s for s in steps if s["part"] == part]
        ids = {i for s in own for i in s["ingredients"]}
        prep = _prep_step([x for x in ingredients if x["id"] in ids], [s["text"] for s in own])
        if prep:
            own.insert(0, {**prep, "temp": None, "part": part})
        bake = next((n for n, s in enumerate(own) if s["kind"] == OVEN and s["temp"] and not s["preheat"]), None)
        if bake is not None and not any(s["preheat"] for s in own[:bake]):
            stone = re.search(r"\b(?:steel|stone)\b", own[bake]["text"], re.I)
            own.insert(bake, {
                "text": f"Heat the oven to {own[bake]['temp']}°F{', with the steel or stone inside' if stone else ''}.",
                "title": "Heat oven", "verb": "preheat", "kind": OVEN, "minutes": 45 if stone else 15, "estimated": True,
                "preheat": True, "temp": own[bake]["temp"], "ingredients": [], "line": own[bake]["line"], "parallel": False, "part": part,
            })  # fmt: skip
        result += own
    return result


def _connect_parts(steps: list[dict]) -> None:
    """Chain each part by itself, then send its last step to whatever uses it."""
    names = list(dict.fromkeys(s["part"] for s in steps))
    for place, part in enumerate(names):
        own = [s for s in steps if s["part"] == part]
        _connect(own)
        later = [s for s in steps if names.index(s["part"]) > place]
        if not part or not later:
            continue
        word = part.split()[-1]
        target = next((s for s in later if word in _words(s["text"])), None)
        target = target or next((s for s in later if not s["part"] and not s["preheat"]), None)
        if target:
            for step in own:
                step["feeds"] = step["feeds"] or target["id"]


def _connect(steps: list[dict]) -> None:
    """Decide which step each step of one part feeds."""
    waiting: list[dict] = []  # finished branches that the next shared step picks up
    tail: dict | None = None
    branch_line = None
    for number, step in enumerate(steps):
        step["feeds"] = None
        if step["preheat"]:
            target = next((s for s in steps[number + 1 :] if s["kind"] == OVEN and not s["preheat"]), None)
            if target:
                step["feeds"] = target["id"]
                continue
            step["preheat"] = False
        if step["parallel"] and tail:
            waiting.append(tail)
            tail, branch_line = None, step["line"]
        elif branch_line is not None and step["line"] != branch_line:
            for other in waiting:
                other["feeds"] = step["id"]
            waiting, branch_line = [], None
        if tail:
            tail["feeds"] = step["id"]
        tail = step
