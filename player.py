"""A stateless player. Its only inputs are public slots and the permitted reading."""

import re
from collections import defaultdict


def tokens(text):
    return re.findall(r"[\w]+", text.upper())


def play(slots, reading, limit, judge):
    # Index each occurrence by length and the surrounding words. No solution key.
    index = defaultdict(list)
    for text in reading:
        for line in text.splitlines():
            words = tokens(line)
            for i, word in enumerate(words):
                if re.fullmatch("[A-Z]{3,9}", word):
                    index[len(word)].append(
                        (word, words[max(0, i - 5) : i], words[i + 1 : i + 6])
                    )

    known, attempts, misses, solved = {}, [], 0, 0
    remaining = dict(slots)
    while remaining and misses < limit:
        choices = []
        for key, (clue, cells) in remaining.items():
            left, right = map(tokens, clue.split("____"))
            best = (0, "")
            for word, before, after in index[len(cells)]:
                if any(known.get(cell, ch) != ch for cell, ch in zip(cells, word)):
                    continue
                context = sum(a == b for a, b in zip(left[::-1], before[::-1]))
                context += sum(a == b for a, b in zip(right, after))
                fixed = sum(cell in known for cell in cells)
                if context >= 2 or (fixed >= 2 and context >= 1):
                    best = max(best, (context + fixed, word))
            choices.append((*best, key))
        _, guess, key = max(choices)
        _, cells = remaining.pop(key)
        attempts.append({"word": key, "guess": guess})
        if judge(key, guess):
            known.update(zip(cells, guess))
            misses = 0
            solved += 1
        else:
            misses += 1
    return {"attempts": attempts, "gave_up": misses >= limit, "words_solved": solved}
