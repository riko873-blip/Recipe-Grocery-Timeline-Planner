"""Changes to the grocery list, and its PDF.

The list itself is worked out from the meal in web/src/lib/groceries.js. Only what
people do to it is stored: ticks, extra and deleted items, staples, sections and merged names.
"""

import unicodedata

EMPTY = {"ticks": {}, "extras": [], "staples": {}, "sections": {}, "same": {}, "apart": [], "gone": {}}


def apply(state: dict, change: dict) -> None:
    """Apply one change. Doing it twice does no harm, so phones can safely resend.

    Keep this in step with `apply` in web/src/lib/groceries.js.
    """
    kind, key, ident = change["op"], change.get("key"), change.get("id")
    if kind == "tick":
        if change.get("bought") is not None:
            state["ticks"][key] = change["bought"]
        else:
            state["ticks"].pop(key, None)
    elif kind == "add":
        if all(e["id"] != ident for e in state["extras"]):
            state["extras"].append({"id": ident, "text": change["text"], "section": change["section"], "done": False})
    elif kind == "done":
        for extra in state["extras"]:
            if extra["id"] == ident:
                extra["done"] = change["on"]
    elif kind == "remove":
        state["extras"] = [e for e in state["extras"] if e["id"] != ident]
    elif kind == "hide":
        if change.get("recipes") is not None:
            state["gone"][key] = change["recipes"]
        else:
            state["gone"].pop(key, None)
    elif kind == "staple":
        state["staples"][key] = change["on"]
    elif kind == "section":
        state["sections"][key] = change["section"]
    elif kind == "same":
        state["same"][key] = change["to"]
        state["same"].pop(change["to"], None)  # never let two names point at each other
    elif kind == "split":
        state["same"].pop(key, None)
        pair = "|".join(sorted([key, change["to"]]))
        if pair not in state["apart"]:
            state["apart"].append(pair)
    elif kind == "clear":
        state["ticks"] = {}
        state["gone"] = {}
        state["extras"] = [e for e in state["extras"] if not e["done"]]


# The PDF uses a built-in font, which has ¼ ½ ¾ but not every fraction.
PLAIN = {"⅓": "1/3", "⅔": "2/3", "⅛": "1/8", "⅜": "3/8", "⅝": "5/8", "⅞": "7/8", "–": "-", "—": "-",
         "’": "'", "‘": "'", "“": '"', "”": '"', "…": "..."}  # fmt: skip


def _latin(text: str) -> str:
    result = ""
    for char in text:
        swap = PLAIN.get(char, char)
        if "/" in swap and result[-1:].isdigit():
            swap = f" {swap}"  # 1⅓ is "1 1/3", not "11/3"
        result += swap
    result = "".join(
        c if ord(c) < 256 else unicodedata.normalize("NFKD", c).encode("latin-1", "ignore").decode("latin-1") for c in result
    )
    return " ".join(result.split())


def make_pdf(title: str, groups: list[dict]) -> bytes:
    """A list with an empty box beside each item."""
    from fpdf import FPDF  # slow to load, so only when needed

    pdf = FPDF(format="letter")
    pdf.set_title(_latin(title))
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()
    width = pdf.epw - 8
    pdf.set_font("helvetica", "B", 18)
    pdf.multi_cell(0, 8, "Groceries", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 10)
    pdf.set_text_color(90)
    pdf.multi_cell(0, 5, _latin(title), new_x="LMARGIN", new_y="NEXT")
    for group in groups:
        # Keep a heading with its first item.
        if pdf.will_page_break(24):
            pdf.add_page()
        pdf.ln(4)
        pdf.set_text_color(154, 52, 18)
        pdf.set_font("helvetica", "B", 12)
        pdf.cell(0, 7, _latin(group["name"]), new_x="LMARGIN", new_y="NEXT")
        for line in group["lines"]:
            text, note = _latin(line["text"]), _latin(line["note"])
            pdf.set_font("helvetica", "", 11)
            height = 6 * len(pdf.multi_cell(width, 6, text, dry_run=True, output="LINES")) + (4 if note else 0) + 1
            if pdf.will_page_break(height):
                pdf.add_page()
            pdf.set_draw_color(60)
            pdf.rect(pdf.l_margin, pdf.get_y() + 1, 4, 4)
            pdf.set_text_color(30)
            pdf.set_x(pdf.l_margin + 8)
            pdf.multi_cell(width, 6, text, align="L", new_x="LMARGIN", new_y="NEXT")
            if note:
                pdf.set_font("helvetica", "", 8.5)
                pdf.set_text_color(110)
                pdf.set_x(pdf.l_margin + 8)
                pdf.multi_cell(width, 4, note, align="L", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
    return bytes(pdf.output())
