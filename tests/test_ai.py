"""Synthetic/mocked integration checks. None of these are live OpenAI evidence."""
import asyncio
import base64
import io
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from backend.ai import AIDesk, OpenAIProvider, ProviderError, validate_image
from backend.main import create_app
from backend.store import Store


class FakeProvider:
    def __init__(self, text='{"action":"hold","explanation":"Synthetic test hold"}', during=None):
        self.text, self.during, self.calls = text, during, []

    def status(self):
        return {"configured": True, "provider": "MOCK ONLY", "model": "mock", "audio_model": "mock"}

    async def respond(self, context, question, **kwargs):
        self.calls.append((context, question, kwargs))
        if self.during:
            self.during()
        if isinstance(self.text, Exception):
            raise self.text
        return {"text": self.text, "model": "mock", "response_id": "mock-response"}

    async def audio(self, context, sdp):
        self.calls.append((context, sdp))
        raise ProviderError("Mock audio-session failure")


def png():
    data=io.BytesIO()
    Image.new('RGB',(20,20)).save(data,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(data.getvalue()).decode()


def desk_with_buy(tmp_path, provider=None):
    store=Store(tmp_path/'ai.sqlite3')
    feed=type('Feed',(),{'status':lambda self:{'state':'live'}})()
    clock=[100001]
    desk=AIDesk(store,feed,True,provider or FakeProvider('{"action":"buy","explanation":"Confirms the synthetic crossover"}'),lambda:clock[0])
    # Slow SMA establishes a falling side, then the last completed bar crosses upward.
    for i,p in enumerate([10,9,8,7,6,5,4,3,2,20,20]):
        stamp=100000+i*5000
        store.ingest({'id':'AAPL','time':stamp,'price':p},stamp+1)
    clock[0]=150001
    return desk,store,clock


def test_preview_is_frozen_and_never_trades(tmp_path):
    desk,store,clock=desk_with_buy(tmp_path)
    result=asyncio.run(desk.decide('AAPL',through=10,mode='replay'))
    assert result['context']['through']==10 and result['context']['mode']=='replay'
    assert result['status']=='skipped' and desk.view('AAPL')['orders']==[]
    assert all(e['receipt_id']<=10 for e in result['context']['latest_observations'])
    frozen=json.dumps(result,sort_keys=True)
    store.ingest({'id':'AAPL','time':100000,'price':999},160001)
    assert json.dumps(desk.view('AAPL')['decisions'][0]['context'],sort_keys=True)==json.dumps(result['context'],sort_keys=True)
    assert json.dumps(result,sort_keys=True)==frozen


@pytest.mark.parametrize('text',[
    '{}','not json','{"action":"BUY","explanation":"bad"}',
    '{"action":"buy","explanation":"ok","quantity":1000000}',
    '{"action":"sell","explanation":" "}', '{"action":"hold","explanation":123}',
])
def test_invalid_model_output_fails_closed(tmp_path,text):
    desk,_,_=desk_with_buy(tmp_path,FakeProvider(text))
    result=asyncio.run(desk.decide('AAPL'))
    assert result['status']=='invalid' and not desk.view('AAPL')['orders']


def test_unavailable_provider_is_audited(tmp_path):
    desk,_,_=desk_with_buy(tmp_path,FakeProvider(ProviderError('Mock timeout')))
    result=asyncio.run(desk.decide('AAPL'))
    assert result['status']=='unavailable' and desk.view('AAPL')['account']['cash']==10000
    assert desk.view('AAPL')['decisions'][0]['reason']=='Mock timeout'


def test_forward_bot_waits_past_response_and_accounts_for_costs(tmp_path):
    desk,store,clock=desk_with_buy(tmp_path)
    # Arm before the final quote, so a NEW completed crossover triggers the provider.
    state=desk.states['AAPL'];state.update(enabled=True,cursor=10,last_bar=140)
    async def scenario():
        await desk.tick('AAPL')
        order=state['orders'][0]
        assert order['status']=='pending' and order['after_receipt']==11
        assert desk.provider.calls[0][0]['sma_decision']['signal']=='buy'
        # Duplicate, revision, and pre-decision delayed quote cannot execute.
        store.ingest({'id':'AAPL','time':150000,'price':20},150002)
        store.ingest({'id':'AAPL','time':150000,'price':21},150003)
        store.ingest({'id':'AAPL','time':149999,'price':19},150004)
        clock[0]=150004;await desk.tick('AAPL')
        assert order['status']=='pending'
        store.ingest({'id':'AAPL','time':151000,'price':20},151001)
        clock[0]=151001;await desk.tick('AAPL')
        assert order['status']=='filled' and order['execution_receipt']>order['after_receipt']
        assert order['execution_source_ms']>=order['decision_ms']
        assert desk.view('AAPL')['account']['cash']==pytest.approx(9978.99)
        assert desk.view('AAPL')['account']['fees']==1
    asyncio.run(scenario())
    history=desk.view('AAPL')['decisions']
    restored=AIDesk(store,desk.feed,True,desk.provider,lambda:clock[0])
    assert not restored.view('AAPL')['enabled']
    assert restored.view('AAPL')['account']==desk.view('AAPL')['account']
    assert restored.view('AAPL')['decisions']==history


@pytest.mark.parametrize('behavior',['hold','disagree','stopped','superseded','stale'])
def test_context_recheck_and_vetoes(tmp_path,behavior):
    text='{"action":"buy","explanation":"Synthetic confirm"}'
    if behavior=='hold':text='{"action":"hold","explanation":"Synthetic hold"}'
    if behavior=='disagree':text='{"action":"sell","explanation":"Synthetic disagreement"}'
    provider=FakeProvider(text)
    desk,store,clock=desk_with_buy(tmp_path,provider)
    desk.states['AAPL'].update(enabled=True,cursor=10,last_bar=140)
    if behavior=='stopped':provider.during=lambda:desk.stop('AAPL')
    if behavior=='superseded':provider.during=lambda:store.ingest({'id':'AAPL','time':155000,'price':22},155001)
    if behavior=='stale':provider.during=lambda:clock.__setitem__(0,200000)
    asyncio.run(desk.tick('AAPL'))
    assert not desk.view('AAPL')['orders']


def test_quote_arriving_during_model_call_is_never_backfilled(tmp_path):
    desk,store,clock=desk_with_buy(tmp_path)
    desk.states['AAPL'].update(enabled=True,cursor=10,last_bar=140)
    def during():
        store.ingest({'id':'AAPL','time':151000,'price':20},151001)
        clock[0]=151001
    desk.provider.during=during
    async def scenario():
        await desk.tick('AAPL')
        order=desk.view('AAPL')['orders'][0]
        assert order['after_receipt']==12
        await desk.tick('AAPL')
        assert order['status']=='pending'
        clock[0]+=31000;await desk.tick('AAPL')
        assert order['status']=='cancelled'
    asyncio.run(scenario())


def test_ai_api_chat_vision_audio_errors_and_origin(tmp_path,monkeypatch):
    provider=FakeProvider()
    app=create_app(tmp_path/'api.sqlite3',live=False,ai_provider=provider)
    with TestClient(app) as client:
        app.state.store.ingest({'id':'AAPL','time':100000,'price':10},100001)
        assert client.post('/api/ai/chat',json={'question':'Explain cash'}).json()['model']=='mock'
        response=client.post('/api/ai/vision',json={'image':png()})
        assert response.status_code==200 and len(response.json()['image_sha256'])==64
        assert provider.calls[-1][2]['image'].startswith('data:image/png;')
        assert client.post('/api/ai/vision',json={'image':'https://example.com/private'}).status_code==422
        assert client.post('/api/ai/audio',json={'sdp':'v=0\r\nmock'}).status_code==503
        assert client.post('/api/ai/audio',json={'sdp':'bad'}).status_code==422
        assert client.post('/api/ai/bot',json={'enabled':True}).status_code==503
        assert client.post('/api/ai/decision',json={'symbol':'BAD'}).status_code==422
        assert client.post('/api/ai/chat',json={},headers={'Origin':'https://attacker.test'}).status_code==403
        assert client.post('/api/ai/chat',content='{}').status_code==415
        assert client.post('/api/ai/chat',content='x'*3000001,headers={'Content-Type':'application/json'}).status_code==413


def test_real_provider_transport_payloads_and_unavailable(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    with pytest.raises(ProviderError,match='not configured'):
        asyncio.run(OpenAIProvider().respond({},'hello'))
    monkeypatch.setenv('OPENAI_API_KEY','test-key-not-a-credential')
    captured=[]
    def handle(request):
        captured.append(request)
        if request.url.path.endswith('/calls'):
            return httpx.Response(201,text='v=0\r\nmock-answer')
        return httpx.Response(200,json={'id':'mock','status':'completed','model':'mock', 'output':[{'type':'message','content':[{'type':'output_text','text':'{"action":"hold","explanation":"mock"}'}]}]})
    provider=OpenAIProvider(httpx.MockTransport(handle))
    asyncio.run(provider.respond({'through':1},'explain',image=png(),decision=True))
    body=json.loads(captured[0].content)
    assert body['store'] is False and body['text']['format']['strict'] is True
    assert body['input'][0]['content'][1]['type']=='input_image'
    assert asyncio.run(provider.audio({'through':1},'v=0\r\noffer')).startswith('v=0')
    assert b'"tools"' not in captured[1].content and b'\\"through\\": 1' in captured[1].content
    for code in (401,429,500):
        provider=OpenAIProvider(httpx.MockTransport(lambda request:httpx.Response(code)))
        with pytest.raises(ProviderError,match=str(code)):asyncio.run(provider.respond({},'hello'))
    for payload in ([], {'status':'completed','output':['malformed']}, {'status':'incomplete'}, {'status':'completed','output':[{'type':'message','content':[{'type':'refusal','refusal':'no'}]}]}):
        provider=OpenAIProvider(httpx.MockTransport(lambda request:httpx.Response(200,json=payload)))
        with pytest.raises(ProviderError):asyncio.run(provider.respond({},'hello'))
    def timeout(request):raise httpx.ReadTimeout('test timeout')
    with pytest.raises(ProviderError,match='timed out'):
        asyncio.run(OpenAIProvider(httpx.MockTransport(timeout)).respond({},'hello'))


def test_png_validation():
    assert len(validate_image(png()))==64
    with pytest.raises(ValueError):validate_image('data:image/png;base64,bad')
