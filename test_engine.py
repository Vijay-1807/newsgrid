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

    def test_blind_reader_waits_for_a_crossing(self):
        clues = {"1A": ("One ____ went", [0, 1, 2])}
        unsure = play(clues, ["One dog went", "One cow went"], 3, lambda k, g: False)
        self.assertEqual(unsure["attempts"][0]["guess"], "")

    def test_questions_need_source_evidence(self):
        from clues import supported

        a = {
            "title": "Spain boycotts the contest over a dispute",
            "body": "",
            "topic": "entertainment",
        }
        question = "Which country boycotts the contest over a dispute?"
        self.assertTrue(supported(a, "SPAIN", question))
        self.assertFalse(supported(a, "ITALY", question))
        self.assertFalse(supported(a, "SPAIN", question.replace("boycotts", "wins")))

    def test_learning_follows_the_feedback(self):
        # Reverse which clues are easy, leaving the grid and clues alone.
        game = json.loads(Path("results/training/round-1.json").read_bytes())
        kinds = json.loads(Path("results/improvement.json").read_bytes())[0][
            "clue_types"
        ]
        original = Policy()
        original.observe(game, kinds)
        for p in game["plays"]:
            p["attempts"] = [
                {
                    "word": w["id"],
                    "guess": "" if kinds[w["id"]] == "headline" else w["answer"],
                }
                for w in game["words"]
            ]
        reversed_policy = Policy()
        reversed_policy.observe(game, kinds)
        self.assertLess(reversed_policy.plans()[0][0], original.plans()[0][0])

    def test_no_learning_on_final_dates(self):
        history = json.loads(Path("results/improvement.json").read_bytes())
        held = json.loads(Path("results/evaluation.json").read_bytes())["held_out"]
        self.assertEqual(len(history), 5)
        self.assertEqual(len(held), 3)
        self.assertLess(max(r["day"] for r in history), min(r["day"] for r in held))
        for i, row in enumerate(held, 1):
            for group, filename in [
                ("scores", f"final-{i}.json"),
                ("baseline", f"control/initial-final-{i}.json"),
            ]:
                game = json.loads((Path("results") / filename).read_bytes())
                validate(game)
                self.assertEqual(game["news_date"], row["day"])
                self.assertEqual(
                    {p["persona"]: p["words_solved"] for p in game["plays"]}, row[group]
                )

    def test_skips_are_not_counted_as_misses(self):
        p = Policy()
        p.observe(
            {
                "words": [{"id": "1D", "answer": "CAT"}],
                "plays": [{"persona": "sports_fan", "attempts": []}],
            },
            {"1D": "headline"},
        )
        self.assertEqual(p.stats, Policy().stats)
