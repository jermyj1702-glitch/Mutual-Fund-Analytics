"""Automated, idempotent ETL pipeline for Bluestock Mutual Fund Analytics.

Integrates:
1. Optional live NAV extraction from MFAPI (never overwrites historical raw datasets).
2. Data cleaning and validation for all 10 original raw CSV datasets.
3. Star-schema SQLite creation (SQL/schema.sql) and loading via SQLAlchemy + pandas.to_sql.
4. Row-count reconciliation, foreign-key orphan checks, and SQL analytical query validation.
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, event, text

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "Data" / "Raw"
PROCESSED_DIR = ROOT_DIR / "Data" / "Processed"
DB_DIR = ROOT_DIR / "Data" / "db"
DB_PATH = DB_DIR / "bluestock_mf.db"
SCHEMA_PATH = ROOT_DIR / "SQL" / "schema.sql"
QUERIES_PATH = ROOT_DIR / "SQL" / "queries.sql"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
LOGGER = logging.getLogger("bluestock_etl")


def clean_fund_master(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    df = pd.read_csv(raw_dir / "01_fund_master.csv")
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="raise").astype("int64")
    for col in [
        "fund_house",
        "scheme_name",
        "category",
        "sub_category",
        "plan",
        "benchmark",
        "fund_manager",
        "risk_category",
        "sebi_category_code",
    ]:
        df[col] = df[col].astype(str).str.strip()
    df["launch_date"] = pd.to_datetime(df["launch_date"], errors="raise").dt.strftime("%Y-%m-%d")
    df["expense_ratio_pct"] = pd.to_numeric(df["expense_ratio_pct"], errors="raise")
    df["exit_load_pct"] = pd.to_numeric(df["exit_load_pct"], errors="raise")
    df["min_sip_amount"] = pd.to_numeric(df["min_sip_amount"], errors="raise").astype("int64")
    df["min_lumpsum_amount"] = pd.to_numeric(df["min_lumpsum_amount"], errors="raise").astype("int64")
    df = df.drop_duplicates(subset=["amfi_code"]).sort_values("amfi_code").reset_index(drop=True)
    assert df["expense_ratio_pct"].between(0.1, 2.5).all(), "Expense ratio out of [0.1, 2.5] in fund_master"
    assert df["plan"].isin(["Direct", "Regular"]).all(), "Unexpected plan value in fund_master"
    LOGGER.info("Cleaned 01_fund_master: %d rows", len(df))
    return df


def clean_nav_history(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Sort by (amfi_code, date), reindex onto business days, forward-fill ONLY (no bfill)."""
    df = pd.read_csv(raw_dir / "02_nav_history.csv")
    initial_rows = len(df)
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="raise").astype("int64")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")

    bad_rows = int((df["date"].isna() | df["nav"].isna() | (df["nav"] <= 0)).sum())
    if bad_rows:
        LOGGER.warning("Dropping %d invalid (missing date or nav<=0) rows from nav_history", bad_rows)
        df = df.loc[df["date"].notna() & df["nav"].gt(0)].copy()

    df = df.sort_values(["amfi_code", "date"]).drop_duplicates(subset=["amfi_code", "date"], keep="last")
    dups_dropped = initial_rows - bad_rows - len(df)

    # Reindex each fund onto the common business-day calendar (Mon-Fri) and forward-fill ONLY
    all_bdays = pd.bdate_range(df["date"].min(), df["date"].max())
    frames: list[pd.DataFrame] = []
    total_ffilled = 0
    for code, grp in df.groupby("amfi_code", sort=True):
        s = grp.set_index("date")["nav"].reindex(all_bdays)
        is_ffilled = s.isna()
        s = s.ffill()  # Strict forward fill — NO bfill() to prevent future data leakage
        # Drop any leading NaNs before scheme inception (if present)
        valid_mask = s.notna()
        s = s.loc[valid_mask]
        is_ffilled = is_ffilled.loc[valid_mask]
        total_ffilled += int(is_ffilled.sum())
        frames.append(
            pd.DataFrame(
                {
                    "amfi_code": code,
                    "date": s.index.strftime("%Y-%m-%d"),
                    "nav": s.values.astype("float64"),
                    "is_ffilled": is_ffilled.astype("int64").values,
                }
            )
        )

    out = pd.concat(frames, ignore_index=True)
    assert (out["nav"] > 0).all(), "Non-positive NAV remains after cleaning"
    assert out.duplicated(subset=["amfi_code", "date"]).sum() == 0, "Duplicate NAV keys remain"
    LOGGER.info(
        "Cleaned 02_nav_history: %d rows (dups_dropped=%d, bday_ffilled=%d)",
        len(out),
        dups_dropped,
        total_ffilled,
    )
    return out


def clean_aum_by_fund_house(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    df = pd.read_csv(raw_dir / "03_aum_by_fund_house.csv")
    df["date"] = pd.to_datetime(df["date"], errors="raise").dt.strftime("%Y-%m-%d")
    df["fund_house"] = df["fund_house"].astype(str).str.strip()
    df["aum_lakh_crore"] = pd.to_numeric(df["aum_lakh_crore"], errors="raise")
    df["aum_crore"] = pd.to_numeric(df["aum_crore"], errors="raise")
    df["num_schemes"] = pd.to_numeric(df["num_schemes"], errors="raise").astype("int64")
    df = df.drop_duplicates(subset=["date", "fund_house"]).sort_values(["date", "fund_house"]).reset_index(drop=True)
    assert (df["aum_lakh_crore"] >= 0).all() and (df["aum_crore"] >= 0).all()
    LOGGER.info("Cleaned 03_aum_by_fund_house: %d rows", len(df))
    return df


def clean_monthly_sip_inflows(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    df = pd.read_csv(raw_dir / "04_monthly_sip_inflows.csv")
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m", errors="raise").dt.strftime("%Y-%m")
    for col in [
        "sip_inflow_crore",
        "active_sip_accounts_crore",
        "new_sip_accounts_lakh",
        "sip_aum_lakh_crore",
        "yoy_growth_pct",
    ]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.drop_duplicates(subset=["month"]).sort_values("month").reset_index(drop=True)
    df["yoy_growth_recomputed_pct"] = (df["sip_inflow_crore"].pct_change(12) * 100.0).round(2)
    LOGGER.info(
        "Cleaned 04_monthly_sip_inflows: %d rows (expected 2022 YoY nulls=%d)",
        len(df),
        int(df["yoy_growth_pct"].isna().sum()),
    )
    return df


def clean_category_inflows(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    df = pd.read_csv(raw_dir / "05_category_inflows.csv")
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m", errors="raise").dt.strftime("%Y-%m")
    df["category"] = df["category"].astype(str).str.strip()
    df["net_inflow_crore"] = pd.to_numeric(df["net_inflow_crore"], errors="raise")
    df = df.drop_duplicates(subset=["month", "category"]).sort_values(["month", "category"]).reset_index(drop=True)
    LOGGER.info("Cleaned 05_category_inflows: %d rows", len(df))
    return df


def clean_industry_folio_count(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    df = pd.read_csv(raw_dir / "06_industry_folio_count.csv")
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m", errors="raise").dt.strftime("%Y-%m")
    for col in [
        "total_folios_crore",
        "equity_folios_crore",
        "debt_folios_crore",
        "hybrid_folios_crore",
        "others_folios_crore",
    ]:
        df[col] = pd.to_numeric(df[col], errors="raise")
    df = df.drop_duplicates(subset=["month"]).sort_values("month").reset_index(drop=True)
    LOGGER.info("Cleaned 06_industry_folio_count: %d rows", len(df))
    return df


def clean_scheme_performance(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Convert numeric metrics and flag anomalies without deleting suspicious observations."""
    df = pd.read_csv(raw_dir / "07_scheme_performance.csv")
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="raise").astype("int64")
    numeric_cols = [
        "return_1yr_pct",
        "return_3yr_pct",
        "return_5yr_pct",
        "benchmark_3yr_pct",
        "alpha",
        "beta",
        "sharpe_ratio",
        "sortino_ratio",
        "std_dev_ann_pct",
        "max_drawdown_pct",
        "aum_crore",
        "expense_ratio_pct",
        "morningstar_rating",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["scheme_name"] = df["scheme_name"].astype(str).str.strip()
    df["fund_house"] = df["fund_house"].astype(str).str.strip()
    df["category"] = df["category"].astype(str).str.strip()
    df["plan"] = df["plan"].astype(str).str.strip()
    df["risk_grade"] = df["risk_grade"].astype(str).str.strip()

    # Anomaly flags — rows are RETAINED, never silently dropped
    df["expense_ratio_flag"] = (
        (df["expense_ratio_pct"] < 0.1) | (df["expense_ratio_pct"] > 2.5)
    ).astype("int64")
    df["sharpe_anomaly_flag"] = (df["sharpe_ratio"].abs() > 3.0).astype("int64")
    df["sortino_anomaly_flag"] = (df["sortino_ratio"].abs() > 4.0).astype("int64")

    notes = []
    for _, row in df.iterrows():
        parts = []
        if row["expense_ratio_flag"]:
            parts.append("expense_ratio outside [0.1%, 2.5%]")
        if row["sharpe_anomaly_flag"]:
            parts.append("source sharpe_ratio > 3.0 (likely unadjusted for Rf=6.5%)")
        if row["sortino_anomaly_flag"]:
            parts.append("source sortino_ratio > 4.0 (extreme low-vol denominator)")
        notes.append("; ".join(parts) if parts else "")
    df["data_quality_note"] = notes

    df = df.drop_duplicates(subset=["amfi_code"]).sort_values("amfi_code").reset_index(drop=True)
    LOGGER.info(
        "Cleaned 07_scheme_performance: %d rows (expense_flags=%d, sharpe_flags=%d, sortino_flags=%d)",
        len(df),
        int(df["expense_ratio_flag"].sum()),
        int(df["sharpe_anomaly_flag"].sum()),
        int(df["sortino_anomaly_flag"].sum()),
    )
    return df


def clean_investor_transactions(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Standardize transaction_type, dates, KYC enum, and flag invalid transactions."""
    df = pd.read_csv(raw_dir / "08_investor_transactions.csv")
    df["investor_id"] = df["investor_id"].astype(str).str.strip().str.upper()
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("int64")

    # Standardize transaction_type
    tx_map = {
        "sip": "SIP",
        "systematic investment plan": "SIP",
        "lumpsum": "Lumpsum",
        "lump sum": "Lumpsum",
        "redemption": "Redemption",
        "redeem": "Redemption",
    }
    raw_type = df["transaction_type"].astype(str).str.strip()
    df["transaction_type"] = raw_type.str.lower().map(tx_map).fillna(raw_type)

    # Parse mixed date formats robustly to ISO-8601 YYYY-MM-DD
    parsed_dt = pd.to_datetime(df["transaction_date"], errors="coerce", format="mixed")
    df["transaction_date"] = parsed_dt.dt.strftime("%Y-%m-%d")

    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce")
    df["annual_income_lakh"] = pd.to_numeric(df["annual_income_lakh"], errors="coerce")
    for col in ["state", "city", "city_tier", "age_group", "gender", "payment_mode", "kyc_status"]:
        df[col] = df[col].astype(str).str.strip()
    df["kyc_status"] = df["kyc_status"].str.title()

    valid_types = {"SIP", "Lumpsum", "Redemption"}
    valid_kyc = {"Verified", "Pending"}
    valid_tiers = {"T30", "B30"}

    bad_type = ~df["transaction_type"].isin(valid_types)
    bad_amt = df["amount_inr"].isna() | (df["amount_inr"] <= 0)
    bad_dt = parsed_dt.isna()
    bad_kyc = ~df["kyc_status"].isin(valid_kyc)
    bad_tier = ~df["city_tier"].isin(valid_tiers)

    df["is_valid"] = (~(bad_type | bad_amt | bad_dt | bad_kyc | bad_tier)).astype("int64")
    notes = np.full(len(df), "", dtype=object)
    for mask, label in [
        (bad_type, "invalid_transaction_type"),
        (bad_amt, "non_positive_amount"),
        (bad_dt, "invalid_date"),
        (bad_kyc, "invalid_kyc_status"),
        (bad_tier, "invalid_city_tier"),
    ]:
        m = mask.to_numpy()
        notes[m] = np.where(notes[m] == "", label, notes[m] + "; " + label)
    df["validation_note"] = notes

    dup_count = int(df.duplicated().sum())
    if dup_count:
        df = df.drop_duplicates().reset_index(drop=True)
    df = df.sort_values(["transaction_date", "investor_id", "amfi_code"]).reset_index(drop=True)
    LOGGER.info(
        "Cleaned 08_investor_transactions: %d rows (dups_dropped=%d, invalid_flagged=%d)",
        len(df),
        dup_count,
        int((df["is_valid"] == 0).sum()),
    )
    return df


def clean_portfolio_holdings(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    df = pd.read_csv(raw_dir / "09_portfolio_holdings.csv")
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="raise").astype("int64")
    for col in ["stock_symbol", "stock_name", "sector"]:
        df[col] = df[col].astype(str).str.strip()
    for col in ["weight_pct", "market_value_cr", "current_price_inr"]:
        df[col] = pd.to_numeric(df[col], errors="raise")
    df["portfolio_date"] = pd.to_datetime(df["portfolio_date"], errors="raise").dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates().sort_values(["amfi_code", "weight_pct"], ascending=[True, False]).reset_index(drop=True)
    LOGGER.info("Cleaned 09_portfolio_holdings: %d rows", len(df))
    return df


def clean_benchmark_indices(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    df = pd.read_csv(raw_dir / "10_benchmark_indices.csv")
    df["date"] = pd.to_datetime(df["date"], errors="raise")
    df["index_name"] = df["index_name"].astype(str).str.strip()
    df["close_value"] = pd.to_numeric(df["close_value"], errors="raise")
    df = df.sort_values(["index_name", "date"]).drop_duplicates(subset=["date", "index_name"], keep="last")

    all_bdays = pd.bdate_range(df["date"].min(), df["date"].max())
    frames: list[pd.DataFrame] = []
    for idx_name, grp in df.groupby("index_name", sort=True):
        s = grp.set_index("date")["close_value"].reindex(all_bdays).ffill().dropna()
        frames.append(
            pd.DataFrame(
                {
                    "date": s.index.strftime("%Y-%m-%d"),
                    "index_name": idx_name,
                    "close_value": s.values.astype("float64"),
                }
            )
        )
    out = pd.concat(frames, ignore_index=True)
    assert (out["close_value"] > 0).all()
    LOGGER.info("Cleaned 10_benchmark_indices: %d rows", len(out))
    return out


def build_dim_date(cleaned: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Create a complete calendar dimension covering every date referenced across all fact tables."""
    date_sets: list[pd.Series] = [
        pd.to_datetime(cleaned["nav"]["date"]),
        pd.to_datetime(cleaned["tx"]["transaction_date"]),
        pd.to_datetime(cleaned["aum"]["date"]),
        pd.to_datetime(cleaned["holdings"]["portfolio_date"]),
        pd.to_datetime(cleaned["bench"]["date"]),
        pd.to_datetime(cleaned["sip"]["month"] + "-01"),
        pd.to_datetime(cleaned["cat"]["month"] + "-01"),
        pd.to_datetime(cleaned["folio"]["month"] + "-01"),
    ]
    all_dates = pd.concat(date_sets, ignore_index=True)
    full_range = pd.date_range(all_dates.min(), all_dates.max(), freq="D")

    fy_year = np.where(full_range.month >= 4, full_range.year + 1, full_range.year)
    dim_date = pd.DataFrame(
        {
            "date": full_range.strftime("%Y-%m-%d"),
            "year": full_range.year.astype("int64"),
            "quarter": full_range.quarter.astype("int64"),
            "month": full_range.month.astype("int64"),
            "month_name": full_range.strftime("%B"),
            "year_month": full_range.strftime("%Y-%m"),
            "day": full_range.day.astype("int64"),
            "day_of_week": full_range.day_of_week.astype("int64"),
            "day_name": full_range.strftime("%A"),
            "is_weekend": (full_range.day_of_week >= 5).astype("int64"),
            "fiscal_year": [f"FY{str(y)[-2:]}" for y in fy_year],
        }
    )
    LOGGER.info("Built dim_date: %d rows (%s to %s)", len(dim_date), dim_date["date"].min(), dim_date["date"].max())
    return dim_date


def save_processed_csvs(cleaned: dict[str, pd.DataFrame], out_dir: Path = PROCESSED_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    mapping = {
        "master": "01_fund_master_clean.csv",
        "nav": "02_nav_history_clean.csv",
        "aum": "03_aum_by_fund_house_clean.csv",
        "sip": "04_monthly_sip_inflows_clean.csv",
        "cat": "05_category_inflows_clean.csv",
        "folio": "06_industry_folio_count_clean.csv",
        "perf": "07_scheme_performance_clean.csv",
        "tx": "08_investor_transactions_clean.csv",
        "holdings": "09_portfolio_holdings_clean.csv",
        "bench": "10_benchmark_indices_clean.csv",
    }
    for key, filename in mapping.items():
        path = out_dir / filename
        cleaned[key].to_csv(path, index=False)
        LOGGER.info("Saved %s (%d rows)", path.relative_to(ROOT_DIR), len(cleaned[key]))


def _create_sqlite_engine(db_path: Path):
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

    return engine


def load_sqlite_database(
    cleaned: dict[str, pd.DataFrame],
    dim_date: pd.DataFrame,
    db_path: Path = DB_PATH,
    schema_path: Path = SCHEMA_PATH,
) -> dict[str, dict]:
    """Recreate SQLite star schema from SQL/schema.sql and load all cleaned tables."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = schema_path.read_text(encoding="utf-8")

    # Apply DDL cleanly via sqlite3 executescript (idempotent reset, no duplicates)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_sql)
        conn.commit()

    engine = _create_sqlite_engine(db_path)

    # Prepare table-aligned DataFrames
    dim_fund = cleaned["master"].rename(
        columns={
            "min_sip_amount": "min_sip_amount_inr",
            "min_lumpsum_amount": "min_lumpsum_inr",
        }
    )
    fact_perf = cleaned["perf"].drop(
        columns=["scheme_name", "fund_house", "category", "plan"]
    ).rename(
        columns={
            "sharpe_ratio": "sharpe_ratio_source",
            "sortino_ratio": "sortino_ratio_source",
        }
    )
    fact_sip = cleaned["sip"].copy()
    fact_sip.insert(1, "date", fact_sip["month"] + "-01")
    fact_cat = cleaned["cat"].copy()
    fact_cat.insert(1, "date", fact_cat["month"] + "-01")
    fact_folio = cleaned["folio"].copy()
    fact_folio.insert(1, "date", fact_folio["month"] + "-01")

    table_map = [
        ("dim_fund", dim_fund),
        ("dim_date", dim_date),
        ("fact_nav", cleaned["nav"]),
        ("fact_transactions", cleaned["tx"]),
        ("fact_performance", fact_perf),
        ("fact_aum", cleaned["aum"]),
        ("fact_sip_inflows", fact_sip),
        ("fact_category_inflows", fact_cat),
        ("fact_folio_count", fact_folio),
        ("fact_holdings", cleaned["holdings"]),
        ("fact_benchmarks", cleaned["bench"]),
    ]

    reconciliation: dict[str, dict] = {}
    with engine.begin() as conn:
        for table_name, df in table_map:
            df.to_sql(table_name, con=conn, if_exists="append", index=False, chunksize=5000)
            db_count = int(conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar_one())
            assert db_count == len(df), f"Row count mismatch for {table_name}: db={db_count} != df={len(df)}"
            reconciliation[table_name] = {"source_rows": len(df), "db_rows": db_count, "match": True}
            LOGGER.info("Loaded %-22s | source=%6d | db=%6d | OK", table_name, len(df), db_count)

        # Foreign-key integrity check via SQLite PRAGMA
        fk_violations = conn.execute(text("PRAGMA foreign_key_check;")).fetchall()
        assert not fk_violations, f"Foreign key violations found: {fk_violations[:5]}"
        LOGGER.info("PRAGMA foreign_key_check passed with 0 orphan records.")

    engine.dispose()
    return reconciliation


def split_sql_queries(sql_text: str) -> list[tuple[str, str]]:
    """Split SQL script into (header, statement) pairs for execution testing."""
    blocks: list[tuple[str, str]] = []
    current_label = "Query"
    buffer: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("-- Q"):
            current_label = stripped[3:].strip()
        elif stripped.startswith("--"):
            continue
        else:
            buffer.append(line)
            if stripped.endswith(";"):
                stmt = "\n".join(buffer).strip()
                if stmt:
                    blocks.append((current_label, stmt))
                buffer = []
    return blocks


def validate_sql_queries(db_path: Path = DB_PATH, queries_path: Path = QUERIES_PATH) -> list[dict]:
    sql_text = queries_path.read_text(encoding="utf-8")
    queries = split_sql_queries(sql_text)
    results = []
    with sqlite3.connect(db_path) as conn:
        for label, stmt in queries:
            df = pd.read_sql_query(stmt, conn)
            assert len(df) > 0, f"Query returned 0 rows: {label}"
            results.append({"query": label, "rows": len(df), "columns": len(df.columns), "status": "PASS"})
            LOGGER.info("SQL PASS | %-62s | rows=%d", label[:62], len(df))
    return results


def run_pipeline(fetch_live: bool = False) -> dict:
    LOGGER.info("Starting Bluestock Mutual Fund Analytics ETL pipeline")
    if fetch_live:
        import live_nav_fetch

        LOGGER.info("Fetching live NAV updates from MFAPI...")
        live_nav_fetch.main()
    else:
        LOGGER.info("Skipping live API call (use --fetch-live to refresh live_nav_*.csv).")

    cleaned = {
        "master": clean_fund_master(),
        "nav": clean_nav_history(),
        "aum": clean_aum_by_fund_house(),
        "sip": clean_monthly_sip_inflows(),
        "cat": clean_category_inflows(),
        "folio": clean_industry_folio_count(),
        "perf": clean_scheme_performance(),
        "tx": clean_investor_transactions(),
        "holdings": clean_portfolio_holdings(),
        "bench": clean_benchmark_indices(),
    }
    dim_date = build_dim_date(cleaned)

    save_processed_csvs(cleaned)
    reconciliation = load_sqlite_database(cleaned, dim_date)
    query_checks = validate_sql_queries()

    LOGGER.info("ETL pipeline completed successfully! DB: %s", DB_PATH.relative_to(ROOT_DIR))
    return {"reconciliation": reconciliation, "query_checks": query_checks}


def main() -> None:
    parser = argparse.ArgumentParser(description="Bluestock Mutual Fund Analytics ETL Pipeline")
    parser.add_argument(
        "--fetch-live",
        action="store_true",
        help="Fetch fresh live NAV CSVs from MFAPI before cleaning and DB loading.",
    )
    args = parser.parse_args()
    run_pipeline(fetch_live=args.fetch_live)


if __name__ == "__main__":
    main()
