import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from hencro.domain.instruments import AssetClass, INSTRUMENT_CATALOG, Instrument
from hencro.domain.backtest_request import BacktestRequest
from hencro.domain.models import (
    Environment,
    ModeSettings,
    OrderProposal,
    OrderResult,
    RiskLimits,
    TradingMode,
)
from hencro.services.backtesting import SmaCrossStrategy, run_backtest
from hencro.services.candle_store import CandleStore
from hencro.services.paper_broker import simulate_order
from hencro.services.portfolio import PaperPortfolio
from hencro.services.risk import evaluate_order

app = FastAPI(title="HENCRO Trading API", version="0.4.0")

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
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)

# Demo-only in-memory state. This is intentionally not production persistence.
settings = ModeSettings()
risk_limits = RiskLimits()
portfolio = PaperPortfolio()
approvals: dict[str, OrderProposal] = {}
candle_store = CandleStore()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "hencro-trading-api"}


@app.get("/api/v1/settings")
def get_settings() -> ModeSettings:
    return settings


@app.put("/api/v1/settings/mode")
def set_mode(mode: TradingMode) -> ModeSettings:
    if settings.environment is Environment.LIVE:
        raise HTTPException(403, "Live mode changes require the protected live-trading workflow.")
    settings.mode = mode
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
