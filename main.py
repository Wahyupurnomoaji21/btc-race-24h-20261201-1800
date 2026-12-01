"""Clean-breakout cbBTC bot for make.fun btc-race-24h-20261201-1800.

Idea: one-minute bars of cbBTC are mostly noise. A full-size round trip
costs roughly 33 bps (4 bps fee + 2 bps slippage + ~14 bps of price
impact per leg at $1,000 against this pool), so only a genuine multi-hour
trend is worth trading. This bot sits in cash through chop and only buys a
breakout that has already proved itself, then rides it with a wide
trailing stop and a momentum-based exit.

Entry (flat only): all of these must hold on the bar that just closed.
  * the close is a fresh 120-bar high (at least 5 bps above the highest
    close of the previous 120 bars),
  * the 120-bar return is at least +60 bps,
  * that 120-bar move beats 0.8x the random-walk noise implied by the
    recent mean absolute 1-minute move (so a driftless chop that happens
    to print +60 bps over two hours does not qualify),
  * the fast EMA (12) sits above the slow EMA (60) and the close sits
    above the slow EMA (the trend points up on both horizons).

Exit (long only): whichever comes first.
  * trailing stop: the close falls 200 bps below the highest close seen
    since entry,
  * momentum reversal: the 120-bar return falls to -80 bps or worse.
After any sell the bot waits 60 bars before it may enter again.

Everything is deterministic: no wall clock, no network, no randomness.
All decisions use only the bars the harness has sent so far.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- strategy constants (all in bars / basis points) ---
FAST_LEN = 12
SLOW_LEN = 60
LOOKBACK = 120            # bars for momentum, breakout window and regime check
ENTRY_MOM_BPS = 60        # 120-bar return needed to buy
BREAKOUT_MARGIN_BPS = 5   # close must beat the 120-bar high by this much
REGIME_FACTOR = 0.8       # momentum must beat this x the ATR-implied noise
ATR_WINDOW = 60           # bars for the mean absolute 1-minute move
TRAIL_BPS = 200           # trailing stop below the peak since entry
EXIT_MOM_BPS = -80        # 120-bar return that forces an exit
COOLDOWN_BARS = 60        # bars to wait after a sell before re-entering
MAX_SLIPPAGE_BPS = 200    # per-order slippage guard vs the latest close


class CleanBreakout:
    """State for one run: price history plus the trend filters."""

    def __init__(self):
        self.closes = []          # closes seen so far, as floats (USDC)
        self.ema_fast = None
        self.ema_slow = None
        self.mean_abs_move = 0.0  # mean |1-min return|, as a fraction
        self._moves_seen = 0
        self.peak = 0.0           # highest close since entry
        self.cool_until = -1      # first bar index allowed to buy again

    def _note_close(self, price):
        if self.closes:
            move = abs(price - self.closes[-1]) / self.closes[-1]
            if self._moves_seen == 0:
                self.mean_abs_move = move
            else:
                step = min(self._moves_seen + 1, ATR_WINDOW)
                self.mean_abs_move += (move - self.mean_abs_move) / step
            self._moves_seen += 1
        self.closes.append(price)
        fast_k = 2.0 / (FAST_LEN + 1)
        slow_k = 2.0 / (SLOW_LEN + 1)
        self.ema_fast = price if self.ema_fast is None else self.ema_fast + fast_k * (price - self.ema_fast)
        self.ema_slow = price if self.ema_slow is None else self.ema_slow + slow_k * (price - self.ema_slow)

    def _momentum_bps(self):
        """Return over the last LOOKBACK bars, in basis points."""
        now = self.closes[-1]
        then = self.closes[-1 - LOOKBACK]
        return (now - then) * 10000.0 / then

    def _is_clean_breakout(self):
        """True when the close breaks the 120-bar high on a real trend."""
        price = self.closes[-1]
        if len(self.closes) <= LOOKBACK:
            return False
        if self._momentum_bps() < ENTRY_MOM_BPS:
            return False
        # Random-walk noise over LOOKBACK bars: mean 1-min move x sqrt(n).
        noise_bps = self.mean_abs_move * 10000.0 * math.sqrt(LOOKBACK)
        if self._momentum_bps() < REGIME_FACTOR * noise_bps:
            return False
        if self.ema_fast <= self.ema_slow or price <= self.ema_slow:
            return False
        window_high = max(self.closes[-1 - LOOKBACK:-1])
        return price >= window_high * (1.0 + BREAKOUT_MARGIN_BPS / 10000.0)

    def _should_exit(self):
        price = self.closes[-1]
        if price > self.peak:
            self.peak = price
        if (self.peak - price) * 10000.0 / self.peak >= TRAIL_BPS:
            return True
        if len(self.closes) > LOOKBACK and self._momentum_bps() <= EXIT_MOM_BPS:
            return True
        return False

    def decide(self, state, batch):
        """One reply's orders for the bar that just closed."""
        bars = [b for b in batch["bars"] if b["symbol"] == SYMBOL]
        if not bars:
            return []
        price = state.close(SYMBOL)
        if price is None:
            return []
        # Build history from warm-up bars too, but never trade on them:
        # their orders would be rejected and the history is what the
        # warm-up is for.
        index = len(self.closes)
        self._note_close(float(price))
        if state.warming_up:
            return []
        holding = state.positions.get(SYMBOL)
        if holding is not None and holding.qty > 0:
            if self._should_exit():
                self.cool_until = index + COOLDOWN_BARS
                return [{"side": "sell", "symbol": SYMBOL, "qty": holding.qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []
        if index < self.cool_until:
            return []
        if self._is_clean_breakout():
            self.peak = float(price)
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": state.cash,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


def on_batch(state, batch):
    return BOT.decide(state, batch)


BOT = CleanBreakout()

if __name__ == "__main__":
    makefun_bars.run(on_batch)
