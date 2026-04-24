from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from .client import KalshiClient
from .models import ArbOpportunity, Leg

log = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    opportunity: ArbOpportunity
    placed: list[dict]
    aborted_at_leg: int | None
    dry_run: bool


class Executor:
    """Fires each leg of an arb as an IOC limit order.

    Because legs are not atomic on Kalshi, we fire them in a single tight loop
    and bail out as soon as any leg fails. Residual exposure may need to be
    unwound manually — log aggressively and cap size via max_notional_cents.
    """

    def __init__(
        self,
        client: KalshiClient,
        max_notional_cents: int,
        dry_run: bool = True,
    ) -> None:
        self.client = client
        self.max_notional_cents = max_notional_cents
        self.dry_run = dry_run

    def _size(self, opp: ArbOpportunity) -> int:
        if opp.cost_cents <= 0:
            return 0
        return max(1, self.max_notional_cents // opp.cost_cents)

    def execute(self, opp: ArbOpportunity) -> ExecutionResult:
        quantity = self._size(opp)
        placed: list[dict] = []
        for idx, leg in enumerate(opp.legs):
            try:
                resp = self._fire(leg, quantity)
            except Exception:
                log.exception(
                    "leg failed: event=%s ticker=%s side=%s qty=%d",
                    opp.event_ticker, leg.ticker, leg.side.value, quantity,
                )
                return ExecutionResult(opp, placed, aborted_at_leg=idx, dry_run=self.dry_run)
            placed.append(resp)
        return ExecutionResult(opp, placed, aborted_at_leg=None, dry_run=self.dry_run)

    def _fire(self, leg: Leg, quantity: int) -> dict:
        if self.dry_run:
            log.info("[dry_run] %s %s x%d @ %d¢", leg.side.value, leg.ticker, quantity, leg.price_cents)
            return {"dry_run": True, "leg": leg.__dict__, "quantity": quantity}
        return self.client.place_limit_order(
            ticker=leg.ticker,
            side=leg.side,
            price_cents=leg.price_cents,
            quantity=quantity,
            client_order_id=f"arb-{uuid.uuid4()}",
            time_in_force="IOC",
        )
