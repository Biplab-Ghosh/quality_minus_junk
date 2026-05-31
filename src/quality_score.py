"""
quality_score.py — QMJ Quality Score & QARP Signal
====================================================
Implements Asness, Frazzini & Pedersen (2018) "Quality Minus Junk".

Pipeline
--------
1. Extract raw metrics per stock from yfinance data dicts.
2. Cross-sectionally rank each metric within the S&P 600 universe.
3. Convert ranks to z-scores  z(x) = (rank − μ_rank) / σ_rank
4. Average z-scores within each pillar, then z-score the average.
5. Sum three pillars → z-score → Quality.
6. z-score log(P/B) → z_Price.
7. QARP = n × Quality − z_Price.
"""

from __future__ import annotations

import warnings
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")


# ─────────────────────────────────────────────────────────────────────────────
# Row-name alias table
# (yfinance changes names between versions; we try all aliases)
# ─────────────────────────────────────────────────────────────────────────────

_ALIASES: Dict[str, List[str]] = {
    # Income statement
    "revenue":      ["Total Revenue", "Revenues", "Revenue", "totalRevenue"],
    "cogs":         ["Cost Of Revenue", "Cost of Goods Sold", "Cost Of Goods Sold", "costOfRevenue"],
    "gross_profit": ["Gross Profit", "Gross Income", "grossProfit"],
    "net_income":   ["Net Income", "Net Income Applicable To Common Shares",
                     "Net Income Common Stockholders", "netIncome"],
    "ebit":         ["Ebit", "EBIT", "Operating Income Or Loss",
                     "Operating Income", "Total Operating Income As Reported"],
    "tax_expense":  ["Income Tax Expense", "Tax Provision"],
    # Balance sheet
    "total_assets":   ["Total Assets", "totalAssets"],
    "equity":         ["Stockholders Equity", "Total Stockholder Equity",
                       "Stockholders' Equity", "stockholdersEquity",
                       "Total Equity Gross Minority Interest"],
    "curr_assets":    ["Total Current Assets", "Current Assets", "totalCurrentAssets"],
    "curr_liab":      ["Total Current Liabilities", "Current Liabilities", "totalCurrentLiabilities"],
    "retained_earn":  ["Retained Earnings", "Retained Earnings Deficit", "retainedEarnings"],
    "total_liab":     ["Total Liabilities Net Minority Interest",
                       "Total Liab", "Total Liabilities", "totalLiabilities"],
    "lt_debt":        ["Long Term Debt", "Long-Term Debt", "longTermDebt"],
    "st_debt":        ["Short Long Term Debt", "Short/Current Long Term Debt",
                       "Current Debt", "Short Term Debt", "shortTermDebt"],
    "cash":           ["Cash And Cash Equivalents", "Cash", "cashAndCashEquivalents"],
    "minority_int":   ["Minority Interest", "Noncontrolling Interest"],
    "pref_stock":     ["Preferred Stock", "preferredStock"],
    # Cash flow
    "op_cf":    ["Total Cash From Operating Activities", "Operating Cash Flow",
                 "operatingCashFlow", "Cash From Operations"],
    "capex":    ["Capital Expenditures", "Capital Expenditure", "capitalExpenditures"],
    "depr":     ["Depreciation", "Depreciation And Amortization",
                 "Depreciation Amortization Depletion", "depreciationAndAmortization"],
    "delta_wc": ["Changes In Working Capital", "Change In Working Capital",
                 "changeInWorkingCapital"],
}


# ─────────────────────────────────────────────────────────────────────────────
# DataFrame row-lookup helpers
# ─────────────────────────────────────────────────────────────────────────────

def _find_row(df: Optional[pd.DataFrame], key: str) -> Optional[pd.Series]:
    """Return the first matching row from a yfinance DataFrame."""
    if df is None or df.empty:
        return None
    aliases = _ALIASES.get(key, [key])
    idx_lower = {str(i).lower(): i for i in df.index}
    for alias in aliases:
        # Exact match
        if alias in df.index:
            return df.loc[alias]
        # Case-insensitive match
        if alias.lower() in idx_lower:
            return df.loc[idx_lower[alias.lower()]]
    # Partial match (last resort)
    for alias in aliases:
        for actual in df.index:
            if alias.lower() in str(actual).lower():
                return df.loc[actual]
    return None


def _latest(df: Optional[pd.DataFrame], key: str, col_idx: int = 0) -> float:
    """Return the most-recent value for a given statement row."""
    row = _find_row(df, key)
    if row is None:
        return np.nan
    try:
        val = row.iloc[col_idx]
        return float(val) if not pd.isna(val) else np.nan
    except Exception:
        return np.nan


def _history(df: Optional[pd.DataFrame], key: str, n: int = 5) -> List[float]:
    """Return up to n annual values (most-recent first) for a statement row."""
    row = _find_row(df, key)
    if row is None:
        return []
    vals = []
    for i in range(min(n, len(row))):
        try:
            v = float(row.iloc[i])
            vals.append(np.nan if pd.isna(v) else v)
        except Exception:
            vals.append(np.nan)
    return vals


def _info_val(info: dict, key: str) -> float:
    """Safely extract a numeric value from yfinance info dict."""
    val = info.get(key)
    if val is None or val == "N/A" or val == "":
        return np.nan
    try:
        return float(val)
    except (TypeError, ValueError):
        return np.nan


# ─────────────────────────────────────────────────────────────────────────────
# Z-score (rank-based) — per the paper
# ─────────────────────────────────────────────────────────────────────────────

def _zrank(series: pd.Series) -> pd.Series:
    """
    Cross-sectional rank-based z-score.
      rank_i = rank(x_i)
      z_i    = (rank_i - mean_rank) / std_rank
    NaN values are kept as NaN and excluded from rank statistics.
    """
    ranks = series.rank(method="average", na_option="keep")
    mu = ranks.mean()
    sd = ranks.std()
    if pd.isna(sd) or sd == 0:
        return pd.Series(0.0, index=series.index)
    return (ranks - mu) / sd


def _pillar_score(df: pd.DataFrame, cols: List[str]) -> pd.Series:
    """
    Average the rank-z-scores of the listed columns (skipping NaN),
    then apply a final rank-z-score to the average.
    """
    z_list = [_zrank(df[c]) for c in cols if c in df.columns]
    if not z_list:
        return pd.Series(np.nan, index=df.index)
    avg = pd.concat(z_list, axis=1).mean(axis=1, skipna=True)
    return _zrank(avg)


# ─────────────────────────────────────────────────────────────────────────────
# Raw-metric extraction — one dict per stock
# ─────────────────────────────────────────────────────────────────────────────

def _extract(ticker: str, data: Dict, rf: float) -> Dict:
    """Extract all raw metrics needed for quality scoring from one stock's data."""
    info = data.get("info", {})
    fin  = data.get("financials")
    bs   = data.get("balance_sheet")
    cf   = data.get("cashflow")
    qfin = data.get("quarterly_financials")
    qbs  = data.get("quarterly_balance_sheet")

    m: Dict = {"ticker": ticker}

    # ── Market / price data ────────────────────────────────────────────────
    m["current_price"]     = (_info_val(info, "currentPrice")
                              or _info_val(info, "regularMarketPrice"))
    m["market_cap"]        = _info_val(info, "marketCap")
    m["pb_ratio"]          = _info_val(info, "priceToBook")
    m["shares_outstanding"]= _info_val(info, "sharesOutstanding")
    m["beta_raw"]          = _info_val(info, "beta")

    # ── Annual point-in-time values ────────────────────────────────────────
    revenue      = _latest(fin, "revenue")
    cogs         = _latest(fin, "cogs")
    gross_profit = _latest(fin, "gross_profit")
    net_income   = _latest(fin, "net_income")
    total_assets = _latest(bs,  "total_assets")
    equity       = _latest(bs,  "equity")
    op_cf        = _latest(cf,  "op_cf")
    capex        = _latest(cf,  "capex")
    depr         = _latest(cf,  "depr")
    delta_wc     = _latest(cf,  "delta_wc")
    lt_debt      = _latest(bs,  "lt_debt")
    st_debt      = _latest(bs,  "st_debt")
    curr_assets  = _latest(bs,  "curr_assets")
    curr_liab    = _latest(bs,  "curr_liab")
    retained     = _latest(bs,  "retained_earn")
    total_liab   = _latest(bs,  "total_liab")
    ebit         = _latest(fin, "ebit")

    # ── Profitability sub-metrics ──────────────────────────────────────────

    # GPOA: Gross Profit / Total Assets
    if _ok(gross_profit) and _ok(total_assets):
        m["gpoa"] = gross_profit / total_assets
    elif _ok(revenue) and _ok(cogs) and _ok(total_assets):
        m["gpoa"] = (revenue - cogs) / total_assets
    else:
        m["gpoa"] = _info_val(info, "grossMargins") or np.nan

    # ROE: Net Income / Book Equity
    if _ok(net_income) and _ok(equity):
        m["roe"] = net_income / equity
    else:
        m["roe"] = _info_val(info, "returnOnEquity")

    # ROA: Net Income / Total Assets
    if _ok(net_income) and _ok(total_assets):
        m["roa"] = net_income / total_assets
    else:
        m["roa"] = _info_val(info, "returnOnAssets")

    # CFOA: Operating Cash Flow / Total Assets
    if _ok(op_cf) and _ok(total_assets):
        m["cfoa"] = op_cf / total_assets
    else:
        m["cfoa"] = np.nan

    # GMAR: Gross Profit / Revenue
    if _ok(gross_profit) and _ok(revenue):
        m["gmar"] = gross_profit / revenue
    elif _ok(revenue) and _ok(cogs):
        m["gmar"] = (revenue - cogs) / revenue
    else:
        m["gmar"] = _info_val(info, "grossMargins")

    # ACC: −(ΔWC − Depreciation) / Total Assets  [low accruals = high quality]
    if _ok(delta_wc) and _ok(depr) and _ok(total_assets):
        m["acc"] = -(delta_wc - depr) / total_assets
    elif _ok(op_cf) and _ok(net_income) and _ok(total_assets):
        # Approximate: acc proxy = (NI - OCF) / Assets  (positive = high accruals = bad)
        m["acc"] = -(net_income - op_cf) / total_assets
    else:
        m["acc"] = np.nan

    # ── Growth sub-metrics (5-yr change in residual per-share metrics) ─────
    # We use up to 5 years of history (yfinance typically gives 4).
    # Residual = reported metric − rf × lagged_denominator
    m["gpoa_growth"] = _residual_growth(fin, bs, "gross_profit", "total_assets", rf)
    m["roe_growth"]  = _residual_growth(fin, bs, "net_income",   "equity",       rf)
    m["roa_growth"]  = _residual_growth(fin, bs, "net_income",   "total_assets", rf)
    m["cfoa_growth"] = _residual_growth(cf,  bs, "op_cf",        "total_assets", rf)
    m["gmar_growth"] = _ratio_growth(_history(fin, "gross_profit"),
                                     _history(fin, "revenue"))

    # ── Safety sub-metrics ─────────────────────────────────────────────────

    # BAB: negative beta (lower beta = safer = higher score)
    beta = m["beta_raw"]
    m["bab"] = -beta if _ok(beta) else np.nan

    # LEV: −Total Debt / Total Assets
    total_debt = (lt_debt if _ok(lt_debt) else 0.0) + (st_debt if _ok(st_debt) else 0.0)
    if _ok(total_assets) and total_assets != 0:
        m["lev"] = -total_debt / total_assets
    else:
        de = _info_val(info, "debtToEquity")
        m["lev"] = -de / 100.0 if _ok(de) else np.nan

    # O-Score (Ohlson 1980) — negated so higher = safer
    m["o_score"] = _ohlson_o(
        total_assets, equity, m["market_cap"], net_income,
        curr_assets, curr_liab, total_liab, ebit
    )

    # Altman Z-Score — higher = safer
    m["z_score"] = _altman_z(
        total_assets, curr_assets, curr_liab, retained,
        ebit, m["market_cap"], revenue, total_liab
    )

    # EVOL: −StdDev(quarterly ROE over ~5 years)
    m["evol"] = _roe_volatility(qfin, qbs)

    return m


# ── Growth helpers ─────────────────────────────────────────────────────────────

def _residual_growth(
    num_df, denom_df,
    num_key: str, denom_key: str,
    rf: float,
    n: int = 5,
) -> float:
    """
    5-year growth in residual ratio = (num/denom − rf) per the paper.
    Returns the change normalised by the oldest absolute value.
    """
    nums   = _history(num_df,   num_key,   n)
    denoms = _history(denom_df, denom_key, n)
    k = min(len(nums), len(denoms))
    if k < 2:
        return np.nan
    # Build residual series (most-recent first)
    residuals = []
    for i in range(k):
        d = denoms[i]
        if _ok(d) and d != 0 and _ok(nums[i]):
            residuals.append(nums[i] / d - rf)
        else:
            residuals.append(np.nan)
    clean = [(v, i) for i, v in enumerate(residuals) if not np.isnan(v)]
    if len(clean) < 2:
        return np.nan
    latest_v  = clean[0][0]
    oldest_v  = clean[-1][0]
    base = abs(oldest_v)
    if base < 1e-10:
        return np.nan
    return (latest_v - oldest_v) / base


def _ratio_growth(nums: List[float], denoms: List[float]) -> float:
    """Simple % change in a ratio (num/denom) — used for GMAR growth."""
    k = min(len(nums), len(denoms))
    ratios = []
    for i in range(k):
        if _ok(nums[i]) and _ok(denoms[i]) and denoms[i] != 0:
            ratios.append(nums[i] / denoms[i])
        else:
            ratios.append(np.nan)
    clean = [v for v in ratios if not np.isnan(v)]
    if len(clean) < 2:
        return np.nan
    oldest, latest = clean[-1], clean[0]
    base = abs(oldest)
    return (latest - oldest) / base if base > 1e-10 else np.nan


# ── Safety helpers ─────────────────────────────────────────────────────────────

def _ohlson_o(total_assets, equity, mkt_cap, net_income,
              curr_assets, curr_liab, total_liab, ebit) -> float:
    """
    Ohlson (1980) O-Score.  Returns −O so that *higher* = safer.
    """
    try:
        if not all(_ok(v) for v in [total_assets, equity, net_income,
                                    curr_assets, curr_liab]):
            return np.nan
        adj_asset = total_assets + 0.1 * ((mkt_cap - equity)
                                           if _ok(mkt_cap) else 0.0)
        if adj_asset <= 0:
            return np.nan
        tl = total_liab if _ok(total_liab) else total_assets * 0.5
        tlta  = tl / adj_asset
        wcta  = (curr_assets - curr_liab) / adj_asset
        clca  = curr_liab / curr_assets if curr_assets != 0 else 0.0
        oeneg = 1.0 if (tl > total_assets) else 0.0
        nita  = net_income / total_assets if total_assets != 0 else 0.0
        futl  = net_income / tl if tl != 0 else 0.0
        intwo = 1.0 if net_income < 0 else 0.0
        chin  = 0.0  # simplified

        o = (-1.32
             - 0.407 * np.log(max(adj_asset, 1))
             + 6.03 * tlta
             - 1.43 * wcta
             + 0.076 * clca
             - 1.72 * oeneg
             - 2.37 * nita
             - 1.83 * futl
             + 0.285 * intwo
             - 0.521 * chin)
        return -float(o)          # negate: lower O = safer = higher score
    except Exception:
        return np.nan


def _altman_z(total_assets, curr_assets, curr_liab, retained,
              ebit, mkt_cap, revenue, total_liab) -> float:
    """Altman (1968) Z-Score.  Higher = safer."""
    try:
        if not _ok(total_assets) or total_assets == 0:
            return np.nan
        wc = (curr_assets - curr_liab) if (_ok(curr_assets) and _ok(curr_liab)) else 0.0
        re = retained if _ok(retained) else 0.0
        eb = ebit    if _ok(ebit)     else 0.0
        me = mkt_cap if _ok(mkt_cap)  else 0.0
        tl = total_liab if _ok(total_liab) else total_assets * 0.5
        rev = revenue if _ok(revenue) else 0.0
        z = (1.2 * wc + 1.4 * re + 3.3 * eb + 0.6 * me + rev) / total_assets
        return float(z)
    except Exception:
        return np.nan


def _roe_volatility(q_fin, q_bs, n_quarters: int = 20) -> float:
    """
    −StdDev(quarterly ROE, up to n_quarters).
    Negate: lower volatility = higher score.
    """
    try:
        ni_list  = _history(q_fin, "net_income", n_quarters)
        eq_list  = _history(q_bs,  "equity",     n_quarters)
        k = min(len(ni_list), len(eq_list))
        if k < 4:
            return np.nan
        roe_q = []
        for i in range(k):
            if _ok(ni_list[i]) and _ok(eq_list[i]) and eq_list[i] != 0:
                roe_q.append(ni_list[i] / eq_list[i])
        if len(roe_q) < 4:
            return np.nan
        return -float(np.std(roe_q))    # negate
    except Exception:
        return np.nan


def _ok(v) -> bool:
    """True if v is a finite number."""
    try:
        return v is not None and not np.isnan(float(v)) and np.isfinite(float(v))
    except Exception:
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Main entry point
# ─────────────────────────────────────────────────────────────────────────────

def compute_quality_scores(
    stock_data: Dict[str, Dict],
    universe: List[Dict],
    n: float = 1.0,
    rf: float = 0.045,
) -> pd.DataFrame:
    """
    Compute Quality scores and QARP signals for all stocks.

    Parameters
    ----------
    stock_data : {ticker: data_dict}  — output of DataFetcher.fetch_universe()
    universe   : list of {ticker, name, sector, sub_industry}
    n          : QARP quality-weight multiplier
    rf         : risk-free rate (decimal) for residual growth computation

    Returns
    -------
    pd.DataFrame sorted by qarp_signal descending, with all score columns.
    """
    meta_map = {s["ticker"]: s for s in universe}

    # ── Step 1: extract raw metrics ────────────────────────────────────────
    rows = []
    for ticker, data in stock_data.items():
        try:
            m = _extract(ticker, data, rf)
        except Exception:
            m = {"ticker": ticker}
        m["name"]         = meta_map.get(ticker, {}).get("name", ticker)
        m["sector"]       = meta_map.get(ticker, {}).get("sector", "Unknown")
        m["sub_industry"] = meta_map.get(ticker, {}).get("sub_industry", "")
        rows.append(m)

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    # Replace infinities with NaN
    df = df.replace([np.inf, -np.inf], np.nan)

    # ── Step 2: Profitability pillar ───────────────────────────────────────
    prof_cols = ["gpoa", "roe", "roa", "cfoa", "gmar", "acc"]
    df["profitability"] = _pillar_score(df, prof_cols)

    # ── Step 3: Growth pillar ──────────────────────────────────────────────
    growth_cols = ["gpoa_growth", "roe_growth", "roa_growth", "cfoa_growth", "gmar_growth"]
    df["growth"] = _pillar_score(df, growth_cols)

    # ── Step 4: Safety pillar ──────────────────────────────────────────────
    safety_cols = ["bab", "lev", "o_score", "z_score", "evol"]
    df["safety"] = _pillar_score(df, safety_cols)

    # ── Step 5: Quality score ──────────────────────────────────────────────
    quality_raw = (
        df["profitability"].fillna(0)
        + df["growth"].fillna(0)
        + df["safety"].fillna(0)
    )
    df["quality_score"] = _zrank(quality_raw)

    # ── Step 6: Price z-score  z(log P/B) ─────────────────────────────────
    pb = pd.to_numeric(df["pb_ratio"], errors="coerce")
    pb = pb.where(pb > 0)          # discard zero / negative P/B
    df["log_pb"]  = np.log(pb)
    df["z_price"] = _zrank(df["log_pb"])

    # ── Step 7: QARP signal ────────────────────────────────────────────────
    df["qarp_signal"] = n * df["quality_score"] - df["z_price"]

    # ── Step 8: Rankings ───────────────────────────────────────────────────
    df["qarp_rank"]    = df["qarp_signal"].rank(ascending=False, method="min").astype("Int64")
    df["quality_rank"] = df["quality_score"].rank(ascending=False, method="min").astype("Int64")

    # ── Step 9: Sort & return ──────────────────────────────────────────────
    df = df.sort_values("qarp_signal", ascending=False).reset_index(drop=True)

    # Placeholder DCF columns (populated later by main.py)
    df["intrinsic_value"]   = np.nan
    df["margin_of_safety"]  = np.nan
    df["dcf_label"]         = ""
    df["dcf_lower"]         = np.nan
    df["dcf_upper"]         = np.nan
    df["dcf_growth_stage1"] = np.nan
    df["dcf_discount_rate"] = np.nan
    df["dcf_notes"]         = ""

    return df
