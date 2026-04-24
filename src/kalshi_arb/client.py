from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Any

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from .models import Event, Market, Side


class KalshiAuthError(RuntimeError):
    pass


class KalshiClient:
    """Thin HTTP client for Kalshi v2 trade API with RSA-PSS request signing.

    Auth reference: https://trading-api.readme.io/reference/authentication
    """

    def __init__(
        self,
        key_id: str,
        private_key_path: str | Path,
        base_url: str = "https://api.elections.kalshi.com/trade-api/v2",
        timeout: float = 10.0,
    ) -> None:
        self.key_id = key_id
        self.base_url = base_url.rstrip("/")
        self._private_key = self._load_private_key(private_key_path)
        self._http = httpx.Client(timeout=timeout, base_url=self.base_url)

    @staticmethod
    def _load_private_key(path: str | Path) -> rsa.RSAPrivateKey:
        data = Path(path).read_bytes()
        key = serialization.load_pem_private_key(data, password=None)
        if not isinstance(key, rsa.RSAPrivateKey):
            raise KalshiAuthError("Kalshi API key must be an RSA private key")
        return key

    def _sign(self, timestamp_ms: str, method: str, path: str) -> str:
        message = f"{timestamp_ms}{method.upper()}{path}".encode()
        signature = self._private_key.sign(
            message,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.DIGEST_LENGTH,
            ),
            hashes.SHA256(),
        )
        return base64.b64encode(signature).decode()

    def _auth_headers(self, method: str, path: str) -> dict[str, str]:
        ts = str(int(time.time() * 1000))
        return {
            "KALSHI-ACCESS-KEY": self.key_id,
            "KALSHI-ACCESS-SIGNATURE": self._sign(ts, method, path),
            "KALSHI-ACCESS-TIMESTAMP": ts,
            "accept": "application/json",
            "content-type": "application/json",
        }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential_jitter(initial=0.5, max=4))
    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        # Signed path must include the full API prefix the server sees.
        signed_path = httpx.URL(self.base_url).path.rstrip("/") + path
        headers = {**self._auth_headers(method, signed_path), **kwargs.pop("headers", {})}
        resp = self._http.request(method, path, headers=headers, **kwargs)
        resp.raise_for_status()
        return resp.json()

    def list_open_events(self, limit: int = 200) -> list[Event]:
        """Fetch open events with nested markets."""
        cursor: str | None = None
        events: list[Event] = []
        while True:
            params: dict[str, Any] = {
                "status": "open",
                "with_nested_markets": "true",
                "limit": limit,
            }
            if cursor:
                params["cursor"] = cursor
            data = self._request("GET", "/events", params=params)
            for raw in data.get("events", []):
                events.append(_parse_event(raw))
            cursor = data.get("cursor") or None
            if not cursor:
                break
        return events

    def place_limit_order(
        self,
        ticker: str,
        side: Side,
        price_cents: int,
        quantity: int,
        client_order_id: str,
        time_in_force: str = "IOC",
    ) -> dict[str, Any]:
        """Post a limit order. IOC by default to avoid resting legs on a multi-leg arb."""
        body = {
            "action": "buy",
            "side": side.value,
            "ticker": ticker,
            "count": quantity,
            "type": "limit",
            "yes_price": price_cents if side == Side.YES else None,
            "no_price": price_cents if side == Side.NO else None,
            "client_order_id": client_order_id,
            "time_in_force": time_in_force,
        }
        body = {k: v for k, v in body.items() if v is not None}
        return self._request("POST", "/portfolio/orders", json=body)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "KalshiClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _parse_event(raw: dict[str, Any]) -> Event:
    markets = tuple(_parse_market(m, raw["event_ticker"]) for m in raw.get("markets", []))
    return Event(
        ticker=raw["event_ticker"],
        title=raw.get("title", ""),
        mutually_exclusive=bool(raw.get("mutually_exclusive", False)),
        markets=markets,
    )


def _parse_market(raw: dict[str, Any], event_ticker: str) -> Market:
    return Market(
        ticker=raw["ticker"],
        event_ticker=event_ticker,
        title=raw.get("title", ""),
        status=raw.get("status", "unknown"),
        yes_bid=int(raw.get("yes_bid") or 0),
        yes_ask=int(raw.get("yes_ask") or 0),
        no_bid=int(raw.get("no_bid") or 0),
        no_ask=int(raw.get("no_ask") or 0),
    )
