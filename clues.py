"""Turn a sentence into a question when we can name the missing word's type."""

import re
import unicodedata

# These labels guide phrasing only. Every candidate must occur in today's news.
GROUPS = {
    "country": """Afghanistan Albania Algeria Angola Argentina Armenia Australia Austria
        Bahrain Bangladesh Belarus Belgium Benin Bhutan Bolivia Botswana Brazil Bulgaria
        Cambodia Cameroon Canada Chad Chile China Colombia Croatia Cuba Cyprus Czechia
        Denmark Ecuador Egypt England Estonia Ethiopia Fiji Finland France Georgia Germany
        Ghana Greece Haiti Honduras Hungary Iceland India Indonesia Iran Iraq Ireland Israel
        Italy Jamaica Japan Jordan Kenya Kuwait Latvia Lebanon Libya Lithuania Malaysia
        Malta Mexico Moldova Monaco Mongolia Morocco Myanmar Nepal Nigeria Norway Oman
        Pakistan Panama Paraguay Peru Poland Portugal Qatar Romania Russia Rwanda Scotland
        Senegal Serbia Singapore Slovakia Slovenia Somalia Spain Sudan Sweden Syria Taiwan
        Thailand Tunisia Turkey Uganda Ukraine Uruguay Venezuela Vietnam Wales Yemen Zambia
        Zimbabwe""",
    "city": """Adelaide Amsterdam Athens Baghdad Barcelona Beijing Belfast Berlin Birmingham
        Boston Brisbane Bristol Budapest Cairo Canberra Chicago Delhi Denver Dhaka Doha Dubai
        Dublin Glasgow Hamburg Havana Istanbul Jakarta Karachi Kyiv Leeds Lisbon London Madrid
        Manila Melbourne Milan Moscow Mumbai Munich Nairobi Paris Perth Prague Rome Seoul
        Shanghai Sydney Tehran Tokyo Toronto Vienna Warsaw""",
    "month": """January February March April May June July August September October November December""",
    "company": """Apple Microsoft Amazon Nvidia Google OpenAI Meta Intel Samsung Tesla Netflix
        Spotify Disney Anthropic Uber""",
}
LABELS = {name: label for label, names in GROUPS.items() for name in names.split()}


def clean(text):
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Cf").split())


def sentences(article):
    title = article["title"].split(" | ")[0]
    yield True, clean(title)
    for line in re.split(r"(?<=[.!?])\s+|\n", article["body"])[:24]:
        yield False, clean(line)


def phrase(line, match, topic):
    left, word, right = line[: match.start()], match[0], line[match.end() :]
    label = LABELS.get(word)
    # A city name can also stand for a team. Keep ambiguous uses as gaps.
    if label == "city" and not re.search(r"\b(in|from|to|near|outside|at) $", left):
        label = None
    if label == "country" and topic == "sports" and not left:
        label = "nation"
    if (
        label
        and not re.search(r"[?!:;“”‘\"()]|[–—]", line)
        and not right.startswith(("’s", "'s", "-"))
    ):
        if not left and re.match(
            r" (?:is|was|has|will|had|plans|faces|says|hopes|wins|leads|bans|loses|makes|boycotts|seeks|backs|takes|wants|joins|warns|cuts|calls|raises|sets|offers|agrees|rejects|aims|sends|opens|announces|beats|orders|claims|urges|expects|asks|vows|holds|hits|targets|launches|approves|gave|paid|took|won|saw|said)\b",
            right,
        ):
            return f"Which {label}{right.rstrip('.')}?"
        if re.search(
            r"\b(in|from|to|near|against|over|for|across|by|on|of|into|outside) $", left
        ) and (
            not right.strip(".")
            or re.match(
                r" (?:in|on|for|at|to|after|over|as|by|from|and|before|with|during|since|while|when|where)\b",
                right,
            )
        ):
            return f"{left}which {label}{right.rstrip('.')}?"
    return left + "____" + right


def supported(article, answer, clue):
    """Rebuild the wording from the named source, including question transformations."""
    for _, line in sentences(article):
        for match in re.finditer(r"\b[A-Za-z]{3,9}\b", line):
            if (
                match[0].upper() == answer
                and phrase(line, match, article["topic"]) == clue
            ):
                return True
    return False
