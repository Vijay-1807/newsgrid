# Newsgrid

A news crossword creator learns how many headline clues to use by watching three fixed players. Its target is **5 or 6 correct answers out of 8 per reader**. The final creator reached it in **8 of 9** plays, against **1 of 9** with learning disabled.

[Design note](results/choices.pdf) · [Improvement log](results/improvement.json) · [Evaluation](results/evaluation.json) · [Offline game](results/play.html)

## Run

Use Python 3.9+ and curl. No API keys or Python packages are needed. Open `results/play.html` locally to play immediately. Click a clue to type. Press Enter at a crossing to switch direction.

```sh
git clone https://github.com/Vijay-1807/newsgrid.git
cd newsgrid
python run.py
```

This fetches the articles, runs five updates, freezes the policy, evaluates three new dates, scores the control and writes the JSON files and game. The first download takes several minutes. Reruns use the local cache. The PDF describes the original run and stays fixed.

```sh
python -m unittest -v
python run.py --train-only --out practice
python run.py --end 2026-12-30 --out replay
```

The tests use the checked-in results offline. The second command runs just the five training days. The third takes eight consecutive days ending on the specified date.

### Data and verification

[The Guardian](https://www.theguardian.com/) supplied the headlines and excerpts. [The manifest](sources.json) pins 229 article URLs in reading order, including distractors. The fetcher checks the publisher's datePublished field and reads the article paragraphs. For other dates it discovers stories from section archives. Compare corpus hashes before comparing runs. If a download fails, retry later to resume. An unavailable page or changed markup may prevent exact reproduction.

[validate.py](validate.py) checks grid runs, connectivity, source evidence, dates, numbering and attempt histories. If the supplied dubdub checker is present in the repo root, it also runs after every puzzle. Starter files are excluded from Git. With the original checker, run

```sh
python check_puzzle.py results/final-1.json results/final-2.json results/final-3.json
```

## The experiment

| December 2026 | Sports | Entertainment | Current affairs | Initial policy on same day |
|---|---:|---:|---:|---|
| 23 · train | 4 | 5 | 4 | 4 / 5 / 4 |
| 24 · train | 7 | 6 | 7 | 4 / 4 / 4 |
| 25 · train | 5 | 5 | 6 | 4 / 4 / 4 |
| 26 · train | 5 | 6 | 5 | 4 / 5 / 4 |
| 27 · train | 6 | 5 | 5 | 4 / 4 / 4 |
| [28 · frozen](results/final-1.json) | 5 | 5 | 6 | 4 / 4 / 4 |
| [29 · frozen](results/final-2.json) | 5 | 5 | 7 | 4 / 5 / 4 |
| [30 · frozen](results/final-3.json) | 5 | 5 | 6 | 4 / 4 / 4 |

1. **Create.** [creator.py](creator.py) masks a word in a headline or short sentence. It favors recurring names. Search uses a date seed, tries perpendicular crossings, rejects unintended neighbors and scores complete fills for topic balance, crossings and clue quality. Each answer uses a different article.
2. **Play.** [run.py](run.py) gives [player.py](player.py) only public clues, cell paths, permitted reading, the miss limit and a yes/no referee. Each reader indexes headlines plus full articles in their section. It ranks guesses by matching nearby tokens and confirmed letters, attempts the highest-confidence slot first and passes when evidence is weak. It tries each slot once and stops after 3, 4 or 6 consecutive misses respectively.
3. **Update.** Start with one pseudo-success and one pseudo-failure per persona and clue type. Count only attempted slots. For each mix, estimate expected solves using the posterior means and minimize the sum of squared deviations from 5.5 plus the largest squared deviation. Ties favor a balanced mix. If a grid cannot fit, try the next mix. Log vectors follow headline, sports detail, entertainment detail, current-affairs detail order. The next mix is a proposal. The following round records the actual fill.
4. **Compare.** An independent creator starts from the same prior every day with the same date seed and articles. Its scores never enter training. The policies can choose different stories. Mean distance to the band averages max(5 − solves, 0, solves − 6). On the three unseen days this fell from 0.889 to 0.111. The reader has unusually good verbatim recall. Human difficulty remains untested.

## Walkthrough

Start with the second training day. Six headline clues overshot the target for two readers. Compare the next proposed mix with round three, then inspect the frozen [policy counts](results/policy.json). In final-2 the current-affairs reader also recovered EVE, a sports detail. That extra answer shows why a clue's section alone cannot predict who will solve it.
