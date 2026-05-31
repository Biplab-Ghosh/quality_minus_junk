# QARP Investment Strategy — Final Specification
**Quality at a Reasonable Price (QARP) | S&P SmallCap 600**
*Asness, Frazzini & Pedersen (2018) "Quality Minus Junk"*

---

## Confirmed Decisions

| Decision | Choice |
|---|---|
| Use case | Research · Portfolio construction · Backtesting (v2) |
| Output | Python script, run locally |
| Data | yfinance (free) + SEC API (free) |
| Scope per run | Screen all ~600; highlight top N by QARP |
| QARP `n` | Runtime CLI flag `--n` (default 1.0 in config) |
| Z-score ranking | Within S&P 600 peers |
| DCF growth | Auto-derives from SEC historical financials |
| DCF output | Intrinsic value · market price · margin of safety |
| Terminal output | Top 10–20 formatted table · colour-coded MoS |
| CSV output | All scored stocks, all columns |
| Caching | yfinance 24 h TTL · SEC 7-day TTL |
| Backtesting | Deferred to v2 |
| SEC User-Agent | Placeholder → user fills in config.yaml |

---

## Architecture

```
qarp_screener/
├── main.py             # CLI entry point + pipeline orchestrator
├── universe.py         # S&P 600 from Wikipedia (+ fallback)
├── data_fetcher.py     # yfinance batch fetch + disk cache
├── quality_score.py    # QMJ profitability/growth/safety + QARP
├── dcf_runner.py       # Wraps TwoStageFCFEValuation for batch
├── DCF_2_Stage_v2.py   # Existing DCF model (unmodified)
├── reporter.py         # Terminal table + CSV export
├── config.yaml         # All user parameters
└── README.md           # Setup + usage guide
```

---

## Quality Score Formula

```
Profitability = z( z_GPOA + z_ROE + z_ROA + z_CFOA + z_GMAR + z_ACC )
Growth        = z( z_ΔGPOA + z_ΔROE + z_ΔROA + z_ΔCFOA + z_ΔGMAR )
Safety        = z( z_BAB + z_LEV + z_{-O} + z_Z + z_EVOL )
Quality       = z( Profitability + Growth + Safety )

QARP          = n × Quality − z(log P/B)
```

z-scores are **rank-based** and computed **cross-sectionally within S&P 600**.

---

## Usage

```bash
pip install yfinance pandas numpy requests pyyaml

# Edit config.yaml → set dcf.sec_user_agent

python main.py                        # defaults from config.yaml
python main.py --n 1.5 --top 15       # quality-heavy, 15 picks
python main.py --refresh              # force-refresh all data
python main.py --no-dcf               # fast quality-only screen
python main.py --tickers SAIA LNTH    # custom list
```

---

## Valuation Labels

| Margin of Safety | Label |
|---|---|
| ≥ +30% | Strong Buy |
| ≥ +10% | Buy |
| ≥ −10% | Fair Value |
| ≥ −30% | Overvalued |
| < −30% | Avoid |

---

## v2 Backlog

- [ ] Historical backtesting (monthly rebalance, walk-forward)
- [ ] Sector-neutral QARP variant
- [ ] Export to Excel with formatting (xlsx skill)
- [ ] HTML dashboard with scatter + radar charts
