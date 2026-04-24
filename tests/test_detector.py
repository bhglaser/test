from kalshi_arb.detector import find_opportunities
from kalshi_arb.models import Event, Market, Side


def _market(ticker: str, event: str, yes_ask: int, no_ask: int, status: str = "active") -> Market:
    return Market(
        ticker=ticker,
        event_ticker=event,
        title=ticker,
        status=status,
        yes_bid=max(0, yes_ask - 1),
        yes_ask=yes_ask,
        no_bid=max(0, no_ask - 1),
        no_ask=no_ask,
    )


def test_yes_no_pair_triggers_when_sum_under_100():
    m = _market("M1", "E1", yes_ask=40, no_ask=55)
    event = Event(ticker="E1", title="t", mutually_exclusive=False, markets=(m,))

    opps = find_opportunities([event], min_edge_cents=1)

    assert len(opps) == 1
    opp = opps[0]
    assert opp.kind == "yes_no_pair"
    assert opp.cost_cents == 95
    assert opp.guaranteed_payout_cents == 100
    assert opp.edge_cents == 5
    assert {l.side for l in opp.legs} == {Side.YES, Side.NO}


def test_yes_no_pair_ignored_when_no_edge():
    m = _market("M1", "E1", yes_ask=50, no_ask=50)
    event = Event(ticker="E1", title="t", mutually_exclusive=False, markets=(m,))

    assert find_opportunities([event], min_edge_cents=1) == []


def test_min_edge_filter_respected():
    m = _market("M1", "E1", yes_ask=49, no_ask=50)  # 1¢ edge
    event = Event(ticker="E1", title="t", mutually_exclusive=False, markets=(m,))

    assert find_opportunities([event], min_edge_cents=2) == []
    assert len(find_opportunities([event], min_edge_cents=1)) == 1


def test_event_yes_sweep_triggers_when_sum_under_100():
    markets = (
        _market("A", "E", yes_ask=30, no_ask=72),
        _market("B", "E", yes_ask=25, no_ask=77),
        _market("C", "E", yes_ask=40, no_ask=62),
    )  # yes sum = 95
    event = Event(ticker="E", title="t", mutually_exclusive=True, markets=markets)

    opps = find_opportunities([event], min_edge_cents=1)

    yes_sweep = [o for o in opps if o.kind == "event_yes_sweep"]
    assert len(yes_sweep) == 1
    opp = yes_sweep[0]
    assert opp.cost_cents == 95
    assert opp.guaranteed_payout_cents == 100
    assert opp.edge_cents == 5
    assert len(opp.legs) == 3
    assert all(l.side == Side.YES for l in opp.legs)


def test_event_no_sweep_triggers_when_sum_under_n_minus_1():
    markets = (
        _market("A", "E", yes_ask=40, no_ask=55),
        _market("B", "E", yes_ask=40, no_ask=55),
        _market("C", "E", yes_ask=40, no_ask=55),
    )  # no sum = 165, payout = 200, edge = 35
    event = Event(ticker="E", title="t", mutually_exclusive=True, markets=markets)

    opps = find_opportunities([event], min_edge_cents=10)
    no_sweep = [o for o in opps if o.kind == "event_no_sweep"]

    assert len(no_sweep) == 1
    assert no_sweep[0].cost_cents == 165
    assert no_sweep[0].guaranteed_payout_cents == 200
    assert no_sweep[0].edge_cents == 35


def test_event_sweeps_skipped_when_not_mutually_exclusive():
    markets = (
        _market("A", "E", yes_ask=10, no_ask=10),
        _market("B", "E", yes_ask=10, no_ask=10),
    )
    event = Event(ticker="E", title="t", mutually_exclusive=False, markets=markets)

    opps = find_opportunities([event], min_edge_cents=1)
    assert all(o.kind == "yes_no_pair" for o in opps)


def test_inactive_markets_skipped_for_pair():
    m = _market("M1", "E1", yes_ask=40, no_ask=55, status="closed")
    event = Event(ticker="E1", title="t", mutually_exclusive=False, markets=(m,))

    assert find_opportunities([event], min_edge_cents=1) == []


def test_results_sorted_by_edge_desc():
    big = _market("BIG", "E1", yes_ask=10, no_ask=10)
    small = _market("SMALL", "E2", yes_ask=48, no_ask=48)
    e1 = Event(ticker="E1", title="", mutually_exclusive=False, markets=(big,))
    e2 = Event(ticker="E2", title="", mutually_exclusive=False, markets=(small,))

    opps = find_opportunities([e2, e1], min_edge_cents=1)
    assert [o.edge_cents for o in opps] == sorted([o.edge_cents for o in opps], reverse=True)
