from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import requests

RAW_DIR = Path(__file__).resolve().parent / "Data" / "Raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

SCHEMES = {
    "HDFC_Top_100": 125497,
    "SBI_Bluechip": 119551,
    "ICICI_Bluechip": 120503,
    "Nippon_Large_Cap": 118632,
    "Axis_Bluechip": 119092,
    "Kotak_Bluechip": 120841,
}


def fetch_nav(label, scheme_code):
    url = f"https://api.mfapi.in/mf/{scheme_code}"

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        payload = response.json()

        records = payload.get("data", [])
        if not records:
            print(f"No NAV data for {scheme_code}")
            return

        meta = payload.get("meta", {})
        df = pd.DataFrame(records)

        df["amfi_code"] = scheme_code
        df["scheme_name"] = meta.get("scheme_name", "Unknown")
        df["fetched_at_utc"] = datetime.now(
            timezone.utc
        ).isoformat()

        output = RAW_DIR / f"live_nav_{scheme_code}.csv"
        df.to_csv(output, index=False)

        print(f"\nRequested label: {label}")
        print(f"AMFI code: {scheme_code}")
        print(f"API scheme name: {meta.get('scheme_name')}")
        print(f"Rows saved: {len(df)}")
        print(f"Saved to: {output}")
        print(df.head(3).to_string(index=False))

    except (requests.RequestException, ValueError) as exc:
        print(f"Failed for {scheme_code}: {exc}")


def main():
    for label, scheme_code in SCHEMES.items():
        fetch_nav(label, scheme_code)


if __name__ == "__main__":
    main()