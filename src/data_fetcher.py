"""
data_fetcher.py — yfinance data collection with local disk caching.

For each ticker we cache a dict containing:
  info                  — ticker.info (summary stats, ratios)
  financials            — annual income statement (4 yrs, recent-first columns)
  balance_sheet         — annual balance sheet
  cashflow              — annual cash flow statement
  quarterly_financials  — quarterly income statement (20 quarters)
  quarterly_balance_sheet — quarterly balance sheet
  fetched_at            — ISO timestamp
"""

from __future__ import annotations

import datetime
import os
import pickle
import time
from typing import Dict, List, Optional

import numpy as np

try:
    import yfinance as yf
except ImportError:
    raise ImportError("yfinance is required:  pip install yfinance")


# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

_DELAY_BETWEEN_TICKERS = 0.25   # seconds — avoid yfinance rate-limiting
_DEFAULT_TTL_HOURS     = 24


# ─────────────────────────────────────────────────────────────────────────────
# DataFetcher
# ─────────────────────────────────────────────────────────────────────────────

class DataFetcher:
    """
    Fetch and cache yfinance fundamental data for a universe of tickers.

    Usage:
        fetcher = DataFetcher(cache_dir="./cache", ttl_hours=24)
        stock_data = fetcher.fetch_universe(universe)   # {ticker: data_dict}
    """

    def __init__(
        self,
        cache_dir: str = "./cache",
        ttl_hours: float = _DEFAULT_TTL_HOURS,
        force_refresh: bool = False,
    ):
        self.cache_dir = cache_dir
        self.ttl_hours = ttl_hours
        self.force_refresh = force_refresh
        os.makedirs(cache_dir, exist_ok=True)

    # ── Public ────────────────────────────────────────────────────────────────

    def fetch_universe(self, universe: List[Dict]) -> Dict[str, Dict]:
        """
        Fetch data for every stock in *universe*.
        Returns {ticker: data_dict}; silently skips failures.
        """
        results: Dict[str, Dict] = {}
        total = len(universe)

        for idx, stock in enumerate(universe, 1):
            ticker = stock["ticker"]
            _progress(f"  Fetching data  [{idx:>3}/{total}]  {ticker:<8}", end="\r")
            data = self._get(ticker)
            if data is not None:
                results[ticker] = data
            time.sleep(_DELAY_BETWEEN_TICKERS)

        print()   # newline after progress bar
        return results

    def get_risk_free_rate(self) -> float:
        """Return current 10-year Treasury yield (decimal).  Falls back to 4.5%."""
        try:
            tnx = yf.Ticker("^TNX")
            rate = tnx.fast_info.get("last_price")
            if rate and rate > 0:
                return float(rate) / 100.0
        except Exception:
            pass
        return 0.045

    # ── Caching helpers ───────────────────────────────────────────────────────

    def _cache_path(self, ticker: str) -> str:
        safe = ticker.replace("/", "_").replace("\\", "_")
        return os.path.join(self.cache_dir, f"{safe}_yf.pkl")

    def _is_fresh(self, path: str) -> bool:
        if not os.path.exists(path):
            return False
        age_h = (time.time() - os.path.getmtime(path)) / 3600.0
        return age_h < self.ttl_hours

    def _get(self, ticker: str) -> Optional[Dict]:
        path = self._cache_path(ticker)
        if not self.force_refresh and self._is_fresh(path):
            try:
                with open(path, "rb") as f:
                    return pickle.load(f)
            except Exception:
                pass   # corrupted cache — re-download

        data = self._download(ticker)
        if data is not None:
            try:
                with open(path, "wb") as f:
                    pickle.dump(data, f)
            except Exception:
                pass   # non-fatal
        return data

    # ── yfinance download ─────────────────────────────────────────────────────

    def _download(self, ticker: str) -> Optional[Dict]:
        """Download all required DataFrames for one ticker from yfinance."""
        try:
            t = yf.Ticker(ticker)

            # info dict — has many pre-computed ratios we use as fallbacks
            try:
                info = t.info or {}
            except Exception:
                info = {}

            # Annual statements (up to 4–5 years, most-recent column first)
            fin  = _safe_df(t, "financials")
            bs   = _safe_df(t, "balance_sheet")
            cf   = _safe_df(t, "cashflow")

            # Quarterly (for ROE volatility — safety pillar)
            q_fin = _safe_df(t, "quarterly_financials")
            q_bs  = _safe_df(t, "quarterly_balance_sheet")

            # Require at least info or one financial statement to proceed
            if not info and fin is None and bs is None:
                return None

            return {
                "ticker":                   ticker,
                "info":                     info,
                "financials":               fin,
                "balance_sheet":            bs,
                "cashflow":                 cf,
                "quarterly_financials":     q_fin,
                "quarterly_balance_sheet":  q_bs,
                "fetched_at":               datetime.datetime.now().isoformat(),
            }
        except Exception:
            return None


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _safe_df(ticker_obj, attr: str):
    """Fetch a yfinance DataFrame attribute; return None on any error."""
    try:
        df = getattr(ticker_obj, attr, None)
        if df is None or (hasattr(df, "empty") and df.empty):
            return None
        return df
    except Exception:
        return None


def _progress(msg: str, end: str = "\n"):
    print(msg.ljust(70), end=end, flush=True)
