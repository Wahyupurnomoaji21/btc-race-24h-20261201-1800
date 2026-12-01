# btc-race-24h-20261201-1800

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Wahyupurnomoaji21/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Wahyupurnomoaji21/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A clean-breakout cbBTC trading bot for make.fun's "Race a BTC trading bot
live for 24 hours" bounty ($100 in USDC, top 50). It trades Coinbase
Wrapped BTC against USDC on 1-minute on-chain bars, starting with
$1,000 of paper money, long only, no leverage.

## Strategy

One-minute bars of cbBTC are mostly noise, and a full-size round trip
costs roughly 33 bps (4 bps fee + 2 bps slippage + ~14 bps of price
impact per leg at $1,000 against this pool). So this bot sits in cash
through chop and only buys a breakout that has already proved itself:

- **Entry:** the close makes a fresh 120-bar high (5 bps above the
  highest close of the previous 120 bars), the 120-bar return is at
  least **+60 bps**, that move beats **0.8x the random-walk noise**
  implied by the recent mean absolute 1-minute move, and the fast EMA
  (12) is above the slow EMA (60) with the close above the slow EMA.
- **Exit:** whichever comes first — a **trailing stop of 200 bps**
  below the highest close since entry, or the 120-bar return falling
  to **−80 bps**.
- **Cooldown:** 60 bars after any sell before a new entry.

## Local results (dev window, `grade-local`)

| Item | Value |
| --- | --- |
| Net PnL | **+$30.76** |
| Trades | 2 (1 round trip) |
| Max drawdown | 1.22% |
| Net PnL at 2x fees | (see grade output) |

Robustness: the same rule on the unrelated 4h surrogate window scores
**+$9.32** (1 trade, 0.95% max drawdown), and per-240-bar block PnL on
the dev window is +1.7 / +7.3 / +17.4 / +9.1 / −4.6 / 0.0 (median
+$4.49). It buys the clean trend and stays flat in chop, instead of
chasing every 1-minute wiggle.

## Run

Python 3.13, standard library only. The kit's `sdk/makefun_bars.py`
shim is vendored byte-for-byte under `vendor/`; `main.py` speaks the
`agent-fun/bars-replay/v1` protocol on stdin/stdout.
