"""Day 1: Data ingestion, profiling, anomaly detection, and AMFI validation."""

from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent
RAW_DIR = ROOT_DIR / "Data" / "Raw"


def detect_unusual_values(df: pd.DataFrame, dataset_name: str) -> list[str]:
    """Check numeric columns and categorical fields for notable anomalies."""
    findings: list[str] = []

    if dataset_name == "02_nav_history.csv":
        neg_zero = int((df["nav"] <= 0).sum())
        if neg_zero > 0:
            findings.append(f"{neg_zero} non-positive NAV rows")
        temp = df.copy()
        temp["date"] = pd.to_datetime(temp["date"], errors="coerce")
        temp = temp.sort_values(["amfi_code", "date"])
        ret = temp.groupby("amfi_code")["nav"].pct_change()
        extreme = int((ret.abs() > 0.10).sum())
        if extreme > 0:
            findings.append(f"{extreme} single-day NAV moves >10%")
        bdays = pd.bdate_range(temp["date"].min(), temp["date"].max())
        missing_bdays = len(set(bdays) - set(temp["date"].dropna().unique()))
        findings.append(
            f"Date range: {temp['date'].min().date()} to {temp['date'].max().date()} "
            f"({missing_bdays} missing business days)"
        )

    elif dataset_name == "04_monthly_sip_inflows.csv":
        yoy_nulls = int(df["yoy_growth_pct"].isna().sum())
        if yoy_nulls > 0:
            findings.append(
                f"{yoy_nulls} missing yoy_growth_pct values (expected for first 12 months: 2022)"
            )
        max_row = df.loc[df["sip_inflow_crore"].idxmax()]
        findings.append(
            f"Peak SIP inflow: Rs {max_row['sip_inflow_crore']:,.0f} Cr in {max_row['month']}"
        )

    elif dataset_name == "07_scheme_performance.csv":
        out_of_range = int(
            ((df["expense_ratio_pct"] < 0.1) | (df["expense_ratio_pct"] > 2.5)).sum()
        )
        if out_of_range > 0:
            findings.append(f"{out_of_range} expense_ratio_pct outside [0.1%, 2.5%]")
        extreme_sharpe = int((df["sharpe_ratio"] > 3.0).sum())
        if extreme_sharpe > 0:
            findings.append(
                f"{extreme_sharpe} rows with sharpe_ratio > 3.0 (low-volatility debt/liquid funds "
                f"in source CSV; likely computed without Rf=6.5% subtraction)"
            )

    elif dataset_name == "08_investor_transactions.csv":
        non_pos = int((df["amount_inr"] <= 0).sum())
        if non_pos > 0:
            findings.append(f"{non_pos} non-positive transaction amounts")
        invalid_type = int(
            (~df["transaction_type"].isin(["SIP", "Lumpsum", "Redemption"])).sum()
        )
        invalid_kyc = int((~df["kyc_status"].isin(["Verified", "Pending"])).sum())
        if invalid_type or invalid_kyc:
            findings.append(
                f"Invalid transaction_type={invalid_type}, invalid kyc_status={invalid_kyc}"
            )
        parsed_dates = pd.to_datetime(df["transaction_date"], errors="coerce")
        bad_dates = int(parsed_dates.isna().sum())
        findings.append(
            f"Date range: {parsed_dates.min().date()} to {parsed_dates.max().date()} "
            f"(unparseable dates: {bad_dates})"
        )

    elif dataset_name == "09_portfolio_holdings.csv":
        sums = df.groupby("amfi_code")["weight_pct"].sum()
        findings.append(
            f"Fund holding weight sums range: {sums.min():.2f}% to {sums.max():.2f}%"
        )

    else:
        for col in df.select_dtypes(include="number").columns:
            q1, q3 = df[col].quantile(0.25), df[col].quantile(0.75)
            iqr = q3 - q1
            if iqr > 0:
                outliers = int(
                    ((df[col] < q1 - 3 * iqr) | (df[col] > q3 + 3 * iqr)).sum()
                )
                if outliers > 0:
                    findings.append(f"{col}: {outliers} extreme IQR outliers (>3*IQR)")

    return findings


def main() -> None:
    csv_files = sorted(RAW_DIR.glob("[0-9][0-9]_*.csv"))
    print(f"Found {len(csv_files)} original CSV files in {RAW_DIR}")

    for file in csv_files:
        print("\n" + "=" * 75)
        print(f"DATASET: {file.name}")

        df = pd.read_csv(file)
        print(f"Shape (rows, columns): {df.shape}")
        print("\nData types:")
        print(df.dtypes.to_string())
        print("\nFirst 5 rows:")
        print(df.head(5).to_string(index=False))
        missing = df.isna().sum()
        missing_nonzero = missing[missing > 0]
        print(
            "\nMissing values:",
            "None" if missing_nonzero.empty else missing_nonzero.to_dict(),
        )
        print("Duplicate rows:", int(df.duplicated().sum()))

        anomalies = detect_unusual_values(df, file.name)
        print("Notable checks / anomalies:")
        if anomalies:
            for item in anomalies:
                print(f"  - {item}")
        else:
            print("  - No anomalies detected")


def validate_fund_codes() -> dict:
    master = pd.read_csv(RAW_DIR / "01_fund_master.csv")
    nav = pd.read_csv(RAW_DIR / "02_nav_history.csv")

    master_codes = set(master["amfi_code"])
    nav_codes = set(nav["amfi_code"])
    missing_in_nav = sorted(master_codes - nav_codes)
    extra_in_nav = sorted(nav_codes - master_codes)
    duplicate_keys = int(nav.duplicated(subset=["amfi_code", "date"]).sum())

    print("\n" + "=" * 75)
    print("AMFI CODE VALIDATION & DATA QUALITY SUMMARY")
    print(f"Unique fund master codes : {len(master_codes)}")
    print(f"Unique NAV history codes : {len(nav_codes)}")
    print(f"Master codes missing NAV : {missing_in_nav}")
    print(f"Extra codes in NAV       : {extra_in_nav}")
    print(f"Duplicate (amfi, date)   : {duplicate_keys}")

    if not missing_in_nav and not extra_in_nav:
        print("PASS: Exact 1-to-1 match between fund_master and nav_history AMFI codes.")
    else:
        print("WARNING: AMFI code mismatch detected between fund_master and nav_history.")

    return {
        "master_codes": len(master_codes),
        "nav_codes": len(nav_codes),
        "missing_in_nav": missing_in_nav,
        "extra_in_nav": extra_in_nav,
        "duplicate_nav_keys": duplicate_keys,
    }


def explore_fund_master() -> None:
    master = pd.read_csv(RAW_DIR / "01_fund_master.csv")

    print("\n" + "=" * 75)
    print("FUND MASTER EXPLORATION")
    for column in ["fund_house", "category", "sub_category", "risk_category", "plan"]:
        print(f"\n{column.upper()} (unique={master[column].nunique()}):")
        print(master[column].value_counts().to_string())

    print(f"\nAMFI SCHEME CODES (total={master['amfi_code'].nunique()}):")
    print(
        master[["amfi_code", "fund_house", "scheme_name", "sub_category", "plan"]]
        .sort_values("amfi_code")
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
    explore_fund_master()
    validate_fund_codes()
