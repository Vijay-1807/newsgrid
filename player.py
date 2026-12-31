"""A fresh reader per game. Only permitted text and public clues reach the reader."""

import re
from collections import defaultdict
from math import log

QUESTION = re.compile(r"\bwhich (?:city|nation|country|month|company)\b", re.I)
COMMON = set(
    "A AN AND AT BY FOR FROM IN INTO IS IT OF ON OR S THAT THE TO WAS WERE WITH".split()
)


def tokens(text):
    return re.findall(r"[\w]+", text.upper())


def remember(reading):
    """Store short contexts and how often each cue appears across lines."""
    index = defaultdict(list)
    frequency = defaultdict(int)
    n = 0
    for text in reading:
        for line in text.splitlines():
            words = tokens(line)
            n += 1
            for cue in set(words):
                frequency[cue] += 1
            for i, word in enumerate(words):
                if re.fullmatch("[A-Z]{3,9}", word):
                    index[len(word)].append(
                        (word, words[max(0, i - 5) : i], words[i + 1 : i + 6])
                    )
    return index, {
        cue: 1 + log((n + 1) / (count + 1)) for cue, count in frequency.items()
    }


def recall(clue, length, memory):
    index, weights = memory
    masked = clue if "____" in clue else QUESTION.sub("____", clue, count=1)
    left, right = map(tokens, masked.split("____"))
    cues = set(left + right) - COMMON
    scores = {}
    for word, before, after in index[length]:
        if word in left or word in right:
            continue
        shared = cues.intersection(before + after)
        aligned = sum(a == b for a, b in zip(left[::-1], before[::-1]))
        aligned += sum(a == b for a, b in zip(right, after))
        if aligned < 2 and len(shared) < 2:
            continue
        # A rare name is stronger evidence than another occurrence of "the".
        strength = aligned + sum(weights[w] for w in sorted(shared)) / 3
        scores[word] = max(scores.get(word, 0), strength)
    return sorted(((score, word) for word, score in scores.items()), reverse=True)


def best_fit(ranked, cells, known):
    fixed = [(i, known[c]) for i, c in enumerate(cells) if c in known]
    matches = []
    for score, word in ranked:
        if all(word[i] == ch for i, ch in fixed):
            matches.append((score, word))
            if len(matches) == 2:
                break
    if not matches:
        return 0, ""
    score, word = matches[0]
    margin = score - matches[1][0] if len(matches) > 1 else score
    if margin < 0.5 or (score < 2.25 and not fixed):
        return 0, ""
    return score + len(fixed) + min(margin, 3), word


def play(slots, reading, limit, judge):
    memory = remember(reading)
    remaining = {
        k: (recall(clue, len(cells), memory), cells)
        for k, (clue, cells) in slots.items()
    }
    known, attempts, misses, solved = {}, [], 0, 0
    while remaining and misses < limit:
        # Reconsider ambiguous clues after each crossing. Leave passes until last.
        _, guess, key = max(
            (*best_fit(ranked, cells, known), k)
            for k, (ranked, cells) in remaining.items()
        )
        _, cells = remaining.pop(key)
        attempts.append({"word": key, "guess": guess})
        if judge(key, guess):
            known.update(zip(cells, guess))
            solved += 1
            misses = 0
        else:
            misses += 1
    return {"attempts": attempts, "gave_up": misses >= limit, "words_solved": solved}
