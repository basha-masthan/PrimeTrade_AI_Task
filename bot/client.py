"""
Binance Futures Testnet REST API client.

Wraps raw HMAC-signed requests so the rest of the application never
has to deal with authentication boilerplate.
"""
from __future__ import annotations

import hashlib
import hmac
import time
import urllib.parse
from decimal import Decimal
from typing import Any, Optional

import requests

from .logging_config import get_logger

logger = get_logger("client")

TESTNET_BASE_URL = "https://testnet.binancefuture.com"

# Default timeout for every HTTP request (seconds)
_DEFAULT_TIMEOUT = 10


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx response or an error body."""

    def __init__(self, code: int, message: str, http_status: int = 0) -> None:
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(f"Binance API error {code}: {message} (HTTP {http_status})")


class BinanceClient:
    """
    Lightweight Binance Futures Testnet REST client.

    Parameters
    ----------
    api_key:    Testnet API key.
    api_secret: Testnet API secret.
    base_url:   Override if needed (e.g. for mocking in tests).
    timeout:    HTTP request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = _DEFAULT_TIMEOUT,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("Both api_key and api_secret must be non-empty strings.")

        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.info("BinanceClient initialised (base_url=%s)", self._base_url)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> dict:
        """Append a timestamp and HMAC-SHA256 signature to *params*."""
        params["timestamp"] = int(time.time() * 1000)
        query_string = urllib.parse.urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _handle_response(self, response: requests.Response) -> dict:
        """Parse response JSON and raise BinanceAPIError on failure."""
        logger.debug(
            "HTTP %s %s → %d | body: %.400s",
            response.request.method,
            response.request.url,
            response.status_code,
            response.text,
        )
        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            return {}

        if isinstance(data, dict) and "code" in data and int(data["code"]) < 0:
            raise BinanceAPIError(
                code=int(data["code"]),
                message=data.get("msg", "Unknown error"),
                http_status=response.status_code,
            )

        if not response.ok:
            raise BinanceAPIError(
                code=response.status_code,
                message=response.text,
                http_status=response.status_code,
            )
        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> dict:
        """GET /fapi/v1/time — connectivity / clock-skew check."""
        url = f"{self._base_url}/fapi/v1/time"
        logger.debug("GET %s", url)
        resp = self._session.get(url, timeout=self._timeout)
        return self._handle_response(resp)

    def get_exchange_info(self, symbol: Optional[str] = None) -> dict:
        """GET /fapi/v1/exchangeInfo — symbol filters (optional symbol)."""
        url = f"{self._base_url}/fapi/v1/exchangeInfo"
        params: dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol.upper()
        logger.debug("GET %s params=%s", url, params)
        resp = self._session.get(url, params=params, timeout=self._timeout)
        return self._handle_response(resp)

    def get_account(self) -> dict:
        """GET /fapi/v2/account — account info (signed)."""
        url = f"{self._base_url}/fapi/v2/account"
        params = self._sign({})
        logger.debug("GET %s", url)
        resp = self._session.get(url, params=params, timeout=self._timeout)
        return self._handle_response(resp)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: Decimal,
        price: Optional[Decimal] = None,
        stop_price: Optional[Decimal] = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> dict:
        """
        POST /fapi/v1/order — place a new order.

        Parameters
        ----------
        symbol       : e.g. 'BTCUSDT'
        side         : 'BUY' or 'SELL'
        order_type   : 'MARKET', 'LIMIT', or 'STOP_MARKET'
        quantity     : Order quantity (Decimal for precision)
        price        : Limit price — required for LIMIT orders.
        stop_price   : Trigger price — required for STOP_MARKET orders.
        time_in_force: 'GTC' (default) | 'IOC' | 'FOK'  (ignored for MARKET)
        reduce_only  : If True, the order may only reduce an existing position.
        """
        url = f"{self._base_url}/fapi/v1/order"

        params: dict[str, Any] = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": order_type.upper(),
            "quantity": str(quantity),
        }

        if order_type.upper() == "LIMIT":
            if price is None:
                raise ValueError("price is required for LIMIT orders.")
            params["price"] = str(price)
            params["timeInForce"] = time_in_force

        if order_type.upper() == "STOP_MARKET":
            if stop_price is None:
                raise ValueError("stopPrice is required for STOP_MARKET orders.")
            params["stopPrice"] = str(stop_price)

        if reduce_only:
            params["reduceOnly"] = "true"

        logger.info(
            "Placing order → symbol=%s side=%s type=%s qty=%s price=%s stopPrice=%s",
            symbol,
            side,
            order_type,
            quantity,
            price,
            stop_price,
        )

        signed = self._sign(params)
        logger.debug("POST %s | signed_params=%s", url, {k: v for k, v in signed.items() if k != "signature"})

        resp = self._session.post(url, data=signed, timeout=self._timeout)
        result = self._handle_response(resp)

        logger.info(
            "Order placed ✓ | orderId=%s status=%s executedQty=%s avgPrice=%s",
            result.get("orderId"),
            result.get("status"),
            result.get("executedQty"),
            result.get("avgPrice"),
        )
        return result

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """DELETE /fapi/v1/order — cancel an open order."""
        url = f"{self._base_url}/fapi/v1/order"
        params = self._sign({"symbol": symbol.upper(), "orderId": order_id})
        logger.info("Cancelling orderId=%s for %s", order_id, symbol)
        resp = self._session.delete(url, params=params, timeout=self._timeout)
        return self._handle_response(resp)

    def get_open_orders(self, symbol: Optional[str] = None) -> list[dict]:
        """GET /fapi/v1/openOrders — list open orders (optionally filtered by symbol)."""
        url = f"{self._base_url}/fapi/v1/openOrders"
        params: dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol.upper()
        signed = self._sign(params)
        logger.debug("GET %s", url)
        resp = self._session.get(url, params=signed, timeout=self._timeout)
        return self._handle_response(resp)  # type: ignore[return-value]
