from dataclasses import dataclass, field
from decimal import Decimal
from threading import RLock

from hencro.domain.models import OrderProposal, OrderSide


D = Decimal


@dataclass
class Position:
    quantity: Decimal = D("0")
    cost_basis_eur: Decimal = D("0")

    @property
    def average_cost(self) -> Decimal:
        return self.cost_basis_eur / self.quantity if self.quantity else D("0")


@dataclass
class PaperPortfolio:
    starting_cash_eur: Decimal = D("10000")
    fee_rate: Decimal = D("0.0026")  # Configurable demo assumption: 0.26% per fill.
    cash_eur: Decimal = field(init=False)
    positions: dict[str, Position] = field(default_factory=dict)
    realized_pnl_eur: Decimal = D("0")
    fees_paid_eur: Decimal = D("0")
    trades: list[dict] = field(default_factory=list)
    _lock: RLock = field(default_factory=RLock, repr=False)

    def __post_init__(self) -> None:
        self.cash_eur = self.starting_cash_eur

    def execute(self, proposal: OrderProposal, order_id: str) -> dict:
        qty = D(str(proposal.quantity))
        price = D(str(proposal.reference_price))
        gross = qty * price
        fee = gross * self.fee_rate
        position = self.positions.setdefault(proposal.symbol, Position())

        with self._lock:
            if proposal.side is OrderSide.BUY:
                total = gross + fee
                if total > self.cash_eur:
                    raise ValueError("Insufficient paper cash for order including fees.")
                old_cost = position.cost_basis_eur
                self.cash_eur -= total
                position.quantity += qty
                position.cost_basis_eur = old_cost + total
            else:
                if qty > position.quantity:
                    raise ValueError("Insufficient paper position to sell.")
                average_cost = position.average_cost
                proceeds = gross - fee
                self.cash_eur += proceeds
                self.realized_pnl_eur += (price - average_cost) * qty - fee
                position.quantity -= qty
                position.cost_basis_eur -= average_cost * qty
                if position.quantity == 0:
                    position.cost_basis_eur = D("0")

            self.fees_paid_eur += fee
            trade = {
                "id": order_id,
                "symbol": proposal.symbol,
                "side": proposal.side.value,
                "quantity": float(qty),
                "price_eur": float(price),
                "gross_eur": round(float(gross), 2),
                "fee_eur": round(float(fee), 2),
            }
            self.trades.append(trade)
            return trade

    def snapshot(self, marks: dict[str, float] | None = None) -> dict:
        marks = marks or {}
        with self._lock:
            holdings = []
            market_value = D("0")
            unrealized = D("0")
            for symbol, position in self.positions.items():
                mark = D(str(marks.get(symbol, float(position.average_cost))))
                value = position.quantity * mark
                pnl = value - position.cost_basis_eur
                market_value += value
                unrealized += pnl
                holdings.append({
                    "symbol": symbol,
                    "quantity": float(position.quantity),
                    "average_cost_eur": round(float(position.average_cost), 2),
                    "mark_price_eur": float(mark),
                    "market_value_eur": round(float(value), 2),
                    "unrealized_pnl_eur": round(float(pnl), 2),
                })
            equity = self.cash_eur + market_value
            return {
                "environment": "paper",
                "starting_cash_eur": float(self.starting_cash_eur),
                "cash_eur": round(float(self.cash_eur), 2),
                "market_value_eur": round(float(market_value), 2),
                "equity_eur": round(float(equity), 2),
                "realized_pnl_eur": round(float(self.realized_pnl_eur), 2),
                "unrealized_pnl_eur": round(float(unrealized), 2),
                "fees_paid_eur": round(float(self.fees_paid_eur), 2),
                "fee_rate": float(self.fee_rate),
                "holdings": holdings,
                "recent_trades": self.trades[-20:],
                "persistence": "in_memory_demo_only",
            }
