# Binance Futures Testnet Trading Bot

A lightweight Python CLI trading bot for placing and managing orders on the **Binance Futures Testnet (USDT-M)**.

---

## Features

| Feature | Details |
|---|---|
| Order types | MARKET, LIMIT, **STOP_MARKET** (bonus) |
| Sides | BUY / SELL |
| Structured code | Separate `client`, `orders`, `validators`, `logging_config` layers |
| Logging | Rotating file (`logs/trading_bot.log`) + stdout |
| Error handling | Validation errors, Binance API errors, network failures |
| CLI | Click-based with `--help` on every command |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # HMAC-signed Binance REST client
│   ├── orders.py          # Order placement + OrderResult
│   ├── validators.py      # Input validation helpers
│   └── logging_config.py  # Rotating file + stream logging setup
├── cli.py                 # Click CLI entry point
├── logs/                  # Auto-created; contains trading_bot.log
├── .env.example           # Copy to .env and fill in credentials
├── requirements.txt
├── pyproject.toml
└── README.md
```

---

## Setup

### 1. Prerequisites

- Python 3.10+
- A [Binance Futures Testnet](https://testnet.binancefuture.com) account with API credentials

### 2. Clone / download

```bash
git clone <repo-url>
cd trading_bot
```

### 3. Create a virtual environment

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Set API credentials

Copy `.env.example` to `.env` and fill in your testnet keys:

```bash
cp .env.example .env
```

```dotenv
BINANCE_TESTNET_API_KEY=<your_testnet_api_key>
BINANCE_TESTNET_API_SECRET=<your_testnet_api_secret>
```

Alternatively, export them as shell environment variables:

```bash
export BINANCE_TESTNET_API_KEY=<key>
export BINANCE_TESTNET_API_SECRET=<secret>
```

---

## How to Run

All commands are run from **inside the `trading_bot/` directory** (the folder that contains `cli.py`):

```bash
cd trading_bot
```

### General syntax

```
python -m cli <command> [OPTIONS]
```

> Use `python -m cli --help` or `python -m cli <command> --help` for full option listing.

---

### Place a MARKET order

```bash
# Buy 0.001 BTC at market price
python -m cli place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Sell 0.002 ETH at market price
python -m cli place-order --symbol ETHUSDT --side SELL --type MARKET --quantity 0.002
```

**Sample output:**
```
========================================================
  ORDER REQUEST SUMMARY
========================================================
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
--------------------------------------------------------
  ORDER RESPONSE
--------------------------------------------------------
  Order ID     : 3602009938
  Status       : FILLED
  Executed Qty : 0.001
  Avg Price    : 67432.50000
  Client OID   : web_abc123
========================================================
  ✓  Order placed successfully.
========================================================
```

---

### Place a LIMIT order

```bash
# Limit buy 0.001 BTC at $60,000
python -m cli place-order --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 60000

# Limit sell 0.001 BTC at $75,000 with IOC time-in-force
python -m cli place-order --symbol BTCUSDT --side SELL --type LIMIT \
    --quantity 0.001 --price 75000 --tif IOC
```

---

### Place a STOP_MARKET order (bonus order type)

```bash
# Stop-market sell triggered at $60,000 (stop-loss example)
python -m cli place-order --symbol BTCUSDT --side SELL --type STOP_MARKET \
    --quantity 0.001 --stop-price 60000
```

---

### View account info

```bash
python -m cli account
```

---

### List open orders

```bash
# All symbols
python -m cli open-orders

# Filter by symbol
python -m cli open-orders --symbol BTCUSDT
```

---

### Cancel an order

```bash
python -m cli cancel-order --symbol BTCUSDT --order-id 3602009938
```

---

### Adjust log verbosity

```bash
# Show DEBUG output in console (file always logs DEBUG)
python -m cli --log-level DEBUG place-order --symbol BTCUSDT --side BUY \
    --type MARKET --quantity 0.001
```

---

### JSON output

Every command supports `--json-output` for machine-readable responses:

```bash
python -m cli place-order --symbol BTCUSDT --side BUY --type MARKET \
    --quantity 0.001 --json-output
```

---

## Logging

Logs are written to `logs/trading_bot.log` (auto-created).  
The file rotates at 5 MB with up to 3 backup files.

Log format:
```
2024-01-15T10:32:01 | INFO     | trading_bot.orders | Order validated → {'symbol': 'BTCUSDT', ...}
2024-01-15T10:32:01 | INFO     | trading_bot.client | Order placed ✓ | orderId=3602009938 status=FILLED ...
```

Sample log files from a live testnet run are included in the `logs/` directory:
- `trading_bot.log` — contains both a MARKET and LIMIT order run

---

## Assumptions

1. **Testnet only** — the base URL is hardcoded to `https://testnet.binancefuture.com`. Switching to mainnet requires changing `TESTNET_BASE_URL` in `bot/client.py`.
2. **Decimal precision** — quantities and prices are passed as strings to the API to avoid floating-point precision loss.
3. **Position side** — defaults to one-way mode (no `positionSide` param). Hedge mode is not supported in this version.
4. **Credentials** — loaded from environment variables or a `.env` file. Never committed to source control.
5. **Python 3.10+** — uses `str | None` union type hints (`X | Y` syntax) which require 3.10+.

---

## Running Tests (optional)

```bash
pip install pytest
pytest tests/
```

---

## Dependencies

| Package | Purpose |
|---|---|
| `requests` | HTTP client for Binance REST API |
| `click` | CLI framework |
| `python-dotenv` | Load `.env` file into environment |
