"""An extra test on earlier, separate dates. This never updates the creator."""

import json
from pathlib import Path

from creator import Policy
from fetch import CACHE, fetch
from run import metrics, save, scores, simulate


def backtest():
    out = Path("results")
    policy = Policy()
    policy.stats = json.loads((out / "policy.json").read_bytes())
    days = [f"2026-12-{d}" for d in range(18, 23)]
    fetch(days)
    rows = []
    for day in days:
        articles = json.loads((CACHE / (day + ".json")).read_bytes())
        game, _ = simulate(day, articles, policy, day)
        initial, _ = simulate(day, articles, Policy(), day)
        rows.append(dict(day=day, scores=scores(game), baseline=scores(initial)))
    summary = {k: metrics(rows, k) for k in ("baseline", "scores")}
    save(out / "backtest.json", dict(summary=summary, days=rows))
    print(summary)


if __name__ == "__main__":
    backtest()
