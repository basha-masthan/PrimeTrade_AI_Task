"""
Input validation helpers for trading bot CLI parameters.
Each function raises ValueError with a user-friendly message on failure.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Minimum notional / quantity sanity guards (not exchange-specific — those
# are enforced by the API and surfaced as clear error messages).
_MIN_QTY = Decimal("0.00000001")


# ---------------------------------------------------------------------------
# Individual field validators
# ---------------------------------------------------------------------------

def validate_symbol(symbol: str) -> str:
    """
    Normalise and validate a trading pair symbol.
    Must be non-empty and contain only alphanumeric characters.
    """
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("Symbol must not be empty.")
    if not symbol.isalnum():
        raise ValueError(
            f"Symbol '{symbol}' contains invalid characters. "
            "Use alphanumeric only (e.g. BTCUSDT)."
        )
    return symbol


def validate_side(side: str) -> str:
    """Return normalised side ('BUY' or 'SELL'), or raise ValueError."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Side '{side}' is invalid. Choose from: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Return normalised order type, or raise ValueError."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Order type '{order_type}' is invalid. "
            f"Choose from: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float | Decimal) -> Decimal:
    """
    Parse and validate order quantity.
    Must be a positive number greater than the minimum representable quantity.
    """
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be positive. Got: {qty}.")
    if qty < _MIN_QTY:
        raise ValueError(f"Quantity {qty} is below the minimum ({_MIN_QTY}).")
    return qty


def validate_price(price: str | float | Decimal | None, order_type: str) -> Optional[Decimal]:
    """
    Parse and validate limit price.
    - Required when order_type is LIMIT.
    - Must be None / omitted for MARKET orders.
    Returns the parsed Decimal price, or None for MARKET orders.
    """
    order_type = order_type.strip().upper()

    if order_type in ("MARKET", "STOP_MARKET"):
        if price is not None and str(price).strip() not in ("", "0", "None"):
            raise ValueError(f"Price must not be set for {order_type} orders.")
        return None

    # LIMIT — price is required
    if price is None or str(price).strip() in ("", "None"):
        raise ValueError(f"Price is required for {order_type} orders.")

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValueError(f"Price must be positive. Got: {p}.")
    return p


def validate_stop_price(
    stop_price: str | float | Decimal | None, order_type: str
) -> Optional[Decimal]:
    """
    Parse and validate stop price (used by STOP_MARKET orders).
    Required when order_type is STOP_MARKET.
    """
    order_type = order_type.strip().upper()

    if order_type != "STOP_MARKET":
        return None

    if stop_price is None or str(stop_price).strip() in ("", "None"):
        raise ValueError("stopPrice is required for STOP_MARKET orders.")

    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")
    if sp <= 0:
        raise ValueError(f"Stop price must be positive. Got: {sp}.")
    return sp


# ---------------------------------------------------------------------------
# Composite validator — validates all order params together
# ---------------------------------------------------------------------------

def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float | Decimal,
    price: str | float | Decimal | None = None,
    stop_price: str | float | Decimal | None = None,
) -> dict:
    """
    Validate all order parameters in one call.
    Returns a dict of normalised, typed values ready for the API client.
    Raises ValueError on the first validation failure.
    """
    validated = {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
    }
    validated["quantity"] = validate_quantity(quantity)
    validated["price"] = validate_price(price, validated["order_type"])
    validated["stop_price"] = validate_stop_price(stop_price, validated["order_type"])
    return validated
