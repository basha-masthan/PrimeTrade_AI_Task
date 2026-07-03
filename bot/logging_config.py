"""
Logging configuration for the trading bot.
Writes structured logs to both a rotating file handler and stdout (INFO+).
"""
import logging
import logging.handlers
import os
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "trading_bot.log"

_CONFIGURED = False


def setup_logging(level: str = "DEBUG") -> logging.Logger:
    """
    Configure root logger once per process.

    - File handler  → logs/trading_bot.log  (DEBUG+, rotating 5 MB × 3)
    - Stream handler → stdout               (INFO+)

    Returns the 'trading_bot' logger.
    """
    global _CONFIGURED

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger("trading_bot")
    if _CONFIGURED:
        return root

    root.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    # --- Rotating file handler (always DEBUG) ---
    fh = logging.handlers.RotatingFileHandler(
        LOG_FILE,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    # --- Stream handler (INFO+ so console stays clean) ---
    sh = logging.StreamHandler()
    sh.setLevel(getattr(logging, level.upper(), logging.INFO))
    sh.setFormatter(fmt)
    root.addHandler(sh)

    _CONFIGURED = True
    return root


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the 'trading_bot' namespace."""
    return logging.getLogger(f"trading_bot.{name}")
