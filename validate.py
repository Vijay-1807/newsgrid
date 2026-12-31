"""Independent invariants, including source evidence and replay consistency."""

import re

LIMIT = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


def validate(puzzle, articles=None):
    def require(condition, reason):
        if not condition:
            raise ValueError(reason)

    grid = puzzle["grid"]
    require(
        len(grid) == 9 and all(re.fullmatch("[A-Z#]{9}", row) for row in grid), "grid"
    )
    words = puzzle["words"]
    require(len(words) == len({w["answer"] for w in words}) == 8, "distinct words")
    require(len({w["id"] for w in words}) == 8, "distinct IDs")
    starts = sorted({(w["row"], w["col"]) for w in words})
    runs = {}
    cells = set()
    for step, lines in [("across", grid), ("down", map("".join, zip(*grid)))]:
        for i, line in enumerate(lines, 1):
            for match in re.finditer("[A-Z]{2,}", line):
                point = (i, match.start() + 1)
                if step == "down":
                    point = point[::-1]
                runs[point, step] = match[0]
    evidence = {a["url"]: a for a in articles or []}
    for w in words:
        point = w["row"], w["col"]
        d, ans, source = w["direction"], w["answer"], w["source"]
        require(len(ans) >= 3 and runs.pop((point, d), None) == ans, "grid mismatch")
        require(w["id"] == str(starts.index(point) + 1) + d[0].upper(), "numbering")
        require(ans not in re.sub("[^A-Z]", "", w["clue"].upper()), "answer leak")
        require(source["published_date"] == puzzle["news_date"], "date mismatch")
        if articles is not None:
            a = evidence[source["url"]]
            require(
                all(a[k] == v for k, v in source.items()) and a["topic"] == w["topic"],
                "source",
            )
            quote = w["clue"].replace("____", ans).upper()
            require(
                quote in " ".join((a["title"] + " " + a["body"]).upper().split()),
                "missing evidence",
            )
        for i in range(len(ans)):
            cells.add((point[0] + i * (d == "down"), point[1] + i * (d == "across")))
    require(
        not runs and len(cells) == 81 - "".join(grid).count("#"), "extra runs or cells"
    )
    frontier = [next(iter(cells))]
    while frontier:
        r, c = frontier.pop()
        if (r, c) in cells:
            cells.remove((r, c))
            frontier.extend([(r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)])
    require(not cells, "disconnected")
    require(sorted(p["persona"] for p in puzzle["plays"]) == sorted(LIMIT), "personas")
    for p in puzzle["plays"]:
        left = {w["id"]: w["answer"] for w in words}
        limit = LIMIT[p["persona"]]
        solved = misses = 0
        for a in p["attempts"]:
            require(misses < limit and a["word"] in left, "invalid attempt")
            if left.pop(a["word"]) == a["guess"]:
                solved += 1
                misses = 0
            else:
                misses += 1
        require(
            (not left or misses == limit)
            and p["gave_up"] == (misses == limit)
            and p["words_solved"] == solved,
            "score or stopping rule",
        )
