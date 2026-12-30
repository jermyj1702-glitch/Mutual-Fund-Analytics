-- ============================================================================
-- Bluestock Fintech - Capstone Project I: Mutual Fund Analytics
-- 10 Analytical SQL Queries (SQLite)
-- Database: Data/db/bluestock_mf.db
-- ============================================================================

-- Q1 [MANDATORY]: Top 5 Funds by Scheme-Level AUM (in Crore)
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.sub_category,
    f.plan,
    ROUND(p.aum_crore, 2) AS aum_crore,
    ROUND(p.return_3yr_pct, 2) AS return_3yr_pct,
    p.morningstar_rating
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- Q2 [MANDATORY]: Average NAV per Month (Across All 40 Schemes)
SELECT
    d.year_month,
    COUNT(DISTINCT n.amfi_code) AS active_schemes,
    COUNT(*) AS nav_observations,
    ROUND(AVG(n.nav), 2) AS avg_nav,
    ROUND(MIN(n.nav), 2) AS min_nav,
    ROUND(MAX(n.nav), 2) AS max_nav
FROM fact_nav n
JOIN dim_date d ON n.date = d.date
GROUP BY d.year_month
ORDER BY d.year_month;

-- Q3 [MANDATORY]: SIP Inflow Year-over-Year (YoY) Growth (Industry Monthly Series)
SELECT
    curr.month,
    ROUND(curr.sip_inflow_crore, 2) AS sip_inflow_crore,
    ROUND(prev.sip_inflow_crore, 2) AS prev_year_sip_crore,
    ROUND(
        (curr.sip_inflow_crore - prev.sip_inflow_crore) * 100.0 / prev.sip_inflow_crore,
        2
    ) AS calculated_yoy_growth_pct,
    curr.yoy_growth_pct AS source_yoy_growth_pct
FROM fact_sip_inflows curr
LEFT JOIN fact_sip_inflows prev
    ON CAST(SUBSTR(curr.month, 1, 4) AS INTEGER) - 1 = CAST(SUBSTR(prev.month, 1, 4) AS INTEGER)
   AND SUBSTR(curr.month, 6, 2) = SUBSTR(prev.month, 6, 2)
ORDER BY curr.month;

-- Q4 [MANDATORY]: Investor Transactions Grouped by State
SELECT
    state,
    COUNT(*) AS total_transactions,
    COUNT(DISTINCT investor_id) AS unique_investors,
    ROUND(SUM(amount_inr) / 1e7, 2) AS total_amount_crore,
    ROUND(AVG(amount_inr), 2) AS avg_transaction_inr,
    ROUND(SUM(CASE WHEN transaction_type = 'SIP' THEN amount_inr ELSE 0 END) / 1e7, 2) AS sip_amount_crore,
    ROUND(SUM(CASE WHEN transaction_type = 'Lumpsum' THEN amount_inr ELSE 0 END) / 1e7, 2) AS lumpsum_amount_crore,
    ROUND(SUM(CASE WHEN transaction_type = 'Redemption' THEN amount_inr ELSE 0 END) / 1e7, 2) AS redemption_amount_crore
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_crore DESC;

-- Q5 [MANDATORY]: Funds with Expense Ratio Below 1.0%
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.category,
    f.sub_category,
    f.plan,
    ROUND(f.expense_ratio_pct, 2) AS expense_ratio_pct,
    ROUND(p.return_3yr_pct, 2) AS return_3yr_pct,
    ROUND(p.aum_crore, 2) AS aum_crore
FROM dim_fund f
JOIN fact_performance p ON f.amfi_code = p.amfi_code
WHERE f.expense_ratio_pct < 1.0
ORDER BY f.expense_ratio_pct ASC, p.return_3yr_pct DESC;

-- Q6 [ADDITIONAL]: AMC Market Share & AUM Growth (First vs Latest Reporting Date)
WITH bounds AS (
    SELECT MIN(date) AS min_date, MAX(date) AS max_date FROM fact_aum
),
totals AS (
    SELECT SUM(a.aum_lakh_crore) AS latest_total_lc
    FROM fact_aum a
    JOIN bounds b ON a.date = b.max_date
)
SELECT
    latest.fund_house,
    ROUND(first_dt.aum_lakh_crore, 2) AS aum_start_lakh_cr,
    ROUND(latest.aum_lakh_crore, 2) AS aum_latest_lakh_cr,
    ROUND((latest.aum_lakh_crore - first_dt.aum_lakh_crore) * 100.0 / first_dt.aum_lakh_crore, 2) AS growth_pct,
    ROUND(latest.aum_lakh_crore * 100.0 / t.latest_total_lc, 2) AS market_share_top10_pct,
    latest.num_schemes
FROM fact_aum latest
JOIN bounds b ON latest.date = b.max_date
JOIN fact_aum first_dt ON latest.fund_house = first_dt.fund_house AND first_dt.date = b.min_date
CROSS JOIN totals t
ORDER BY latest.aum_lakh_crore DESC;

-- Q7 [ADDITIONAL]: Net Category Inflows Summary for FY25 (Apr 2024 - Mar 2025)
SELECT
    category,
    COUNT(*) AS months_reported,
    ROUND(SUM(net_inflow_crore), 2) AS total_fy25_net_inflow_cr,
    ROUND(AVG(net_inflow_crore), 2) AS avg_monthly_inflow_cr,
    ROUND(MIN(net_inflow_crore), 2) AS min_monthly_inflow_cr,
    ROUND(MAX(net_inflow_crore), 2) AS max_monthly_inflow_cr
FROM fact_category_inflows
WHERE month BETWEEN '2024-04' AND '2025-03'
GROUP BY category
ORDER BY total_fy25_net_inflow_cr DESC;

-- Q8 [ADDITIONAL]: T30 vs B30 City Tier Investor Behavior & SIP Share
SELECT
    city_tier,
    COUNT(*) AS tx_count,
    COUNT(DISTINCT investor_id) AS unique_investors,
    ROUND(SUM(amount_inr) / 1e7, 2) AS total_amount_crore,
    ROUND(AVG(CASE WHEN transaction_type = 'SIP' THEN amount_inr END), 2) AS avg_sip_inr,
    ROUND(AVG(annual_income_lakh), 2) AS avg_income_lakh,
    ROUND(100.0 * SUM(CASE WHEN kyc_status = 'Verified' THEN 1 ELSE 0 END) / COUNT(*), 2) AS kyc_verified_pct
FROM fact_transactions
GROUP BY city_tier
ORDER BY total_amount_crore DESC;

-- Q9 [ADDITIONAL]: Direct vs Regular Plan Comparison by Sub-Category
SELECT
    f.sub_category,
    f.plan,
    COUNT(*) AS scheme_count,
    ROUND(AVG(f.expense_ratio_pct), 2) AS avg_expense_ratio_pct,
    ROUND(AVG(p.return_3yr_pct), 2) AS avg_return_3yr_pct,
    ROUND(AVG(p.alpha), 2) AS avg_alpha,
    ROUND(AVG(p.max_drawdown_pct), 2) AS avg_max_drawdown_pct
FROM dim_fund f
JOIN fact_performance p ON f.amfi_code = p.amfi_code
GROUP BY f.sub_category, f.plan
ORDER BY f.sub_category, f.plan;

-- Q10 [ADDITIONAL]: Equity Portfolio Sector Exposure & Concentration (Weighted Average)
SELECT
    h.sector,
    COUNT(*) AS holding_lines,
    COUNT(DISTINCT h.amfi_code) AS funds_holding_sector,
    ROUND(SUM(h.market_value_cr), 2) AS total_market_value_cr,
    ROUND(SUM(h.weight_pct) / (SELECT COUNT(DISTINCT amfi_code) FROM fact_holdings), 2) AS avg_portfolio_weight_pct
FROM fact_holdings h
JOIN dim_fund f ON h.amfi_code = f.amfi_code
WHERE f.category = 'Equity'
GROUP BY h.sector
ORDER BY avg_portfolio_weight_pct DESC;
