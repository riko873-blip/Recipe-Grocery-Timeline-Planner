"""Turn pasted ingredient lines into amounts, units and names."""

import re
from functools import lru_cache

UNITS = {
    "teaspoon": "tsp", "tablespoon": "tbsp", "cup": "cup", "pint": "pint",
    "quart": "quart", "gallon": "gallon", "fluid_ounce": "fl oz",
    "ounce": "oz", "pound": "lb", "gram": "g", "kilogram": "kg",
    "milliliter": "ml", "millilitre": "ml", "liter": "l", "litre": "l",
    "centiliter": "cl", "deciliter": "dl",
}  # fmt: skip

BULLET = re.compile(r"^\s*(?:[-*•▢☐□◦‣–]|\[\s?\]|\d+[.)]\s(?=\D))\s*")
HEADING = re.compile(r"^(?:for (?:the )?)?(?P<name>[^,\d]{2,40}):$", re.I)


def _unit(unit) -> str:
    text = str(unit or "").strip().lower()
    key = text.replace(" ", "_")
    if key in UNITS:
        return UNITS[key]
    # Other units ("cloves", "cans") keep their own word, in the singular.
    if text.endswith("ches") or text.endswith("shes"):
        return text[:-2]
    if text == "leaves":
        return "leaf"
    return text[:-1] if text.endswith("s") and not text.endswith("ss") else text


def _amount(amount) -> dict | None:
    if not hasattr(amount, "quantity") or isinstance(amount.quantity, str):
        return None
    low, high = float(amount.quantity), float(amount.quantity_max)
    return {"qty": low, "max": high if high > low else None, "unit": _unit(amount.unit)}


@lru_cache(maxsize=1)
def _parser():
    # Loaded on first use: the model takes about a second and 100 MB.
    from ingredient_parser import parse_ingredient

    return parse_ingredient


def parse_line(line: str) -> dict:
    raw = re.sub(r"\s+", " ", line).strip()
    parsed = _parser()(raw)
    names = [n.text for n in parsed.name]
    amounts = []
    size = ""
    for item in parsed.amount:
        if hasattr(item, "amounts"):  # "1/2 cup plus 2 tbsp"
            amounts += [a for a in map(_amount, item.amounts) if a]
            break
        found = _amount(item)
        if not found:
            continue
        if not amounts:
            amounts.append(found)
        elif getattr(item, "SINGULAR", False):  # "1 (14 oz) can"
            size = size or item.text
        # Anything else is the same amount again in another unit: skip it.
    return {
        "raw": raw,
        "name": " and ".join(names) or raw,
        "names": names or [raw],
        "amounts": amounts,
        "size": size,
        "prep": parsed.preparation.text if parsed.preparation else "",
    }


def parse_ingredients(text: str) -> list[dict]:
    result, section = [], ""
    for line in text.splitlines():
        line = BULLET.sub("", line).strip()
        if not line or re.fullmatch(r"ingredients:?", line, re.I):
            continue
        heading = HEADING.match(line)
        if heading:
            section = heading["name"].strip().lower()
            continue
        item = parse_line(line)
        result.append({"id": f"i{len(result) + 1}", "section": section, **item})
    return result
