#!/usr/bin/env python3
"""Long-only cbBTC trend bot for agent-fun/bars-replay/v1.

Strategy (1-minute bars, 24h window, ~26-37 bps full-size round-trip cost):
  * Enter only on a confirmed uptrend: EMA20 above EMA90, close above EMA90,
    60-minute momentum above +20 bps, 4-hour momentum positive, price not
    stretched more than 180 bps above the slow EMA, and 1-minute realised
    volatility not extreme. Hysteresis plus a 30-bar cooldown after each exit
    keeps turnover (and therefore fees/impact) low.
  * Exit on trend failure (EMA20 below EMA90 with 60m momentum below
    -20 bps), a 140 bps trailing stop from the post-entry peak close, or a
    150 bps hard stop versus the entry close. Minimum hold 20 bars except
    for the hard stop.
  * Size at 95% of cash (capped by equity); no new buys in the last
    90 bars, where a move is unlikely to cover round-trip costs.
Deterministic: no clock, environment, randomness, network, or files.
Protocol handling is implemented here from the published schema: newline
JSON on stdin/stdout, one reply per batch echoing its seq.
"""

import json
import math
import sys

SYMBOL = "CBBTC"
FAST, SLOW = 20, 90
MOM_W, MOM_IN_BPS, MOM_OUT_BPS = 60, 20.0, -20.0
TRAIL_BPS, STOP_BPS = 140.0, 150.0
MIN_HOLD, COOLDOWN, LAST_BUY_SEQ = 20, 30, 1350
SIZE_NUM, SIZE_DEN = 95, 100
BUY_SLIPPAGE_BPS, SELL_SLIPPAGE_BPS = 70, 200
MIN_NOTIONAL = 1_000_000  # 1 USDC in quote units


class Bot:
    def __init__(self, hello):
        self.warmup = int(hello.get("warmup_bars", 0) or 0)
        self.closes = []
        self.ema_fast = None
        self.ema_slow = None
        self.holding = False
        self.entry_seq = None
        self.entry_close = None
        self.peak_close = None
        self.last_exit_seq = -10**9
        self.last_buy_attempt_seq = -10**9
        self.order_no = 0

    def _order(self, side, amount):
        self.order_no += 1
        key = "notional_quote_units" if side == "buy" else "qty"
        return {
            "side": side,
            "client_id": f"o{self.order_no}",
            "symbol": SYMBOL,
            key: str(int(amount)),
            "max_slippage_bps": BUY_SLIPPAGE_BPS if side == "buy" else SELL_SLIPPAGE_BPS,
        }

    def on_batch(self, batch):
        seq = int(batch["seq"])
        account = batch.get("account") or {}
        cash = int(account.get("cash_quote_units", 0))
        equity = int(account.get("equity_quote_units", cash))
        qty = 0
        for pos in account.get("positions") or []:
            if pos.get("symbol") == SYMBOL:
                qty = int(pos.get("qty", 0))

        bar = None
        for b in batch.get("bars") or []:
            if b.get("symbol") == SYMBOL:
                bar = b
        if bar is None:
            return []
        close = int(bar["c"])
        self.closes.append(close)
        for attr, span in (("ema_fast", FAST), ("ema_slow", SLOW)):
            prev = getattr(self, attr)
            k = 2.0 / (span + 1)
            setattr(self, attr, float(close) if prev is None else close * k + prev * (1 - k))

        # Reconcile internal trade state with the account the harness reports.
        if qty > 0 and not self.holding:
            self.holding = True
            self.entry_seq = seq
            self.entry_close = self.closes[-2] if len(self.closes) > 1 else close
            self.peak_close = close
        elif qty == 0 and self.holding:
            self.holding = False
            self.entry_seq = None
            self.entry_close = None
            self.peak_close = None
            self.last_exit_seq = seq

        if seq < self.warmup:
            return []

        n = len(self.closes)
        mom = None
        if n > MOM_W:
            mom = (close / self.closes[-1 - MOM_W] - 1.0) * 10000.0
        mom_long = mom
        if n > 240:
            mom_long = (close / self.closes[-1 - 240] - 1.0) * 10000.0

        if self.holding:
            self.peak_close = max(self.peak_close or close, close)
            held = seq - (self.entry_seq if self.entry_seq is not None else seq)
            ret_entry = (close / self.entry_close - 1.0) * 10000.0 if self.entry_close else 0.0
            drawdown_peak = (close / self.peak_close - 1.0) * 10000.0 if self.peak_close else 0.0
            trend_failed = (
                mom is not None
                and self.ema_fast < self.ema_slow
                and mom < MOM_OUT_BPS
            )
            if ret_entry <= -STOP_BPS or (
                held >= MIN_HOLD and (trend_failed or drawdown_peak <= -TRAIL_BPS)
            ):
                return [self._order("sell", qty)]
            return []

        # Flat: look for a confirmed uptrend entry.
        if mom is None or seq > LAST_BUY_SEQ:
            return []
        if seq - self.last_exit_seq < COOLDOWN:
            return []
        if seq - self.last_buy_attempt_seq < 5:
            return []
        if not (self.ema_fast > self.ema_slow and close > self.ema_slow):
            return []
        if mom <= MOM_IN_BPS or (mom_long is not None and mom_long <= 0):
            return []
        if (close / self.ema_slow - 1.0) * 10000.0 > 180.0:
            return []
        # Volatility filter: skip entries in a disorderly tape.
        window = self.closes[-61:]
        rets = [window[i] / window[i - 1] - 1.0 for i in range(1, len(window))]
        if len(rets) >= 30:
            mean = sum(rets) / len(rets)
            sd_bps = math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets)) * 10000.0
            if sd_bps > 25.0:
                return []
        spend = min(cash * SIZE_NUM // SIZE_DEN, equity * 98 // 100)
        if spend < MIN_NOTIONAL:
            return []
        self.last_buy_attempt_seq = seq
        return [self._order("buy", spend)]


def main():
    bot = None
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            bot = Bot(msg)
        elif kind == "batch":
            orders = bot.on_batch(msg) if bot is not None else []
            out.write(json.dumps(
                {"type": "reply", "seq": msg["seq"], "orders": orders},
                separators=(",", ":"),
            ) + "\n")
            out.flush()
        elif kind == "done":
            return


if __name__ == "__main__":
    main()
