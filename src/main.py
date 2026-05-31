"""
main.py — QARP Screener Entry Point
=====================================
Usage:
    python main.py                       # use config.yaml defaults
    python main.py --n 1.5 --top 15      # override n and top-N
    python main.py --refresh             # force-refresh all cached data
    python main.py --tickers SAIA LNTH AAON   # custom ticker list (skip S&P 600)

Full option reference:
    --n FLOAT          QARP quality-weight (default: config.yaml → qarp.n)
    --top INT          Top-N stocks to highlight + run DCF on (default: 20)
    --refresh          Ignore all caches; re-fetch everything from scratch
    --tickers T [T …]  Custom ticker list (overrides universe.source)
    --output FILE      Output CSV filename (default: qarp_results.csv)
    --no-dcf           Skip DCF step entirely (faster; no intrinsic value)
    --sec-agent STR    Override SEC User-Agent string
    --config FILE      Path to config YAML (default: config.yaml)
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import numpy as np
import pandas as pd

# ── Local imports ──────────────────────────────────────────────────────────
from universe import get_universe, universe_label
from data_fetcher import DataFetcher
from quality_score import compute_quality_scores
from dcf_runner import run_dcf_for_top_picks
from reporter import print_top_picks, export_csv, print_summary_stats


# ─────────────────────────────────────────────────────────────────────────────
# Config loader
# ─────────────────────────────────────────────────────────────────────────────

def load_config(path: str = "config.yaml") -> dict:
    """Load config.yaml; return empty dict if not found or yaml not installed."""
    if not os.path.exists(path):
        return {}
    try:
        import yaml
        with open(path, "r") as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        # yaml not installed — fall back to all defaults
        print("  ⚠ PyYAML not found; using built-in defaults. "
              "Install with: pip install pyyaml")
        return {}


def _cfg(cfg: dict, *keys, default=None):
    """Nested dict getter:  _cfg(cfg, 'qarp', 'n', default=1.0)."""
    val = cfg
    for k in keys:
        if not isinstance(val, dict):
            return default
        val = val.get(k, default)
        if val is default:
            return default
    return val


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="QARP Screener — Quality at a Reasonable Price for S&P SmallCap 600",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--n",        type=float, default=None,
                   help="QARP quality-weight multiplier (default: config.yaml qarp.n)")
    p.add_argument("--top",      type=int,   default=None,
                   help="Top-N stocks to highlight and run DCF on")
    p.add_argument("--refresh",  action="store_true",
                   help="Force-refresh all cached data")
    p.add_argument("--tickers",  nargs="+",  default=None,
                   help="Custom ticker list (skips S&P 600 fetch)")
    p.add_argument("--output",   type=str,   default=None,
                   help="Output CSV filename")
    p.add_argument("--no-dcf",   action="store_true",
                   help="Skip DCF step (no intrinsic value computed)")
    p.add_argument("--sec-agent",type=str,   default=None,
                   help="SEC API User-Agent string (name + email)")
    p.add_argument("--config",   type=str,   default="config.yaml",
                   help="Path to config YAML")
    return p


# ─────────────────────────────────────────────────────────────────────────────
# DCF merge helper
# ─────────────────────────────────────────────────────────────────────────────

def _mos_label(mos: float, thresholds: dict) -> str:
    if mos >= thresholds.get("strong_buy", 0.30):  return "Strong Buy"
    if mos >= thresholds.get("buy",        0.10):  return "Buy"
    if mos >= thresholds.get("fair",      -0.10):  return "Fair Value"
    if mos >= thresholds.get("overvalued",-0.30):  return "Overvalued"
    return "Avoid"


def merge_dcf(df: pd.DataFrame, dcf_results: dict, thresholds: dict) -> pd.DataFrame:
    """Attach DCF valuation columns into the main results DataFrame."""
    df = df.copy()
    ticker_to_idx = {row["ticker"]: i for i, row in df.iterrows()}

    for ticker, res in dcf_results.items():
        i = ticker_to_idx.get(ticker)
        if i is None or res is None:
            continue

        val   = res.value_per_share
        price = df.at[i, "current_price"]

        if val is not None and _ok(val) and _ok(price) and price > 0:
            mos = (val - price) / price
            df.at[i, "intrinsic_value"]   = round(val, 2)
            df.at[i, "margin_of_safety"]  = round(mos, 4)
            df.at[i, "dcf_label"]         = _mos_label(mos, thresholds)
            df.at[i, "dcf_lower"]         = res.lower_20pct
            df.at[i, "dcf_upper"]         = res.upper_20pct
            df.at[i, "dcf_growth_stage1"] = res.g_stage1
            df.at[i, "dcf_discount_rate"] = res.discount_rate
        elif val is not None and _ok(val):
            df.at[i, "intrinsic_value"] = round(val, 2)
            df.at[i, "dcf_label"]       = "No price"

        # Store first two notes (keep output concise)
        if res.notes:
            df.at[i, "dcf_notes"] = " | ".join(res.notes[:2])

    return df


def _ok(v) -> bool:
    try:
        return v is not None and not np.isnan(float(v)) and np.isfinite(float(v))
    except Exception:
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    t0 = time.time()
    args   = build_parser().parse_args()
    cfg    = load_config(args.config)

    # ── Resolve parameters (CLI > config.yaml > hard defaults) ──────────────
    n_weight    = args.n        or _cfg(cfg, "qarp", "n",             default=1.0)
    top_n       = args.top      or _cfg(cfg, "qarp", "top_n",         default=20)
    disp_top    = _cfg(cfg, "output", "top_n_display", default=top_n)
    csv_out     = args.output   or _cfg(cfg, "output", "csv_file",    default="qarp_results.csv")
    cache_dir   = _cfg(cfg, "cache", "dir",             default="./cache")
    yf_ttl_h    = _cfg(cfg, "cache", "yfinance_ttl_hours", default=24)
    sec_ttl_d   = _cfg(cfg, "cache", "sec_ttl_days",    default=7)
    sec_agent   = (args.sec_agent
                   or _cfg(cfg, "dcf", "sec_user_agent",
                           default="QARP Screener researcher@example.com"))

    dcf_cfg = cfg.get("dcf", {})
    val_cfg = cfg.get("valuation", {})

    thresholds = {
        "strong_buy": val_cfg.get("strong_buy_threshold",  0.30),
        "buy":        val_cfg.get("buy_threshold",         0.10),
        "fair":       val_cfg.get("fair_threshold",       -0.10),
        "overvalued": val_cfg.get("overvalued_threshold", -0.30),
    }

    # ── Resolve universe source ──────────────────────────────────────────────
    uni_source  = str(_cfg(cfg, "universe", "source", default="sp500_top100"))
    uni_label   = universe_label(uni_source)

    # ── Header ───────────────────────────────────────────────────────────────
    print("\n" + "═" * 60)
    print(f"  QARP Screener — {uni_label}")
    print(f"  n={n_weight:.2f}  |  top {top_n}  |  "
          + ("refreshing" if args.refresh else "using cache"))
    print("═" * 60)

    # ── Step 1: Universe ─────────────────────────────────────────────────────
    print("\n[1/4]  Loading universe …")
    _custom_cfg = _cfg(cfg, "universe", "custom_tickers") if uni_source == "custom" else None
    custom: list[str] | None = args.tickers or (_custom_cfg if isinstance(_custom_cfg, list) else None)
    universe = get_universe(source=uni_source, custom_tickers=custom)
    print(f"       {len(universe)} tickers loaded.")

    # ── Step 2: Fetch financial data ─────────────────────────────────────────
    print(f"\n[2/4]  Fetching yfinance data (cache TTL = {yf_ttl_h}h) …")
    fetcher = DataFetcher(
        cache_dir=cache_dir,
        ttl_hours=yf_ttl_h,
        force_refresh=args.refresh,
    )
    stock_data = fetcher.fetch_universe(universe)
    print(f"       Data fetched for {len(stock_data)} / {len(universe)} tickers.")

    # Resolve risk-free rate
    rf_cfg = dcf_cfg.get("risk_free", "auto")
    if rf_cfg == "auto":
        rf = fetcher.get_risk_free_rate()
        print(f"       Risk-free rate (10-yr Treasury) : {rf:.2%}")
    else:
        rf = float(rf_cfg)
        print(f"       Risk-free rate (from config)    : {rf:.2%}")

    # ── Step 3: Quality scores ────────────────────────────────────────────────
    print(f"\n[3/4]  Computing Quality scores & QARP signals (n = {n_weight:.2f}) …")
    results_df = compute_quality_scores(
        stock_data=stock_data,
        universe=universe,
        n=n_weight,
        rf=rf,
    )
    print(f"       Scored {results_df['quality_score'].notna().sum()} stocks "
          f"out of {len(results_df)}.")

    # ── Step 4: DCF for top picks ─────────────────────────────────────────────
    if not args.no_dcf:
        top_tickers = results_df["ticker"].tolist()
        print(f"\n[4/4]  Running DCF on all {len(top_tickers)} tickers "
              f"(SEC cache TTL = {sec_ttl_d}d) …")

        # Warn about placeholder User-Agent
        if "researcher@example.com" in sec_agent:
            print("  ⚠  SEC User-Agent is still a placeholder. "
                  "Update 'dcf.sec_user_agent' in config.yaml "
                  "or pass --sec-agent 'Your Name your@email.com'")

        dcf_results = run_dcf_for_top_picks(
            tickers=top_tickers,
            sec_user_agent=sec_agent,
            cache_dir=cache_dir,
            ttl_days=sec_ttl_d,
            force_refresh=args.refresh,
            stage_years=dcf_cfg.get("stage_years", 5),
            terminal_growth=dcf_cfg.get("terminal_growth", 0.02),
            risk_free=rf,
            market_risk_premium=dcf_cfg.get("market_risk_premium", 0.055),
            min_growth=dcf_cfg.get("min_growth", -0.10),
            max_growth=dcf_cfg.get("max_growth", 0.25),
            default_discount_rate=dcf_cfg.get("default_discount_rate", 0.12),
        )
        results_df = merge_dcf(results_df, dcf_results, thresholds)
        dcf_ok = results_df["intrinsic_value"].notna().sum()
        print(f"       DCF completed for {dcf_ok} / {len(top_tickers)} tickers.")
    else:
        print("\n[4/4]  DCF skipped (--no-dcf flag).")

    # ── Output ───────────────────────────────────────────────────────────────
    print_summary_stats(results_df)
    print_top_picks(results_df, n=disp_top, qarp_n=n_weight, universe_label=uni_label)
    export_csv(results_df, csv_out)

    elapsed = time.time() - t0
    print(f"  Total runtime: {elapsed:.0f}s\n")


if __name__ == "__main__":
    main()
