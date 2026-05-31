"""
reporter.py — Terminal output and CSV export for QARP results.

Terminal: top N stocks in a formatted table with colour-coded margin of safety.
CSV:      all scored stocks with every metric column.
"""

from __future__ import annotations

import csv
import os
from typing import Optional

import numpy as np
import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# ANSI colours  (disabled automatically on Windows without colorama)
# ─────────────────────────────────────────────────────────────────────────────

def _supports_color() -> bool:
    import sys, os
    return (hasattr(sys.stdout, "isatty") and sys.stdout.isatty()
            and os.name != "nt")          # skip on plain Windows cmd

_COLOR = _supports_color()

GREEN       = "\033[92m" if _COLOR else ""
DARK_GREEN  = "\033[32m" if _COLOR else ""
YELLOW      = "\033[93m" if _COLOR else ""
LIGHT_RED   = "\033[91m" if _COLOR else ""
RED         = "\033[31m" if _COLOR else ""
BOLD        = "\033[1m"  if _COLOR else ""
RESET       = "\033[0m"  if _COLOR else ""


def _mos_color(mos: Optional[float]) -> str:
    if mos is None or (isinstance(mos, float) and np.isnan(mos)):
        return ""
    if mos >= 0.30:   return GREEN
    if mos >= 0.10:   return DARK_GREEN
    if mos >= -0.10:  return YELLOW
    if mos >= -0.30:  return LIGHT_RED
    return RED


# ─────────────────────────────────────────────────────────────────────────────
# Formatting helpers
# ─────────────────────────────────────────────────────────────────────────────

def _f(val, fmt: str = ".2f", na: str = "  N/A") -> str:
    if val is None:
        return na
    try:
        if isinstance(val, float) and np.isnan(val):
            return na
        return format(float(val), fmt)
    except Exception:
        return str(val)


def _pct(val, na: str = "  N/A") -> str:
    """Format as percentage string e.g. '+34.2%'."""
    if val is None:
        return na
    try:
        if isinstance(val, float) and np.isnan(val):
            return na
        v = float(val)
        sign = "+" if v >= 0 else ""
        return f"{sign}{v:.1%}"
    except Exception:
        return na


def _trunc(s: str, n: int) -> str:
    s = str(s) if s else ""
    return s[:n] if len(s) <= n else s[:n - 1] + "…"


# ─────────────────────────────────────────────────────────────────────────────
# Terminal output
# ─────────────────────────────────────────────────────────────────────────────

_LINE = "─" * 110

def print_top_picks(
    df: pd.DataFrame,
    n: int = 20,
    qarp_n: float = 1.0,
    universe_label: str = "S&P 500 Top 100",
):
    """
    Print the top-n QARP picks as a formatted table in the terminal.

    Columns: Rank | Ticker | Name | Sector | QARP | Quality | Prof | Grow | Safe |
             P/B | Price | IV | MoS% | Label
    """
    top = df.head(n)

    print(f"\n{BOLD}{'═' * 110}{RESET}")
    print(f"{BOLD}  TOP {n} QARP PICKS  │  {universe_label}  │  n = {qarp_n:.2f}{RESET}")
    print(f"{BOLD}{'═' * 110}{RESET}")

    # Header
    hdr = (
        f"{'#':>3}  {'Ticker':<7}  {'Name':<28}  {'Sector':<20}  "
        f"{'QARP':>6}  {'Qual':>6}  {'Prof':>5}  {'Grow':>5}  {'Safe':>5}  "
        f"{'P/B':>5}  {'Price':>8}  {'IV':>8}  {'MoS':>7}  {'Label':<12}"
    )
    print(f"{BOLD}{hdr}{RESET}")
    print(_LINE)

    for rank, (_, row) in enumerate(top.iterrows(), 1):
        mos  = _get_float(row, "margin_of_safety")
        iv   = _get_float(row, "intrinsic_value")
        price= _get_float(row, "current_price")
        pb   = _get_float(row, "pb_ratio")
        col  = _mos_color(mos)

        line = (
            f"{rank:>3}  "
            f"{str(row.get('ticker', '')):.<7}  "
            f"{_trunc(row.get('name', ''), 28):<28}  "
            f"{_trunc(row.get('sector', ''), 20):<20}  "
            f"{_f(row.get('qarp_signal')):>6}  "
            f"{_f(row.get('quality_score')):>6}  "
            f"{_f(row.get('profitability')):>5}  "
            f"{_f(row.get('growth')):>5}  "
            f"{_f(row.get('safety')):>5}  "
            f"{_f(pb, '.1f'):>5}  "
            f"{'$' + _f(price, '.2f'):>8}  "
            f"{'$' + _f(iv, '.2f') if iv is not None and not np.isnan(iv) else '   N/A':>8}  "
            f"{col}{_pct(mos):>7}{RESET}  "
            f"{str(row.get('dcf_label', '')):.<12}"
        )
        print(line)

    print(_LINE)
    _print_legend(n)


def _print_legend(n: int):
    print(f"""
{BOLD}Columns{RESET}
  QARP  = n × Quality − z(P/B)   ·   higher = cheaper relative to quality
  Qual  = z(Profitability + Growth + Safety)   [rank-based z-score within universe]
  Prof / Grow / Safe = individual quality pillars
  P/B   = price-to-book ratio    ·    IV = DCF intrinsic value per share
  MoS   = margin of safety  (IV − Price) / Price

{BOLD}Valuation labels{RESET}
  {GREEN}Strong Buy{RESET}  MoS ≥ +30%   {DARK_GREEN}Buy{RESET}  MoS ≥ +10%   {YELLOW}Fair Value{RESET}  MoS ≥ −10%
  {LIGHT_RED}Overvalued{RESET} MoS ≥ −30%   {RED}Avoid{RESET}  MoS < −30%
""")


def _get_float(row: pd.Series, col: str) -> Optional[float]:
    val = row.get(col)
    if val is None:
        return None
    try:
        v = float(val)
        return None if np.isnan(v) else v
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────────────
# CSV export
# ─────────────────────────────────────────────────────────────────────────────

# Columns in CSV output — raw metric columns at the end for analysts
_CSV_FRONT = [
    "qarp_rank", "ticker", "name", "sector", "sub_industry",
    "qarp_signal", "quality_score", "quality_rank",
    "profitability", "growth", "safety",
    "pb_ratio", "log_pb", "z_price",
    "current_price", "market_cap", "beta_raw",
    "intrinsic_value", "dcf_lower", "dcf_upper",
    "margin_of_safety", "dcf_label",
    "dcf_growth_stage1", "dcf_discount_rate", "dcf_notes",
]

_CSV_RAW = [
    "gpoa", "roe", "roa", "cfoa", "gmar", "acc",
    "gpoa_growth", "roe_growth", "roa_growth", "cfoa_growth", "gmar_growth",
    "bab", "lev", "o_score", "z_score", "evol",
]


def export_csv(df: pd.DataFrame, path: str):
    """Export the full ranked DataFrame to CSV."""
    ordered = _CSV_FRONT + _CSV_RAW
    cols = [c for c in ordered if c in df.columns]
    extra = [c for c in df.columns if c not in cols]
    out = df[cols + extra].copy()

    try:
        out.to_csv(path, index=False, float_format="%.6f")
        print(f"\n  ✓  Full results ({len(out)} stocks) → {os.path.abspath(path)}")
    except PermissionError:
        import datetime
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        alt = path.replace(".csv", f"_{stamp}.csv")
        out.to_csv(alt, index=False, float_format="%.6f")
        print(f"\n  ⚠  {path} is locked (close it first).")
        print(f"  ✓  Full results ({len(out)} stocks) → {os.path.abspath(alt)}")


# ─────────────────────────────────────────────────────────────────────────────
# Summary statistics
# ─────────────────────────────────────────────────────────────────────────────

def print_summary_stats(df: pd.DataFrame):
    """Print brief universe-level statistics after scoring."""
    total     = len(df)
    scored_q  = df["quality_score"].notna().sum()
    scored_p  = df["z_price"].notna().sum()
    scored_qarp = df["qarp_signal"].notna().sum()
    dcf_done  = (df["intrinsic_value"].notna()).sum()

    print(f"\n{'─' * 50}")
    print(f"  Universe size          : {total:>5}")
    print(f"  Stocks with Quality    : {scored_q:>5}")
    print(f"  Stocks with z(Price)   : {scored_p:>5}")
    print(f"  Stocks with QARP signal: {scored_qarp:>5}")
    print(f"  Stocks with DCF value  : {dcf_done:>5}")
    if scored_qarp > 0:
        print(f"\n  QARP signal stats (cross-section):")
        print(f"    Mean   : {df['qarp_signal'].mean():+.3f}")
        print(f"    Std    : {df['qarp_signal'].std():.3f}")
        print(f"    Max    : {df['qarp_signal'].max():+.3f}")
        print(f"    Min    : {df['qarp_signal'].min():+.3f}")
    print(f"{'─' * 50}")
