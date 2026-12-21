from dataclasses import dataclass

from hencro.domain.models import OrderProposal, RiskLimits


@dataclass(frozen=True)
class RiskDecision:
    allowed: bool
    reason: str
    estimated_value_eur: float


def evaluate_order(proposal: OrderProposal, limits: RiskLimits) -> RiskDecision:
    value = proposal.quantity * proposal.reference_price
    if value > limits.max_order_eur:
        return RiskDecision(False, "Order exceeds the configured maximum order value.", value)
    return RiskDecision(True, "Order passed the configured risk checks.", value)
