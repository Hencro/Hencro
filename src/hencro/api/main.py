import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import threading

from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from hencro.api.access import OwnerAccessMiddleware, configured_access_key
from hencro.domain.instruments import AssetClass, INSTRUMENT_CATALOG, Instrument
from hencro.domain.market_data import MarketDataStatus
from hencro.domain.backtest_request import BacktestRequest
from hencro.domain.bot import BotActivity, BotRuntimeState, BotTickRequest
from hencro.domain.models import (
    Environment,
    ModeSettings,
    OrderProposal,
    OrderResult,
    RiskLimits,
    TradingMode,
)
from hencro.services.backtesting import SmaCrossStrategy, run_backtest
from hencro.services.balanced_replay import compare_cost_filter, replay_balanced
from hencro.services.research_replay import FEE_BPS, research_replay
from hencro.services.candle_store import CandleStore
from hencro.services.paper_broker import simulate_order
from hencro.services.paper_bot import evaluate_latest_candle
from hencro.services.kraken_market_data import KrakenMarketDataError, fetch_kraken_ohlc
from hencro.services.kraken_stream import BalancedTickStrategy, stream_kraken_btc_eur
from hencro.services.portfolio import PaperPortfolio
from hencro.services.leveraged_paper import LeveragedPaperEngine
from hencro.services.strategy_lab import PROFILES, StrategyLab
from hencro.services.paper_state_store import PaperStateStore
from hencro.services.risk import evaluate_order

BOT_INTERVAL = timedelta(hours=1)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_bot_scheduler_loop())
    try:
        if _auto_resume_enabled and _paper_store.should_resume():
            settings.mode = TradingMode.AUTOMATIC
            await start_bot()
            _record_bot_activity("resumed", "Paper bot resumed after process restart.")
        yield
    finally:
        bot_state.running = False
        _live_stream_stop.set()
        if (_live_stream_task is not None and not _live_stream_task.done()
                and _live_stream_task.get_loop() is asyncio.get_running_loop()):
            _live_stream_task.cancel()
            try:
                await _live_stream_task
            except asyncio.CancelledError:
                pass
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="HENCRO Trading API", version="0.5.0", lifespan=lifespan)

# Browser clients (GitHub Pages) need CORS. Restrict production origins via
# HENCRO_CORS_ORIGINS, a comma-separated list. Local development is allowed.
_cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "HENCRO_CORS_ORIGINS",
        "http://localhost:3000,http://localhost:5000,http://127.0.0.1:5000,https://hencro.github.io",
    ).split(",")
    if origin.strip()
]
app.add_middleware(OwnerAccessMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type", "Accept", "Authorization"],
)

# Demo-only in-memory state. This is intentionally not production persistence.
settings = ModeSettings()
risk_limits = RiskLimits()
portfolio = PaperPortfolio(starting_cash_eur=Decimal("100"))
approvals: dict[str, OrderProposal] = {}
candle_store = CandleStore(os.getenv('HENCRO_CANDLE_DB') or (os.environ['HENCRO_PAPER_DB'] + '.candles' if os.getenv('HENCRO_PAPER_DB') else 'hencro_market_data.sqlite3'))
_research_lock = threading.Lock()
bot_state = BotRuntimeState()
_bot_processed_candles: dict[str, str] = {}
_live_stream_task: asyncio.Task | None = None
_live_stream_stop = asyncio.Event()
_live_strategy = BalancedTickStrategy()
_live_order_lock = threading.Lock()
_paper_store = PaperStateStore(os.getenv("HENCRO_PAPER_DB", "hencro_paper.sqlite3"))
_auto_resume_enabled = (
    os.getenv("HENCRO_PAPER_AUTO_RESUME", "false").strip().lower() == "true"
    and configured_access_key() is not None
    and bool(os.getenv("HENCRO_PAPER_DB"))
)
_leveraged_engine = LeveragedPaperEngine(_paper_store)
_strategy_lab = StrategyLab(PaperStateStore(_paper_store.path + '.strategies'))
_live_status: dict = {
    "connected": False,
    "last_quote": None,
    "last_decision": None,
    "strategy": "balanced_ema_rsi_atr",
    "analysis": "each_quote",
    "paper_config": {
        "symbol": "BTC/EUR",
        "starting_capital_eur": 100.0,
        "leverage_variants": [2, 3, 5],
        "risk_per_trade_pct": 0.5,
        "risk_budget_eur": 0.50,
        "execution": "paper_only",
    },
}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "hencro-trading-api"}


@app.get("/api/v1/auth/session")
def owner_session() -> dict:
    return {"authenticated": True, "paper_only": True}


@app.get("/api/v1/settings")
def get_settings() -> ModeSettings:
    return settings


@app.put("/api/v1/settings/mode")
def set_mode(
    mode: TradingMode | None = None,
    payload: TradingMode | None = Body(default=None),
) -> ModeSettings:
    """Accept mode as a query parameter or a raw JSON enum string for client compatibility."""
    selected_mode = mode or payload
    if selected_mode is None:
        raise HTTPException(422, "Provide mode as a query parameter or JSON string.")
    if settings.environment is Environment.LIVE:
        raise HTTPException(403, "Live mode changes require the protected live-trading workflow.")
    if selected_mode is not TradingMode.AUTOMATIC and _auto_resume_enabled:
        _paper_store.set_run_intent(False)
    settings.mode = selected_mode
    return settings


@app.get("/api/v1/instruments", response_model=list[Instrument])
def list_instruments(asset_class: AssetClass | None = None) -> list[Instrument]:
    """Return the reference catalog; entries do not imply live broker availability."""
    if asset_class is None:
        return list(INSTRUMENT_CATALOG)
    return [item for item in INSTRUMENT_CATALOG if item.asset_class is asset_class]


@app.get("/api/v1/portfolio")
def get_portfolio() -> dict:
    return portfolio.snapshot()


@app.post("/api/v1/market-data/kraken/sync")
def sync_kraken_market_data(interval: str = "1h", limit: int = 500) -> dict:
    """Import completed BTC/EUR candles from Kraken public market data."""
    if interval not in {"1m", "5m", "15m", "1h", "4h", "1d", "1w"}:
        raise HTTPException(422, "Unsupported candle interval.")
    if limit < 1 or limit > 720:
        raise HTTPException(422, "limit must be between 1 and 720.")
    try:
        candles = fetch_kraken_ohlc(interval=interval)
    except (KrakenMarketDataError, ValueError) as exc:
        raise HTTPException(502, str(exc)) from exc
    selected = candles[-limit:]
    for candle in selected:
        candle_store.save(candle)
    return {
        "provider": "kraken",
        "instrument_id": "crypto:btc-eur",
        "symbol": "BTC/EUR",
        "interval": interval,
        "fetched": len(candles),
        "stored": len(selected),
        "latest_completed_candle": selected[-1].model_dump(mode="json") if selected else None,
        "note": "Public market data; only completed candles are stored. No orders are placed.",
    }



@app.get("/api/v1/market-data/candles")
def get_market_candles(
    instrument_id: str = "crypto:btc-eur",
    interval: str = "1h",
    limit: int = 100,
) -> dict:
    """Return stored completed candles for the requested instrument and interval."""
    if limit < 1 or limit > 720:
        raise HTTPException(422, "limit must be between 1 and 720.")
    candles = candle_store.get(instrument_id, interval, limit=limit)
    return {
        "instrument_id": instrument_id,
        "interval": interval,
        "count": len(candles),
        "candles": [candle.model_dump(mode="json") for candle in candles],
    }

@app.get("/api/v1/bot/status")
def get_bot_status() -> BotRuntimeState:
    return bot_state


@app.get("/api/v1/market-data/live/status")
def get_live_market_status() -> dict:
    status = dict(_live_status)
    quote = status.get("last_quote")
    age = None
    if quote:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(quote["received_at"])).total_seconds()
    status["quote_age_seconds"] = age
    status["warmup"] = {"completed": min(len(_live_strategy.bars), 30), "required": 30,
                        "ready": len(_live_strategy.bars) >= 30}
    status["connected"] = bool(status["connected"] and age is not None and 0 <= age <= 15)
    with _live_order_lock:
        leveraged = _leveraged_engine.snapshot()
        strategies = _strategy_lab.snapshot()
    return {**status, "running": bot_state.running, "paper_only": True,
            "auto_resume_enabled": _auto_resume_enabled,
            "leveraged_paper": leveraged, "strategy_lab": strategies}


async def _on_live_quote(quote) -> None:
    _live_status["connected"] = True
    _live_status["last_quote"] = quote.model_dump(mode="json")
    # Never make a trading decision from delayed or stale market data.
    if quote.status is not MarketDataStatus.LIVE:
        _live_status["last_decision"] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "signal": "hold",
            "rationale": f"Quote rejected: market data status is {quote.status.value}.",
            "price": float(quote.last) if quote.last is not None else None,
        }
        return
    if not bot_state.running or settings.mode is not TradingMode.AUTOMATIC:
        return
    signal, rationale = _live_strategy.evaluate(quote)
    _live_status["indicators"] = dict(_live_strategy.indicators)
    _live_status["last_decision"] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "signal": signal,
        "rationale": rationale,
        "price": float(quote.last) if quote.last is not None else None,
    }
    bot_state.last_check_at = datetime.now(timezone.utc)
    bot_state.last_signal = signal
    bot_state.last_message = rationale
    if settings.environment is not Environment.PAPER or quote.bid is None or quote.ask is None:
        return
    # Protective exits run even when the signal is hold or the spread is wide.
    with _live_order_lock:
        try:
            now = datetime.now(timezone.utc)
            events = _leveraged_engine.step(signal, quote.bid, quote.ask, now,
                                            _live_strategy.stop_fraction)
            for event in events:
                message = f"Paper {event['leverage']}x: {event['event']}"
                _record_bot_activity("leveraged_paper", message, signal)
            if events:
                _live_status["last_leveraged_events"] = events
                bot_state.simulated_orders += len(events)

            lab_events = _strategy_lab.step(_live_strategy, signal, quote, now)
            for event in lab_events:
                label = PROFILES[event["strategy"]]["label"]
                _record_bot_activity("strategy_lab", f"Strategielabor {label}: {event['event']}")
            if lab_events:
                _live_status["last_strategy_events"] = lab_events
        except Exception as exc:
            bot_state.running = False
            bot_state.last_message = "Paper checkpoint/engine failure: trading paused."
            _live_status["last_error"] = f"{type(exc).__name__}: {exc}"
            _record_bot_activity("error", bot_state.last_message)
            _live_stream_stop.set()
            if _auto_resume_enabled:
                try:
                    _paper_store.set_run_intent(False)
                except Exception:
                    _record_bot_activity("error", "Could not disarm stored restart intent; inspect database before restarting.")
            return


@app.get("/api/v1/bot/leveraged-paper")
def get_leveraged_paper() -> dict:
    with _live_order_lock:
        return _leveraged_engine.snapshot()


async def _live_market_stream_loop() -> None:
    _live_status["connected"] = False
    try:
        await stream_kraken_btc_eur(_on_live_quote, _live_stream_stop)
    finally:
        _live_status["connected"] = False


def _record_bot_activity(event: str, message: str, signal: str | None = None) -> None:
    bot_state.activity.append(BotActivity(
        timestamp=datetime.now(timezone.utc),
        event=event,
        signal=signal,
        message=message,
    ))
    bot_state.activity = bot_state.activity[-50:]


async def _bot_scheduler_loop() -> None:
    """Run hourly paper evaluations while the hosting process is awake."""
    while True:
        await asyncio.sleep(10)
        if not bot_state.running or bot_state.next_check_at is None:
            continue
        if datetime.now(timezone.utc) < bot_state.next_check_at:
            continue
        try:
            await asyncio.to_thread(_scheduled_bot_check)
        except Exception as exc:
            now = datetime.now(timezone.utc)
            bot_state.last_check_at = now
            bot_state.next_check_at = now + BOT_INTERVAL
            bot_state.last_message = f"Automatische Prüfung fehlgeschlagen: {exc}"
            _record_bot_activity("error", bot_state.last_message)


def _scheduled_bot_check() -> None:
    sync_kraken_market_data(interval="1h", limit=500)
    tick_bot(BotTickRequest())


@app.post("/api/v1/bot/start")
async def start_bot() -> BotRuntimeState:
    global _live_stream_task, _live_stream_stop
    if settings.environment is not Environment.PAPER:
        raise HTTPException(403, "The bot is restricted to paper trading.")
    if settings.mode is not TradingMode.AUTOMATIC:
        raise HTTPException(409, "Select automatic mode before starting the paper bot.")
    if _auto_resume_enabled:
        _paper_store.set_run_intent(True)
    if bot_state.running and _live_stream_task is not None and not _live_stream_task.done():
        return bot_state
    if (_live_stream_task is not None and not _live_stream_task.done()
            and _live_stream_task.get_loop() is asyncio.get_running_loop()):
        _live_stream_task.cancel()
        try:
            await _live_stream_task
        except asyncio.CancelledError:
            pass
    bot_state.running = True
    bot_state.interval = "tick"
    bot_state.strategy = "balanced_ema_rsi_atr"
    bot_state.next_check_at = None
    _live_strategy.reset()
    _strategy_lab.reset_signals()
    _live_status["indicators"] = {}
    _live_status["last_decision"] = None
    if _live_stream_task is None or _live_stream_task.done():
        _live_stream_stop = asyncio.Event()
        _live_stream_task = asyncio.create_task(_live_market_stream_loop())
    bot_state.last_message = "Paper bot started. Waiting for live Kraken BTC/EUR ticker updates."
    _record_bot_activity("started", bot_state.last_message)
    return bot_state


@app.post("/api/v1/bot/stop")
async def stop_bot() -> BotRuntimeState:
    bot_state.running = False
    if _auto_resume_enabled:
        try:
            _paper_store.set_run_intent(False)
        except Exception as exc:
            _live_stream_stop.set()
            raise HTTPException(503, "Paper bot paused; persistent restart intent could not be cleared.") from exc
    bot_state.next_check_at = None
    _live_stream_stop.set()
    if (_live_stream_task is not None and not _live_stream_task.done()
            and _live_stream_task.get_loop() is asyncio.get_running_loop()):
        _live_stream_task.cancel()
        try:
            await _live_stream_task
        except asyncio.CancelledError:
            pass
    bot_state.last_message = "Paper bot stopped."
    _record_bot_activity("stopped", bot_state.last_message)
    return bot_state


@app.post("/api/v1/bot/tick")
def tick_bot(request: BotTickRequest) -> dict:
    if not bot_state.running:
        raise HTTPException(409, "Start the paper bot first.")
    if settings.environment is not Environment.PAPER:
        raise HTTPException(403, "The bot is restricted to paper trading.")
    if settings.mode is not TradingMode.AUTOMATIC:
        raise HTTPException(409, "Automatic mode is required for bot ticks.")
    now = datetime.now(timezone.utc)
    bot_state.last_check_at = now
    # Manual candle tests stay separate from the live leveraged strategy.
    if bot_state.interval != "tick":
        bot_state.next_check_at = now + BOT_INTERVAL
    try:
        candles = candle_store.get(request.instrument_id, request.interval, limit=max(500, request.slow_period + 2))
        signal = evaluate_latest_candle(candles, fast_period=request.fast_period, slow_period=request.slow_period)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if signal is None:
        bot_state.last_message = "Waiting for enough completed market candles. No order was placed."
        return {"status": "waiting_for_data", "bot": bot_state.model_dump(), "order": None}
    candle_key = f"{signal.instrument_id}:{signal.interval}"
    if _bot_processed_candles.get(candle_key) == signal.candle_opened_at:
        return {"status": "already_processed", "signal": signal.signal, "bot": bot_state.model_dump(), "order": None}
    _bot_processed_candles[candle_key] = signal.candle_opened_at
    bot_state.last_processed_candle = signal.candle_opened_at
    bot_state.last_signal = signal.signal
    if signal.signal == "hold":
        bot_state.last_message = "Strategy signal: hold. No order was placed."
        _record_bot_activity("evaluated", bot_state.last_message, "hold")
        return {"status": "no_trade", "signal": "hold", "bot": bot_state.model_dump(mode="json"), "order": None}
    current_position = portfolio.positions.get(signal.symbol)
    held_quantity = current_position.quantity if current_position else Decimal("0")
    if signal.signal == "buy" and held_quantity > 0:
        bot_state.last_message = "Buy signal ignored because a paper position already exists."
        _record_bot_activity("evaluated", bot_state.last_message, "buy")
        return {"status": "position_exists", "signal": "buy", "bot": bot_state.model_dump(mode="json"), "order": None}
    if signal.signal == "sell" and held_quantity <= 0:
        bot_state.last_message = "Sell signal ignored because there is no paper position."
        _record_bot_activity("evaluated", bot_state.last_message, "sell")
        return {"status": "no_position", "signal": "sell", "bot": bot_state.model_dump(mode="json"), "order": None}
    price = signal.reference_price
    quantity = Decimal(str(request.order_budget_eur)) / price
    if signal.signal == "sell":
        quantity = min(quantity, held_quantity)
    proposal = OrderProposal(symbol=signal.symbol, side=signal.signal, quantity=float(quantity), reference_price=float(price), rationale=f"SMA {request.fast_period}/{request.slow_period} crossover; completed candle from {signal.provider}. Paper simulation only.")
    decision = evaluate_order(proposal, risk_limits)
    if not decision.allowed:
        bot_state.last_message = f"Risk gate blocked the order: {decision.reason}"
        _record_bot_activity("risk_blocked", bot_state.last_message, signal.signal)
        return {"status": "risk_blocked", "signal": signal.signal, "bot": bot_state.model_dump(mode="json"), "order": None}
    result = _execute_paper_order(proposal)
    bot_state.simulated_orders += 1
    bot_state.last_message = f"Paper {signal.signal} order simulated for {signal.symbol}."
    return {"status": "simulated", "signal": signal.signal, "bot": bot_state.model_dump(), "order": result.model_dump(mode="json")}

@app.post("/api/v1/backtests/balanced")
def create_balanced_backtest(limit: int = 720, spread_bps: int = 5) -> dict:
    """Replay stored completed one-minute candles without modifying live accounts."""
    if not 31 <= limit <= 10000 or not 0 <= spread_bps <= 25:
        raise HTTPException(422, "limit must be 31..10000; spread_bps must be 0..25.")
    candles = candle_store.get("crypto:btc-eur", "1m", limit=limit)
    now = datetime.now(timezone.utc)
    candles = [c for c in candles if c.closed_at <= now]
    try:
        return replay_balanced(candles, spread_bps)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/v1/backtests/compare-cost-filter")
def compare_paper_strategies(limit: int = 720, spread_bps: int = 5) -> dict:
    """Compare two paper strategies on stored completed BTC/EUR minute candles."""
    if not 31 <= limit <= 720 or not 0 <= spread_bps <= 25:
        raise HTTPException(422, "limit must be 31..720; spread_bps must be 0..25.")
    candles = candle_store.get("crypto:btc-eur", "1m", limit=limit)
    now = datetime.now(timezone.utc)
    candles = [c for c in candles if c.closed_at <= now]
    try:
        return compare_cost_filter(candles, spread_bps)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/v1/backtests/research")
def run_research_comparison(limit: int = 720, fee_bps: int = 26, spread_bps: int = 5) -> dict:
    if not 31 <= limit <= 2880 or fee_bps not in FEE_BPS or not 0 <= spread_bps <= 25:
        raise HTTPException(422, "Unsupported research parameters.")
    if not _research_lock.acquire(blocking=False):
        raise HTTPException(429, "Another research comparison is running.")
    try:
        now = datetime.now(timezone.utc)
        candles = [c for c in candle_store.get("crypto:btc-eur", "1m", limit=limit)
                   if c.closed_at <= now]
        return research_replay(candles, fee_bps, spread_bps)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        _research_lock.release()


@app.post("/api/v1/backtests/sma")
def create_sma_backtest(request: BacktestRequest) -> dict:
    """Run an offline SMA backtest against candles already stored locally."""
    candles = candle_store.get(
        request.instrument_id,
        request.interval,
        limit=request.limit,
    )
    if len(candles) < request.slow_period + 2:
        raise HTTPException(
            422,
            "Not enough stored candles for this strategy. Import more historical data first.",
        )
    strategy = SmaCrossStrategy(
        fast_period=request.fast_period,
        slow_period=request.slow_period,
    )
    try:
        result = run_backtest(
            candles,
            strategy,
            initial_cash=request.initial_cash,
            fee_rate=request.fee_rate,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return result.model_dump(mode="json")


def _execute_paper_order(proposal: OrderProposal) -> OrderResult:
    order_id = simulate_order(proposal)
    try:
        portfolio.execute(proposal, order_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    decision = evaluate_order(proposal, risk_limits)
    return OrderResult(
        id=order_id,
        status="simulated",
        mode=settings.mode,
        environment=settings.environment,
        symbol=proposal.symbol,
        side=proposal.side,
        quantity=proposal.quantity,
        estimated_value_eur=round(decision.estimated_value_eur, 2),
        message="Paper order simulated and added to the virtual portfolio. No real funds were used.",
    )


@app.post("/api/v1/orders/propose", response_model=None)
def propose_order(proposal: OrderProposal) -> dict | OrderResult:
    decision = evaluate_order(proposal, risk_limits)
    if not decision.allowed:
        raise HTTPException(422, decision.reason)

    if settings.mode is TradingMode.ASSISTED:
        approval_id = f"approval_{len(approvals) + 1}"
        approvals[approval_id] = proposal
        return {
            "status": "awaiting_approval",
            "approval_id": approval_id,
            "estimated_value_eur": round(decision.estimated_value_eur, 2),
            "message": "Paper order proposal created. Explicit approval is required.",
        }

    return _execute_paper_order(proposal)


@app.post("/api/v1/orders/approve/{approval_id}")
def approve_order(approval_id: str) -> OrderResult:
    if settings.mode is not TradingMode.ASSISTED:
        raise HTTPException(409, "Approval endpoint is available only in assisted mode.")
    proposal = approvals.pop(approval_id, None)
    if proposal is None:
        raise HTTPException(404, "Approval proposal not found or already used.")

    decision = evaluate_order(proposal, risk_limits)
    if not decision.allowed:
        raise HTTPException(422, decision.reason)
    return _execute_paper_order(proposal)
