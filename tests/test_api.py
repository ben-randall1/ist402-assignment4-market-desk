from fastapi.testclient import TestClient
from backend.main import create_app


def test_websocket_database_chart_contract_and_failure(tmp_path):
    app=create_app(tmp_path / "market.db",live=False)
    with TestClient(app) as client:
        # Synthetic fixtures test the integration contract, never claimed as live Yahoo evidence.
        app.state.store.ingest({"id":"AAPL","time":100000,"price":10,"day_volume":100},100001)
        app.state.store.ingest({"id":"AAPL","time":102000,"price":12,"day_volume":120},102001)
        with client.websocket_connect('/ws') as ws:
            packet=ws.receive_json()
            assert packet['candles'][0]['close'] == 12
            assert packet['candles'][0]['volume'] == 20
            assert packet['stats']['receipts'] == 2
            ws.send_json({'action':'disconnect'})
            assert ws.receive_json()['feed']['state'] == 'unavailable'
            ws.send_json({'action':'replay'})
            packet=ws.receive_json()
            assert packet['mode'] == 'replay'
            assert packet['candles'] == []
            packet=ws.receive_json()
            assert packet['cursor'] == 1
            assert packet['candles'][0]['close'] == 10
            packet=ws.receive_json()
            assert packet['replay_finished'] is True
            assert packet['candles'][0]['close'] == 12
        assert len(client.get('/api/observations').json()) == 2
        assert client.get('/api/candles?through=1').json()['candles'][0]['close'] == 10
        assert client.get('/api/observations?limit=1001').status_code == 422


def test_rejects_cross_site_control_channel(tmp_path):
    app=create_app(tmp_path / "market.db",live=False)
    from starlette.websockets import WebSocketDisconnect
    import pytest
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/ws',headers={'origin':'https://example.com'}): pass


def test_frozen_backtest_persists_and_does_not_consult_future_revisions(tmp_path):
    path=tmp_path / 'market.db'
    app=create_app(path,live=False)
    with TestClient(app) as client:
        for i,p in enumerate([10,9,8,9,10,11,10,9,8,9,10,11]):
            app.state.store.ingest({'id':'AAPL','time':100000+i*5000,'price':p},100001+i*5000)
        stats=app.state.store.stats()
        result=client.post('/api/backtests',json={'fast':2,'slow':3,'fee':0,'slippage_bps':0}).json()
        assert result['id']==1 and result['fills']
        assert app.state.store.stats()==stats  # Runs never append/rewrite market receipts.
        app.state.store.ingest({'id':'AAPL','time':100000,'price':999},200001)
        assert client.get('/api/backtests/1').json()==result
        repeated=client.post('/api/backtests',json={'through':12,'fast':2,'slow':3,'fee':0,'slippage_bps':0}).json()
        assert repeated['orders']==result['orders'] and repeated['account']==result['account']
        assert client.post('/api/backtests',json={'fast':8,'slow':3}).status_code==422
        assert client.post('/api/backtests',json={'symbol':'FAKE'}).status_code==422
        assert client.get('/api/backtests/999').status_code==404
    restored=create_app(path,live=False)
    with TestClient(restored) as client:
        assert client.get('/api/backtests/1').json()==result
        assert len(client.get('/api/backtests').json())==2
