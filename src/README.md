# QARP Screener — Quality at a Reasonable Price for S&P SmallCap 600

Screens the S&P SmallCap 600 using the **Quality Minus Junk (QMJ)** framework
(Asness, Frazzini & Pedersen 2018) to produce a **QARP signal** for every
constituent, then values the top picks with a two-stage FCFE DCF model.

---

## Quick Start

```bash
# 1. Install dependencies
pip install yfinance pandas numpy requests pyyaml

# 2. Set your SEC User-Agent in config.yaml
#    → dcf.sec_user_agent: "Your Name your@email.com"

# 3. Run
python main.py
```

---

## Requirements

| Package   | Purpose                            | Install                  |
|-----------|------------------------------------|--------------------------|
| yfinance  | Price + fundamental data           | `pip install yfinance`   |
| pandas    | Data manipulation                  | `pip install pandas`     |
| numpy     | Numerical computation              | `pip install numpy`      |
| requests  | SEC API HTTP calls (DCF)           | `pip install requests`   |
| pyyaml    | Config file parsing                | `pip install pyyaml`     |

Python ≥ 3.9 recommended.

---

## File Structure

```
qarp_screener/
├── main.py               # Entry point — run this
├── universe.py           # S&P 600 constituent fetcher (Wikipedia)
├── data_fetcher.py       # yfinance data collection + caching
├── quality_score.py      # QMJ Quality Score + QARP signal computation
├── dcf_runner.py         # Batch DCF wrapper (calls DCF_2_Stage_v2.py)
├── DCF_2_Stage_v2.py     # Two-Stage FCFE valuation (SEC API)
├── reporter.py           # Terminal output + CSV export
├── config.yaml           # All user-facing parameters
├── cache/                # Auto-created; stores downloaded data
└── qarp_results.csv      # Generated output (after first run)
```

---

## Configuration (`config.yaml`)

```yaml
qarp:
  n: 1.0          # Quality weight — QARP = n × Quality − z(P/B)
  top_n: 20       # Run DCF on top N stocks

dcf:
  sec_user_agent: "Your Name your@email.com"   # ← REQUIRED
  stage_years: 5
  terminal_growth: 0.02
  risk_free: auto            # "auto" = live 10-yr Treasury

cache:
  yfinance_ttl_hours: 24
  sec_ttl_days: 7
```

---

## CLI Reference

```
python main.py [OPTIONS]

Options:
  --n FLOAT          QARP quality-weight (overrides config)
  --top INT          Top-N picks for terminal + DCF
  --refresh          Force re-fetch all data (ignore cache)
  --tickers T [T …]  Custom ticker list (skips S&P 600 fetch)
  --output FILE      CSV output filename
  --no-dcf           Skip DCF step (much faster)
  --sec-agent STR    Override SEC User-Agent
  --config FILE      Path to config YAML (default: config.yaml)
```

### Examples

```bash
# Standard run — n=1, top 20, use cached data
python main.py

# Quality-heavy weighting, show top 15
python main.py --n 1.5 --top 15

# Force refresh all data (ignore cache)
python main.py --refresh

# Screen a custom list of stocks — no S&P 600 needed
python main.py --tickers SAIA LNTH AAON CSWI EXPO --no-dcf

# Skip DCF for a fast quality-only screen
python main.py --no-dcf --output quality_only.csv

# Override n interactively without editing config
python main.py --n 2.0 --top 10
```

---

## How It Works

### Quality Score (QMJ)

```
Quality = z( Profitability + Growth + Safety )
```

Each pillar is built by averaging rank-based z-scores of sub-metrics,
then z-scoring the average — all cross-sectionally within the S&P 600.

| Pillar | Sub-metrics |
|--------|-------------|
| **Profitability** | GPOA, ROE, ROA, CFOA, GMAR, −Accruals |
| **Growth** | 5-yr change in residual GPOA, ROE, ROA, CFOA, GMAR (per share) |
| **Safety** | −Beta, −Leverage, −O-Score, Altman Z, −ROE volatility |

### QARP Signal

```
QARP = n × Quality − z(log P/B)
```

High QARP = high quality + cheap price-to-book.
- **n = 1.0** — equal weight on quality and price (paper's empirical optimum)
- **n > 1.0** — tilt toward quality
- **n < 1.0** — tilt toward value/price

### DCF Valuation

Two-stage FCFE model per `DCF_2_Stage_v2.py`:
- **Stage 1**: 5-year high-growth phase (estimated from historical FCFE CAGR)
- **Stage 2**: Terminal growth at 2% (default)
- **Discount rate**: CAPM (beta × market risk premium + risk-free rate)
- **Data source**: SEC Company Facts API (10-K / 10-Q)

**Margin of Safety** = (Intrinsic Value − Market Price) / Market Price

| MoS | Label |
|-----|-------|
| ≥ +30% | Strong Buy |
| ≥ +10% | Buy |
| ≥ −10% | Fair Value |
| ≥ −30% | Overvalued |
| < −30% | Avoid |

---

## Output

### Terminal (top N picks)

```
══════════════════════════════════════════════════════════════════════════
  TOP 20 QARP PICKS  │  S&P SmallCap 600  │  n = 1.00
══════════════════════════════════════════════════════════════════════════
  #  Ticker   Name                          Sector                QARP    Qual  Prof  Grow  Safe   P/B    Price       IV     MoS  Label
──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
  1  EXPO....  Exponent Inc.                 Industrials           2.41    1.87  1.92  0.83  1.44   8.2   $95.40  $142.00  +48.8%  Strong Buy
  2  CSWI....  CSW Industrials               Industrials           2.18    1.65  1.71  0.62  1.33   6.4  $184.30  $210.50  +14.2%  Buy
  ...
```

### CSV (`qarp_results.csv`)

All ~600 stocks, every column:
`qarp_rank, ticker, name, sector, qarp_signal, quality_score, profitability, growth, safety, pb_ratio, current_price, intrinsic_value, margin_of_safety, dcf_label, [raw sub-metrics …]`

---

## Performance Notes

| Step | First run | Subsequent runs (cached) |
|------|-----------|--------------------------|
| yfinance fetch (~600 stocks) | 15–25 min | ~2–5 min (24h TTL) |
| Quality score computation | < 30 sec | < 30 sec |
| DCF — top 20 picks (SEC API) | 3–8 min | ~30 sec (7d TTL) |

Use `--no-dcf` for a fast quality-only screen in under 30 minutes first run.

---

## Caveats

1. **yfinance data quality**: yfinance pulls from Yahoo Finance which can have
   missing or incorrect values for smaller S&P 600 stocks. Missing sub-metrics
   are skipped (score averaged over available metrics only).

2. **Growth window**: yfinance typically provides 4 years of annual history;
   the paper uses 5. Growth scores are based on whatever history is available
   (minimum 2 years).

3. **SEC API for DCF**: The SEC API requires a descriptive User-Agent and
   rate-limits requests. Set `dcf.sec_user_agent` in `config.yaml` before
   running with DCF enabled.

4. **Negative FCFE**: Stocks with consistently negative FCFE (common in
   capital-light small-caps or growth companies) will have DCF flagged as
   `"N/A"` but still receive a QARP quality score.

5. **Not investment advice**: This tool is for research and education only.

---

## Methodology Reference

> Asness, C.S., Frazzini, A., & Pedersen, L.H. (2019).
> *Quality minus junk.* Review of Accounting Studies, 24(1), 34–112.
> https://doi.org/10.1007/s11142-018-9470-2
