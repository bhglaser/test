from __future__ import annotations

from collections.abc import Iterable

from .models import ArbOpportunity, Event, Leg, Market, Side


def _yes_no_pair(market: Market, min_edge: int) -> ArbOpportunity | None:
    """YES_ask + NO_ask < 100 → buy one of each, guaranteed 100¢ payout."""
    if market.yes_ask <= 0 or market.no_ask <= 0:
        return None
    cost = market.yes_ask + market.no_ask
    edge = 100 - cost
    if edge < min_edge:
        return None
    return ArbOpportunity(
        kind="yes_no_pair",
        event_ticker=market.event_ticker,
        legs=(
            Leg(market.ticker, Side.YES, market.yes_ask, 1),
            Leg(market.ticker, Side.NO, market.no_ask, 1),
        ),
        cost_cents=cost,
        guaranteed_payout_cents=100,
    )


def _event_yes_sweep(event: Event, min_edge: int) -> ArbOpportunity | None:
    """Buying 1 YES on every market in a mutually-exclusive event.

    Exactly one resolves YES → payout is 100¢.
    """
    if not event.mutually_exclusive or len(event.markets) < 2:
        return None
    if any(m.yes_ask <= 0 for m in event.markets):
        return None
    cost = sum(m.yes_ask for m in event.markets)
    edge = 100 - cost
    if edge < min_edge:
        return None
    legs = tuple(Leg(m.ticker, Side.YES, m.yes_ask, 1) for m in event.markets)
    return ArbOpportunity(
        kind="event_yes_sweep",
        event_ticker=event.ticker,
        legs=legs,
        cost_cents=cost,
        guaranteed_payout_cents=100,
    )


def _event_no_sweep(event: Event, min_edge: int) -> ArbOpportunity | None:
    """Buying 1 NO on every market in a mutually-exclusive event with N≥2 markets.

    Exactly one market resolves YES → N-1 NO contracts pay 100¢ each.
    """
    if not event.mutually_exclusive or len(event.markets) < 2:
        return None
    if any(m.no_ask <= 0 for m in event.markets):
        return None
    n = len(event.markets)
    payout = (n - 1) * 100
    cost = sum(m.no_ask for m in event.markets)
    edge = payout - cost
    if edge < min_edge:
        return None
    legs = tuple(Leg(m.ticker, Side.NO, m.no_ask, 1) for m in event.markets)
    return ArbOpportunity(
        kind="event_no_sweep",
        event_ticker=event.ticker,
        legs=legs,
        cost_cents=cost,
        guaranteed_payout_cents=payout,
    )


def find_opportunities(
    events: Iterable[Event], min_edge_cents: int = 1
) -> list[ArbOpportunity]:
    """Scan events for risk-free arbitrage opportunities.

    min_edge_cents should be set above expected fees + slippage.
    """
    found: list[ArbOpportunity] = []
    for event in events:
        for market in event.markets:
            if market.status != "active":
                continue
            if (opp := _yes_no_pair(market, min_edge_cents)) is not None:
                found.append(opp)
        if (opp := _event_yes_sweep(event, min_edge_cents)) is not None:
            found.append(opp)
        if (opp := _event_no_sweep(event, min_edge_cents)) is not None:
            found.append(opp)
    found.sort(key=lambda o: o.edge_cents, reverse=True)
    return found
