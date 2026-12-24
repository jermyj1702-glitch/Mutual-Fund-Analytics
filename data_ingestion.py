from pathlib import Path
import pandas as pd

RAW_DIR = Path(__file__).resolve().parent / "Data" / "Raw"


def main():
    csv_files = csv_files = sorted(RAW_DIR.glob("[0-9][0-9]_*.csv"))
    print(f"Found {len(csv_files)} CSV files")

    for file in csv_files:
        print("\n" + "=" * 70)
        print(f"FILE: {file.name}")

        df = pd.read_csv(file)
        print("\nShape (rows, columns):", df.shape)
        print("\nData types:\n", df.dtypes)
        print("\nFirst 5 rows:\n", df.head())
        print("\nMissing values per column:\n", df.isna().sum())
        print("\nDuplicate rows:", df.duplicated().sum())


def validate_fund_codes():
    master = pd.read_csv(RAW_DIR / "01_fund_master.csv")
    nav = pd.read_csv(RAW_DIR / "02_nav_history.csv")

    master_codes = set(master["amfi_code"])
    nav_codes = set(nav["amfi_code"])
    missing_codes = master_codes - nav_codes

    duplicate_keys = nav.duplicated(
        subset=["amfi_code", "date"]
    ).sum()

    print("\n" + "=" * 70)
    print("AMFI CODE VALIDATION")
    print("Unique fund master codes:", len(master_codes))
    print("Unique NAV history codes:", len(nav_codes))
    print("Master codes missing from NAV:", missing_codes)
    print("Duplicate AMFI code + date pairs:", duplicate_keys)

    if not missing_codes:
        print("PASS: Every master fund has NAV history.")
    else:
        print("WARNING: Some funds have no NAV history.")


def explore_fund_master():
    master = pd.read_csv(RAW_DIR / "01_fund_master.csv")

    print("\nFUND MASTER EXPLORATION")
    for column in ["fund_house", "category", "sub_category", "risk_category"]:
        print(f"\n{column.upper()}")
        print("Unique values:", master[column].nunique())
        print(master[column].value_counts().to_string())

if __name__ == "__main__":
    main()
    validate_fund_codes()
    explore_fund_master()
    