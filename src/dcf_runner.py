"""
dcf_runner.py — Batch DCF valuation for top QARP picks.

Wraps the existing TwoStageFCFEValuation (DCF_2_Stage_v2.py) and adds:
  • Per-ticker disk caching (7-day TTL by default)
  • Rate-limiting between SEC API calls
  • Graceful failure handling
"""

from __future__ import annotations

import datetime
import os
import pickle
import time
from typing import Dict, List, Optional

from DCF_2_Stage_v2 import TwoStageFCFEValuation, ValuationResult


_SEC_DELAY = 0.6          # seconds between SEC API requests
_DEFAULT_TTL_DAYS = 7


class DCFRunner:
    """
    Runs TwoStageFCFEValuation for a list of tickers with local caching.

    Usage:
        runner = DCFRunner(
            sec_user_agent="Jane Doe jane@example.com",
            cache_dir="./cache",
            ttl_days=7,
        )
        results = runner.run_batch(["AAON", "SAIA", "LNTH"])
    """

    def __init__(
        self,
        sec_user_agent: str,
        cache_dir: str = "./cache",
        ttl_days: int = _DEFAULT_TTL_DAYS,
        force_refresh: bool = False,
        stage_years: int = 5,
        terminal_growth: float = 0.02,
        risk_free: float = 0.045,
        market_risk_premium: float = 0.055,
        min_growth: float = -0.10,
        max_growth: float = 0.25,
        default_discount_rate: float = 0.12,
    ):
        self.cache_dir     = cache_dir
        self.ttl_days      = ttl_days
        self.force_refresh = force_refresh
        os.makedirs(cache_dir, exist_ok=True)

        self._model = TwoStageFCFEValuation(
            sec_user_agent=sec_user_agent,
            stage_years=stage_years,
            terminal_growth=terminal_growth,
            risk_free=risk_free,
            market_risk_premium=market_risk_premium,
            min_growth=min_growth,
            max_growth=max_growth,
            default_discount_rate=default_discount_rate,
        )

    # ── Public API ─────────────────────────────────────────────────────────

    def run_batch(
        self,
        tickers: List[str],
    ) -> Dict[str, Optional[ValuationResult]]:
        """
        Value each ticker. Returns {ticker: ValuationResult | None}.
        None means DCF failed (e.g. no SEC data, negative FCFE throughout).
        """
        results: Dict[str, Optional[ValuationResult]] = {}
        total = len(tickers)

        for idx, ticker in enumerate(tickers, 1):
            print(f"  DCF valuation   [{idx:>3}/{total}]  {ticker:<8}", end="\r", flush=True)
            results[ticker] = self._get(ticker)

        print()   # newline
        return results

    # ── Caching ────────────────────────────────────────────────────────────

    def _cache_path(self, ticker: str) -> str:
        safe = ticker.replace("/", "_").replace("\\", "_")
        return os.path.join(self.cache_dir, f"{safe}_dcf.pkl")

    def _is_fresh(self, path: str) -> bool:
        if not os.path.exists(path):
            return False
        age_days = (time.time() - os.path.getmtime(path)) / 86400.0
        return age_days < self.ttl_days

    def _get(self, ticker: str) -> Optional[ValuationResult]:
        path = self._cache_path(ticker)
        if not self.force_refresh and self._is_fresh(path):
            try:
                with open(path, "rb") as f:
                    cached = pickle.load(f)
                # Don't serve a cached failure — re-fetch so code fixes apply
                if cached is not None and cached.value_per_share is not None:
                    return cached
            except Exception:
                pass   # corrupted — re-fetch

        result = self._fetch(ticker)
        if result is not None:
            try:
                with open(path, "wb") as f:
                    pickle.dump(result, f)
            except Exception:
                pass
        return result

    def _fetch(self, ticker: str) -> Optional[ValuationResult]:
        try:
            res = self._model.value(ticker)
            time.sleep(_SEC_DELAY)
            return res
        except Exception:
            return None


# ─────────────────────────────────────────────────────────────────────────────
# Module-level convenience function
# ─────────────────────────────────────────────────────────────────────────────

def run_dcf_for_top_picks(
    tickers: List[str],
    sec_user_agent: str,
    cache_dir: str = "./cache",
    ttl_days: int = _DEFAULT_TTL_DAYS,
    force_refresh: bool = False,
    stage_years: int = 5,
    terminal_growth: float = 0.02,
    risk_free: float = 0.045,
    market_risk_premium: float = 0.055,
    min_growth: float = -0.10,
    max_growth: float = 0.25,
    default_discount_rate: float = 0.12,
) -> Dict[str, Optional[ValuationResult]]:
    """Convenience wrapper — instantiates DCFRunner and runs the batch."""
    runner = DCFRunner(
        sec_user_agent=sec_user_agent,
        cache_dir=cache_dir,
        ttl_days=ttl_days,
        force_refresh=force_refresh,
        stage_years=stage_years,
        terminal_growth=terminal_growth,
        risk_free=risk_free,
        market_risk_premium=market_risk_premium,
        min_growth=min_growth,
        max_growth=max_growth,
        default_discount_rate=default_discount_rate,
    )
    return runner.run_batch(tickers)
