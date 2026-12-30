# Power BI Interactive Dashboard Build Guide
**Bluestock Fintech – Capstone Project I: Mutual Fund Analytics**  
Target file: `Dashboard/bluestock_mf.pbix`  
Theme file: `Dashboard/bluestock_theme.json`  
Prepared source tables: `Dashboard/powerbi_data/*.csv` (generated from `Data/db/bluestock_mf.db`)

> **Status:** built. The finished report is `Dashboard/bluestock_mf.pbix`. This guide records how the model, measures and pages are set up, in case the report has to be rebuilt.

---

## Step 1: Import Theme & Connect Data Sources
1. Open **Power BI Desktop**.
2. Go to **View → Themes → Browse for themes** and select `Dashboard/bluestock_theme.json`.
3. Go to **Home → Get Data → Folder** (or **Text/CSV**), select `Dashboard/powerbi_data/`, and load these **14 tables**:
   - `dim_fund` (40 rows)
   - `dim_date` (1,610 rows)
   - `fact_nav` (46,000 rows)
   - `fact_transactions` (32,778 rows)
   - `fact_performance` (40 rows)
   - `fact_aum` (90 rows)
   - `fact_sip_inflows` (48 rows)
   - `fact_category_inflows` (144 rows)
   - `fact_folio_count` (21 rows)
   - `fact_benchmarks` (8,050 rows)
   - `fact_holdings` (322 rows)
   - `fund_scorecard` (40 rows)
   - `var_cvar_report` (40 rows)
   - `sector_hhi` (34 rows)

   `alpha_beta`, `investor_cohorts` and `sip_continuity` are also in the folder but are not loaded in the report.
4. *(Alternative SQLite connector)* Install the SQLite ODBC driver (64-bit) and connect via **Get Data → ODBC** pointing to `Data/db/bluestock_mf.db`.

---

## Step 2: Star-Schema Model Relationships
In **Model View**, create these **15 active relationships**. Many:1 relationships filter in a single direction; the four 1:1 relationships filter in both directions.

| From Table (Many) | Column | To Table (One) | Column | Cardinality |
|---|---|---|---|---|
| `fact_nav` | `amfi_code` | `dim_fund` | `amfi_code` | Many:1 |
| `fact_nav` | `date` | `dim_date` | `date` | Many:1 |
| `fact_transactions` | `amfi_code` | `dim_fund` | `amfi_code` | Many:1 |
| `fact_transactions` | `transaction_date` | `dim_date` | `date` | Many:1 |
| `fact_performance` | `amfi_code` | `dim_fund` | `amfi_code` | 1:1 |
| `fund_scorecard` | `amfi_code` | `dim_fund` | `amfi_code` | 1:1 |
| `var_cvar_report` | `amfi_code` | `dim_fund` | `amfi_code` | 1:1 |
| `sector_hhi` | `amfi_code` | `dim_fund` | `amfi_code` | 1:1 |
| `fact_holdings` | `amfi_code` | `dim_fund` | `amfi_code` | Many:1 |
| `fact_holdings` | `portfolio_date` | `dim_date` | `date` | Many:1 |
| `fact_aum` | `date` | `dim_date` | `date` | Many:1 |
| `fact_sip_inflows` | `date` | `dim_date` | `date` | Many:1 |
| `fact_category_inflows` | `date` | `dim_date` | `date` | Many:1 |
| `fact_folio_count` | `date` | `dim_date` | `date` | Many:1 |
| `fact_benchmarks` | `date` | `dim_date` | `date` | Many:1 |

Mark `dim_date` as a **Date Table** (**Table tools → Mark as date table → `date`**).

---

## Step 3: Core DAX Measures (Create a `_Measures` Table)

```dax
-- Verified dataset metrics vs stated industry benchmarks
Top10 AMC AUM (L Cr) =
VAR MaxDt = MAX(fact_aum[date])
RETURN CALCULATE(SUM(fact_aum[aum_lakh_crore]), fact_aum[date] = MaxDt)

Latest SIP Inflow (Cr) =
VAR MaxDt = MAX(fact_sip_inflows[date])
RETURN CALCULATE(SUM(fact_sip_inflows[sip_inflow_crore]), fact_sip_inflows[date] = MaxDt)

Latest Total Folios (Cr) =
VAR MaxDt = MAX(fact_folio_count[date])
RETURN CALCULATE(SUM(fact_folio_count[total_folios_crore]), fact_folio_count[date] = MaxDt)

Tracked Schemes = DISTINCTCOUNT(dim_fund[amfi_code])

-- Industry benchmark disclosure cards (stated AMFI project benchmarks)
Benchmark Industry AUM = "₹81.0 L Cr"
Benchmark Total Schemes = "1,908"

-- Investor Analytics
Total Tx Value (Cr) = SUM(fact_transactions[amount_inr]) / 10000000
Avg SIP Amount (INR) =
CALCULATE(AVERAGE(fact_transactions[amount_inr]), fact_transactions[transaction_type] = "SIP")
Total Tx Count = COUNTROWS(fact_transactions)

-- Category & Benchmark Trends
FY25 Net Inflow (Cr) =
CALCULATE(SUM(fact_category_inflows[net_inflow_crore]), dim_date[fiscal_year] = "FY25")
NIFTY 50 Close =
CALCULATE(AVERAGE(fact_benchmarks[close_value]), fact_benchmarks[index_name] = "NIFTY50")
NIFTY 100 Close =
CALCULATE(AVERAGE(fact_benchmarks[close_value]), fact_benchmarks[index_name] = "NIFTY100")

-- Performance
Avg Sharpe = AVERAGE(fund_scorecard[sharpe_ratio])
Avg Composite Score = AVERAGE(fund_scorecard[composite_score])
```

---

## Step 4: Four Required Dashboard Pages + Drill-Through Page

Every page has a title header with the Bluestock logo (`Dashboard/bluestock_logo.png`) on the right, and **at least 2 functional slicers**. The hidden drill-through page has no logo.

### Page 1: Industry Overview
- **KPI Cards (4):**
  1. Industry AUM: `₹81.0 L Cr` (stated benchmark; footnote: Top-10 AMC dataset = `₹62.74 L Cr` as of Dec 2025)
  2. Latest SIP Inflow: `[Latest SIP Inflow (Cr)]` → `₹31,002 Cr` (Dec 2025 verified peak)
  3. Total Folios: `[Latest Total Folios (Cr)]` → `26.12 Cr` (Dec 2025 verified)
  4. Total Schemes: `1,908` (stated benchmark; footnote: `40` tracked schemes in DB)
- **Visuals:**
  - Line chart: `dim_date[date]` vs `SUM(fact_aum[aum_lakh_crore])` (2022–2025 trend)
  - Clustered bar chart: `fact_aum[fund_house]` vs `[Top10 AMC AUM (L Cr)]`
- **Slicers (2):** `dim_date[year]`, `fact_aum[fund_house]`

### Page 2: Fund Performance
- **Visuals:**
  - Scatter/Bubble chart: X = `fund_scorecard[cagr_3yr_pct]`, Y = `fund_scorecard[ann_volatility_pct]`, Bubble Size = `fund_scorecard[aum_crore]`, Legend = `dim_fund[sub_category]`, Tooltips = `sharpe_ratio`, `alpha_ann_pct`, `expense_ratio_pct`, `max_drawdown_pct`
  - Sortable Scorecard Table: `overall_rank`, `scheme_name`, `fund_house`, `plan`, `cagr_3yr_pct`, `sharpe_ratio`, `alpha_ann_pct`, `expense_ratio_pct`, `max_drawdown_pct`, `composite_score` (enable **drill-through** to *Fund NAV Detail*)
  - Line chart: `dim_date[date]` vs `AVERAGE(fact_nav[nav])` and `[NIFTY 100 Close]` (secondary axis)
- **Slicers (3):** `dim_fund[fund_house]`, `dim_fund[category]`, `dim_fund[plan]`

### Page 3: Investor Analytics
- **Visuals:**
  - Horizontal bar chart: `fact_transactions[state]` vs `[Total Tx Value (Cr)]`
  - Donut chart: `fact_transactions[transaction_type]` vs `[Total Tx Value (Cr)]` (SIP / Lumpsum / Redemption)
  - Clustered bar chart: `fact_transactions[age_group]` vs `[Avg SIP Amount (INR)]`
  - Line chart: `dim_date[year_month]` vs `[Total Tx Count]`
- **Slicers (3):** `fact_transactions[state]`, `fact_transactions[age_group]`, `fact_transactions[city_tier]`

### Page 4: SIP and Market Trends
- **Visuals:**
  - Line & Clustered Column (Dual-Axis): X = `dim_date[year_month]`, Column = `SUM(fact_sip_inflows[sip_inflow_crore])`, Line = `[NIFTY 50 Close]` (filter 2022–2025)
  - Matrix (Conditional Heatmap): Rows = `fact_category_inflows[category]`, Columns = `fact_category_inflows[month]`, Values = `SUM(net_inflow_crore)`, Background color scale diverging Red → Yellow → Green
  - Bar chart: Top 5 categories by `[FY25 Net Inflow (Cr)]` (Visual filter: Top N = 5)
- **Slicers (2):** `dim_date[year]`, `fact_category_inflows[category]`

### Drill-Through Page: Fund NAV Detail (Hidden Page)
- Drag `dim_fund[amfi_code]` and `dim_fund[scheme_name]` into **Drill through filters**.
- Visuals: Card KPIs (`cagr_3yr_pct`, `sharpe_ratio`, `max_drawdown_pct`, `expense_ratio_pct`, `composite_score`), daily NAV line chart (`fact_nav`), and equity holdings table (`fact_holdings`).

---

## Step 5: Export Deliverables
1. Save as **`Dashboard/bluestock_mf.pbix`**.
2. Export **File → Export → Export to PDF** → save as **`Reports/Dashboard.pdf`**.
3. Capture PNG screenshots of Pages 1–4 and save under **`Reports/`** (`Page_1_Industry_Overview.png`, `Page_2_Fund_Performance.png`, `Page_3_Investor_Analytics.png`, `Page_4_SIP_Market_Trends.png`).
