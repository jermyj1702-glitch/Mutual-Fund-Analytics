# Final Project Audit

Bluestock Fintech, Capstone Project I: Mutual Fund Analytics. Audited 30 December 2026.

| Task | Status | Verification | File location |
|---|---|---|---|
| Data ingestion | COMPLETED AND VERIFIED | Runs without errors; 10 files profiled, no duplicate rows, 40 of 40 AMFI codes matched to NAV history | `data_ingestion.py`, `Notebook/01_data_ingestion.ipynb` |
| Live NAV fetching | COMPLETED AND VERIFIED | Six saved files checked (3,233 to 3,705 rows each); success, HTTP 500 and empty-response paths tested with stubbed responses. MFAPI was not called again during this audit | `live_nav_fetch.py`, `Data/Raw/live_nav_*.csv` |
| Data cleaning | COMPLETED AND VERIFIED | Re-run gives the same 10 cleaned files; forward fill only | `Data/Processed/`, `Notebook/02_data_cleaning.ipynb` |
| SQLite schema | COMPLETED AND VERIFIED | 11 tables; database and source row counts match; 0 foreign key violations | `SQL/schema.sql`, `Data/db/bluestock_mf.db` |
| SQL queries | COMPLETED AND VERIFIED | All 10 queries run and return rows | `SQL/queries.sql` |
| EDA | COMPLETED AND VERIFIED | Notebook runs; 16 EDA charts; 10 findings in Markdown, each matched to a computed value | `Notebook/03_eda_analysis.ipynb`, `Reports/charts/` |
| Performance analytics | COMPLETED AND VERIFIED | CAGR, Sharpe, Sortino, beta, drawdown, tracking error and score recomputed separately for all 40 funds; differences are rounding only | `Notebook/04_performance_analytics.ipynb`, `Data/Processed/fund_scorecard.csv`, `alpha_beta.csv` |
| Advanced analytics | COMPLETED AND VERIFIED | VaR and CVaR recomputed separately; cohort, continuity and HHI outputs reproduce; 5 insights in Markdown | `Notebook/05_advanced_analytics.ipynb`, `Data/Processed/var_cvar_report.csv` |
| Fund recommender | COMPLETED AND VERIFIED | Returns three funds each for Low, Moderate and High, with disclaimer | `scripts/recommender.py` |
| Power BI dashboard | COMPLETED AND VERIFIED | Saved file reopened; 14 tables, 15 active relationships, 10 slicers and drill-through tested; PDF and 4 page images exported | `Dashboard/bluestock_mf.pbix`, `Reports/Dashboard.pdf`, `Reports/Page_*.png` |
| Final PDF report | COMPLETED AND VERIFIED | 20 sections, 15 pages, dashboard screenshots included | `Reports/Final_Report.pdf` |
| Presentation | COMPLETED AND VERIFIED | 16 slides, all rendered and checked | `Reports/Presentation.pptx` |
| ETL pipeline | COMPLETED AND VERIFIED | Run twice in a row with the same row counts, so no duplicate loading; keeps going if MFAPI cannot be reached | `scripts/etl_pipeline.py` |
| GitHub repository | INCOMPLETE | Work is committed locally; `*.db` is ignored and has never been committed. The commits still have to be pushed | branch `main` |

## Next action

GitHub: run `git push origin main` from the project folder.

## Corrections made during the audit

- Drawdown and sector concentration charts showed 11 bars instead of 12, because the Direct and Regular plans of one fund shared a label and overlapped.
- EDA finding 10 claimed strong co-movement between equity funds while quoting a correlation of -0.01. The finding was rewritten.
- The shaded "2024 correction" now starts on 13 March 2024, the peak of the supplied NIFTY 50 series.
- The AUM chart was titled "Year-End", but the 2022 and 2023 values are from September.
- The most-used fund in the cohort table depended on row order when two funds tied. Ties are now broken by transaction value.
- The report and presentation said the dashboard was not built. Both now include it.

## Known limits

- **No Bluestock logo.** The brief asks for one on the dashboard. The project owner chose to leave it out.
- **The supplied NAV and index data looks simulated.** The Regular and Direct plans of SBI Bluechip correlate at -0.007, and NIFTY 50 and NIFTY 100 at -0.05. The formulas are verified, but the fund rankings do not describe the real funds.
- **Five of the six AMFI codes in the brief return a different scheme from MFAPI.** For example, 125497 returns SBI Small Cap, not HDFC Top 100. These files are not used in any metric.
- **Five-year CAGR is blank.** The history covers 1,150 business days; 1,260 are needed.
- **Folder names** keep the project's existing spelling (`Notebook`, `Data`, `SQL`) rather than the lower-case names in the brief.
- **Commit messages:** the Day 2 work was committed on 30 December under a different message from the one in the brief. Existing history was not rewritten.
- Optional bonus tasks B1 to B5 were not built.
- Run notebooks 04 and 05 one after the other, not at the same time, because both use the same CSV files.
