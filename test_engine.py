import json
import unittest
from pathlib import Path

from creator import Policy
from player import play
from validate import LIMIT, validate


class EngineTests(unittest.TestCase):
    def test_saved_games(self):
        files = list(Path("results").rglob("final-*.json")) + list(
            Path("results/training").glob("round-*.json")
        )
        self.assertEqual(len(files), 8)
        games = [json.loads(f.read_bytes()) for f in files]
        self.assertEqual(len({g["news_date"] for g in games}), 8)
        for game in games:
            validate(game)

    def test_limits_and_empty_guesses(self):
        slots = {str(i): ("A ____ here", [i] * 3) for i in range(8)}
        for limit in LIMIT.values():
            p = play(slots, [], limit, lambda k, g: False)
            self.assertTrue(p["gave_up"])
            self.assertEqual(len(p["attempts"]), limit)
            self.assertTrue(all(not a["guess"] for a in p["attempts"]))

    def test_streak_resets(self):
        slots = {str(i): ("A ____ here", [i] * 3) for i in range(8)}
        p = play(slots, ["A cat here"], 3, lambda k, g: k == "5" and g == "CAT")
        self.assertEqual(len(p["attempts"]), 6)
        self.assertTrue(p["gave_up"])

    def test_crossing_and_statelessness(self):
        slots = {
            "1A": ("The ____ sat here today", [0, 1, 2]),
            "1D": ("One ____ went", [0, 3, 4]),
        }
        corpus = ["The cat sat here today", "One dog went", "One cow went"]
        for _ in range(2):
            result = play(slots, corpus, 3, lambda k, g: g in ("CAT", "COW"))
            self.assertEqual(result["words_solved"], 2)
        self.assertEqual(play(slots, [], 3, lambda k, g: False)["words_solved"], 0)

    def test_feedback_replay(self):
        history = json.loads(Path("results/improvement.json").read_bytes())
        policy = Policy()
        for row in history:
            game = json.loads(
                Path("results/training/round-{}.json".format(row["round"])).read_bytes()
            )
            self.assertEqual(policy.rates(), row["before"])
            policy.observe(game, row["clue_types"])
            self.assertEqual(policy.rates(), row["after"])
        self.assertEqual(
            policy.stats, json.loads(Path("results/policy.json").read_bytes())
        )
        self.assertNotEqual(policy.plans()[0], Policy().plans()[0])

    def test_reject_wrong_date(self):
        game = json.loads(Path("results/final-1.json").read_bytes())
        game["news_date"] = "2000-01-01"
        with self.assertRaises(ValueError):
            validate(game)
