"""Completed-bar SMA strategy and receipt-time paper execution. No broker integration."""
from collections import deque
from dataclasses import asdict, dataclass
from decimal import Decimal


def dec(value):
    return Decimal(str(value))


def number(value):
    return round(float(value), 8)


@dataclass(frozen=True)
class Config:
    fast: int = 3
    slow: int = 8
    initial_cash: float = 10000
    quantity: float = 1
    fee: float = 1
    slippage_bps: float = 5

    def __post_init__(self):
        if not 1 <= self.fast < self.slow <= 200:
            raise ValueError("Use 1 <= fast < slow <= 200")
        for name in ("initial_cash", "quantity", "fee", "slippage_bps"):
            value = dec(getattr(self, name))
            if not value.is_finite() or value < 0:
                raise ValueError(f"Invalid {name}")
        if not 0 < self.quantity <= 1000000 or not 0 < self.initial_cash <= 1e9:
            raise ValueError("Cash and quantity must be positive and within limits")
        if self.fee > 10000 or self.slippage_bps > 1000:
            raise ValueError("Fee/slippage exceeds simulation limit")


def relation(fast, slow):
    # Suppress floating/reference noise at equality; retain the previous strict side.
    tolerance = max(abs(fast), abs(slow), dec(1)) * dec("1e-12")
    return 1 if fast - slow > tolerance else -1 if slow - fast > tolerance else 0


class Indicators:
    """Rolling sums, full-window warmup, and strict side-to-side crossover."""
    def __init__(self, fast=3, slow=8):
        Config(fast=fast, slow=slow)
        self.fast, self.slow = fast, slow
        self.values = deque()
        self.fast_sum = dec(0)
        self.slow_sum = dec(0)
        self.side = 0

    def update(self, close):
        value = dec(close)
        self.values.append(value)
        self.fast_sum += value
        self.slow_sum += value
        if len(self.values) > self.fast:
            self.fast_sum -= self.values[-self.fast-1]
        if len(self.values) > self.slow:
            self.slow_sum -= self.values.popleft()
        fast = self.fast_sum / self.fast if len(self.values) >= self.fast else None
        slow = self.slow_sum / self.slow if len(self.values) >= self.slow else None
        signal = None
        if slow is not None:
            side = relation(fast, slow)
            if side and self.side and side != self.side:
                signal = "buy" if side > 0 else "sell"
            if side:
                self.side = side
        return {"fast": number(fast) if fast is not None else None,
                "slow": number(slow) if slow is not None else None, "signal": signal}


def batch_indicators(bars, fast=3, slow=8):
    """Independent slice-and-sum calculation, also used for the corrected chart."""
    Config(fast=fast, slow=slow)
    closes, result, side = [], [], 0
    for bar in bars:
        closes.append(dec(bar["close"]))
        a = sum(closes[-fast:]) / fast if len(closes) >= fast else None
        b = sum(closes[-slow:]) / slow if len(closes) >= slow else None
        signal = None
        if b is not None:
            current = relation(a, b)
            if current and side and current != side:
                signal = "buy" if current > 0 else "sell"
            if current:
                side = current
        result.append({"time": bar["time"], "fast": number(a) if a is not None else None,
                       "slow": number(b) if b is not None else None, "signal": signal,
                       "provisional": not bar["complete"]})
    return result


class Account:
    def __init__(self, config):
        self.config = config
        self.cash = dec(config.initial_cash)
        self.quantity = self.cost = self.realized = self.fees = dec(0)
        self.mark = None

    def execute(self, side, quote):
        quantity = dec(self.config.quantity) if side == "buy" else self.quantity
        fee = dec(self.config.fee)
        multiplier = dec(1) + dec(self.config.slippage_bps) / 10000 * (1 if side == "buy" else -1)
        price = dec(quote) * multiplier
        if side == "buy" and self.quantity:
            return {"status": "rejected", "reason": "Already long; no pyramiding"}
        if side == "sell" and not self.quantity:
            return {"status": "rejected", "reason": "Flat; short selling disabled"}
        if side == "buy" and price * quantity + fee > self.cash:
            return {"status": "rejected", "reason": "Insufficient cash including fee/slippage"}
        realized = dec(0)
        if side == "buy":
            self.cost = price * quantity + fee
            self.cash -= self.cost
            self.quantity = quantity
        else:
            proceeds = price * quantity - fee
            realized = proceeds - self.cost
            self.realized += realized
            self.cash += proceeds
            self.quantity = self.cost = dec(0)
        self.fees += fee
        return {"status": "filled", "reason": "Simulated later-quote execution", "price": number(price), "quantity": number(quantity),
                "fee": number(fee), "realized_pnl": number(realized)}

    def snapshot(self):
        value = self.quantity * (self.mark or dec(0))
        equity = self.cash + value
        return {"cash": number(self.cash), "position": number(self.quantity),
                "cost_basis": number(self.cost), "mark": number(self.mark) if self.mark is not None else None,
                "realized_pnl": number(self.realized), "unrealized_pnl": number(value-self.cost),
                "equity": number(equity), "total_pnl": number(equity-dec(self.config.initial_cash)),
                "fees": number(self.fees), "return_pct": number((equity/dec(self.config.initial_cash)-1)*100)}


def simulate(events, symbol, config=None):
    """Fold receipts only. Freeze bars when first eligible, never rewrite past decisions.

    A signal at receipt N cannot fill on N. Only a later first-seen quote whose
    source time is at/after the decision clock can fill it. Revisions/duplicates
    and delayed pre-decision prices cannot become fictional next-open fills.
    """
    config = config or Config(quantity=0.01 if symbol == "BTC-USD" else 1)
    account, indicator = Account(config), Indicators(config.fast, config.slow)
    buckets, seen, orders, fills, signals, curve, decisions = {}, set(), [], [], [], [], []
    pending, clock, last_bar, mark_time = None, 0, -1, -1
    ignored, completed, peak, drawdown = 0, 0, dec(config.initial_cash), dec(0)
    for event in events:
        if event["symbol"] != symbol:
            continue
        clock = max(clock, event["receipt_ms"])
        fresh = event["revision_id"] not in seen
        seen.add(event["revision_id"])
        first = fresh and event["disposition"] == "new"
        if first and event["source_ms"] >= mark_time:
            account.mark, mark_time = dec(event["price"]), event["source_ms"]
        if pending and first and event["source_ms"] >= pending["decision_ms"]:
            execution = account.execute(pending["side"], event["price"])
            pending.update(execution, execution_receipt=event["receipt_id"], execution_ms=clock,
                           execution_source_ms=event["source_ms"])
            if execution["status"] == "filled":
                fills.append({**pending, "quote": event["price"], **account.snapshot()})
            pending = None
        if fresh:
            bucket = event["source_ms"] // 5000 * 5
            if bucket <= last_bar:
                ignored += 1
            else:
                buckets.setdefault(bucket, {})[event["source_ms"]] = event
        # All data used here has arrived by this receipt, including revisions.
        for bucket in sorted(b for b in buckets if (b+5)*1000 <= clock):
            points = buckets.pop(bucket)
            close = points[max(points)]["price"]
            values = indicator.update(close)
            completed += 1
            last_bar = bucket
            decision = {"time": bucket, "receipt_id": event["receipt_id"], "decision_ms": clock,
                        "close": close, **values}
            decisions.append(decision)
            if values["signal"]:
                signals.append(decision)
                if pending:
                    pending.update(status="cancelled", reason="Superseded by newer crossover")
                pending = {"id": len(orders)+1, "side": values["signal"], "signal_time": bucket,
                           "decision_receipt": event["receipt_id"], "decision_ms": clock,
                           "status": "pending", "reason": "Waiting for a later eligible source quote"}
                orders.append(pending)
        state = account.snapshot()
        equity = dec(state["equity"])
        peak = max(peak, equity)
        drawdown = max(drawdown, (peak-equity)/peak*100)
        curve.append({"receipt_id": event["receipt_id"], "time_ms": clock, **state})
    return {"engine": "receipt-sma-v1", "symbol": symbol, "config": asdict(config),
            "through": events[-1]["receipt_id"] if events else 0,
            "start_ms": curve[0]["time_ms"] if curve else None, "end_ms": clock or None,
            "account": account.snapshot(), "orders": orders, "fills": fills, "signals": signals,
            "decisions": decisions, "equity_curve": curve, "completed_bars": completed,
            "ignored_late_revisions": ignored, "max_drawdown_pct": number(drawdown),
            "closed_trades": sum(f["side"] == "sell" for f in fills),
            "pending_orders": int(pending is not None)}
