# Bluestock Fintech — Capstone Project I: Mutual Fund Analytics

End-to-end mutual fund analytics pipeline covering data ingestion, live MFAPI fetching, cleaning & anomaly auditing, SQLite star-schema warehousing, EDA (25 charts + interactive Plotly), performance & risk analytics (CAGR, Sharpe, Sortino, Alpha/Beta, Drawdown, VaR/CVaR, Rolling Sharpe, HHI, Cohorts, SIP Continuity), rule-based fund recommendations, Power BI assets, PDF final report, and executive presentation deck.

## Project Structure

```text
Mutual fund Analytics/
├── data_ingestion.py                 # Day 1 dataset profiler & AMFI validator
├── live_nav_fetch.py                 # Live MFAPI extractor with HTTP/JSON/NAV validation
├── data_dictionary.md                # Full schema, column, unit & PK/FK documentation
├── requirements.txt                  # Python dependencies
├── .gitignore                        # Excludes *.db, caches, virtualenvs, .env
│
├── Data/
│   ├── Raw/                          # 10 original CSVs + 6 live_nav_*.csv files (preserved)
│   ├── Processed/                    # 10 cleaned CSVs + 6 analytical output CSVs
│   └── db/
│       └── bluestock_mf.db           # SQLite star schema (generated; git-ignored)
│
├── scripts/
│   ├── etl_pipeline.py               # Automated, idempotent end-to-end ETL pipeline
│   ├── live_nav_fetch.py             # Wrapper delegating to root live_nav_fetch.py
│   ├── compute_metrics.py            # Performance, VaR/CVaR, cohort, continuity & HHI engine
│   └── recommender.py                # Risk-grade + Sharpe rule-based recommender
│
├── SQL/
│   ├── schema.sql                    # SQLite star schema DDL (2 dims + 9 facts + indexes)
│   └── queries.sql                   # 10 validated analytical SQL queries
│
├── Notebook/
│   ├── 01_data_ingestion.ipynb       # Executed Day 1 profiling & validation notebook
│   ├── 02_data_cleaning.ipynb        # Executed Day 2 cleaning, SQLite load & SQL outputs
│   ├── 03_eda_analysis.ipynb         # Executed EDA with Plotly + 16 exported PNG charts
│   ├── 04_performance_analytics.ipynb# Executed CAGR, Sharpe, Sortino, Alpha/Beta, Scorecard
│   └── 05_advanced_analytics.ipynb   # Executed VaR/CVaR, Rolling Sharpe, Cohorts, HHI, Recs
│
├── Dashboard/
│   ├── bluestock_mf.pbix             # Interactive report: 4 pages + drill-through, 10 slicers
│   ├── powerbi_data/                 # 17 Power BI-ready CSV tables (star schema + analytics)
│   ├── bluestock_theme.json          # Corporate Bluestock Power BI theme
│   ├── bluestock_logo.png            # Logo from bluestock.in (permission not confirmed)
│   └── POWER_BI_BUILD_GUIDE.md       # Exact model, DAX, 4-page layout & export guide
│
└── Reports/
    ├── charts/                       # 25 high-resolution PNG analytical charts
    ├── Dashboard.pdf                 # Power BI export (4 pages)
    ├── Page_1..4_*.png               # Dashboard page images
    ├── Final_Report.pdf              # 20-section capstone report (15 pages)
    ├── Presentation.pptx             # 16-slide presentation
    └── Final_Audit.md                # Requirement-by-requirement audit
```

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run Day 1 ingestion & offline live-NAV checks
python data_ingestion.py

# 3. (Optional) Refresh live NAV feeds from MFAPI (does NOT overwrite historical CSVs)
python live_nav_fetch.py

# 4. Run the full idempotent ETL pipeline (clean -> SQLite -> FK & SQL checks)
python scripts/etl_pipeline.py

# 5. Compute performance, risk, cohort, continuity & HHI CSVs
python scripts/compute_metrics.py

# 6. Run the fund recommender demo (Low / Moderate / High)
python scripts/recommender.py
```

## Key Methodology & Data Quality Notes

- **Trading-day annualization:** Returns, CAGR, volatility, Sharpe (`Rf = 6.5%`), Sortino, Alpha, and Tracking Error use **252 trading days/year**. 5-year NAV CAGR is intentionally left `NaN` because the NAV history covers **1,150 business days (4.56 trading years)**.
- **Strict leakage prevention:** `02_nav_history_clean.csv` is reindexed on `pd.bdate_range` and forward-filled only (`ffill()`), with zero backward-filling.
- **No silent deletion:** 3 liquid funds in `07_scheme_performance.csv` with extreme source Sharpe (>3.0) / Sortino (>4.0) ratios are retained and flagged; true risk-adjusted ratios are recomputed from daily NAVs.
- **Unit clarity:** Industry-level AUM is reported in **lakh crore INR** (`₹62.74 L Cr` top-10 AMC pool as of Dec 2025; stated industry benchmark `₹81 L Cr`). Scheme-level AUM and monthly inflows are in **crore INR** (`₹31,002 Cr` peak monthly SIP in Dec 2025).
- **Live MFAPI note:** 5 of 6 prompt-specified AMFI codes resolve to different scheme names on `api.mfapi.in` (only `118632` matches Nippon India Large Cap Direct Growth); `live_nav_120503.csv` contains 1 historical non-positive NAV entry (2013-04-07). Both are documented verbatim without altering historical data.
- **Power BI:** `Dashboard/bluestock_mf.pbix` was built in Power BI Desktop `2.145.1602.0` and holds its own copy of the data. To refresh it on another computer, change the CSV folder path under *Transform data > Data source settings*.
- **Data realism:** The supplied NAV and index files behave like simulated series. The Regular and Direct plans of SBI Bluechip have a daily return correlation of -0.007 (expected: close to 1), and NIFTY 50 and NIFTY 100 correlate at -0.05. The formulas are correct for this data, but alpha, beta, tracking error and the rankings are not evidence about the real funds.
