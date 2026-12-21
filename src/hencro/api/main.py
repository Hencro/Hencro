from fastapi import FastAPI, HTTPException

from hencro.domain.models import (
    Environment,
    ModeSettings,
    OrderProposal,
    OrderResult,
    RiskLimits,
    TradingMode,
)
from hencro.services.paper_broker import simulate_order
from hencro.services.risk import evaluate_order

app = FastAPI(title="HENCRO Trading API", version="0.1.0")

# Temporary in-memory settings for the first scaffold. Replace with per-user DB storage
# and authentication before any deployment beyond local development.
settings = ModeSettings()
risk_limits = RiskLimits()
approvals: dict[str, OrderProposal] = {}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "hencro-trading-api"}


@app.get("/api/v1/settings")
def get_settings() -> ModeSettings:
    return settings


@app.put("/api/v1/settings/mode")
def set_mode(mode: TradingMode) -> ModeSettings:
    # Live mode is deliberately unavailable in this initial scaffold.
    if settings.environment is Environment.LIVE:
        raise HTTPException(403, "Live mode changes require the protected live-trading workflow.")
    settings.mode = mode
    return settings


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

    order_id = simulate_order(proposal)
    return OrderResult(
        id=order_id,
        status="simulated",
        mode=settings.mode,
        environment=settings.environment,
        symbol=proposal.symbol,
        side=proposal.side,
        quantity=proposal.quantity,
        estimated_value_eur=round(decision.estimated_value_eur, 2),
        message="Paper order simulated. No real funds were used.",
    )


@app.post("/api/v1/orders/approve/{approval_id}")
def approve_order(approval_id: str) -> OrderResult:
    if settings.mode is not TradingMode.ASSISTED:
        raise HTTPException(409, "Approval endpoint is available only in assisted mode.")
    proposal = approvals.pop(approval_id, None)
    if proposal is None:
        raise HTTPException(404, "Approval proposal not found or already used.")

    # Re-check risk at approval time.
    decision = evaluate_order(proposal, risk_limits)
    if not decision.allowed:
        raise HTTPException(422, decision.reason)

    return OrderResult(
        id=simulate_order(proposal),
        status="simulated",
        mode=settings.mode,
        environment=settings.environment,
        symbol=proposal.symbol,
        side=proposal.side,
        quantity=proposal.quantity,
        estimated_value_eur=round(decision.estimated_value_eur, 2),
        message="Approved paper order simulated. No real funds were used.",
    )
