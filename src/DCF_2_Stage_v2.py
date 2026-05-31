

"""
Two-Stage FCFE Valuation using SEC 10-K/10-Q (Company Facts API)

Features
- Pulls financial statement data from the SEC Company Facts API (10-K/10-Q)
- Computes Free Cash Flow to Equity (FCFE) from statement items
- Estimates first-stage growth from historical FCFE (last up to 10 years)
- Uses CAPM for cost of equity (falls back to 12% if beta/inputs unavailable)
- Two-stage valuation: 5-year high-growth, 2% terminal growth by default
- Outputs value per share, ±20% bounds, ROE, ROA, Leverage, PVGO
- Optionally estimates beta from Yahoo Finance (yfinance) weekly returns vs. ^GSPC

Notes
- The SEC API requires a descriptive User-Agent string. Set `sec_user_agent` when initializing.
- yfinance is optional but recommended for better beta and share count; install via `pip install yfinance`.
- All rates are decimals (e.g., 0.02 for 2%).
- This class aims for practicality; SEC tagging varies by filer. We include several common tag fallbacks.

I built you a ready-to-run Python class that:

pulls 10-K/10-Q data from the SEC’s Company Facts API,

computes FCFE and its 10-year growth for stage-1,

uses CAPM for the discount rate (falls back to 12% if needed),

runs a 2-stage FCFE valuation (default: 5-year stage-1, 2% terminal),

returns per-share value with ±20% bounds, ROE, ROA, leverage, and PVGO.

It’s in the canvas to the right as a single Python file: Two-Stage FCFE Valuation (SEC 10-K/10-Q) — Python Class.

Quick start:

Replace the sec_user_agent string with your info (SEC requires a descriptive UA).

pip install requests yfinance pandas

Run the __main__ block or:

from fcfe_two_stage import TwoStageFCFEValuation
model = TwoStageFCFEValuation(sec_user_agent="Your Name your.email@example.com")
result = model.value("AAPL")
print(result)


Defaults you can tweak:

stage_years=5, terminal_growth=0.02

risk_free=0.04, market_risk_premium=0.055

Growth clamps (min_growth, max_growth) for sanity

Uses yfinance for beta & current shares if available, else falls back to SEC and 12% rate.

If you want me to adapt it (e.g., different FCFE formula, stage length, terminal growth per sector,
or market-price-based PVGO), say the word and I’ll tailor it.

"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import datetime as dt
import json
import time

try:
    import requests
except Exception:  # pragma: no cover
    requests = None  # type: ignore

# yfinance is optional; we only use it if available
try:
    import pandas as pd
except Exception:  # pragma: no cover
    pd = None  # type: ignore

try:
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None  # type: ignore


@dataclass
class ValuationResult:
    ticker: str
    as_of: str
    value_per_share: Optional[float]
    lower_20pct: Optional[float]
    upper_20pct: Optional[float]
    discount_rate: Optional[float]
    g_stage1: Optional[float]
    g_stage2: float
    stage_years: int
    shares_outstanding: Optional[float]
    metrics: Dict[str, Optional[float]]  # ROE, ROA, Leverage
    pvgo: Optional[float]  # based on intrinsic value vs no-growth value
    notes: List[str]


class TwoStageFCFEValuation:
    SEC_TICKER_JSON          = "https://www.sec.gov/files/company_tickers.json"
    SEC_TICKERS_EXCHANGE_JSON = "https://www.sec.gov/files/company_tickers_exchange.json"
    SEC_FACTS_URL            = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

    # Common GAAP tags (we provide alternates because filers vary)
    TAGS = {
        "cfo": [
            "NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
        ],
        "capex": [
            "PaymentsToAcquirePropertyPlantAndEquipment",
            "CapitalExpendituresIncurredButNotYetPaid",
            "CapitalExpenditures",
        ],
        "proceeds_debt": [
            "ProceedsFromIssuanceOfLongTermDebt",
            "ProceedsFromDebt",
            "ProceedsFromShortTermDebt",
        ],
        "repay_debt": [
            "RepaymentsOfLongTermDebt",
            "RepaymentsOfDebt",
            "RepaymentsOfShortTermDebt",
        ],
        "net_income": [
            "NetIncomeLoss",
            "ProfitLoss",
        ],
        "assets": [
            "Assets",
        ],
        "equity": [
            "StockholdersEquity",
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
            "LiabilitiesAndStockholdersEquity",
        ],
        "shares": [
            # End-of-period common shares outstanding (dei taxonomy)
            "EntityCommonStockSharesOutstanding",
            # Weighted-average shares basic as fallback
            "WeightedAverageNumberOfSharesOutstandingBasic",
            "WeightedAverageNumberOfDilutedSharesOutstanding",
        ],
        "revenue": [
            "SalesRevenueNet",
            "Revenues",
        ],
    }

    def __init__(
        self,
        sec_user_agent: str,
        stage_years: int = 5,
        terminal_growth: float = 0.02,
        risk_free: float = 0.04,
        market_risk_premium: float = 0.055,
        min_growth: float = -0.10,
        max_growth: float = 0.25,
        default_discount_rate: float = 0.12,
        prefer_yfinance_shares: bool = True,
    ):
        """
        sec_user_agent: A descriptive UA per SEC guidance, e.g. "Your Name your.email@example.com".
        stage_years: Years in first (high-growth) stage.
        terminal_growth: Long-run FCFE growth (defaults to 2%).
        risk_free: Risk-free rate for CAPM (defaults to 4%).
        market_risk_premium: Market risk premium for CAPM (defaults to 5.5%).
        min_growth / max_growth: Clamp for estimated stage-1 growth.
        default_discount_rate: Used if CAPM cannot be estimated (12%).
        prefer_yfinance_shares: If True and yfinance available, use it for current shares out.
        """
        self.ua = sec_user_agent
        self.stage_years = stage_years
        self.g2 = terminal_growth
        self.rf = risk_free
        self.mrp = market_risk_premium
        self.gmin = min_growth
        self.gmax = max_growth
        self.default_r = default_discount_rate
        self.prefer_yf_shares = prefer_yfinance_shares
        if requests is None:
            raise ImportError("The 'requests' package is required to use the SEC API.")

    # ----------------------------- SEC Helpers ----------------------------- #
    def _get(self, url: str) -> dict:
        hdrs = {"User-Agent": self.ua, "Accept-Encoding": "gzip", "Host": "data.sec.gov"}
        if "sec.gov/files/company_tickers" in url:
            hdrs["Host"] = "www.sec.gov"
        r = requests.get(url, headers=hdrs, timeout=30)
        r.raise_for_status()
        return r.json()

    def _ticker_to_cik(self, ticker: str) -> Optional[str]:
        t = ticker.upper()
        # Primary: company_tickers.json — dict of {idx: {cik_str, ticker, title}}
        data = self._get(self.SEC_TICKER_JSON)
        for _, row in data.items():
            if row.get("ticker", "").upper() == t:
                return str(row.get("cik_str")).zfill(10)
        # Fallback: company_tickers_exchange.json — more complete, covers community banks
        # Format: {"fields": ["cik","name","ticker","exchange"], "data": [[cik, name, ticker, exchange], ...]}
        try:
            ex = self._get(self.SEC_TICKERS_EXCHANGE_JSON)
            ticker_idx = ex.get("fields", []).index("ticker") if "ticker" in ex.get("fields", []) else 2
            cik_idx    = ex.get("fields", []).index("cik")    if "cik"    in ex.get("fields", []) else 0
            for row in ex.get("data", []):
                if len(row) > max(ticker_idx, cik_idx) and str(row[ticker_idx]).upper() == t:
                    return str(int(row[cik_idx])).zfill(10)
        except Exception:
            pass
        return None

    def _facts(self, cik: str) -> dict:
        try:
            return self._get(self.SEC_FACTS_URL.format(cik=cik))
        except Exception as e:
            if "404" in str(e):
                return {}   # company has no XBRL facts on file
            raise

    def _extract_series(self, facts: dict, tag: str, prefer_annual: bool = True) -> List[Tuple[int, float]]:
        """Return list of (year, value) sorted ascending. Chooses US-GAAP tag if present.
        We take either annual or quarterly units (USD)."""
        gaap = facts.get("facts", {}).get("us-gaap", {})
        dei = facts.get("facts", {}).get("dei", {})
        pool = {**gaap, **dei}
        if tag not in pool:
            return []
        item = pool[tag]
        units = item.get("units", {})
        # Try USD first
        series = []
        for unit_key in ["USD", "shares", "pure"]:
            if unit_key in units:
                series = units[unit_key]
                break
        if not series:
            # Fallback: pick any unit
            if units:
                series = list(units.values())[0]
        # Filter for annual (form 10-K) if prefer_annual, else take 10-Q too
        rows = []
        for obs in series:
            fy = obs.get("fy")
            val = obs.get("val")
            form = (obs.get("form") or "").upper()
            if fy is None or val is None:
                continue
            if prefer_annual and form not in {"10-K", "20-F", "40-F"}:
                continue
            rows.append((int(fy), float(val)))
        rows.sort(key=lambda x: x[0])
        return rows

    def _choose_first_available(self, facts: dict, tag_candidates: List[str], prefer_annual=True) -> List[Tuple[int, float]]:
        for tag in tag_candidates:
            series = self._extract_series(facts, tag, prefer_annual=prefer_annual)
            if series:
                return series
        return []

    # ----------------------------- yfinance fallbacks ---------------------- #
    def _fcfe_from_yfinance(self, ticker: str) -> List[Tuple[int, float]]:
        """Annual FCFE from yfinance cash flow; used when SEC XBRL is unavailable."""
        if yf is None or pd is None:
            return []
        try:
            cf = yf.Ticker(ticker).cashflow  # index=line items, columns=dates
            if cf is None or cf.empty:
                return []

            def val(key, col):
                if key in cf.index and col in cf.columns:
                    v = cf.loc[key, col]
                    return float(v) if pd.notna(v) else None
                return None

            out = []
            for col in cf.columns:
                cfo = val("Operating Cash Flow", col)
                if cfo is None:
                    continue
                capex  = abs(val("Capital Expenditure", col) or 0.0)
                issued = val("Long Term Debt Issuance", col) or 0.0
                repaid = abs(val("Long Term Debt Payments", col) or 0.0)
                out.append((col.year, cfo - capex + issued - repaid))
            out.sort(key=lambda x: x[0])
            return out
        except Exception:
            return []

    def _ni_from_yfinance(self, ticker: str) -> List[Tuple[int, float]]:
        """Annual Net Income from yfinance; used when SEC XBRL is unavailable."""
        if yf is None or pd is None:
            return []
        try:
            inc = yf.Ticker(ticker).financials  # index=line items, columns=dates
            if inc is None or inc.empty:
                return []
            out = []
            for col in inc.columns:
                for key in ("Net Income", "Net Income From Continuing Operations"):
                    if key in inc.index:
                        v = inc.loc[key, col]
                        if pd.notna(v):
                            out.append((col.year, float(v)))
                            break
            out.sort(key=lambda x: x[0])
            return out
        except Exception:
            return []

    # ----------------------------- FCFE & Growth --------------------------- #
    def _compute_fcfe_series(self, facts: dict) -> List[Tuple[int, float]]:
        cfo = self._choose_first_available(facts, self.TAGS["cfo"], prefer_annual=True)
        capex = self._choose_first_available(facts, self.TAGS["capex"], prefer_annual=True)
        proceeds = self._choose_first_available(facts, self.TAGS["proceeds_debt"], prefer_annual=True)
        repays = self._choose_first_available(facts, self.TAGS["repay_debt"], prefer_annual=True)

        # CFO is the only required field; CapEx defaults to 0 when unreported
        # (banks and asset-light firms legitimately have near-zero CapEx)
        years = sorted({y for y, _ in cfo})
        m = {"cfo": dict(cfo), "capex": dict(capex), "pro": dict(proceeds), "rep": dict(repays)}
        out = []
        for y in years:
            if y not in m["cfo"]:
                continue
            capex_val = m["capex"].get(y, 0.0)
            net_borrow = m["pro"].get(y, 0.0) - m["rep"].get(y, 0.0)
            fcfe = m["cfo"][y] - capex_val + net_borrow
            out.append((y, fcfe))
        return out

    def _estimate_stage1_growth(self, fcfe_series: List[Tuple[int, float]]) -> Optional[float]:
        if not fcfe_series:
            return None
        # keep last up to 10 years with positive FCFE to stabilize CAGR
        series = [v for _, v in fcfe_series if v is not None]
        # Simplify: use absolute values, but if negatives dominate, bail to revenue growth later
        pos = [v for v in series if v > 0]
        if len(pos) >= 2:
            first = pos[max(0, len(pos) - 10)]
            last = pos[-1]
            years = min(10, len(pos) - max(0, len(pos) - 10) - 1)
            if years <= 0 or first <= 0:
                return None
            cagr = (last / first) ** (1 / years) - 1
            return float(min(self.gmax, max(self.gmin, cagr)))
        return None

    # ----------------------------- CAPM ----------------------------------- #
    def _estimate_beta(self, ticker: str, lookback_years: int = 5) -> Optional[float]:
        if yf is None or pd is None:
            return None
        try:
            end = dt.date.today()
            start = end - dt.timedelta(days=365 * lookback_years)
            asset = yf.download(ticker, start=start, end=end, interval="1wk", progress=False)
            mkt = yf.download("^GSPC", start=start, end=end, interval="1wk", progress=False)
            if asset is None or mkt is None or asset.empty or mkt.empty:
                return None
            r_a = asset["Adj Close"].pct_change().dropna()
            r_m = mkt["Adj Close"].pct_change().dropna()
            df = pd.concat([r_a, r_m], axis=1).dropna()
            df.columns = ["ra", "rm"]
            if len(df) < 26:
                return None
            cov = df.cov().loc["ra", "rm"]
            var = df.var().loc["rm"]
            if var == 0:
                return None
            return float(cov / var)
        except Exception:
            return None

    def _estimate_shares_out(self, ticker: str, facts: dict) -> Optional[float]:
        # Prefer yfinance's current shares if available
        if self.prefer_yf_shares and yf is not None:
            try:
                info = yf.Ticker(ticker).fast_info
                sh = getattr(info, "shares", None)
                if sh and sh > 0:
                    return float(sh)
            except Exception:
                pass
        # Fallback to SEC end-of-period shares
        shares_series = []
        for tag in self.TAGS["shares"]:
            shares_series = self._extract_series(facts, tag, prefer_annual=True)
            if shares_series:
                break
        if shares_series:
            return float(shares_series[-1][1])
        return None

    def _capm_or_default(self, ticker: str) -> Tuple[float, List[str]]:
        notes = []
        beta = self._estimate_beta(ticker)
        if beta is None:
            notes.append("Beta unavailable/failed; using default 12% discount rate.")
            return self.default_r, notes
        r = self.rf + beta * self.mrp
        notes.append(f"CAPM: rf={self.rf:.4f}, beta={beta:.2f}, mrp={self.mrp:.4f} -> r={r:.4f}")
        # Sanity clamp
        r = float(max(0.05, min(0.25, r)))
        return r, notes

    # ----------------------------- Metrics -------------------------------- #
    def _latest_metric_set(self, facts: dict) -> Dict[str, Optional[float]]:
        ni = self._choose_first_available(facts, self.TAGS["net_income"], prefer_annual=True)
        assets = self._choose_first_available(facts, self.TAGS["assets"], prefer_annual=True)
        equity = self._choose_first_available(facts, self.TAGS["equity"], prefer_annual=True)
        metrics = {"ROE": None, "ROA": None, "Leverage": None}
        try:
            if len(ni) >= 2 and len(equity) >= 2:
                avg_eq = (equity[-1][1] + equity[-2][1]) / 2
                if avg_eq != 0:
                    metrics["ROE"] = float(ni[-1][1] / avg_eq)
            if len(ni) >= 2 and len(assets) >= 2:
                avg_as = (assets[-1][1] + assets[-2][1]) / 2
                if avg_as != 0:
                    metrics["ROA"] = float(ni[-1][1] / avg_as)
            if assets and equity and equity[-1][1] != 0:
                metrics["Leverage"] = float(assets[-1][1] / equity[-1][1])
        except Exception:
            pass
        return metrics

    # ----------------------------- Valuation ------------------------------- #
    def _two_stage_value_from_fcfe(self, latest_fcfe: float, r: float, g1: float, g2: float, n: int) -> float:
        """Classic two-stage DCF on FCFE.
        Stage 1: grow FCFE at g1 for n years.
        Stage 2: terminal value with g2 from year n+1 onward (Gordon growth) using FCFE at year n+1.
        Returns enterprise-to-equity value of equity cash flows (no net debt add-back since FCFE).
        """
        if r <= g2:
            # Ensure mathematical soundness
            g2 = r - 0.005
        pv = 0.0
        fcfe_t = latest_fcfe
        for t in range(1, n + 1):
            fcfe_t = fcfe_t * (1 + g1)
            pv += fcfe_t / ((1 + r) ** t)
        # Terminal value at year n (based on year n+1 cash flow)
        fcfe_np1 = fcfe_t * (1 + g2)
        tv = fcfe_np1 / (r - g2)
        pv += tv / ((1 + r) ** n)
        return float(pv)

    def _pvgo(self, value_equity: float, ni_latest: Optional[float], shares: Optional[float], r: float, g1: float) -> Optional[float]:
        # PVGO per share = intrinsic value per share - (E1_per_share / r)
        # where E1_per_share = EPS_latest * (1+g1). If NI or shares missing, return None.
        if ni_latest is None or shares is None or shares <= 0:
            return None
        eps1 = (ni_latest / shares) * (1 + g1)
        no_growth_val = eps1 / r
        if not math.isfinite(no_growth_val):
            return None
        return float((value_equity / shares) - no_growth_val)

    # ----------------------------- Public API ------------------------------ #
    def value(self, ticker: str) -> ValuationResult:
        ticker = ticker.upper()
        notes: List[str] = []

        # ── SEC data ───────────────────────────────────────────────────────
        cik = self._ticker_to_cik(ticker)
        if cik is None:
            notes.append("Ticker not found in SEC mapping; using yfinance data only.")
            facts = {}
        else:
            facts = self._facts(cik)
            if not facts:
                notes.append("No XBRL facts found for this CIK; using yfinance data.")

        fcfe_series = self._compute_fcfe_series(facts)
        ni_series   = self._choose_first_available(facts, self.TAGS["net_income"], prefer_annual=True)

        # ── yfinance fallback when SEC gave nothing ────────────────────────
        if not fcfe_series:
            fcfe_series = self._fcfe_from_yfinance(ticker)
            if fcfe_series:
                notes.append("SEC XBRL unavailable; FCFE sourced from yfinance.")
        if not ni_series:
            ni_series = self._ni_from_yfinance(ticker)
            if ni_series:
                notes.append("NI sourced from yfinance.")

        ni_latest = ni_series[-1][1] if ni_series else None

        # ── Growth estimate ────────────────────────────────────────────────
        g1 = self._estimate_stage1_growth(fcfe_series)
        if g1 is None:
            rev = self._choose_first_available(facts, self.TAGS["revenue"], prefer_annual=True)
            if len(rev) >= 2:
                y0, v0 = rev[max(0, len(rev) - 11)]
                y1, v1 = rev[-1]
                years = y1 - y0 if (y1 - y0) > 0 else 1
                cagr = (v1 / v0) ** (1 / years) - 1 if v0 > 0 else 0.0
                g1 = float(min(self.gmax, max(self.gmin, cagr)))
                notes.append("Using revenue CAGR as growth proxy.")
            else:
                g1 = 0.03
                notes.append("Growth fallback to 3% due to limited history.")

        r, capm_notes = self._capm_or_default(ticker)
        notes.extend(capm_notes)

        shares = self._estimate_shares_out(ticker, facts)

        value_per_share = None
        lower = None
        upper = None
        pvgo = None

        # Prefer FCFE; fall back to Net Income (reasonable proxy for banks)
        if fcfe_series:
            base_cf = fcfe_series[-1][1]
        elif ni_series:
            base_cf = ni_series[-1][1]
            notes.append("FCFE unavailable; using Net Income as FCFE proxy.")
        else:
            base_cf = None

        if base_cf is not None and shares and shares > 0:
            equity_value = self._two_stage_value_from_fcfe(base_cf, r, g1, self.g2, self.stage_years)
            value_per_share = float(equity_value / shares)
            lower = value_per_share * 0.8
            upper = value_per_share * 1.2
            pvgo = self._pvgo(equity_value, ni_latest, shares, r, g1)
        else:
            if not shares:
                notes.append("Missing shares outstanding; cannot compute per-share value.")
            if base_cf is None:
                notes.append("Missing FCFE and Net Income; cannot compute value.")

        metrics = self._latest_metric_set(facts)

        return ValuationResult(
            ticker=ticker,
            as_of=dt.date.today().isoformat(),
            value_per_share=value_per_share,
            lower_20pct=lower,
            upper_20pct=upper,
            discount_rate=r,
            g_stage1=g1,
            g_stage2=self.g2,
            stage_years=self.stage_years,
            shares_outstanding=shares,
            metrics=metrics,
            pvgo=pvgo,
            notes=notes,
        )


# ----------------------------- Example Usage ----------------------------- #
if __name__ == "__main__":
    ua = "Your Name your.email@example.com"  # Replace with your contact info per SEC guidance
    model = TwoStageFCFEValuation(sec_user_agent=ua)

    # Example tickers
    for tkr in ["TSLA", "OXY", "DPZ", "XOM"]:
        try:
            res = model.value(tkr)
            print("\nTicker:", res.ticker)
            print("As of:", res.as_of)
            print("Value/share:", res.value_per_share)
            print("Bounds (±20%):", res.lower_20pct, res.upper_20pct)
            print("Discount rate:", res.discount_rate)
            print("Stage1 growth:", res.g_stage1, "Terminal growth:", res.g_stage2)
            print("Shares out:", res.shares_outstanding)
            print("Metrics:", res.metrics)
            print("PVGO/share:", res.pvgo)
            print("Notes:", "; ".join(res.notes))
        except Exception as e:
            print(f"Error valuing {tkr}: {e}")



