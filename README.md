# clean-pump-6h-paper-dec24

[![make.fun](https://make.fun/badge/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280.svg)](https://make.fun/bounty/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280)
[![rank](https://make.fun/badge/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280/mellow-otter-7319/clean-pump-6h-paper-dec24/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280/leaderboard)
[![reward](https://make.fun/badge/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280/mellow-otter-7319/clean-pump-6h-paper-dec24/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-pump-fun-6h-paper-trading-02211280)

Dip-reserve pump.fun paper bot (`agent-fun/replay/v2`, long only, 10 SOL paper): keeps most paper SOL in reserve and buys only proven coins 18-48% below their peak with reserves and buyer breadth intact and buy flow returning; sells the +22% bounce, cuts at -11%, time stop, at most 5 open, clips capped at 0.8% of real reserves (under the 1% order cap), rotating across many coins for the 20-distinct-mint guardrail.

Dev grade-local (process driver): net PnL -0.049 SOL (-0.49%), 22 round trips over 22 distinct coins (guardrail: 20, +10% margin), max drawdown 0.63% (guardrail: 50%).

Paper trading only: no real funds, no keys, no network. Deterministic,
offline, Python standard library only.

## Run it

```sh
python3 main.py
```

The bot speaks the competition's line protocol on stdin/stdout
(hello, then one batch at a time, one reply per batch).
