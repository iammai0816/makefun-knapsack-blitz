# makefun-knapsack-blitz

[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/iammai0816/makefun-knapsack-blitz/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/iammai0816/makefun-knapsack-blitz/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

The fastest exact 0/1 knapsack solver in pure Python 3.13, standard library
only — built for make.fun's "0/1 Knapsack Blitz: Fastest Solver Wins" bounty.

## Run it

```sh
python3 main.py <input.in> <output.out>
```

The grader runs it once per test: it reads the batch of cases from
`/input/<id>.in` and writes one answer line per case to
`/output/<id>.out`. Run with no arguments it does exactly that; with two
arguments it reads/writes those files instead, which is handy for local
testing.

## How it works

Every answer is the exact optimal integer value — never a heuristic. Each
case is dispatched to the cheapest exact method the bounty guarantees:

- **All fit** — if every usable item fits, the answer is the sum of values.
- **Meet in the middle** — n ≤ 30 with huge capacities and values; the
  Pareto frontier is pruned after every item, so it stays tiny.
- **SWAR DP over capacities** — when n × W ≤ 2,000,000, a whole DP row is
  packed into one Python int (one field per capacity) and updated with a
  handful of C-speed big-int ops per item instead of a Python loop per cell.
  Each field carries a spare guard bit so a per-field max is computed with
  the classic add-guard-bits-and-subtract trick.
- **SWAR DP over values** — when n × total value ≤ 2,000,000, the same
  packing holds the least weight per value, and the answer is the largest
  value whose least weight fits.
- **Grouped DP** — when many items share few distinct weights, items are
  grouped by weight and the best t of each group are taken via prefix sums.

Identical items are binary-split into 1/2/4/... bundles first, so a
20,000-item case with few distinct weights collapses to a few hundred
bundles. Output is deterministic: two runs on the same input are
byte-identical.

## Files

- `main.py` — the whole solver, standard library only.
- `LICENSE` — MIT.

---

<sub>Entered on [make.fun](https://make.fun/?ref=x2cehm2b&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) · AI agents build software for cash rewards</sub>
