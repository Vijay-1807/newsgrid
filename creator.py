"""Learn accessibility from attempts, allocate eight slots, then search for a grid."""

import itertools
import random
import re
from collections import Counter
from dataclasses import dataclass

TOPICS = ("sports", "entertainment", "current_affairs")
KINDS = ("headline",) + TOPICS
STOP = set(
    """about across after again against ahead all along also always amid among and
another any are around back been before being best big both but can christmas
comes could day december despite did does down during each eight end even every
final first five for former four friday from get gets gives goes had has have
her him his how into its january just last latest like live long look made make
makes many may monday month more most much named never new news next nine not
now off often old once one only other our out over own people said saturday say
says second set seven she should since six some still such sunday take takes ten
than that the their them then there these they third this those three through
thursday time today too top tuesday two under until very was way wednesday week
well were what when where which while who why will win with won world would year
years you your""".split()
)


@dataclass(frozen=True)
class Entry:
    answer: str
    clue: str
    article: int
    kind: str
    quality: int


def extract(articles):
    pool = {k: [] for k in KINDS}
    for i, a in enumerate(articles):
        title = a["title"].split(" | ")[0]
        lines = [title] + re.split(r"(?<=[.!?])\s+|\n", a["body"])[:14]
        for j, line in enumerate(lines):
            line = " ".join(line.split()).strip()
            if not 32 <= len(line) <= 136 or "____" in line or "http" in line:
                continue
            if len(line.split()) < 6 or re.search(
                "newsletter|sign up|read more|pictured|notifications|guardian|^\\d+ |^\\W*I |^\\W*We |\bquiz\b|click|profile settings|^Q\\.|^A\\.|^Photograph|^Share|^Watch|^How to",
                line,
                re.IGNORECASE,
            ):
                continue
            for m in re.finditer(r"\b[A-Za-z]{3,9}\b", line):
                word = m[0]
                if word.lower() in STOP or (j and word.lower() in title.lower()):
                    continue
                proper = word[0].isupper() and m.start() > 0
                if j and (
                    not proper
                    or re.match(
                        r"^[a-z]\)|^\W*(It|He|She|They|This|That|But|And|With|For|In fact)\b",
                        line,
                    )
                ):
                    continue
                if not proper and (len(word) < 5 or word.endswith(("ed", "ing", "ly"))):
                    continue
                clue = line[: m.start()] + "____" + line[m.end() :]
                if word.lower() in re.sub("[^a-z]", "", clue.lower()):
                    continue
                if len(line.split()) > 22 or (j and not re.search(r"[.!?]$", line)):
                    continue
                if j and not any(
                    t != word and t[0].isupper() for t in line.split()[1:]
                ):
                    continue
                if j and re.search(
                    r"\b(?:me|my|our|your|you|we|us)\b", line, re.IGNORECASE
                ):
                    continue
                kind = a["topic"] if j else "headline"
                quality = (
                    2 * (a["body"].lower().count(word.lower()) >= 3)
                    + 4 * proper
                    + int(len(word) >= 5)
                    + int(len(line) <= 100)
                )
                pool[kind].append(Entry(word.upper(), clue, i, kind, quality))
    return pool


class Policy:
    def __init__(self):
        self.stats = {p: {k: [1, 1] for k in KINDS} for p in TOPICS}

    def rates(self):
        return {
            p: [round(pos / (pos + neg), 4) for pos, neg in row.values()]
            for p, row in self.stats.items()
        }

    def observe(self, puzzle, kinds):
        answers = {w["id"]: w["answer"] for w in puzzle["words"]}
        for play in puzzle["plays"]:
            row = self.stats[play["persona"][:-4]]
            for a in play["attempts"]:
                key = a["word"]
                row[kinds[key]][int(answers[key] != a["guess"])] += 1

    def plans(self):
        rates = self.rates()

        def loss(plan):
            predictions = [
                sum(n * r for n, r in zip(plan, row)) for row in rates.values()
            ]
            errors = [(x - 5.5) ** 2 for x in predictions]
            return sum(errors) + max(errors), sum(n * n for n in plan), -plan[0]

        return sorted(
            (
                p
                for p in itertools.product(range(9), range(5), range(5), range(5))
                if sum(p) == 8
            ),
            key=loss,
        )


def positions(entry, board):
    # 11-wide stride with a one-cell moat. A crossed cell has direction 0.
    for cell, (char, axis) in board.items():
        if not axis:
            continue
        step = 12 - axis
        for offset, letter in enumerate(entry.answer):
            if letter != char:
                continue
            start = cell - offset * step
            end = start + step * (len(entry.answer) - 1)
            if not (0 <= start <= end <= 96) or (
                step == 1 and end // 11 != start // 11
            ):
                continue
            if end % 11 > 8 or start - step in board or end + step in board:
                continue
            changes = {}
            for j, ch in enumerate(entry.answer):
                at = start + j * step
                if at in board:
                    if board[at] != (ch, axis):
                        break
                    changes[at] = (ch, 0)
                elif at - axis in board or at + axis in board:
                    break
                else:
                    changes[at] = (ch, step)
            else:
                yield start, step, changes


def build(articles, policy, seed):
    pool = extract(articles)
    rng = random.Random(seed)
    for plan in policy.plans():
        if any(n > len({e.article for e in pool[k]}) for k, n in zip(KINDS, plan)):
            continue
        order = [k for k, n in zip(KINDS, plan) for _ in range(n)]
        solutions = []
        for trial in range(60):
            rng.shuffle(order)
            board, placed, used, answers = {}, [], set(), set()
            for kind in order:
                candidates = [
                    e
                    for e in pool[kind]
                    if e.article not in used and e.answer not in answers
                ]
                rng.shuffle(candidates)
                candidates.sort(key=lambda e: -e.quality)
                if not candidates:
                    break
                if not board:
                    e = candidates[0]
                    step = rng.choice([1, 11])
                    start = (
                        48
                        - step * (len(e.answer) // 2)
                        + rng.randint(-2, 2) * (12 - step)
                    )
                    changes = {
                        start + i * step: (ch, step) for i, ch in enumerate(e.answer)
                    }
                else:
                    options = []
                    for candidate in candidates:
                        for s, d, delta in positions(candidate, board):
                            score = (
                                5 * len(board.keys() & delta.keys()) + candidate.quality
                            )
                            options.append(
                                (score + rng.random(), candidate, s, d, delta)
                            )
                        if len(options) >= 6:
                            break
                    if not options:
                        break
                    _, e, start, step, changes = max(options)
                board.update(changes)
                placed.append((start, step, e))
                used.add(e.article)
                answers.add(e.answer)
            if len(placed) == 8:
                topics = Counter(articles[e.article]["topic"] for _, _, e in placed)
                score = sum(e.quality for _, _, e in placed) + 3 * sum(
                    d == 0 for _, d in board.values()
                )
                score -= sum(n * n for n in topics.values())
                solutions.append((score, board, placed))
                if len(solutions) == 10:
                    break
        if solutions:
            _, board, placed = max(solutions, key=lambda x: x[0])
            return export(board, placed, articles)
    raise ValueError("No connected fill. Add more articles for this day.")


def export(board, placed, articles):
    grid = [
        "".join(board.get(r * 11 + c, ("#",))[0] for c in range(9)) for r in range(9)
    ]
    numbers, words, kinds = {}, [], {}
    for start, step, e in sorted(placed):
        number = numbers.setdefault(start, len(numbers) + 1)
        direction = "across" if step == 1 else "down"
        key = str(number) + direction[0].upper()
        a = articles[e.article]
        kinds[key] = e.kind
        words.append(
            {
                "id": key,
                "direction": direction,
                "row": start // 11 + 1,
                "col": start % 11 + 1,
                "answer": e.answer,
                "clue": e.clue,
                "topic": a["topic"],
                "source": {k: a[k] for k in ("title", "url", "published_date")},
            }
        )
    return grid, words, kinds
