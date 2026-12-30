# Data Dictionary — Bluestock Mutual Fund Analytics

Database: `Data/db/bluestock_mf.db` (SQLite, Star Schema defined in `SQL/schema.sql`)  
Processed CSVs: `Data/Processed/*_clean.csv`  
Raw Source CSVs: `Data/Raw/[0-9][0-9]_*.csv` and `Data/Raw/live_nav_*.csv`

> **Unit Convention:** Industry-level AUM (`fact_aum.aum_lakh_crore`, `fact_sip_inflows.sip_aum_lakh_crore`) is reported in **lakh crore INR** (1 lakh crore = 100,000 crore = ₹1 trillion). Scheme-level AUM (`fact_performance.aum_crore`) and monthly inflows (`sip_inflow_crore`, `net_inflow_crore`) are reported in **crore INR**. Investor transaction amounts (`amount_inr`) are in **INR**.

---

## 1. Dimension Tables

### `dim_fund` (Source: `01_fund_master.csv` → `01_fund_master_clean.csv`)
| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | **PK** | Unique AMFI scheme code identifier (40 schemes). |
| `fund_house` | TEXT | NOT NULL | Asset Management Company (AMC) name (10 AMCs). |
| `scheme_name` | TEXT | NOT NULL | Full mutual fund scheme name including plan and option. |
| `category` | TEXT | NOT NULL | Broad asset class (`Equity` or `Debt`). |
| `sub_category` | TEXT | NOT NULL | SEBI sub-category (`Large Cap`, `Mid Cap`, `Small Cap`, `Flexi Cap`, `Liquid`, `Gilt`, etc.). |
| `plan` | TEXT | CHECK (`Direct`, `Regular`) | Distribution plan type (`Direct` = no distributor commission). |
| `launch_date` | TEXT | NOT NULL | Scheme inception date (`YYYY-MM-DD`). |
| `benchmark` | TEXT | NOT NULL | Official benchmark index string (e.g., `NIFTY 100 TRI`). |
| `expense_ratio_pct` | REAL | CHECK (0.1–2.5) | Total Expense Ratio (TER) as annual % of AUM. |
| `exit_load_pct` | REAL | CHECK (≥ 0) | Early redemption exit load percentage. |
| `min_sip_amount_inr` | INTEGER | CHECK (> 0) | Minimum SIP installment amount in INR. |
| `min_lumpsum_inr` | INTEGER | CHECK (> 0) | Minimum lumpsum investment amount in INR. |
| `fund_manager` | TEXT | NOT NULL | Lead fund manager name. |
| `risk_category` | TEXT | NOT NULL | Fund risk label (`Low`, `Moderate`, `Moderately High`, `High`, `Very High`). |
| `sebi_category_code` | TEXT | NOT NULL | Internal SEBI category code (e.g., `EC01`, `DC02`). |

### `dim_date` (Generated calendar dimension across all dataset dates)
| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `date` | TEXT | **PK** | Calendar date in ISO-8601 format (`YYYY-MM-DD`). |
| `year` | INTEGER | NOT NULL | Four-digit calendar year. |
| `quarter` | INTEGER | CHECK (1–4) | Calendar quarter (1–4). |
| `month` | INTEGER | CHECK (1–12) | Calendar month number (1–12). |
| `month_name` | TEXT | NOT NULL | Full English month name. |
| `year_month` | TEXT | NOT NULL | Year-month key (`YYYY-MM`) for monthly aggregations. |
| `day` | INTEGER | CHECK (1–31) | Day of month. |
| `day_of_week` | INTEGER | CHECK (0–6) | Weekday integer (`0` = Monday, `6` = Sunday). |
| `day_name` | TEXT | NOT NULL | Weekday name. |
| `is_weekend` | INTEGER | CHECK (0, 1) | `1` if Saturday/Sunday, else `0`. |
| `fiscal_year` | TEXT | NOT NULL | Indian Financial Year (Apr–Mar), e.g., `FY25` = Apr 2024–Mar 2025. |

---

## 2. Core Star-Schema Fact Tables

### `fact_nav` (Source: `02_nav_history.csv` → `02_nav_history_clean.csv`)
| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | **PK, FK → `dim_fund.amfi_code`** | Mutual fund scheme code. |
| `date` | TEXT | **PK, FK → `dim_date.date`** | Trading / business day (`YYYY-MM-DD`). |
| `nav` | REAL | CHECK (> 0) | Net Asset Value per unit in INR. |
| `is_ffilled` | INTEGER | CHECK (0, 1) | `1` if forward-filled from prior trading day during business-day reindexing (never backfilled). |

### `fact_transactions` (Source: `08_investor_transactions.csv` → `08_investor_transactions_clean.csv`)
| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `transaction_id` | INTEGER | **PK** (AUTOINCREMENT) | Surrogate primary key. |
| `investor_id` | TEXT | NOT NULL | Anonymized investor identifier (`INV000001`–`INV005000`). |
| `transaction_date` | TEXT | **FK → `dim_date.date`** | Transaction execution date (`YYYY-MM-DD`). |
| `amfi_code` | INTEGER | **FK → `dim_fund.amfi_code`** | Target mutual fund scheme code. |
| `transaction_type` | TEXT | CHECK (`SIP`, `Lumpsum`, `Redemption`) | Standardized transaction type. |
| `amount_inr` | REAL | CHECK (> 0) | Transaction value in INR. |
| `state` | TEXT | NOT NULL | Indian state/UT of investor (12 states). |
| `city` | TEXT | NOT NULL | City of investor. |
| `city_tier` | TEXT | CHECK (`T30`, `B30`) | Top 30 cities (`T30`) vs Beyond Top 30 cities (`B30`). |
| `age_group` | TEXT | NOT NULL | Investor age bracket (`18-25`, `26-35`, `36-45`, `46-55`, `56+`). |
| `gender` | TEXT | NOT NULL | Investor gender (`Male`, `Female`). |
| `annual_income_lakh` | REAL | CHECK (≥ 0) | Stated annual income in lakh INR. |
| `payment_mode` | TEXT | NOT NULL | Payment channel (`UPI`, `Mandate`, `Net Banking`, `Cheque`). |
| `kyc_status` | TEXT | CHECK (`Verified`, `Pending`) | KYC compliance status. |
| `is_valid` | INTEGER | CHECK (0, 1) | `1` if record passed all cleaning validation rules. |
| `validation_note` | TEXT | NULLABLE | Description of any validation issue if `is_valid = 0`. |

### `fact_performance` (Source: `07_scheme_performance.csv` → `07_scheme_performance_clean.csv`)
| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | **PK, FK → `dim_fund.amfi_code`** | Mutual fund scheme code (40 schemes). |
| `return_1yr_pct` | REAL | NOT NULL | Source 1-year annualized return (%). |
| `return_3yr_pct` | REAL | NOT NULL | Source 3-year annualized return (%). |
| `return_5yr_pct` | REAL | NULLABLE | Source 5-year annualized return (%). |
| `benchmark_3yr_pct` | REAL | NOT NULL | Scheme benchmark 3-year annualized return (%). |
| `alpha` | REAL | NOT NULL | Source Jensen's Alpha vs benchmark (%). |
| `beta` | REAL | NOT NULL | Source Beta sensitivity vs benchmark. |
| `sharpe_ratio_source` | REAL | NOT NULL | Source Sharpe ratio (note: liquid funds flagged as >3.0 anomaly). |
| `sortino_ratio_source` | REAL | NOT NULL | Source Sortino ratio (flagged where extreme). |
| `std_dev_ann_pct` | REAL | CHECK (> 0) | Source annualized return standard deviation (%). |
| `max_drawdown_pct` | REAL | CHECK (≤ 0) | Source peak-to-trough maximum drawdown (%). |
| `aum_crore` | REAL | CHECK (> 0) | Scheme-level AUM in crore INR. |
| `expense_ratio_pct` | REAL | CHECK (0.1–2.5) | Scheme Total Expense Ratio (%). |
| `morningstar_rating` | INTEGER | CHECK (1–5) | Star rating (1–5). |
| `risk_grade` | TEXT | NOT NULL | Risk grade (`Low`, `Moderate`, `Moderately High`, `High`, `Very High`). |
| `expense_ratio_flag` | INTEGER | DEFAULT 0 | `1` if expense ratio outside `[0.1%, 2.5%]`. |
| `sharpe_anomaly_flag` | INTEGER | DEFAULT 0 | `1` if source `sharpe_ratio > 3.0` (retained, not deleted). |
| `sortino_anomaly_flag` | INTEGER | DEFAULT 0 | `1` if source `sortino_ratio > 4.0` (retained, not deleted). |
| `data_quality_note` | TEXT | NULLABLE | Audit note explaining any flagged anomalies. |

### `fact_aum` (Source: `03_aum_by_fund_house.csv` → `03_aum_by_fund_house_clean.csv`)
| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `date` | TEXT | **PK, FK → `dim_date.date`** | Reporting quarter/period-end date. |
| `fund_house` | TEXT | **PK** | Asset Management Company name (10 AMCs). |
| `aum_lakh_crore` | REAL | CHECK (≥ 0) | AMC total AUM in lakh crore INR. |
| `aum_crore` | REAL | CHECK (≥ 0) | AMC total AUM in crore INR. |
| `num_schemes` | INTEGER | CHECK (≥ 0) | Total number of schemes managed by the AMC. |

---

## 3. Supporting Analytical Tables

### `fact_sip_inflows` (Source: `04_monthly_sip_inflows.csv` → `04_monthly_sip_inflows_clean.csv`)
- `month` (**PK**, `YYYY-MM`), `date` (**FK → `dim_date.date`**), `sip_inflow_crore` (monthly SIP inflow in crore INR), `active_sip_accounts_crore`, `new_sip_accounts_lakh`, `sip_aum_lakh_crore`, `yoy_growth_pct` (12 expected nulls in 2022), `yoy_growth_recomputed_pct`.

### `fact_category_inflows` (Source: `05_category_inflows.csv` → `05_category_inflows_clean.csv`)
- `month` (**PK**, `YYYY-MM`), `category` (**PK**), `date` (**FK → `dim_date.date`**), `net_inflow_crore` (FY25 monthly net inflow by category in crore INR).

### `fact_folio_count` (Source: `06_industry_folio_count.csv` → `06_industry_folio_count_clean.csv`)
- `month` (**PK**, `YYYY-MM`), `date` (**FK → `dim_date.date`**), `total_folios_crore`, `equity_folios_crore`, `debt_folios_crore`, `hybrid_folios_crore`, `others_folios_crore`.

### `fact_holdings` (Source: `09_portfolio_holdings.csv` → `09_portfolio_holdings_clean.csv`)
- `holding_id` (**PK** AUTOINCREMENT), `amfi_code` (**FK → `dim_fund.amfi_code`**), `stock_symbol`, `stock_name`, `sector`, `weight_pct` (% portfolio weight), `market_value_cr` (crore INR), `current_price_inr`, `portfolio_date` (**FK → `dim_date.date`**).

### `fact_benchmarks` (Source: `10_benchmark_indices.csv` → `10_benchmark_indices_clean.csv`)
- `date` (**PK, FK → `dim_date.date`**), `index_name` (**PK**; `NIFTY50`, `NIFTY100`, `NIFTY_MIDCAP150`, `BSE_SMALLCAP`, `NIFTY500`, `CRISIL_LIQUID`, `CRISIL_GILT`), `close_value`.

---

## 4. Analytical Output CSVs (Phases 5 & 6)
- `Data/Processed/fund_scorecard.csv` — 40-fund composite scorecard (0–100) using `NAV`-derived CAGR, Sharpe, Sortino, Alpha, Beta, Max Drawdown, and Expense Ratio.
- `Data/Processed/alpha_beta.csv` — Regression alpha, daily alpha, annualized alpha, beta, R², p-value, and tracking error vs `NIFTY100` (and `NIFTY50`).
- `Data/Processed/var_cvar_report.csv` — 95% Historical VaR and CVaR (both return-threshold and positive-loss conventions) for all 40 schemes.
- `Data/Processed/sector_hhi.csv` — Herfindahl-Hirschman Index (HHI) sector concentration across all 34 equity funds.
- `Data/Processed/investor_cohorts.csv` — Investor cohort analysis by first transaction year.
- `Data/Processed/sip_continuity.csv` — SIP continuity gap analysis flagging investors with ≥6 SIPs and avg gap >35 days.
