# Final Project Audit

Bluestock Fintech, Capstone Project I: Mutual Fund Analytics. Audited 30 December 2026. Updated the same day after the official logo was added.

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
| Power BI dashboard | COMPLETED AND VERIFIED | 14 tables, 15 active relationships. Logo on all four pages. All 10 slicers, cross-filtering on all four pages and drill-through tested in the final saved file (see Logo update). PDF and 4 page images exported again | `Dashboard/bluestock_mf.pbix`, `Reports/Dashboard.pdf`, `Reports/Page_*.png` |
| Final PDF report | COMPLETED AND VERIFIED | 20 sections, 15 pages; the four dashboard screenshots show the logo. Only pages 13 and 14 changed in the logo update | `Reports/Final_Report.pdf` |
| Presentation | COMPLETED AND VERIFIED | 16 slides; the four dashboard screenshots show the logo. Only slides 13 to 15 changed in the logo update. Every slide rendered in LibreOffice. PowerPoint loads all 16 slides with no repair warning; a sign-in prompt there prevented paging through them | `Reports/Presentation.pptx` |
| ETL pipeline | COMPLETED AND VERIFIED | Run twice in a row with the same row counts, so no duplicate loading; keeps going if MFAPI cannot be reached | `scripts/etl_pipeline.py` |
| GitHub repository | COMPLETED AND VERIFIED | All work, including the logo update, is pushed to `main`. A fresh clone was downloaded and its dashboard, report and presentation match the local files. `*.db` is ignored and has never been committed | branch `main` |

## Next action

None. All required tasks are complete. See Known limits for open points.

## Logo update, 30 December 2026

The official Bluestock logo is in the header of all four dashboard pages: Industry Overview, Fund Performance, Investor Analytics, and SIP and Market Trends. The hidden drill-through page, Fund NAV Detail, has no logo.

**Source:** captured from the header of https://bluestock.in/ and saved as `Dashboard/bluestock_logo.png`. It was not redrawn and its proportions were kept. An earlier logo file in this project was generated in Matplotlib and was not official, so it was not reused.

**Files updated:** `Dashboard/bluestock_mf.pbix`, `Reports/Dashboard.pdf`, `Reports/Page_1_Industry_Overview.png`, `Reports/Page_2_Fund_Performance.png`, `Reports/Page_3_Investor_Analytics.png`, `Reports/Page_4_SIP_Market_Trends.png`, `Reports/Final_Report.pdf`, `Reports/Presentation.pptx` and this audit.

| Check after the logo update | Result |
|---|---|
| Logo on all four pages of the saved PBIX | Verified |
| PBIX saved, closed and reopened | Verified, no errors |
| Page layout compared with the previous version | Verified: one image added per page, no other visible change, data model the same size |
| Dashboard PDF and four page images compared with the previous exports | Verified: only the logo area differs |
| Industry Overview slicers: Year, Fund House | Retested, values match the CSVs |
| Fund Performance slicers: Fund House, Category, Plan | Retested, values match the CSVs |
| Investor Analytics slicers: State, Age Group, City Tier | Retested, values match the CSVs |
| SIP and Market Trends slicers: Year, Fund Category | Retested, values match the CSVs |
| Cross-filtering, one click on each of the four pages | Tested, works |
| Drill-through from the scorecard to Fund NAV Detail | Retested with one fund, works |

Each slicer was tested with one value, not with every value or combination.

## Corrections made during the audit

- Drawdown and sector concentration charts showed 11 bars instead of 12, because the Direct and Regular plans of one fund shared a label and overlapped.
- EDA finding 10 claimed strong co-movement between equity funds while quoting a correlation of -0.01. The finding was rewritten.
- The shaded "2024 correction" now starts on 13 March 2024, the peak of the supplied NIFTY 50 series.
- The AUM chart was titled "Year-End", but the 2022 and 2023 values are from September.
- The most-used fund in the cohort table depended on row order when two funds tied. Ties are now broken by transaction value.
- The report and presentation said the dashboard was not built. Both now include it.

## Known limits

- **Permission to use the logo is not confirmed.** The bluestock.in footer claims copyright and a registered trademark. The home page and terms page, checked on 30 December 2026, do not say whether others may use the logo. The project owner chose to go ahead without waiting for permission. Replace or remove the logo if Bluestock asks.
- **The supplied NAV and index data looks simulated.** The Regular and Direct plans of SBI Bluechip correlate at -0.007, and NIFTY 50 and NIFTY 100 at -0.05. The formulas are verified, but the fund rankings do not describe the real funds.
- **Five of the six AMFI codes in the brief return a different scheme from MFAPI.** For example, 125497 returns SBI Small Cap, not HDFC Top 100. These files are not used in any metric.
- **Five-year CAGR is blank.** The history covers 1,150 business days; 1,260 are needed.
- **Folder names** keep the project's existing spelling (`Notebook`, `Data`, `SQL`) rather than the lower-case names in the brief.
- **Commit messages:** the Day 2 work was committed on 30 December under a different message from the one in the brief. Existing history was not rewritten.
- Optional bonus tasks B1 to B5 were not built.
- Run notebooks 04 and 05 one after the other, not at the same time, because both use the same CSV files.
