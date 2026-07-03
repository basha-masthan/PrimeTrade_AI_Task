"""
CLI entry point for the Binance Futures Testnet Trading Bot.

Usage examples
--------------
# Market buy
python -m trading_bot.cli place-order --symbol BTCUSDT --side BUY \\
    --type MARKET --quantity 0.001

# Limit sell
python -m trading_bot.cli place-order --symbol BTCUSDT --side SELL \\
    --type LIMIT --quantity 0.001 --price 70000

# Stop-market (bonus order type)
python -m trading_bot.cli place-order --symbol BTCUSDT --side SELL \\
    --type STOP_MARKET --quantity 0.001 --stop-price 60000

# Check account balance
python -m trading_bot.cli account

# List open orders
python -m trading_bot.cli open-orders --symbol BTCUSDT
"""
from __future__ import annotations

import json
import os
import sys

import click
from dotenv import load_dotenv

try:
    from .bot.client import BinanceAPIError, BinanceClient
    from .bot.logging_config import get_logger, setup_logging
    from .bot.orders import OrderManager
except ImportError:
    # Allow running as `python cli.py` directly from within trading_bot/
    from bot.client import BinanceAPIError, BinanceClient  # type: ignore
    from bot.logging_config import get_logger, setup_logging  # type: ignore
    from bot.orders import OrderManager  # type: ignore

# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------
load_dotenv()  # load .env if present — never required, just convenient


def _make_client() -> BinanceClient:
    """Build a BinanceClient from environment variables or raise a clear error."""
    api_key = os.getenv("BINANCE_TESTNET_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_TESTNET_API_SECRET", "").strip()

    if not api_key or not api_secret:
        raise click.ClickException(
            "API credentials not found.\n"
            "Set BINANCE_TESTNET_API_KEY and BINANCE_TESTNET_API_SECRET as "
            "environment variables (or add them to a .env file)."
        )
    return BinanceClient(api_key=api_key, api_secret=api_secret)


# ---------------------------------------------------------------------------
# Root group
# ---------------------------------------------------------------------------

@click.group()
@click.option(
    "--log-level",
    default="INFO",
    show_default=True,
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    help="Console log verbosity (file always logs at DEBUG).",
)
@click.pass_context
def cli(ctx: click.Context, log_level: str) -> None:
    """Binance Futures Testnet Trading Bot — place and manage orders via CLI."""
    setup_logging(level=log_level.upper())
    ctx.ensure_object(dict)
    ctx.obj["logger"] = get_logger("cli")


# ---------------------------------------------------------------------------
# place-order command
# ---------------------------------------------------------------------------

@cli.command("place-order")
@click.option("--symbol",     required=True,  help="Trading pair, e.g. BTCUSDT")
@click.option("--side",       required=True,  type=click.Choice(["BUY", "SELL"], case_sensitive=False), help="Order side.")
@click.option("--type",       "order_type",
              required=True,
              type=click.Choice(["MARKET", "LIMIT", "STOP_MARKET"], case_sensitive=False),
              help="Order type.")
@click.option("--quantity",   required=True,  type=str, help="Order quantity.")
@click.option("--price",      default=None,   type=str, help="Limit price (required for LIMIT).")
@click.option("--stop-price", default=None,   type=str, help="Stop trigger price (required for STOP_MARKET).")
@click.option("--tif",        default="GTC",  show_default=True,
              type=click.Choice(["GTC", "IOC", "FOK"], case_sensitive=False),
              help="Time-in-force (LIMIT only).")
@click.option("--reduce-only", is_flag=True,  default=False, help="Reduce-only flag.")
@click.option("--json-output", is_flag=True,  default=False, help="Emit raw JSON response instead of formatted output.")
@click.pass_context
def place_order(
    ctx: click.Context,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
    stop_price: str | None,
    tif: str,
    reduce_only: bool,
    json_output: bool,
) -> None:
    """Place a MARKET, LIMIT, or STOP_MARKET order on Binance Futures Testnet."""
    logger = ctx.obj["logger"]

    try:
        client = _make_client()
    except click.ClickException:
        raise

    manager = OrderManager(client)

    logger.info(
        "CLI → place-order | symbol=%s side=%s type=%s qty=%s price=%s stopPrice=%s",
        symbol, side, order_type, quantity, price, stop_price,
    )

    result = manager.place_order(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        time_in_force=tif,
        reduce_only=reduce_only,
    )

    if json_output:
        click.echo(json.dumps(result.raw_response, indent=2, default=str))
    else:
        click.echo(result.summary())

    sys.exit(0 if result.success else 1)


# ---------------------------------------------------------------------------
# account command
# ---------------------------------------------------------------------------

@cli.command("account")
@click.option("--json-output", is_flag=True, default=False, help="Emit raw JSON.")
@click.pass_context
def account(ctx: click.Context, json_output: bool) -> None:
    """Display current Binance Futures Testnet account information."""
    logger = ctx.obj["logger"]
    logger.info("CLI → account")

    try:
        client = _make_client()
        data = client.get_account()
    except (click.ClickException, BinanceAPIError, Exception) as exc:
        logger.error("Failed to fetch account info: %s", exc)
        raise click.ClickException(str(exc))

    if json_output:
        click.echo(json.dumps(data, indent=2, default=str))
        return

    # Pretty-print key metrics
    click.echo("=" * 56)
    click.echo("  ACCOUNT INFO (Binance Futures Testnet)")
    click.echo("=" * 56)
    click.echo(f"  Total Wallet Balance : {data.get('totalWalletBalance', 'N/A')} USDT")
    click.echo(f"  Unrealised PnL       : {data.get('totalUnrealizedProfit', 'N/A')} USDT")
    click.echo(f"  Available Balance    : {data.get('availableBalance', 'N/A')} USDT")
    click.echo(f"  Can Trade            : {data.get('canTrade', 'N/A')}")
    click.echo("-" * 56)

    assets = [a for a in data.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
    if assets:
        click.echo("  Non-zero asset balances:")
        for asset in assets:
            click.echo(
                f"    {asset['asset']:<6} wallet={asset['walletBalance']}  "
                f"available={asset['availableBalance']}"
            )
    click.echo("=" * 56)


# ---------------------------------------------------------------------------
# open-orders command
# ---------------------------------------------------------------------------

@cli.command("open-orders")
@click.option("--symbol",      default=None,  help="Filter by symbol (e.g. BTCUSDT).")
@click.option("--json-output", is_flag=True,  default=False, help="Emit raw JSON.")
@click.pass_context
def open_orders(ctx: click.Context, symbol: str | None, json_output: bool) -> None:
    """List all open orders (optionally filtered by symbol)."""
    logger = ctx.obj["logger"]
    logger.info("CLI → open-orders | symbol=%s", symbol)

    try:
        client = _make_client()
        orders = client.get_open_orders(symbol=symbol)
    except (click.ClickException, BinanceAPIError, Exception) as exc:
        logger.error("Failed to fetch open orders: %s", exc)
        raise click.ClickException(str(exc))

    if json_output:
        click.echo(json.dumps(orders, indent=2, default=str))
        return

    if not orders:
        click.echo("No open orders found.")
        return

    click.echo("=" * 70)
    click.echo(f"  OPEN ORDERS ({len(orders)} total)")
    click.echo("=" * 70)
    for o in orders:
        click.echo(
            f"  [{o.get('orderId')}] {o.get('symbol')} | {o.get('side')} | "
            f"{o.get('type')} | qty={o.get('origQty')} | price={o.get('price')} | "
            f"status={o.get('status')}"
        )
    click.echo("=" * 70)


# ---------------------------------------------------------------------------
# cancel-order command
# ---------------------------------------------------------------------------

@cli.command("cancel-order")
@click.option("--symbol",   required=True, help="Trading pair, e.g. BTCUSDT")
@click.option("--order-id", required=True, type=int, help="Order ID to cancel.")
@click.pass_context
def cancel_order(ctx: click.Context, symbol: str, order_id: int) -> None:
    """Cancel an open order by symbol and order ID."""
    logger = ctx.obj["logger"]
    logger.info("CLI → cancel-order | symbol=%s orderId=%s", symbol, order_id)

    try:
        client = _make_client()
        result = client.cancel_order(symbol=symbol, order_id=order_id)
    except (click.ClickException, BinanceAPIError, Exception) as exc:
        logger.error("Failed to cancel order: %s", exc)
        raise click.ClickException(str(exc))

    click.echo("=" * 56)
    click.echo("  ORDER CANCELLED")
    click.echo("=" * 56)
    click.echo(f"  Order ID : {result.get('orderId')}")
    click.echo(f"  Symbol   : {result.get('symbol')}")
    click.echo(f"  Status   : {result.get('status')}")
    click.echo("=" * 56)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    cli()
