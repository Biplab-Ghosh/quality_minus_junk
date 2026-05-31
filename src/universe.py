"""
universe.py — Fetch stock universe constituents.

Sources
  sp500_top100  : Top 100 S&P 500 companies by market cap
                  Primary  → Wikipedia S&P 100 page
                  Fallback → Wikipedia S&P 500 page + yfinance market-cap sort
                  Final    → built-in curated list
  sp600         : S&P SmallCap 600 (legacy)
                  Primary  → Wikipedia S&P 600 page
                  Fallback → built-in curated list
  custom        : user-supplied ticker list via config
"""

from __future__ import annotations

import re
from typing import List, Dict, Optional


# ─────────────────────────────────────────────────────────────────────────────
# Public dispatcher
# ─────────────────────────────────────────────────────────────────────────────

def get_universe(
    source: str = "sp500_top100",
    custom_tickers: Optional[List[str]] = None,
) -> List[Dict]:
    """
    Returns a list of dicts: {ticker, name, sector, sub_industry}

    Args:
        source:         "sp500_top100" | "sp600" | "custom"
        custom_tickers: used when source == "custom" (or when tickers are
                        passed in directly from the CLI --tickers flag)
    """
    if custom_tickers:
        return [{"ticker": t.upper(), "name": t.upper(),
                 "sector": "Unknown", "sub_industry": ""} for t in custom_tickers]

    if source == "sp600":
        return get_sp600_universe()
    return get_sp500_top100_universe()


def universe_label(source: str) -> str:
    """Human-readable label for the chosen universe (used in terminal headers)."""
    return {
        "sp500_top100": "S&P 500 Top 100",
        "sp600":        "S&P SmallCap 600",
    }.get(source, source)


# ─────────────────────────────────────────────────────────────────────────────
# S&P 500 Top 100
# ─────────────────────────────────────────────────────────────────────────────

def get_sp500_top100_universe() -> List[Dict]:
    """Top 100 S&P 500 companies by market cap."""
    try:
        return _sp100_from_wikipedia()
    except Exception as e:
        print(f"  ⚠ S&P 100 Wikipedia fetch failed ({e}). Trying S&P 500 + market-cap sort …")

    try:
        return _sp500_top100_by_marketcap()
    except Exception as e2:
        print(f"  ⚠ Market-cap sort failed ({e2}). Using built-in fallback list.")
        return _fallback_sp500_top100()


def _sp100_from_wikipedia() -> List[Dict]:
    import pandas as pd
    tables = pd.read_html("https://en.wikipedia.org/wiki/S%26P_100", header=0)
    df = _pick_constituents_table(tables)
    if df is None:
        raise ValueError("No constituents table found on S&P 100 Wikipedia page.")
    return _parse_table(df)


def _sp500_top100_by_marketcap() -> List[Dict]:
    """Fetch S&P 500 list from Wikipedia, sort by live market cap, return top 100."""
    import pandas as pd
    tables = pd.read_html(
        "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", header=0
    )
    df = _pick_constituents_table(tables)
    if df is None:
        raise ValueError("No table found on S&P 500 Wikipedia page.")
    records = _parse_table(df)

    try:
        import yfinance as yf
    except ImportError:
        raise RuntimeError("yfinance not available for market-cap sort.")

    print(f"  Fetching market caps for {len(records)} S&P 500 tickers …")
    mcaps: List[tuple] = []
    for rec in records:
        try:
            fi = yf.Ticker(rec["ticker"]).fast_info
            mc = getattr(fi, "market_cap", None) or 0
        except Exception:
            mc = 0
        mcaps.append((mc, rec))

    mcaps.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in mcaps[:100]]


def _fallback_sp500_top100() -> List[Dict]:
    """Pre-seeded top-100 S&P 500 companies (approximate 2025 ranking by market cap)."""
    rows = [
        ("AAPL",  "Apple Inc.",                        "Information Technology"),
        ("MSFT",  "Microsoft Corporation",             "Information Technology"),
        ("NVDA",  "NVIDIA Corporation",                "Information Technology"),
        ("AMZN",  "Amazon.com Inc.",                   "Consumer Discretionary"),
        ("GOOGL", "Alphabet Inc. (Class A)",           "Communication Services"),
        ("META",  "Meta Platforms Inc.",               "Communication Services"),
        ("BRK-B", "Berkshire Hathaway Inc.",           "Financials"),
        ("AVGO",  "Broadcom Inc.",                     "Information Technology"),
        ("TSLA",  "Tesla Inc.",                        "Consumer Discretionary"),
        ("LLY",   "Eli Lilly and Company",             "Health Care"),
        ("JPM",   "JPMorgan Chase & Co.",              "Financials"),
        ("WMT",   "Walmart Inc.",                      "Consumer Staples"),
        ("V",     "Visa Inc.",                         "Financials"),
        ("UNH",   "UnitedHealth Group Inc.",           "Health Care"),
        ("XOM",   "Exxon Mobil Corporation",           "Energy"),
        ("MA",    "Mastercard Incorporated",           "Financials"),
        ("JNJ",   "Johnson & Johnson",                 "Health Care"),
        ("PG",    "Procter & Gamble Co.",              "Consumer Staples"),
        ("COST",  "Costco Wholesale Corporation",      "Consumer Staples"),
        ("ORCL",  "Oracle Corporation",                "Information Technology"),
        ("HD",    "The Home Depot Inc.",               "Consumer Discretionary"),
        ("ABBV",  "AbbVie Inc.",                       "Health Care"),
        ("BAC",   "Bank of America Corporation",       "Financials"),
        ("KO",    "The Coca-Cola Company",             "Consumer Staples"),
        ("NFLX",  "Netflix Inc.",                      "Communication Services"),
        ("AMD",   "Advanced Micro Devices Inc.",       "Information Technology"),
        ("CRM",   "Salesforce Inc.",                   "Information Technology"),
        ("MRK",   "Merck & Co. Inc.",                  "Health Care"),
        ("CVX",   "Chevron Corporation",               "Energy"),
        ("PEP",   "PepsiCo Inc.",                      "Consumer Staples"),
        ("ADBE",  "Adobe Inc.",                        "Information Technology"),
        ("TMO",   "Thermo Fisher Scientific Inc.",     "Health Care"),
        ("CSCO",  "Cisco Systems Inc.",                "Information Technology"),
        ("ACN",   "Accenture plc",                     "Information Technology"),
        ("MCD",   "McDonald's Corporation",            "Consumer Discretionary"),
        ("QCOM",  "QUALCOMM Incorporated",             "Information Technology"),
        ("TXN",   "Texas Instruments Inc.",            "Information Technology"),
        ("INTU",  "Intuit Inc.",                       "Information Technology"),
        ("LIN",   "Linde plc",                         "Materials"),
        ("DHR",   "Danaher Corporation",               "Health Care"),
        ("AMGN",  "Amgen Inc.",                        "Health Care"),
        ("GE",    "GE Aerospace",                      "Industrials"),
        ("PM",    "Philip Morris International",       "Consumer Staples"),
        ("WFC",   "Wells Fargo & Company",             "Financials"),
        ("ISRG",  "Intuitive Surgical Inc.",           "Health Care"),
        ("AMAT",  "Applied Materials Inc.",            "Information Technology"),
        ("NOW",   "ServiceNow Inc.",                   "Information Technology"),
        ("NEE",   "NextEra Energy Inc.",               "Utilities"),
        ("SPGI",  "S&P Global Inc.",                   "Financials"),
        ("RTX",   "RTX Corporation",                   "Industrials"),
        ("MS",    "Morgan Stanley",                    "Financials"),
        ("BKNG",  "Booking Holdings Inc.",             "Consumer Discretionary"),
        ("UBER",  "Uber Technologies Inc.",            "Industrials"),
        ("CAT",   "Caterpillar Inc.",                  "Industrials"),
        ("GS",    "The Goldman Sachs Group Inc.",      "Financials"),
        ("BLK",   "BlackRock Inc.",                    "Financials"),
        ("COP",   "ConocoPhillips",                    "Energy"),
        ("GILD",  "Gilead Sciences Inc.",              "Health Care"),
        ("LOW",   "Lowe's Companies Inc.",             "Consumer Discretionary"),
        ("VRTX",  "Vertex Pharmaceuticals Inc.",       "Health Care"),
        ("DE",    "Deere & Company",                   "Industrials"),
        ("MDT",   "Medtronic plc",                     "Health Care"),
        ("SYK",   "Stryker Corporation",               "Health Care"),
        ("AXP",   "American Express Company",          "Financials"),
        ("SBUX",  "Starbucks Corporation",             "Consumer Discretionary"),
        ("AMT",   "American Tower Corporation",        "Real Estate"),
        ("LRCX",  "Lam Research Corporation",         "Information Technology"),
        ("BMY",   "Bristol-Myers Squibb Company",      "Health Care"),
        ("REGN",  "Regeneron Pharmaceuticals Inc.",    "Health Care"),
        ("ELV",   "Elevance Health Inc.",              "Health Care"),
        ("PLD",   "Prologis Inc.",                     "Real Estate"),
        ("CB",    "Chubb Limited",                     "Financials"),
        ("MU",    "Micron Technology Inc.",            "Information Technology"),
        ("PGR",   "Progressive Corporation",           "Financials"),
        ("PANW",  "Palo Alto Networks Inc.",           "Information Technology"),
        ("ADI",   "Analog Devices Inc.",               "Information Technology"),
        ("KLAC",  "KLA Corporation",                   "Information Technology"),
        ("ETN",   "Eaton Corporation plc",             "Industrials"),
        ("MMC",   "Marsh & McLennan Companies",        "Financials"),
        ("TJX",   "The TJX Companies Inc.",            "Consumer Discretionary"),
        ("AON",   "Aon plc",                           "Financials"),
        ("HCA",   "HCA Healthcare Inc.",               "Health Care"),
        ("ITW",   "Illinois Tool Works Inc.",          "Industrials"),
        ("SNPS",  "Synopsys Inc.",                     "Information Technology"),
        ("CI",    "The Cigna Group",                   "Health Care"),
        ("SLB",   "Schlumberger Limited",              "Energy"),
        ("FI",    "Fiserv Inc.",                       "Financials"),
        ("CDNS",  "Cadence Design Systems Inc.",       "Information Technology"),
        ("ICE",   "Intercontinental Exchange Inc.",    "Financials"),
        ("MCO",   "Moody's Corporation",               "Financials"),
        ("ECL",   "Ecolab Inc.",                       "Materials"),
        ("WM",    "Waste Management Inc.",             "Industrials"),
        ("APH",   "Amphenol Corporation",              "Information Technology"),
        ("CME",   "CME Group Inc.",                    "Financials"),
        ("CTAS",  "Cintas Corporation",                "Industrials"),
        ("NSC",   "Norfolk Southern Corporation",      "Industrials"),
        ("ROP",   "Roper Technologies Inc.",           "Information Technology"),
        ("ADSK",  "Autodesk Inc.",                     "Information Technology"),
        ("TT",    "Trane Technologies plc",            "Industrials"),
        ("ZTS",   "Zoetis Inc.",                       "Health Care"),
        ("USB",   "U.S. Bancorp",                      "Financials"),
    ]
    return [
        {"ticker": t, "name": n, "sector": s, "sub_industry": ""}
        for t, n, s in rows
    ]


# ─────────────────────────────────────────────────────────────────────────────
# S&P SmallCap 600  (legacy)
# ─────────────────────────────────────────────────────────────────────────────

def get_sp600_universe(custom_tickers: Optional[List[str]] = None) -> List[Dict]:
    if custom_tickers:
        return [{"ticker": t.upper(), "name": t.upper(),
                 "sector": "Unknown", "sub_industry": ""} for t in custom_tickers]
    try:
        return _sp600_from_wikipedia()
    except Exception as e:
        print(f"  ⚠ Wikipedia fetch failed ({e}). Using built-in fallback list.")
        return _fallback_sp600()


def _sp600_from_wikipedia() -> List[Dict]:
    import pandas as pd
    tables = pd.read_html(
        "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies", header=0
    )
    df = _pick_constituents_table(tables)
    if df is None:
        raise ValueError("No constituents table found on Wikipedia page.")
    return _parse_table(df)


def _fallback_sp600() -> List[Dict]:
    rows = [
        ("SAIA",  "Saia Inc.",                         "Industrials"),
        ("LNTH",  "Lantheus Holdings",                  "Health Care"),
        ("AAON",  "AAON Inc.",                          "Industrials"),
        ("MGLN",  "Magellan Health",                    "Health Care"),
        ("PLUS",  "ePlus Inc.",                         "Information Technology"),
        ("MGEE",  "MGE Energy",                         "Utilities"),
        ("SRCE",  "1st Source Corp.",                   "Financials"),
        ("NBTB",  "NBT Bancorp",                        "Financials"),
        ("CRVL",  "CorVel Corp.",                       "Health Care"),
        ("PRGS",  "Progress Software",                  "Information Technology"),
        ("HIFS",  "Hingham Institution for Savings",    "Financials"),
        ("RLI",   "RLI Corp.",                          "Financials"),
        ("ANDE",  "Andersons Inc.",                     "Consumer Staples"),
        ("WSBC",  "WesBanco Inc.",                      "Financials"),
        ("TOWN",  "Towne Bank",                         "Financials"),
        ("HWKN",  "Hawkins Inc.",                       "Materials"),
        ("CCOI",  "Cogent Communications",              "Communication Services"),
        ("NWFL",  "Norwood Financial",                  "Financials"),
        ("PFBC",  "Preferred Bank",                     "Financials"),
        ("JJSF",  "J&J Snack Foods",                    "Consumer Staples"),
        ("MGRC",  "McGrath RentCorp",                   "Industrials"),
        ("HTLF",  "Heartland Financial",                "Financials"),
        ("SSNC",  "SS&C Technologies",                  "Information Technology"),
        ("EXPO",  "Exponent Inc.",                      "Industrials"),
        ("CSWI",  "CSW Industrials",                    "Industrials"),
        ("LANC",  "Lancaster Colony",                   "Consumer Staples"),
        ("POWI",  "Power Integrations",                 "Information Technology"),
        ("MLAB",  "Mesa Labs",                          "Health Care"),
        ("ENS",   "EnerSys",                            "Industrials"),
        ("MXWL",  "Maxwell Technologies",               "Information Technology"),
    ]
    return [
        {"ticker": t, "name": n, "sector": s, "sub_industry": ""}
        for t, n, s in rows
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Shared Wikipedia helpers
# ─────────────────────────────────────────────────────────────────────────────

def _parse_table(df) -> List[Dict]:
    """Extract records from a normalised Wikipedia constituents DataFrame."""
    df.columns = [_norm(c) for c in df.columns]

    ticker_col  = _find_col(df, ["ticker", "symbol"])
    name_col    = _find_col(df, ["company", "security", "name"])
    sector_col  = _find_col(df, ["gics_sector", "sector"])
    sub_col     = _find_col(df, ["gics_sub", "industry", "sub"])

    if ticker_col is None:
        raise ValueError("Cannot locate ticker column in Wikipedia table.")

    records: List[Dict] = []
    for _, row in df.iterrows():
        raw_ticker = str(row.get(ticker_col, "")).strip()
        if not raw_ticker or raw_ticker.lower() == "nan":
            continue
        ticker = _fix_ticker(raw_ticker)
        records.append({
            "ticker":       ticker,
            "name":         str(row.get(name_col, ticker)).strip() if name_col else ticker,
            "sector":       str(row.get(sector_col, "Unknown")).strip() if sector_col else "Unknown",
            "sub_industry": str(row.get(sub_col, "")).strip() if sub_col else "",
        })

    if len(records) < 10:
        raise ValueError(f"Too few records parsed ({len(records)}). Likely wrong table.")
    return records


def _pick_constituents_table(tables):
    """Return the DataFrame that looks like a constituents table."""
    for t in tables:
        cols_norm = [_norm(c) for c in t.columns]
        if any("ticker" in c or "symbol" in c for c in cols_norm):
            return t
    return max(tables, key=len) if tables else None


def _norm(col: str) -> str:
    return re.sub(r"\s+", "_", str(col).strip().lower())


def _find_col(df, candidates: List[str]):
    for col in df.columns:
        for c in candidates:
            if c in col:
                return col
    return None


def _fix_ticker(raw: str) -> str:
    return raw.replace(".", "-").strip()
