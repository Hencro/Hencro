from uuid import uuid4

from hencro.domain.models import OrderProposal


def simulate_order(proposal: OrderProposal) -> str:
    """Return a local simulated order identifier; no exchange request is made."""
    return f"paper_{uuid4().hex[:12]}"
