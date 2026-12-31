"""Run five online updates and evaluate a frozen policy on three later days."""

import argparse
import random
import re
import hashlib
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from creator import KINDS, Policy, build
from fetch import CACHE, fetch
from player import play
from validate import LIMIT, validate


def save(path, value):
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


def simulate(day, articles, policy, name):
    grid, words, kinds = build(articles, policy, day)
    slots, key = {}, {}
    for w in words:
        start = (w["row"] - 1) * 9 + w["col"] - 1
        step = 1 if w["direction"] == "across" else 9
        slots[w["id"]] = (
            w["clue"],
            tuple(start + i * step for i in range(len(w["answer"]))),
        )
        key[w["id"]] = w["answer"]
    plays = []
    for who, limit in LIMIT.items():
        reading = [a["title"] for a in articles]
        reading.extend(a["body"] for a in articles if a["topic"] == who[:-4])
        plays.append(
            dict(persona=who, **play(slots, reading, limit, lambda k, g: key[k] == g))
        )
    puzzle = {
        "news_date": day,
        "puzzle_id": name,
        "grid": grid,
        "words": words,
        "plays": plays,
    }
    validate(puzzle, articles)
    return puzzle, kinds


def scores(puzzle):
    return {p["persona"]: p["words_solved"] for p in puzzle["plays"]}


def metrics(rows, field):
    values = [v for r in rows for v in r[field].values()]
    return {
        "in_band": sum(5 <= x <= 6 for x in values),
        "total": len(values),
        "mean_distance": round(
            sum(max(5 - x, 0, x - 6) for x in values) / len(values), 3
        ),
    }


def explain(puzzle, actual, following):
    """Explain the decision with evidence from this round only."""
    outcome = []
    for reader in puzzle["plays"]:
        who = reader["persona"].replace("_fan", "").replace("_", " ")
        n = reader["words_solved"]
        outcome.append(f"{who} {n}/8")
    count = following["headline"]
    change = count - actual["headline"]
    headline = (
        f"{'Raise' if change > 0 else 'Lower'} headline clues from {actual['headline']} to {count}"
        if change
        else f"Keep {count} headline clues"
    )
    details = ", ".join(f"{following[k]} in {k.replace('_', ' ')}" for k in KINDS[1:])
    return f"Scores were {', '.join(outcome)}. {headline}. Use the remaining clues for article details ({details})."


def hint_options(game, articles):
    """Optional help for people only. Never called by either agent."""
    rng = random.Random(game["news_date"])
    names = sorted(
        set(
            w.upper()
            for a in articles
            for w in re.findall(r"\b[A-Z][a-zA-Z]{2,8}\b", a["title"] + " " + a["body"])
        )
    )
    solutions = {w["answer"] for w in game["words"]}
    hints = {}
    for w in game["words"]:
        ans = w["answer"]
        choices = [
            n
            for n in names
            if len(n) == len(ans) and n not in solutions and n not in w["clue"].upper()
        ]
        others = rng.sample(choices, min(3, len(choices)))
        hints[w["id"]] = sorted(others + [ans])
    return hints


def run(end, out, train_only=False):
    days = [(end - timedelta(days=i)).isoformat() for i in reversed(range(8))]
    if train_only:
        days = days[:5]
    fetch(days)
    training = out / "training"
    training.mkdir(parents=True, exist_ok=True)
    (out / "control").mkdir(exist_ok=True)
    policy, history, evaluation = Policy(), [], []
    for i, day in enumerate(days):
        raw = (CACHE / (day + ".json")).read_bytes()
        articles = json.loads(raw)
        if any(a["published_date"] != day for a in articles):
            raise ValueError("Wrong source day")
        train = i < 5
        name = f"round-{i + 1}" if train else f"final-{i - 4}"
        puzzle, kinds = simulate(day, articles, policy, name)
        path = (training if train else out) / (name + ".json")
        save(path, puzzle)
        if Path("check_puzzle.py").exists():
            subprocess.run([sys.executable, "check_puzzle.py", str(path)], check=True)
        before = policy.rates()
        if train:
            policy.observe(puzzle, kinds)
        # The control is evaluated after the decision and never enters observe().
        baseline, _ = simulate(day, articles, Policy(), name)
        save(out / "control" / ("initial-" + name + ".json"), baseline)
        actual = {k: list(kinds.values()).count(k) for k in KINDS}
        row = {
            "day": day,
            "scores": scores(puzzle),
            "baseline": scores(baseline),
            "mix": actual,
            "clue_types": kinds,
            "articles": len(articles),
            "corpus_sha256": hashlib.sha256(raw).hexdigest(),
        }
        if train:
            following = dict(zip(KINDS, policy.plans()[0]))
            row.update(
                round=i + 1,
                decision=explain(puzzle, actual, following),
                evidence={
                    k: {
                        p["persona"]: {
                            "correct": sum(
                                a["guess"] == w["answer"]
                                for a in p["attempts"]
                                for w in puzzle["words"]
                                if a["word"] == w["id"] and kinds[w["id"]] == k
                            ),
                            "attempted": sum(
                                kinds[a["word"]] == k for a in p["attempts"]
                            ),
                        }
                        for p in puzzle["plays"]
                    }
                    for k in KINDS
                },
                before=before,
                after=policy.rates(),
                next_mix=following,
                change={k: following[k] - actual[k] for k in KINDS},
            )
            history.append(row)
            save(out / "improvement.json", history)
            save(out / "policy.json", policy.stats)
        else:
            evaluation.append(row)
        print(
            day,
            *row["scores"].values(),
            "control",
            *row["baseline"].values(),
            actual,
            flush=True,
        )
    summary = {
        phase: {field: metrics(rows, field) for field in ("scores", "baseline")}
        for phase, rows in [("training", history), ("held_out", evaluation)]
        if rows
    }
    save(out / "evaluation.json", {"summary": summary, "held_out": evaluation})
    if evaluation:
        template = Path("demo.template.html").read_text(encoding="utf-8-sig")
        games = [
            json.loads((out / f"final-{i}.json").read_bytes()) for i in range(1, 4)
        ]
        for game in games:
            articles = json.loads((CACHE / (game["news_date"] + ".json")).read_bytes())
            game["options"] = hint_options(game, articles)
        template = template.replace(
            "/*ROUNDS*/[]",
            json.dumps(
                [{k: r[k] for k in ("mix", "scores", "decision")} for r in history]
            ),
        )
        data = json.dumps(games).replace("<", r"\u003c")
        (out / "play.html").write_text(
            template.replace("/*DATA*/[]", data), encoding="utf8"
        )
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 30))
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--train-only", action="store_true")
    args = parser.parse_args()
    run(args.end, args.out, args.train_only)
