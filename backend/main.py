import asyncio
import contextlib
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import yfinance as yf
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .store import Store, SOURCE
from .strategy import Config, batch_indicators, simulate
from .ai import AIDesk, ProviderError, validate_image

SYMBOLS = ["AAPL", "BTC-USD"]
ORIGINS = ("http://127.0.0.1:8000", "http://localhost:8000", "http://localhost:5173", "http://127.0.0.1:5173")


class AIRequest(BaseModel):
    symbol: str = "AAPL"
    through: int | None = Field(None, ge=0)
    mode: str = Field("stored", pattern="^(live|stored|replay)$")
    question: str = Field("Explain the workstation's current data and simulated activity.", min_length=1, max_length=2000)
    image: str | None = Field(None, max_length=2800000)
    sdp: str | None = Field(None, max_length=100000)

    @model_validator(mode="after")
    def supported(self):
        if self.symbol not in SYMBOLS:
            raise ValueError("Unsupported symbol")
        return self


class BotRequest(BaseModel):
    symbol: str = "AAPL"
    enabled: bool


class BacktestRequest(BaseModel):
    symbol: str = "AAPL"
    through: int | None = Field(None, ge=0)
    fast: int = Field(3, ge=1, le=199)
    slow: int = Field(8, ge=2, le=200)
    initial_cash: float = Field(10000, gt=0, le=1e9, allow_inf_nan=False)
    quantity: float = Field(1, gt=0, le=1000000, allow_inf_nan=False)
    fee: float = Field(1, ge=0, le=10000, allow_inf_nan=False)
    slippage_bps: float = Field(5, ge=0, le=1000, allow_inf_nan=False)

    @model_validator(mode="after")
    def valid_strategy(self):
        if self.symbol not in SYMBOLS or self.fast >= self.slow:
            raise ValueError("Choose a supported symbol and fast < slow")
        return self


class Feed:
    def __init__(self, store):
        self.store = store
        self.state = "connecting"
        self.detail = "Connecting to Yahoo Finance"
        self.last_receipt = None
        self.paused = False

    async def run(self):
        while True:
            if self.paused:
                await asyncio.sleep(1)
                continue
            self.state, self.detail = "connecting", "Opening Yahoo Finance WebSocket"
            try:
                async with yf.AsyncWebSocket(verbose=False) as stream:
                    await stream.subscribe(SYMBOLS)
                    self.state, self.detail = "waiting", "Subscribed; waiting for a source observation"

                    async def receive(message):
                        if self.paused:
                            return
                        try:
                            if message.get("id") not in SYMBOLS:
                                return
                            self.store.ingest(message)
                            self.last_receipt = int(time.time()*1000)
                            self.state, self.detail = "live", "Receiving Yahoo Finance observations"
                        except (ValueError, KeyError, TypeError, OverflowError):
                            self.detail = "Rejected an invalid provider observation"

                    listener = asyncio.create_task(stream.listen(receive))
                    try:
                        while not self.paused and not listener.done():
                            await asyncio.sleep(1)
                        if listener.done():
                            listener.result()
                            raise ConnectionError("Provider listener ended")
                    finally:
                        listener.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await listener
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.state = "unavailable"
                self.detail = f"Yahoo connection failed ({type(exc).__name__}); retrying in 5s"
                await asyncio.sleep(5)

    def status(self):
        if self.paused:
            return {"state": "unavailable", "detail": "Feed disconnected deliberately for failure demonstration"}
        result = {"state": self.state, "detail": self.detail}
        if self.last_receipt and time.time()*1000-self.last_receipt > 20000:
            result = {"state": "stale", "detail": "No new source observation for over 20 seconds"}
        return result


def create_app(db_path=None, live=True, ai_provider=None, now=None):
    store = Store(db_path or os.getenv("MARKET_DB", "data/market.sqlite3"))
    feed = Feed(store)
    if not live:
        feed.state, feed.detail = "unavailable", "Live provider disabled; use Replay record for stored observations"
    desk = AIDesk(store, feed, live, provider=ai_provider, now=now)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(feed.run()) if live else None
        bot_task = asyncio.create_task(desk.run())
        yield
        bot_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await bot_task
        if task:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        store.db.close()

    app = FastAPI(title="Market Desk", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
    app.state.store, app.state.feed = store, feed
    app.state.desk = desk
    simulation_cache = {}

    @app.middleware("http")
    async def local_writes(request: Request, call_next):
        if request.method == "POST":
            origin = request.headers.get("origin")
            if origin and origin not in ORIGINS:
                return JSONResponse({"detail": "Cross-site control rejected"}, status_code=403)
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "Use application/json"}, status_code=415)
            # Cap JSON before parsing, including chunked requests; no unbounded image body.
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 3000000:
                    return JSONResponse({"detail": "Request too large"}, status_code=413)
            request._body = bytes(body)
        return await call_next(request)

    @app.exception_handler(ProviderError)
    async def provider_error(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=503)

    @app.get("/api/ai/status")
    async def ai_status(symbol: str = "AAPL"):
        if symbol not in SYMBOLS:
            raise HTTPException(422, "Unsupported symbol")
        return desk.view(symbol)

    @app.post("/api/ai/bot")
    async def ai_bot(request: BotRequest):
        if request.symbol not in SYMBOLS:
            raise HTTPException(422, "Unsupported symbol")
        if request.enabled:
            async with desk.lock:
                desk.start(request.symbol)
        else:
            desk.stop(request.symbol)
        return desk.view(request.symbol)

    @app.post("/api/ai/decision")
    async def ai_decision(request: AIRequest):
        if desk.lock.locked():
            raise HTTPException(409, "A decision is already in progress")
        async with desk.lock:
            return await desk.decide(request.symbol, request.through, request.mode)

    @app.post("/api/ai/chat")
    async def ai_chat(request: AIRequest):
        context = desk.context(request.symbol, request.through, request.mode)
        response = await desk.provider.respond(context, request.question)
        return {**response, "through": context["through"], "mode": request.mode}

    @app.post("/api/ai/vision")
    async def ai_vision(request: AIRequest):
        try:
            digest = validate_image(request.image or "")
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        context = desk.context(request.symbol, request.through, request.mode)
        response = await desk.provider.respond(context, "Interpret this chart image, distinguish visible patterns from exact numeric calculations, and explain uncertainty. " + request.question, image=request.image)
        return {**response, "through": context["through"], "mode": request.mode, "image_sha256": digest}

    @app.post("/api/ai/audio")
    async def ai_audio(request: AIRequest):
        if not request.sdp or not request.sdp.startswith("v=0"):
            raise HTTPException(422, "A WebRTC SDP offer is required")
        context = desk.context(request.symbol, request.through, request.mode)
        answer = await desk.provider.audio(context, request.sdp)
        return {"sdp": answer, "through": context["through"], "mode": request.mode}

    def snapshot(symbol, through=None):
        events = store.events(through)
        replay_clock = events[-1]["receipt_ms"] if through is not None and events else None
        bars = store.candles(through=through, clock_ms=replay_clock)
        selected = [b for b in bars if b["symbol"] == symbol][-500:]
        symbol_events = [e for e in events if e["symbol"] == symbol]
        newest = max(symbol_events, key=lambda e:e["source_ms"], default=None)
        cursor = events[-1]["receipt_id"] if events else 0
        cache_key = (symbol, cursor)
        if cache_key not in simulation_cache:
            simulation_cache.clear()
            simulation_cache[cache_key] = simulate(events, symbol)
        simulation = simulation_cache[cache_key]
        derived = batch_indicators([b for b in bars if b["symbol"] == symbol])[-500:]
        return {"type": "snapshot", "mode": "replay" if through is not None else "live",
                "symbol": symbol, "source": SOURCE, "interval": 5, "candles": selected,
                "feed": {**feed.status(), "enabled": live}, "stats": store.stats(), "server_ms": int(time.time()*1000),
                "source_ms": newest["source_ms"] if newest else None,
                "receipt_ms": symbol_events[-1]["receipt_ms"] if symbol_events else None,
                "replay_clock_ms": replay_clock, "cursor": through,
                "indicators": derived,
                "simulation": {**{k:v for k,v in simulation.items() if k not in ("equity_curve", "decisions")},
                               "orders": simulation["orders"][-20:], "fills": simulation["fills"][-20:],
                               "signals": simulation["signals"][-20:], "order_count": len(simulation["orders"]),
                               "fill_count": len(simulation["fills"])},
                "recent": [{k:e[k] for k in ("receipt_id","revision_id","source_ms","receipt_ms","price","version","disposition")} for e in symbol_events[-6:][::-1]]}

    @app.get("/api/status")
    async def status():
        return {"feed": feed.status(), "stats": store.stats(), "symbols": SYMBOLS}

    @app.get("/api/candles")
    async def candles(symbol: str = "AAPL", through: int | None = Query(None, ge=0)):
        return snapshot(symbol, through)

    @app.get("/api/observations")
    async def observations(after: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=1000)):
        return [e for e in store.events() if e["receipt_id"] > after][:limit]

    @app.post("/api/backtests")
    async def run_backtest(request: BacktestRequest):
        # Read/freeze one prefix. Never use materialized final bars for past decisions.
        events = store.events(request.through)
        config = Config(**request.model_dump(exclude={"symbol", "through"}))
        return store.save_backtest(simulate(events, request.symbol, config))

    @app.get("/api/backtests")
    async def list_backtests():
        return store.backtests()

    @app.get("/api/backtests/{run_id}")
    async def get_backtest(run_id: int):
        result = store.backtest(run_id)
        if result is None:
            raise HTTPException(404, "Backtest run not found")
        return result

    @app.websocket("/ws")
    async def socket(ws: WebSocket):
        # Local control channel: reject cross-site browser clients.
        origin = ws.headers.get("origin", "")
        if origin and origin not in ORIGINS:
            await ws.close(code=1008)
            return
        await ws.accept()
        symbol, replay, cursor = "AAPL", False, 0
        end_cursor = 0
        try:
            while True:
                if not replay:
                    store.materialize()
                packet = snapshot(symbol, cursor if replay else None)
                packet["replay_end"] = end_cursor
                packet["replay_finished"] = replay and cursor >= end_cursor
                await ws.send_json(packet)
                try:
                    command = await asyncio.wait_for(ws.receive_json(), timeout=0.4 if replay else 1)
                    if command.get("symbol") in SYMBOLS:
                        symbol = command["symbol"]
                    action = command.get("action")
                    if action == "replay":
                        end_cursor = max((e["receipt_id"] for e in store.events()), default=0)
                        replay, cursor = True, 0
                    elif action == "live":
                        replay = False
                    elif action == "disconnect":
                        feed.paused = True
                    elif action == "reconnect":
                        feed.paused = False
                except asyncio.TimeoutError:
                    if replay:
                        cursor = min(end_cursor, cursor + max(1, end_cursor//100))
        except (WebSocketDisconnect, RuntimeError):
            pass

    dist = Path(__file__).resolve().parent.parent / "frontend/dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app(live=os.getenv("MARKET_OFFLINE") != "1")
