-- ============================================================================
-- Bluestock Fintech - Capstone Project I: Mutual Fund Analytics
-- SQLite Star Schema DDL (Data/db/bluestock_mf.db)
-- ============================================================================
PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- DIMENSION TABLES
-- ----------------------------------------------------------------------------

DROP TABLE IF EXISTS fact_holdings;
DROP TABLE IF EXISTS fact_benchmarks;
DROP TABLE IF EXISTS fact_folio_count;
DROP TABLE IF EXISTS fact_category_inflows;
DROP TABLE IF EXISTS fact_sip_inflows;
DROP TABLE IF EXISTS fact_aum;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS dim_fund;
DROP TABLE IF EXISTS dim_date;

CREATE TABLE dim_fund (
    amfi_code           INTEGER PRIMARY KEY,
    fund_house          TEXT    NOT NULL,
    scheme_name         TEXT    NOT NULL,
    category            TEXT    NOT NULL,
    sub_category        TEXT    NOT NULL,
    plan                TEXT    NOT NULL CHECK (plan IN ('Direct', 'Regular')),
    launch_date         TEXT    NOT NULL,
    benchmark           TEXT    NOT NULL,
    expense_ratio_pct   REAL    NOT NULL CHECK (expense_ratio_pct >= 0.1 AND expense_ratio_pct <= 2.5),
    exit_load_pct       REAL    NOT NULL CHECK (exit_load_pct >= 0.0),
    min_sip_amount_inr  INTEGER NOT NULL CHECK (min_sip_amount_inr > 0),
    min_lumpsum_inr     INTEGER NOT NULL CHECK (min_lumpsum_inr > 0),
    fund_manager        TEXT    NOT NULL,
    risk_category       TEXT    NOT NULL,
    sebi_category_code  TEXT    NOT NULL
);

CREATE TABLE dim_date (
    date                TEXT    PRIMARY KEY,   -- ISO-8601 YYYY-MM-DD
    year                INTEGER NOT NULL,
    quarter             INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month               INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name          TEXT    NOT NULL,
    year_month          TEXT    NOT NULL,      -- YYYY-MM
    day                 INTEGER NOT NULL CHECK (day BETWEEN 1 AND 31),
    day_of_week         INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    day_name            TEXT    NOT NULL,
    is_weekend          INTEGER NOT NULL CHECK (is_weekend IN (0, 1)),
    fiscal_year         TEXT    NOT NULL       -- Indian FY (Apr-Mar), e.g., FY25
);

-- ----------------------------------------------------------------------------
-- CORE STAR-SCHEMA FACT TABLES
-- ----------------------------------------------------------------------------

CREATE TABLE fact_nav (
    amfi_code           INTEGER NOT NULL,
    date                TEXT    NOT NULL,
    nav                 REAL    NOT NULL CHECK (nav > 0),
    is_ffilled          INTEGER NOT NULL DEFAULT 0 CHECK (is_ffilled IN (0, 1)),
    PRIMARY KEY (amfi_code, date),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (date)      REFERENCES dim_date(date)
);

CREATE TABLE fact_transactions (
    transaction_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    investor_id         TEXT    NOT NULL,
    transaction_date    TEXT    NOT NULL,
    amfi_code           INTEGER NOT NULL,
    transaction_type    TEXT    NOT NULL CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption')),
    amount_inr          REAL    NOT NULL CHECK (amount_inr > 0),
    state               TEXT    NOT NULL,
    city                TEXT    NOT NULL,
    city_tier           TEXT    NOT NULL CHECK (city_tier IN ('T30', 'B30')),
    age_group           TEXT    NOT NULL,
    gender              TEXT    NOT NULL,
    annual_income_lakh  REAL    NOT NULL CHECK (annual_income_lakh >= 0),
    payment_mode        TEXT    NOT NULL,
    kyc_status          TEXT    NOT NULL CHECK (kyc_status IN ('Verified', 'Pending')),
    is_valid            INTEGER NOT NULL DEFAULT 1 CHECK (is_valid IN (0, 1)),
    validation_note     TEXT,
    FOREIGN KEY (amfi_code)        REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (transaction_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_performance (
    amfi_code            INTEGER PRIMARY KEY,
    return_1yr_pct       REAL    NOT NULL,
    return_3yr_pct       REAL    NOT NULL,
    return_5yr_pct       REAL,
    benchmark_3yr_pct    REAL    NOT NULL,
    alpha                REAL    NOT NULL,
    beta                 REAL    NOT NULL,
    sharpe_ratio_source  REAL    NOT NULL,
    sortino_ratio_source REAL    NOT NULL,
    std_dev_ann_pct      REAL    NOT NULL CHECK (std_dev_ann_pct > 0),
    max_drawdown_pct     REAL    NOT NULL CHECK (max_drawdown_pct <= 0),
    aum_crore            REAL    NOT NULL CHECK (aum_crore > 0),
    expense_ratio_pct    REAL    NOT NULL CHECK (expense_ratio_pct >= 0.1 AND expense_ratio_pct <= 2.5),
    morningstar_rating   INTEGER CHECK (morningstar_rating BETWEEN 1 AND 5),
    risk_grade           TEXT    NOT NULL,
    expense_ratio_flag   INTEGER NOT NULL DEFAULT 0,
    sharpe_anomaly_flag  INTEGER NOT NULL DEFAULT 0,
    sortino_anomaly_flag INTEGER NOT NULL DEFAULT 0,
    data_quality_note    TEXT,
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code)
);

CREATE TABLE fact_aum (
    date                TEXT    NOT NULL,
    fund_house          TEXT    NOT NULL,
    aum_lakh_crore      REAL    NOT NULL CHECK (aum_lakh_crore >= 0),
    aum_crore           REAL    NOT NULL CHECK (aum_crore >= 0),
    num_schemes         INTEGER NOT NULL CHECK (num_schemes >= 0),
    PRIMARY KEY (date, fund_house),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

-- ----------------------------------------------------------------------------
-- SUPPORTING ANALYTICAL FACT TABLES (REMAINING 5 DATASETS)
-- ----------------------------------------------------------------------------

CREATE TABLE fact_sip_inflows (
    month                     TEXT    PRIMARY KEY,   -- YYYY-MM
    date                      TEXT    NOT NULL,      -- YYYY-MM-01
    sip_inflow_crore          REAL    NOT NULL CHECK (sip_inflow_crore >= 0),
    active_sip_accounts_crore REAL    NOT NULL CHECK (active_sip_accounts_crore >= 0),
    new_sip_accounts_lakh     REAL    NOT NULL CHECK (new_sip_accounts_lakh >= 0),
    sip_aum_lakh_crore        REAL    NOT NULL CHECK (sip_aum_lakh_crore >= 0),
    yoy_growth_pct            REAL,
    yoy_growth_recomputed_pct REAL,
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

CREATE TABLE fact_category_inflows (
    month               TEXT    NOT NULL,   -- YYYY-MM
    date                TEXT    NOT NULL,   -- YYYY-MM-01
    category            TEXT    NOT NULL,
    net_inflow_crore    REAL    NOT NULL,
    PRIMARY KEY (month, category),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

CREATE TABLE fact_folio_count (
    month               TEXT    PRIMARY KEY,   -- YYYY-MM
    date                TEXT    NOT NULL,      -- YYYY-MM-01
    total_folios_crore  REAL    NOT NULL CHECK (total_folios_crore >= 0),
    equity_folios_crore REAL    NOT NULL CHECK (equity_folios_crore >= 0),
    debt_folios_crore   REAL    NOT NULL CHECK (debt_folios_crore >= 0),
    hybrid_folios_crore REAL    NOT NULL CHECK (hybrid_folios_crore >= 0),
    others_folios_crore REAL    NOT NULL CHECK (others_folios_crore >= 0),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

CREATE TABLE fact_holdings (
    holding_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    amfi_code           INTEGER NOT NULL,
    stock_symbol        TEXT    NOT NULL,
    stock_name          TEXT    NOT NULL,
    sector              TEXT    NOT NULL,
    weight_pct          REAL    NOT NULL CHECK (weight_pct > 0 AND weight_pct <= 100),
    market_value_cr     REAL    NOT NULL CHECK (market_value_cr >= 0),
    current_price_inr   REAL    NOT NULL CHECK (current_price_inr > 0),
    portfolio_date      TEXT    NOT NULL,
    FOREIGN KEY (amfi_code)      REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (portfolio_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_benchmarks (
    date                TEXT    NOT NULL,
    index_name          TEXT    NOT NULL,
    close_value         REAL    NOT NULL CHECK (close_value > 0),
    PRIMARY KEY (date, index_name),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

-- ----------------------------------------------------------------------------
-- INDEXES FOR ANALYTICAL QUERY PERFORMANCE
-- ----------------------------------------------------------------------------
CREATE INDEX idx_fact_nav_date           ON fact_nav(date);
CREATE INDEX idx_fact_tx_amfi_date       ON fact_transactions(amfi_code, transaction_date);
CREATE INDEX idx_fact_tx_investor_date   ON fact_transactions(investor_id, transaction_date);
CREATE INDEX idx_fact_tx_state           ON fact_transactions(state);
CREATE INDEX idx_fact_tx_type            ON fact_transactions(transaction_type);
CREATE INDEX idx_fact_holdings_amfi      ON fact_holdings(amfi_code);
CREATE INDEX idx_fact_holdings_sector    ON fact_holdings(sector);
CREATE INDEX idx_fact_benchmarks_index   ON fact_benchmarks(index_name);
