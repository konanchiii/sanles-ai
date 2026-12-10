"""FAQ matching and furniture search for the Sanles chatbot."""

import json
import re
import unicodedata
from pathlib import Path


ROOT = Path(__file__).parent

FALLBACK = (
    "За ова прашање немам потврдена информација. "
    "Ве молиме контактирајте го Санлес."
)

CYR = dict(
    zip(
        "абвгдѓежзѕијклљмнњопрстќуфхцчџш",
        [
            "a", "b", "v", "g", "d", "gj", "e", "zh",
            "z", "dz", "i", "j", "k", "l", "lj", "m",
            "n", "nj", "o", "p", "r", "s", "t", "kj",
            "u", "f", "h", "c", "ch", "dj", "sh",
        ],
    )
)


def normalise(text):
    """Convert text into a consistent format for matching."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(CYR.get(character, character) for character in text)

    replacements = [
        ("č", "ch"),
        ("š", "sh"),
        ("ž", "zh"),
        ("ć", "kj"),
        ("đ", "dj"),
    ]

    for original, replacement in replacements:
        text = text.replace(original, replacement)

    return " ".join(re.findall(r"[a-z0-9]+", text))


def read_json(name):
    """Read current data, including manually updated prices."""
    path = ROOT / "data" / name
    return json.loads(path.read_text(encoding="utf-8"))


def faq_answer(message):
    """Return a stored FAQ answer or the fallback message."""
    q = normalise(message)
    rows = read_json("faqs_mk.json")

    def result(faq_id, reason):
        row = next(row for row in rows if row["id"] == faq_id)

        return {
            "id": faq_id,
            "answer": row["answer"],
            "reason": reason,
        }

    def unknown():
        return {
            "id": None,
            "answer": FALLBACK,
            "reason": "unsupported_or_unclear",
        }

    if not q:
        return unknown()

    # These topics do not have confirmed answers in the dataset.
    unsupported_topics = [
        "bitcoin",
        "bitkoin",
        "paypal",
        "kript",
        "garanc",
        "reklamac",
        "otkaz",
        "depozit",
        "rati",
        "vodootpor",
        "vremenska prognoza",
    ]

    if any(word in q for word in unsupported_topics):
        return unknown()

    unsupported_destinations = [
        "german",
        "srbija",
        "albanija",
        "kosovo",
        "bugarija",
        "grcija",
    ]

    if any(word in q for word in unsupported_destinations):
        return unknown()

    # The prototype cannot track orders or promise exact dates.
    tracking_or_dates = [
        "kade e moj",
        "kade mi e",
        "broj na narachka",
        "narachka broj",
        "naracka broj",
        "sled",
        "denes",
        "utre",
    ]

    if any(word in q for word in tracking_or_dates):
        return unknown()

    # The upholstered-bed colour answer does not apply to other furniture.
    other_furniture = ["plakar", "biro", "komod", "natkasn"]

    if "boj" in q and any(word in q for word in other_furniture):
        return unknown()

    # First check the saved questions and alternative wordings.
    for row in rows:
        examples = [row["question"]] + row["alternatives"]

        if q in [normalise(example) for example in examples]:
            return result(row["id"], "stored_question")

    # Otherwise, use rules to identify the topic.
    candidates = set()

    delivery = any(
        word in q
        for word in [
            "dostav",
            "isporak",
            "isporach",
            "isporac",
            "shipping",
        ]
    )

    # Recognise arrival questions without requiring a delivery keyword.
    arrival = "pristig" in q and any(
        word in q
        for word in ["mebel", "krevet", "plakar", "proizvod"]
    )

    if arrival and any(
        word in q
        for word in ["koga", "vreme", "rok", "cheka", "ceka"]
    ):
        candidates.add("FAQ05")

    if delivery:
        cost_words = [
            "cen",
            "chini",
            "cini",
            "besplat",
            "plakja",
            "plaka",
            "koshta",
            "kosta",
        ]

        if any(word in q for word in cost_words):
            candidates.add("FAQ03")

        time_words = [
            "vreme",
            "rok",
            "cheka",
            "ceka",
            "koga",
            "trae",
            "pristig",
        ]

        if any(word in q for word in time_words):
            candidates.add("FAQ05")

        area_words = [
            "kade",
            "grad",
            "tetovo",
            "skopje",
            "makedonija",
        ]

        if any(word in q for word in area_words):
            candidates.add("FAQ02")

    payment_words = [
        "platam",
        "plakjam",
        "plakam",
        "plakjanje",
        "plakanje",
        "kartich",
        "kartic",
        "gotovin",
    ]

    if any(word in q for word in payment_words):
        if not delivery or "gotovin" in q or "kartic" in q:
            candidates.add("FAQ04")

    if any(word in q for word in ["narach", "narac"]):
        if any(
            word in q
            for word in ["kako", "podat", "informac", "treba"]
        ):
            candidates.add("FAQ01")

    if any(word in q for word in ["pakuv", "okov"]):
        candidates.add("FAQ06")

    assembly_words = ["montazh", "montaz", "sklop", "montir"]

    if any(word in q for word in assembly_words):
        if re.search(r"\bsam\b|samostoj", q):
            candidates.add("FAQ07")
        else:
            candidates.add("FAQ08")

    if "boj" in q and ("krevet" in q or "tapacir" in q):
        candidates.add("FAQ09")

    if "dushek" in q or "dusek" in q:
        mattress_words = [
            "vkluch",
            "vkluc",
            "so dus",
            "poseb",
            "oddel",
            "cen",
            "krevet",
        ]

        if any(word in q for word in mattress_words):
            candidates.add("FAQ10")

    if len(candidates) == 1:
        return result(candidates.pop(), "intent_rules")

    # No recognised topic or multiple topics: avoid choosing arbitrarily.
    return unknown()


def recommend(category="", colour="", budget=None, max_width=None):
    """Return products matching all selected filters, cheapest first."""
    products = read_json("products.json")
    matches = []

    for product in products:
        if category and product["category"] != category:
            continue

        if colour and product["colour"] != colour:
            continue

        if budget is not None and product["price_mkd"] > budget:
            continue

        if max_width is not None:
            width = product["external_width_cm"]

            if width is None or width > max_width:
                continue

        matches.append(product)

    return sorted(
        matches,
        key=lambda product: (product["price_mkd"], product["id"]),
    )