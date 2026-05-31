"""
generate_documentation.py — Create comprehensive QARP investment strategy Word document.
"""

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH


def create_qarp_documentation():
    """Generate QARP Investment Strategy and User Guide Word document."""
    doc = Document()

    # Set default style
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)

    # ─────────────────────────────────────────────────────────────────────────
    # Title Page
    # ─────────────────────────────────────────────────────────────────────────
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title.add_run("QARP Screener")
    title_run.font.size = Pt(28)
    title_run.font.bold = True

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle_run = subtitle.add_run("Quality Minus Junk Investment Methodology")
    subtitle_run.font.size = Pt(18)

    subtitle2 = doc.add_paragraph()
    subtitle2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle2_run = subtitle2.add_run("Investment Strategy & User Guide")
    subtitle2_run.font.size = Pt(16)
    subtitle2_run.font.italic = True

    doc.add_paragraph()
    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    date_para.add_run("May 2026").font.size = Pt(12)

    doc.add_page_break()

    # ─────────────────────────────────────────────────────────────────────────
    # Table of Contents
    # ─────────────────────────────────────────────────────────────────────────
    toc = doc.add_heading("Table of Contents", level=1)
    toc.alignment = WD_ALIGN_PARAGRAPH.CENTER

    toc_items = [
        "1. Executive Summary",
        "2. Investment Philosophy",
        "3. Methodology",
        "   3.1 Universe Definition",
        "   3.2 Quality Metrics Framework",
        "   3.3 QARP Signal Calculation",
        "   3.4 Valuation via Two-Stage DCF Model",
        "   3.5 Investment Decision Framework",
        "4. Usage Instructions",
        "   4.1 Prerequisites and Installation",
        "   4.2 Configuration",
        "   4.3 Running the Screener",
        "   4.4 Output Interpretation",
        "   4.5 Command-Line Usage",
        "5. Advanced Usage",
        "6. Limitations and Considerations",
        "7. Best Practices",
    ]

    for item in toc_items:
        doc.add_paragraph(item, style='List Bullet')

    doc.add_page_break()

    # ─────────────────────────────────────────────────────────────────────────
    # 1. Executive Summary
    # ─────────────────────────────────────────────────────────────────────────
    doc.add_heading("1. Executive Summary", level=1)

    doc.add_paragraph(
        "The QARP Screener implements a systematic, quantitative investment methodology "
        "designed to identify undervalued, high-quality stocks within a specified market "
        "universe. QARP stands for 'Quality Minus Junk'—a signal that combines fundamental "
        "quality metrics with relative valuation to rank securities by their attractiveness "
        "as investment opportunities."
    )

    doc.add_paragraph(
        "The methodology operates in four stages: (1) universe selection, (2) fundamental "
        "quality scoring, (3) valuation via discounted cash flow (DCF) analysis, and "
        "(4) synthesis into actionable investment recommendations with margin-of-safety "
        "thresholds."
    )

    doc.add_heading("Key Features", level=2)
    features = [
        "Multi-factor quality scoring across profitability, growth, and financial stability",
        "Relative valuation adjustment using price-to-book z-scores",
        "DCF-based intrinsic valuation with explicit risk adjustment",
        "Automated data fetching from SEC XBRL and market data providers",
        "Margin-of-safety classification system for investment decision support",
        "CSV export for downstream analysis and portfolio management",
    ]
    for feature in features:
        doc.add_paragraph(feature, style='List Bullet')

    doc.add_page_break()

    # ─────────────────────────────────────────────────────────────────────────
    # 2. Investment Philosophy
    # ─────────────────────────────────────────────────────────────────────────
    doc.add_heading("2. Investment Philosophy", level=1)

    doc.add_paragraph(
        "The QARP Screener is built on the following core investment principles:"
    )

    doc.add_heading("2.1 Quality Matters", level=2)
    doc.add_paragraph(
        "High-quality businesses—defined by stable profitability, consistent growth, and "
        "conservative financial leverage—tend to outperform over long time horizons. Quality "
        "is measured via accounting fundamentals: return on assets, earnings quality, and "
        "balance sheet strength."
    )

    doc.add_heading("2.2 Price is Critical", level=2)
    doc.add_paragraph(
        "Even high-quality companies can be expensive. The methodology normalizes quality "
        "scores against relative valuations (P/B ratios), rewarding investors who buy quality "
        "at reasonable multiples."
    )

    doc.add_heading("2.3 Systematic Risk Adjustment", level=2)
    doc.add_paragraph(
        "Intrinsic value depends on company-specific risk (captured via beta) and the overall "
        "opportunity cost (risk-free rate, market risk premium). DCF valuation explicitly "
        "incorporates these factors."
    )

    doc.add_heading("2.4 Margin of Safety", level=2)
    doc.add_paragraph(
        "The methodology establishes target thresholds for intrinsic value relative to market "
        "price. A meaningful margin of safety protects against estimation error and unforeseen "
        "business deterioration."
    )

    doc.add_page_break()

    # ─────────────────────────────────────────────────────────────────────────
    # 3. Methodology
    # ─────────────────────────────────────────────────────────────────────────
    doc.add_heading("3. Methodology", level=1)

    # 3.1 Universe Definition
    doc.add_heading("3.1 Universe Definition", level=2)
    doc.add_paragraph(
        "The QARP Screener operates within a well-defined stock universe to ensure "
        "consistent, comparable analysis. The default universe is the S&P 500 Top 100 "
        "companies by market capitalization, representing approximately 80–85% of total "
        "U.S. equity market capitalization. Alternative universes (e.g., S&P SmallCap 600 "
        "or custom lists) are supported via configuration."
    )
    doc.add_paragraph(
        "Universe restrictions serve two purposes: (1) practical data availability and "
        "(2) focus on liquid, well-researched equities where fundamental analysis is most "
        "credible."
    )

    # 3.2 Quality Metrics
    doc.add_heading("3.2 Quality Metrics Framework", level=2)
    doc.add_paragraph(
        "Quality is decomposed into three pillars, each capturing a distinct dimension of "
        "business fundamentals:"
    )

    doc.add_heading("3.2.1 Profitability (P)", level=3)
    doc.add_paragraph(
        "Profitability reflects the efficiency with which a business converts capital into "
        "earnings. Metrics include:"
    )
    profitability_metrics = [
        "GPOA: Gross Profit / Total Assets — operating margin relative to asset base",
        "ROE: Return on Equity — net earnings relative to shareholder capital",
        "ROA: Return on Assets — net earnings relative to total assets",
        "CFOA: Operating Cash Flow / Total Assets — cash conversion relative to assets",
        "GMAR: Gross Margin — operating margin as a percentage of revenue",
    ]
    for metric in profitability_metrics:
        doc.add_paragraph(metric, style='List Bullet')

    doc.add_heading("3.2.2 Growth (G)", level=3)
    doc.add_paragraph(
        "Growth captures the trajectory of fundamental business expansion. Year-over-year "
        "growth rates are computed for each profitability metric (GPOA_growth, ROE_growth, etc.). "
        "Growth is bounded to prevent outliers: −10% ≤ G ≤ +25%."
    )

    doc.add_heading("3.2.3 Safety (S)", level=3)
    doc.add_paragraph(
        "Safety reflects financial leverage and balance sheet risk. Key metrics include:"
    )
    safety_metrics = [
        "LEV: Total Debt / Total Equity — financial leverage ratio",
        "O-Score: Beneish M-Score — accounting quality and potential manipulation risk",
        "Accruals: (ΔCurrent Assets − ΔCurrent Liabilities − ΔCash) / Average Assets",
    ]
    for metric in safety_metrics:
        doc.add_paragraph(metric, style='List Bullet')

    doc.add_paragraph(
        "Lower leverage, higher accounting quality, and lower accruals indicate greater safety."
    )

    # 3.3 Quality Score Calculation
    doc.add_heading("3.3 Quality Score Calculation", level=2)
    doc.add_paragraph(
        "Within the stock universe, each metric is rank-normalized to a z-score (mean = 0, std = 1). "
        "The three pillars are aggregated:"
    )

    p = doc.add_paragraph()
    p.add_run("Quality = z(Profitability) + z(Growth) + z(Safety)").bold = True

    doc.add_paragraph(
        "This composite score ranks all stocks within the universe on a common scale. Stocks with "
        "higher Quality scores are considered more attractive from a fundamental perspective."
    )

    # 3.4 QARP Signal
    doc.add_heading("3.4 QARP Signal Calculation", level=2)
    doc.add_paragraph(
        "The QARP signal blends quality and valuation. It rewards investors for buying quality "
        "at reasonable prices:"
    )

    p = doc.add_paragraph()
    p.add_run("QARP = n × Quality − z(P/B)").bold = True

    doc.add_paragraph(
        "where:"
    )
    params = [
        "n = quality weight multiplier (default: 1.0; configurable)",
        "Quality = composite quality score (computed above)",
        "z(P/B) = price-to-book ratio standardized as z-score within the universe",
    ]
    for param in params:
        doc.add_paragraph(param, style='List Bullet')

    doc.add_paragraph(
        "Higher QARP signals indicate stocks ranked higher in fundamental quality relative to "
        "their valuation multiples. Adjusting n shifts emphasis: n > 1 favors quality-focused "
        "investors; n < 1 favors value-oriented investors."
    )

    # 3.5 Two-Stage DCF Valuation
    doc.add_heading("3.5 Valuation via Two-Stage DCF Model", level=2)
    doc.add_paragraph(
        "Intrinsic equity value is computed using a two-stage discounted cash flow (DCF) model:"
    )

    doc.add_heading("3.5.1 Stage 1: Explicit Growth (Years 1–5)", level=3)
    doc.add_paragraph(
        "Free Cash Flow to Equity (FCFE) is projected forward using analyst growth estimates "
        "(or defaults). FCFE is defined as:"
    )

    p = doc.add_paragraph()
    p.add_run("FCFE = Operating Cash Flow − Capital Expenditure + Net Debt Issuance").bold = True

    doc.add_paragraph(
        "Growth estimates are derived from SEC filings (analyst revisions) or historical trends. "
        "Bounds prevent unrealistic scenarios: −10% ≤ g ≤ +25%."
    )

    doc.add_heading("3.5.2 Stage 2: Terminal Value (Perpetuity)", level=3)
    doc.add_paragraph(
        "Year 5 cash flow is projected to grow indefinitely at a long-term terminal growth rate "
        "(default: 2%, configurable). Terminal enterprise value is:"
    )

    p = doc.add_paragraph()
    p.add_run("Terminal Value = FCFE₅ × (1 + g_terminal) / (r − g_terminal)").bold = True

    doc.add_paragraph(
        "where r is the discount rate and g_terminal is the long-run growth rate."
    )

    doc.add_heading("3.5.3 Discount Rate (CAPM)", level=3)
    doc.add_paragraph(
        "The discount rate is computed via the Capital Asset Pricing Model (CAPM):"
    )

    p = doc.add_paragraph()
    p.add_run("r = rf + β × (rm − rf)").bold = True

    doc.add_paragraph(
        "where:"
    )
    capm_params = [
        "rf = risk-free rate (default: live 10-year U.S. Treasury yield)",
        "β = company beta (market sensitivity; defaults to 1.0 if unavailable)",
        "rm − rf = market risk premium (default: 5.5%)",
    ]
    for param in capm_params:
        doc.add_paragraph(param, style='List Bullet')

    doc.add_heading("3.5.4 Intrinsic Value Computation", level=3)
    doc.add_paragraph(
        "Present value is computed by discounting all explicit-stage and terminal-stage cash flows:"
    )

    p = doc.add_paragraph()
    p.add_run("PV = Σ [FCFE_t / (1 + r)^t] + PV(Terminal Value)").bold = True

    doc.add_paragraph(
        "The result is intrinsic equity value. Dividing by diluted shares outstanding yields "
        "intrinsic value per share."
    )

    # 3.6 Investment Decision Framework
    doc.add_heading("3.6 Investment Decision Framework", level=2)
    doc.add_paragraph(
        "Investment recommendations are based on the margin of safety (MoS)—the gap between "
        "intrinsic value and current market price:"
    )

    p = doc.add_paragraph()
    p.add_run("MoS = (Intrinsic Value − Market Price) / Market Price").bold = True

    doc.add_paragraph(
        "Classification thresholds (configurable) map MoS to actionable signals:"
    )

    signals = [
        ("Strong Buy", "MoS ≥ 30%", "Significant margin of safety; substantial upside potential."),
        ("Buy", "10% ≤ MoS < 30%", "Adequate margin of safety; attractive entry point."),
        ("Fair Value", "−10% ≤ MoS < 10%", "Market price near fair value; neutral signal."),
        ("Overvalued", "−30% ≤ MoS < −10%", "Modest overvaluation; caution advised."),
        ("Avoid", "MoS < −30%", "Significant overvaluation; low risk-adjusted return."),
    ]

    table = doc.add_table(rows=1, cols=3)
    table.style = 'Light Grid Accent 1'
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "Signal"
    hdr_cells[1].text = "Margin of Safety"
    hdr_cells[2].text = "Interpretation"

    for signal, mos_range, interpretation in signals:
        row_cells = table.add_row().cells
        row_cells[0].text = signal
        row_cells[1].text = mos_range
        row_cells[2].text = interpretation

    doc.add_page_break()

    # ─────────────────────────────────────────────────────────────────────────
    # 4. Usage Instructions
    # ─────────────────────────────────────────────────────────────────────────
    doc.add_heading("4. Usage Instructions", level=1)

    doc.add_heading("4.1 Prerequisites and Installation", level=2)
    doc.add_paragraph(
        "The QARP Screener requires Python 3.7+ and the following libraries:"
    )

    libs = [
        "pandas: data manipulation and analysis",
        "numpy: numerical computing",
        "yfinance: market data fetching",
        "requests: HTTP library for SEC data retrieval",
        "pyyaml: YAML configuration parsing",
    ]
    for lib in libs:
        doc.add_paragraph(lib, style='List Bullet')

    doc.add_paragraph("Installation command:")
    code = doc.add_paragraph("pip install yfinance pandas numpy requests pyyaml")
    code.style = 'Intense Quote'

    doc.add_heading("4.2 Configuration", level=2)
    doc.add_paragraph(
        "All configuration is stored in config.yaml in the project root. Edit this file before "
        "running the screener. Key parameters:"
    )

    config_items = [
        ("universe.source", "Stock universe selector: 'sp500_top100', 'sp600', or 'custom'"),
        ("qarp.n", "Quality weight multiplier (default: 1.0)"),
        ("qarp.top_n", "Number of stocks to highlight in terminal output and run DCF on (default: 20)"),
        ("dcf.stage_years", "Years in explicit high-growth stage (default: 5)"),
        ("dcf.terminal_growth", "Long-term perpetual growth rate (default: 0.02 or 2%)"),
        ("dcf.risk_free", "'auto' for live 10-yr Treasury, or a float (e.g., 0.045)"),
        ("dcf.market_risk_premium", "Market risk premium (rm − rf); default: 0.055 or 5.5%"),
        ("dcf.sec_user_agent", "REQUIRED: SEC API User-Agent (your name and email)"),
        ("valuation.*_threshold", "MoS thresholds for investment signals"),
        ("cache.dir", "Directory for cached SEC and market data"),
        ("cache.yfinance_ttl_hours", "Cache TTL for market data (hours)"),
        ("cache.sec_ttl_days", "Cache TTL for SEC facts (days)"),
    ]

    for param, desc in config_items:
        p = doc.add_paragraph()
        p.add_run(param).bold = True
        p.add_run(f": {desc}")

    doc.add_heading("4.3 Running the Screener", level=2)
    doc.add_paragraph("Basic usage (uses config.yaml defaults):")
    code = doc.add_paragraph("python main.py")
    code.style = 'Intense Quote'

    doc.add_paragraph(
        "The screener will output a ranked summary table to the terminal and export full "
        "results to qarp_results.csv."
    )

    doc.add_heading("4.4 Output Interpretation", level=2)
    doc.add_paragraph("Terminal output displays the top-N stocks ranked by QARP signal:")

    table_cols = [
        ("Rank (#)", "Position in current universe ranking"),
        ("Ticker", "Stock symbol"),
        ("Name", "Company name (truncated)"),
        ("Sector", "GICS sector classification"),
        ("QARP", "QARP signal (higher is better)"),
        ("Qual", "Composite quality z-score"),
        ("Prof/Grow/Safe", "Individual quality pillar z-scores"),
        ("P/B", "Price-to-book ratio"),
        ("Price", "Current market price per share"),
        ("IV", "Intrinsic value per share (DCF)"),
        ("MoS", "Margin of safety as a percentage"),
        ("Label", "Investment signal (Strong Buy, Buy, etc.)"),
    ]

    table = doc.add_table(rows=1, cols=2)
    table.style = 'Light Grid Accent 1'
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "Column"
    hdr_cells[1].text = "Description"

    for col_name, description in table_cols:
        row_cells = table.add_row().cells
        row_cells[0].text = col_name
        row_cells[1].text = description

    doc.add_paragraph("CSV export (qarp_results.csv) includes all scored stocks and raw metrics.")

    doc.add_heading("4.5 Command-Line Usage", level=2)
    doc.add_paragraph("The screener supports CLI overrides for all major parameters:")

    cli_options = [
        ("python main.py --n 1.5", "Override quality weight to 1.5"),
        ("python main.py --top 15", "Display top 15 stocks instead of 20"),
        ("python main.py --refresh", "Force-refresh all cached data"),
        ("python main.py --tickers AAPL MSFT NVDA", "Custom ticker list (skip universe selection)"),
        ("python main.py --output results.csv", "Specify CSV output filename"),
        ("python main.py --no-dcf", "Skip DCF (faster; no intrinsic values)"),
        ("python main.py --sec-agent 'Your Name email@example.com'", "Override SEC User-Agent"),
    ]

    for cmd, description in cli_options:
        p = doc.add_paragraph()
        p.add_run(cmd).bold = True
        p.add_run(f": {description}")

    doc.add_page_break()

    # ─────────────────────────────────────────────────────────────────────────
    # 5. Advanced Usage
    # ─────────────────────────────────────────────────────────────────────────
    doc.add_heading("5. Advanced Usage", level=1)

    doc.add_heading("5.1 Custom Universes", level=2)
    doc.add_paragraph(
        "To screen a custom list of tickers, edit config.yaml:"
    )
    p = doc.add_paragraph("universe:")
    p = doc.add_paragraph("  source: custom")
    p = doc.add_paragraph("  custom_tickers: [AAPL, MSFT, TSLA]")

    doc.add_paragraph("Or pass via CLI: python main.py --tickers AAPL MSFT TSLA")

    doc.add_heading("5.2 Sensitivity Analysis", level=2)
    doc.add_paragraph(
        "Test the impact of key assumptions by varying configuration parameters and comparing outputs:"
    )
    scenarios = [
        "Quality weight (n = 0.5, 1.0, 1.5): shifts signal from value-biased to quality-biased",
        "Terminal growth (g = 0.015, 0.020, 0.025): impacts intrinsic valuations",
        "Market risk premium (rp = 0.045, 0.055, 0.065): adjusts discount rate and valuations",
    ]
    for scenario in scenarios:
        doc.add_paragraph(scenario, style='List Bullet')

    doc.add_heading("5.3 Cache Management", level=2)
    doc.add_paragraph(
        "The screener maintains a cache of SEC XBRL data and market prices in the cache/ directory. "
        "Use --refresh to clear the cache and re-fetch all data:"
    )
    p = doc.add_paragraph("python main.py --refresh")
    p.style = 'Intense Quote'

    doc.add_page_break()

    # ─────────────────────────────────────────────────────────────────────────
    # 6. Limitations and Considerations
    # ─────────────────────────────────────────────────────────────────────────
    doc.add_heading("6. Limitations and Considerations", level=1)

    limitations = [
        ("Data Completeness",
         "SEC XBRL data is not available for all stocks or years. The screener falls back to "
         "market data (yfinance) when SEC data is unavailable."),

        ("Historical Bias",
         "Quality and growth metrics are backward-looking. Past fundamentals do not guarantee "
         "future performance."),

        ("Valuation Uncertainty",
         "DCF valuations are highly sensitive to growth and discount-rate assumptions. Results "
         "should be treated as indicative, not definitive."),

        ("Market Gaps",
         "The methodology assumes efficient markets with available beta estimates. Some small-cap "
         "stocks may lack reliable beta data."),

        ("Systematic Risk",
         "The model captures systematic (market) risk via beta but does not account for idiosyncratic "
         "or binary event risks."),

        ("Sector Bias",
         "Quality metrics may exhibit sector-specific patterns. Tech stocks often have low leverage; "
         "financials inherently higher. Rank-based z-scores mitigate but do not eliminate this."),
    ]

    for title, description in limitations:
        p = doc.add_paragraph()
        p.add_run(title).bold = True
        p.add_run(f": {description}")

    doc.add_page_break()

    # ─────────────────────────────────────────────────────────────────────────
    # 7. Best Practices and Recommendations
    # ─────────────────────────────────────────────────────────────────────────
    doc.add_heading("7. Best Practices and Recommendations", level=1)

    doc.add_heading("7.1 Data Quality", level=2)
    practices = [
        "Refresh data regularly (weekly or before major portfolio decisions) to incorporate "
        "new financial information.",
        "Monitor cache age via file timestamps. Clear the cache if data is stale or updates "
        "are delayed.",
        "For critical investments, manually verify key inputs (share count, debt levels) from "
        "recent 10-K/10-Q filings.",
    ]
    for practice in practices:
        doc.add_paragraph(practice, style='List Bullet')

    doc.add_heading("7.2 Signal Interpretation", level=2)
    practices = [
        "The QARP signal is relative within the universe. A high-ranked stock is attractive "
        "only relative to its peers; it may still be overvalued in absolute terms.",
        "Use the margin-of-safety classification as a first-pass filter, not a guarantee. "
        "Stocks rated 'Avoid' may warrant deeper research.",
        "Triangulate results with other models (DCF, comparable multiples, scenario analysis) "
        "before making investment decisions.",
    ]
    for practice in practices:
        doc.add_paragraph(practice, style='List Bullet')

    doc.add_heading("7.3 Portfolio Construction", level=2)
    practices = [
        "Treat QARP outputs as a screening tool to reduce analysis scope, not as a complete "
        "portfolio strategy. Diversification, liquidity, and position sizing require separate decisions.",
        "Monitor correlations among top-ranked stocks. A concentrated portfolio of highly "
        "correlated 'Strong Buy' stocks may be undiversified.",
        "Periodically rebalance the portfolio by re-running the screener and assessing whether "
        "margin-of-safety assumptions have changed.",
    ]
    for practice in practices:
        doc.add_paragraph(practice, style='List Bullet')

    doc.add_heading("7.4 Risk Management", level=2)
    practices = [
        "Set position sizes inversely to valuation risk. Stocks with large MoS can support "
        "larger allocations; those near fair value or overvalued should be smaller.",
        "Monitor realized margins of safety post-investment. If intrinsic value declines due to "
        "deteriorating fundamentals, consider exits or position reductions.",
        "Maintain stop-loss discipline and exit criteria independent of the QARP signal.",
    ]
    for practice in practices:
        doc.add_paragraph(practice, style='List Bullet')

    # ─────────────────────────────────────────────────────────────────────────
    # Conclusion
    # ─────────────────────────────────────────────────────────────────────────
    doc.add_page_break()
    doc.add_heading("Conclusion", level=1)

    doc.add_paragraph(
        "The QARP Screener provides a structured, quantitative framework for identifying "
        "investment opportunities in large-cap equity markets. By combining fundamental quality "
        "analysis with rigorous valuation, it aims to guide investors toward securities offering "
        "attractive risk-adjusted return prospects."
    )

    doc.add_paragraph(
        "The tool is most effective when used alongside domain expertise, qualitative research, "
        "and a disciplined investment process. Users should interpret QARP signals as a starting "
        "point for deeper investigation rather than a substitute for rigorous due diligence."
    )

    doc.add_paragraph(
        "Continuous refinement—testing assumptions, validating results against historical returns, "
        "and adapting to changing market conditions—will enhance the methodology's value over time."
    )

    # Save document
    output_path = "QARP_Investment_Strategy_and_User_Guide.docx"
    doc.save(output_path)
    print(f"\n✓ Documentation saved: {output_path}")


if __name__ == "__main__":
    try:
        create_qarp_documentation()
    except ImportError:
        print("\n⚠ python-docx not found. Install with: pip install python-docx")
    except Exception as e:
        print(f"\n✗ Error generating documentation: {e}")
        import traceback
        traceback.print_exc()
