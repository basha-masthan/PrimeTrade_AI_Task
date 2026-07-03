"""
Order placement orchestration layer.

Sits between the CLI and the raw BinanceClient — handles validation,
formats human-readable summaries, and re-raises errors with context.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Optional

from .client import BinanceAPIError, BinanceClient
from .logging_config import get_logger
from .validators import validate_order_params

logger = get_logger("orders")


# ---------------------------------------------------------------------------
# Result object
# ---------------------------------------------------------------------------

@dataclass
class OrderResult:
    """Holds the validated request params alongside the raw API response."""

    symbol: str
    side: str
    order_type: str
    quantity: Decimal
    price: Optional[Decimal]
    stop_price: Optional[Decimal]
    raw_response: dict[str, Any] = field(default_factory=dict)
    success: bool = False
    error: Optional[str] = None

    # Convenience accessors for commonly used response fields
    @property
    def order_id(self) -> Optional[int]:
        return self.raw_response.get("orderId")

    @property
    def status(self) -> Optional[str]:
        return self.raw_response.get("status")

    @property
    def executed_qty(self) -> Optional[str]:
        return self.raw_response.get("executedQty")

    @property
    def avg_price(self) -> Optional[str]:
        return self.raw_response.get("avgPrice")

    @property
    def client_order_id(self) -> Optional[str]:
        return self.raw_response.get("clientOrderId")

    def summary(self) -> str:
        """Human-readable multi-line summary of the order result."""
        lines = [
            "=" * 56,
            "  ORDER REQUEST SUMMARY",
            "=" * 56,
            f"  Symbol     : {self.symbol}",
            f"  Side       : {self.side}",
            f"  Type       : {self.order_type}",
            f"  Quantity   : {self.quantity}",
        ]
        if self.price is not None:
            lines.append(f"  Price      : {self.price}")
        if self.stop_price is not None:
            lines.append(f"  Stop Price : {self.stop_price}")
        lines.append("-" * 56)

        if self.success:
            lines += [
                "  ORDER RESPONSE",
                "-" * 56,
                f"  Order ID     : {self.order_id}",
                f"  Status       : {self.status}",
                f"  Executed Qty : {self.executed_qty}",
                f"  Avg Price    : {self.avg_price}",
                f"  Client OID   : {self.client_order_id}",
                "=" * 56,
                "  [OK]  Order placed successfully.",
                "=" * 56,
            ]
        else:
            lines += [
                f"  [FAIL]  Order FAILED: {self.error}",
                "=" * 56,
            ]
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# OrderManager — public API for the CLI
# ---------------------------------------------------------------------------

class OrderManager:
    """
    High-level order operations.

    Accepts Python-native types from the CLI, validates them, delegates
    to BinanceClient, and returns an OrderResult regardless of success/failure
    so the CLI always has something structured to display.
    """

    def __init__(self, client: BinanceClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_result(
        self,
        validated: dict,
        response: dict,
        *,
        success: bool,
        error: Optional[str] = None,
    ) -> OrderResult:
        return OrderResult(
            symbol=validated["symbol"],
            side=validated["side"],
            order_type=validated["order_type"],
            quantity=validated["quantity"],
            price=validated.get("price"),
            stop_price=validated.get("stop_price"),
            raw_response=response,
            success=success,
            error=error,
        )

    # ------------------------------------------------------------------
    # Public order methods
    # ------------------------------------------------------------------

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str | float | Decimal,
        price: Optional[str | float | Decimal] = None,
        stop_price: Optional[str | float | Decimal] = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> OrderResult:
        """
        Validate inputs, submit the order, and return an OrderResult.

        All exceptions are caught and surfaced via OrderResult.error so that
        callers never have to handle arbitrary exceptions — only check
        ``result.success``.
        """
        # --- 1. Validate inputs ---
        try:
            validated = validate_order_params(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                stop_price=stop_price,
            )
        except ValueError as exc:
            logger.warning("Validation failed: %s", exc)
            return OrderResult(
                symbol=str(symbol),
                side=str(side),
                order_type=str(order_type),
                quantity=Decimal("0"),
                price=None,
                stop_price=None,
                success=False,
                error=f"Validation error: {exc}",
            )

        logger.info(
            "Order validated → %s",
            {k: str(v) for k, v in validated.items() if v is not None},
        )

        # --- 2. Submit to exchange ---
        try:
            response = self._client.place_order(
                symbol=validated["symbol"],
                side=validated["side"],
                order_type=validated["order_type"],
                quantity=validated["quantity"],
                price=validated.get("price"),
                stop_price=validated.get("stop_price"),
                time_in_force=time_in_force,
                reduce_only=reduce_only,
            )
        except BinanceAPIError as exc:
            logger.error("Binance API error: %s", exc)
            return self._build_result(
                validated, {}, success=False, error=str(exc)
            )
        except Exception as exc:  # network / timeout / unexpected
            logger.exception("Unexpected error while placing order: %s", exc)
            return self._build_result(
                validated, {}, success=False, error=f"Unexpected error: {exc}"
            )

        logger.debug("Raw API response: %s", json.dumps(response, default=str))
        return self._build_result(validated, response, success=True)

    # ------------------------------------------------------------------
    # Convenience wrappers
    # ------------------------------------------------------------------

    def place_market_order(
        self,
        symbol: str,
        side: str,
        quantity: str | float | Decimal,
        reduce_only: bool = False,
    ) -> OrderResult:
        """Place a MARKET order — no price needed."""
        return self.place_order(
            symbol=symbol,
            side=side,
            order_type="MARKET",
            quantity=quantity,
            reduce_only=reduce_only,
        )

    def place_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: str | float | Decimal,
        price: str | float | Decimal,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> OrderResult:
        """Place a LIMIT order."""
        return self.place_order(
            symbol=symbol,
            side=side,
            order_type="LIMIT",
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
            reduce_only=reduce_only,
        )

    def place_stop_market_order(
        self,
        symbol: str,
        side: str,
        quantity: str | float | Decimal,
        stop_price: str | float | Decimal,
        reduce_only: bool = False,
    ) -> OrderResult:
        """Place a STOP_MARKET (stop-loss) order."""
        return self.place_order(
            symbol=symbol,
            side=side,
            order_type="STOP_MARKET",
            quantity=quantity,
            stop_price=stop_price,
            reduce_only=reduce_only,
        )
