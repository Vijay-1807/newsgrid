# Newsgrid

**Can three people who read different parts of the news enjoy the same crossword?** I built a creator that learns from their guesses. The goal is for each reader to solve five or six of eight clues.

In the first round, everyone got four. The creator made the next puzzle easier and two readers got seven. By round three, everyone was in range. The creator made those changes on its own.

[Read the one-page story](results/choices.pdf) · [See what changed each round](results/improvement.json) · [Check the results](results/evaluation.json)

## Play a puzzle

Download this repo and open [results/play.html](results/play.html) in your browser. It works offline. Select a clue and type your answer. Press Enter at a crossing to switch direction. Stuck on a name? **Get a hint** gives you a shortlist from that day’s news. Only people see these hints.

Below the grid, **How did the creator learn?** shows the five rounds. Open **Agent scores and sources** to follow each guess and check the original stories.

## Run the whole experiment

You need Python 3.9 or later and curl. No API keys, paid services or Python packages are needed.

```sh
git clone https://github.com/Vijay-1807/newsgrid.git
cd newsgrid
python run.py
```

That last command downloads the news, runs five training rounds, freezes the creator and plays three more puzzles. It also runs the starting creator on each day for comparison. Results go in `results/`. The one-page PDF describes the submitted run and stays fixed.

The first download takes several minutes. Full articles stay in your local `cache/` folder. Reruns use those files. If the publisher limits requests, wait and rerun to resume. The [source list](sources.json) records the articles in reading order. Sites can edit or remove stories, so a fresh download may differ. The log includes a hash of each daily file for comparison.

| What you want to do | Command |
|---|---|
| Check the saved games and learning logic offline | `python -m unittest -v` |
| Run just the five learning rounds | `python run.py --train-only --out practice` |
| Repeat the experiment in another folder | `python run.py --end 2026-12-30 --out replay` |
| Test the saved creator on five other dates | `python backtest.py` |

The end date is the last of eight consecutive days. For dates outside the source list, the fetcher looks in [The Guardian](https://www.theguardian.com/) section archives and checks each article’s publication date.

## What changed?

Each row shows how many words the readers solved. The last column shows their scores in the same order when the creator starts from scratch each day.

| December 2026 | Headline clues | Sports | Entertainment | Current affairs | Without learning |
|---|---:|---:|---:|---:|---|
| [23 · round 1](results/training/round-1.json) | 2 | 4 | 4 | 4 | 4 / 4 / 4 |
| [24 · round 2](results/training/round-2.json) | 6 | 6 | 7 | 7 | 5 / 4 / 4 |
| [25 · round 3](results/training/round-3.json) | 5 | 6 | 6 | 6 | 4 / 4 / 4 |
| [26 · round 4](results/training/round-4.json) | 4 | 6 | 5 | 5 | 4 / 4 / 4 |
| [27 · round 5](results/training/round-5.json) | 4 | 5 | 6 | 5 | 4 / 4 / 4 |
| [28 · final 1](results/final-1.json) | 4 | 5 | 5 | 6 | 4 / 4 / 4 |
| [29 · final 2](results/final-2.json) | 4 | 5 | 5 | 6 | 4 / 5 / 4 |
| [30 · final 3](results/final-3.json) | 4 | 5 | 5 | 6 | 4 / 4 / 4 |

**All nine final plays landed in range.** The starting creator managed one of nine. Both versions used the same articles and date seed but could pick different stories. You can inspect the [comparison puzzles](results/control/) and replay the guesses.

The final dates were kept out of learning. They were also used in an earlier version during development. For a separate check, I tried the frozen settings on [December 18 to 22](results/backtest.json). The trained creator reached the target in 15 of 15 plays and the starting creator in two.

## How it works

1. **Find clues.** [clues.py](clues.py) and [creator.py](creator.py) look for short sentences and headlines. They remove clutter, leave a gap for an answer or ask a question when a place, company or month fits. Each word comes from a different story.
2. **Build the grid.** The creator tries different placements on a 9×9 board. Each new word must cross an existing one. Extra accidental words are forbidden. More crossings, a spread of topics and shorter clues help a layout score well.
3. **Read and guess.** [player.py](player.py) starts fresh for each reader. Everyone sees headlines. Only fans of that section see the full articles. The reader ranks candidates using nearby words, giving rare words more weight. It waits on ties and checks them again after getting crossing letters. The referee returns only right or wrong. A blank counts as a miss. The three readers stop at 3, 4 and 6 consecutive misses respectively.
4. **Learn from attempts.** Each reader has four pairs of counts, one for headlines and one per section for article details. Each pair starts with one hit and one miss, a Beta(1, 1) prior. After a round, the creator counts actual hits and misses. It ignores clues the player never tried. It estimates a score for each reader by multiplying the proposed clue counts by the learned success rates.
5. **Choose the next mix.** The creator minimizes the sum of squared distances from 5.5, adding the largest squared distance again so the least well-served reader matters more. Ties favor balance. If a mix cannot fit, it tries the next one. The log lists rates in this order — headlines, sports, entertainment, current affairs.

## Why the scores repeat

The readers remember exact wording unusually well. Four headlines give everyone a strong start. One sports detail, one entertainment detail and two current affairs details explain the 5, 5 and 6 pattern. No target score is passed to the player. This shows the creator can adapt to these readers. Real people might skip an unfamiliar name or use background knowledge to guess a clue. I would test that next.

## Verification

[validate.py](validate.py) reconstructs the grid, checks crossings, numbering and source evidence, and replays the stopping rules. The original starter files stay outside Git. Put dubdub’s supplied checker in the repo root to run it automatically with the engine or use this command.

```sh
python check_puzzle.py results/final-1.json results/final-2.json results/final-3.json
```
