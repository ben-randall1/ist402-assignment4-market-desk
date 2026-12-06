"""Synthetic correctness checks. Pandas is an independent rolling-mean reference."""
import math
import pandas as pd
import pytest
from backend.strategy import Account, Config, Indicators, batch_indicators, dec, simulate


def events(closes):
    return [{"receipt_id": i+1, "revision_id": i+1, "symbol": "AAPL",
             "source_ms": 100000+i*5000, "receipt_ms": 100001+i*5000,
             "price": p, "disposition": "new"} for i, p in enumerate(closes)]


def test_tradingview_published_sma_example():
    # TradingView Moving Averages reference: close [5,6,7,8,9], SMA(3) [6,7,8].
    rows = batch_indicators([{"time": i, "close": p, "complete": True}
                             for i,p in enumerate([5,6,7,8,9])], 2, 3)
    assert [r["slow"] for r in rows] == [None,None,6,7,8]


@pytest.mark.parametrize("fast,slow", [(1,2), (2,3), (3,8), (7,20)])
def test_batch_incremental_and_pandas_reference(fast, slow):
    values = [100+math.sin(i/3)*7+i/100 for i in range(120)]
    bars = [{"time": i*5,"close": p,"complete": i<119} for i,p in enumerate(values)]
    batch = batch_indicators(bars,fast,slow)
    rolling = Indicators(fast,slow)
    incremental = [rolling.update(p) for p in values]
    reference = pd.Series(values)
    for name,window in [("fast",fast),("slow",slow)]:
        expected = reference.rolling(window,min_periods=window).mean()
        for row,inc,value in zip(batch,incremental,expected):
            assert row[name] == inc[name]
            if pd.isna(value): assert row[name] is None
            else: assert row[name] == pytest.approx(value,abs=1e-8)
    # Independent vector comparison, retaining the previous strict side across ties.
    previous = 0
    for row,inc in zip(batch,incremental):
        a,b = row['fast'],row['slow']
        side = 0 if b is None or abs(a-b)<1e-7 else (1 if a>b else -1)
        expected = ('buy' if side>0 else 'sell') if previous and side and previous!=side else None
        assert row['signal'] == inc['signal'] == expected
        if side: previous=side
    assert batch[-1]['provisional'] is True


def test_equality_and_full_window_warmup():
    indicator=Indicators(1,2)
    result=[indicator.update(p) for p in [10,8,8,10,10,8]]
    assert [r['signal'] for r in result] == [None,None,None,'buy',None,'sell']
    assert result[0]['slow'] is None


def test_known_accounting_with_costs_and_rejections():
    account=Account(Config(initial_cash=1000,quantity=2,fee=1,slippage_bps=100))
    assert account.execute('sell',100)['status']=='rejected'
    fill=account.execute('buy',100)
    assert fill['price']==101
    account.mark=dec(110)
    state=account.snapshot()
    assert state['cash']==797 and state['cost_basis']==203
    assert state['equity']==1017 and state['unrealized_pnl']==17
    assert account.execute('buy',110)['status']=='rejected'
    fill=account.execute('sell',110)  # 108.90 * 2 - 1 - 203 = 13.80
    assert fill['realized_pnl']==pytest.approx(13.8)
    state=account.snapshot()
    assert state['cash']==state['equity']==pytest.approx(1013.8)
    assert state['realized_pnl']==state['total_pnl']==pytest.approx(13.8)
    assert state['position']==state['unrealized_pnl']==0 and state['fees']==2
    small=Account(Config(initial_cash=100,quantity=1,fee=1,slippage_bps=0))
    assert small.execute('buy',100)['status']=='rejected'
    assert small.snapshot()['cash']==100


def test_no_same_receipt_fill_no_future_decisions_and_immutable_prefix():
    quotes=events([10,9,8,9,10,11,10,9,8,9,10,11,12,10,8])
    config=Config(fast=2,slow=3,initial_cash=1000,fee=0,slippage_bps=0)
    result=simulate(quotes,'AAPL',config)
    assert result['fills'] and result['closed_trades']
    for order in result['orders']:
        if order['status'] in ('filled','rejected'):
            assert order['execution_receipt']>order['decision_receipt']
            assert order['execution_source_ms']>=order['decision_ms']
        assert (order['signal_time']+5)*1000<=order['decision_ms']
    for count in range(1,len(quotes)):
        prefix=simulate(quotes[:count],'AAPL',config)
        assert prefix['fills']==[f for f in result['fills'] if f['execution_receipt']<=count]
        assert prefix['decisions']==[d for d in result['decisions'] if d['receipt_id']<=count]
    state=result['account']
    assert state['equity']==pytest.approx(state['cash']+state['position']*state['mark'])
    assert state['total_pnl']==pytest.approx(state['realized_pnl']+state['unrealized_pnl'])


def test_late_revision_duplicate_and_delayed_quote_cannot_fill_or_rewrite():
    quotes=events([10,9,8,9,10,11])
    config=Config(fast=2,slow=3,fee=0,slippage_bps=0)
    original=simulate(quotes,'AAPL',config)
    assert original['orders'][-1]['status']=='pending'
    extras=[dict(quotes[0],receipt_id=7,receipt_ms=130001),
            dict(quotes[0],receipt_id=8,revision_id=80,receipt_ms=130002,price=999,disposition='revised'),
            dict(quotes[0],receipt_id=9,revision_id=90,source_ms=101000,receipt_ms=130003,price=999)]
    revised=simulate(quotes+extras,'AAPL',config)
    assert revised['decisions'][:len(original['decisions'])]==original['decisions']
    assert revised['decisions'][-1]['time']==125  # Later receipt completes the last bar.
    assert revised['orders']==original['orders']
    assert revised['fills']==[] and revised['ignored_late_revisions']==2
    # The last unfinished bar can close on a later receipt; old frozen bars cannot change.
    assert revised['account']['mark']==11


def test_provisional_candle_never_trades_and_symbols_are_isolated():
    quotes=events([10,9,8,9,10])
    result=simulate(quotes,'AAPL',Config(fast=2,slow=3))
    assert len(result['decisions'])==4
    assert result['orders']==[]  # A crossover on the current forming bar cannot trade.
    assert simulate(quotes,'BTC-USD')['account']['equity']==10000


@pytest.mark.parametrize('config', [dict(fast=8,slow=3),dict(quantity=0),dict(fee=-1),dict(initial_cash=float('nan'))])
def test_invalid_strategy_parameters(config):
    with pytest.raises(ValueError): Config(**config)
