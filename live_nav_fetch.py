"""Fetch live NAV history from MFAPI (api.mfapi.in) with validation and safe raw CSV storage."""

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT_DIR = Path(__file__).resolve().parent
RAW_DIR = ROOT_DIR / "Data" / "Raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

SCHEMES: dict[str, int] = {
    "HDFC_Top_100": 125497,
    "SBI_Bluechip": 119551,
    "ICICI_Bluechip": 120503,
    "Nippon_Large_Cap": 118632,
    "Axis_Bluechip": 119092,
    "Kotak_Bluechip": 120841,
}


def validate_and_clean_live_records(
    records: list[dict], scheme_code: int, meta: dict
) -> tuple[pd.DataFrame, dict]:
    """Parse dates, validate numeric positive NAVs, and drop duplicate dates."""
    if not isinstance(records, list) or not records:
        raise ValueError(f"Invalid or empty 'data' array for AMFI code {scheme_code}")

    df = pd.DataFrame(records)
    required_cols = {"date", "nav"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Missing expected JSON keys {missing} for AMFI code {scheme_code}")

    raw_rows = len(df)
    parsed_date = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    bad_dates = int(parsed_date.isna().sum())
    df["date"] = parsed_date.dt.strftime("%d-%m-%Y")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    invalid_nav = int((df["nav"].isna() | (df["nav"] <= 0)).sum())

    df = df.loc[parsed_date.notna() & df["nav"].gt(0)].copy()
    dup_dates = int(df.duplicated(subset=["date"]).sum())
    if dup_dates > 0:
        df = df.drop_duplicates(subset=["date"], keep="first")

    df = df.assign(
        _sort_dt=pd.to_datetime(df["date"], format="%d-%m-%Y")
    ).sort_values("_sort_dt", ascending=False).drop(columns=["_sort_dt"])

    df["amfi_code"] = scheme_code
    df["scheme_name"] = meta.get("scheme_name", "Unknown")
    df["fetched_at_utc"] = datetime.now(timezone.utc).isoformat()

    stats = {
        "raw_rows": raw_rows,
        "valid_rows": len(df),
        "bad_dates_dropped": bad_dates,
        "invalid_nav_dropped": invalid_nav,
        "duplicate_dates_dropped": dup_dates,
        "api_scheme_name": meta.get("scheme_name", "Unknown"),
    }
    return df, stats


def fetch_nav(label: str, scheme_code: int, timeout: int = 30) -> dict | None:
    """Fetch NAV JSON for a single AMFI scheme code and save as Data/Raw/live_nav_{code}.csv."""
    url = f"https://api.mfapi.in/mf/{scheme_code}"

    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()

        if not isinstance(payload, dict) or payload.get("status") not in ("SUCCESS", None):
            raise ValueError(f"Unexpected API status payload: {payload.get('status')}")

        records = payload.get("data", [])
        meta = payload.get("meta", {}) or {}
        df, stats = validate_and_clean_live_records(records, scheme_code, meta)

        output = RAW_DIR / f"live_nav_{scheme_code}.csv"
        df.to_csv(output, index=False)

        print(f"\nRequested label     : {label}")
        print(f"AMFI code           : {scheme_code}")
        print(f"API scheme name     : {stats['api_scheme_name']}")
        print(
            f"Rows saved          : {stats['valid_rows']} "
            f"(bad_dates={stats['bad_dates_dropped']}, invalid_nav={stats['invalid_nav_dropped']}, "
            f"duplicates={stats['duplicate_dates_dropped']})"
        )
        print(f"Saved to            : {output}")
        print(df.head(3).to_string(index=False))
        return {"label": label, "amfi_code": scheme_code, "output": str(output), **stats}

    except (requests.RequestException, ValueError, KeyError) as exc:
        print(f"Failed for {label} ({scheme_code}): {exc}")
        return None


def validate_existing_live_files() -> list[dict]:
    """Validate already-saved live_nav_*.csv files offline without hitting the API."""
    results = []
    for label, scheme_code in SCHEMES.items():
        path = RAW_DIR / f"live_nav_{scheme_code}.csv"
        if not path.exists():
            results.append({"label": label, "amfi_code": scheme_code, "exists": False})
            continue
        df = pd.read_csv(path)
        parsed = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
        results.append(
            {
                "label": label,
                "amfi_code": scheme_code,
                "exists": True,
                "rows": len(df),
                "bad_dates": int(parsed.isna().sum()),
                "non_pos_nav": int((pd.to_numeric(df["nav"], errors="coerce") <= 0).sum()),
                "dup_dates": int(df.duplicated(subset=["date"]).sum()),
                "min_date": str(parsed.min().date()) if parsed.notna().any() else None,
                "max_date": str(parsed.max().date()) if parsed.notna().any() else None,
                "api_scheme_name": df["scheme_name"].iloc[0] if "scheme_name" in df.columns and len(df) else "Unknown",
            }
        )
    return results


def main() -> None:
    print(f"Fetching live NAV for {len(SCHEMES)} schemes from MFAPI...")
    succeeded = 0
    for label, scheme_code in SCHEMES.items():
        if fetch_nav(label, scheme_code) is not None:
            succeeded += 1
    print(f"\nCompleted live NAV fetch: {succeeded}/{len(SCHEMES)} succeeded.")


if __name__ == "__main__":
    main()
