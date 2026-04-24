from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class Side(str, Enum):
    YES = "yes"
    NO = "no"


@dataclass(frozen=True)
class Market:
    """A single Kalshi binary market. Prices are integer cents in [1, 99]."""

    ticker: str
    event_ticker: str
    title: str
    status: str
    yes_bid: int
    yes_ask: int
    no_bid: int
    no_ask: int

    def best_ask(self, side: Side) -> int:
        return self.yes_ask if side == Side.YES else self.no_ask

    def best_bid(self, side: Side) -> int:
        return self.yes_bid if side == Side.YES else self.no_bid


@dataclass(frozen=True)
class Event:
    """A Kalshi event, grouping one or more mutually-exclusive markets."""

    ticker: str
    title: str
    mutually_exclusive: bool
    markets: tuple[Market, ...]


@dataclass(frozen=True)
class Leg:
    ticker: str
    side: Side
    price_cents: int
    quantity: int


@dataclass(frozen=True)
class ArbOpportunity:
    kind: Literal["yes_no_pair", "event_yes_sweep", "event_no_sweep"]
    event_ticker: str
    legs: tuple[Leg, ...]
    cost_cents: int
    guaranteed_payout_cents: int
    edge_cents: int = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "edge_cents", self.guaranteed_payout_cents - self.cost_cents)
