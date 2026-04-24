from __future__ import annotations

import logging
import os
import time

from dotenv import load_dotenv

from .client import KalshiClient
from .detector import find_opportunities
from .executor import Executor
from .models import ArbOpportunity


log = logging.getLogger("kalshi_arb")


def _format_opp(opp: ArbOpportunity) -> str:
    legs = ", ".join(f"{l.side.value} {l.ticker}@{l.price_cents}" for l in opp.legs)
    return (
        f"[{opp.kind}] event={opp.event_ticker} "
        f"cost={opp.cost_cents}¢ payout={opp.guaranteed_payout_cents}¢ "
        f"edge={opp.edge_cents}¢ :: {legs}"
    )


def run() -> None:
    load_dotenv()
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )

    base_url = os.environ["KALSHI_API_BASE"]
    key_id = os.environ["KALSHI_KEY_ID"]
    key_path = os.environ["KALSHI_PRIVATE_KEY_PATH"]

    min_edge = int(os.getenv("ARB_MIN_EDGE_CENTS", "2"))
    max_notional = int(os.getenv("ARB_MAX_NOTIONAL_CENTS", "10000"))
    poll_seconds = float(os.getenv("ARB_POLL_SECONDS", "5"))
    dry_run = os.getenv("ARB_DRY_RUN", "true").lower() == "true"

    with KalshiClient(key_id=key_id, private_key_path=key_path, base_url=base_url) as client:
        executor = Executor(client, max_notional_cents=max_notional, dry_run=dry_run)
        log.info("kalshi arb loop started (dry_run=%s, min_edge=%d¢)", dry_run, min_edge)
        while True:
            try:
                events = client.list_open_events()
                opportunities = find_opportunities(events, min_edge_cents=min_edge)
                log.info("scanned %d events → %d opportunities", len(events), len(opportunities))
                for opp in opportunities:
                    log.info("opportunity: %s", _format_opp(opp))
                    result = executor.execute(opp)
                    if result.aborted_at_leg is not None:
                        log.warning(
                            "aborted at leg %d of %d for %s",
                            result.aborted_at_leg, len(opp.legs), opp.event_ticker,
                        )
            except Exception:
                log.exception("scan loop error")
            time.sleep(poll_seconds)


if __name__ == "__main__":
    run()
