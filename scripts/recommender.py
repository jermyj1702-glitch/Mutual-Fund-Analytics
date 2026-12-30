"""Rule-based Mutual Fund Recommender based on risk appetite and NAV-derived Sharpe ratio.

NOTE: Informational analytical demonstration only — NOT personalised financial advice.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
SCORECARD_PATH = ROOT_DIR / "Data" / "Processed" / "fund_scorecard.csv"

RISK_MAPPING: dict[str, set[str]] = {
    "Low": {"Low"},
    "Moderate": {"Moderate", "Moderately High"},
    "High": {"High", "Very High"},
}

DISCLAIMER = (
    "DISCLAIMER: This fund recommender is an educational/analytical demonstration based on "
    "historical project data. It does NOT constitute personalised investment or financial advice."
)


def recommend_funds(risk_appetite: str, top_n: int = 3, scorecard_path: Path = SCORECARD_PATH) -> pd.DataFrame:
    """Return top N funds matching risk_appetite, ordered by Sharpe ratio and composite score."""
    if not scorecard_path.exists():
        raise FileNotFoundError(
            f"Scorecard file not found at {scorecard_path}. Run scripts/compute_metrics.py first."
        )

    normalized = risk_appetite.strip().title()
    if normalized not in RISK_MAPPING:
        raise ValueError(f"Invalid risk_appetite '{risk_appetite}'. Choose from: Low, Moderate, High.")

    scorecard = pd.read_csv(scorecard_path)
    allowed_grades = RISK_MAPPING[normalized]
    matched = scorecard[scorecard["risk_grade"].isin(allowed_grades)].copy()
    matched = matched.sort_values(
        by=["sharpe_ratio", "composite_score"], ascending=[False, False]
    ).reset_index(drop=True)

    cols = [
        "amfi_code",
        "scheme_name",
        "fund_house",
        "sub_category",
        "plan",
        "risk_grade",
        "sharpe_ratio",
        "cagr_3yr_pct",
        "expense_ratio_pct",
        "max_drawdown_pct",
        "composite_score",
    ]
    result = matched[cols].head(top_n).copy()
    result.insert(0, "rec_rank", range(1, len(result) + 1))

    if len(result) < top_n:
        print(
            f"Note: Only {len(result)} fund(s) matched risk appetite '{normalized}' "
            f"(requested top {top_n})."
        )
    return result


def print_recommendations(risk_appetite: str, top_n: int = 3) -> pd.DataFrame:
    recs = recommend_funds(risk_appetite, top_n=top_n)
    print("\n" + "=" * 95)
    print(f"TOP {len(recs)} FUND RECOMMENDATIONS | Risk Appetite: {risk_appetite.title()} (Ranked by Sharpe Ratio)")
    print("=" * 95)
    print(recs.to_string(index=False))
    print("-" * 95)
    print(DISCLAIMER)
    return recs


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple Mutual Fund Recommender")
    parser.add_argument(
        "--risk",
        default=None,
        choices=["Low", "Moderate", "High", "low", "moderate", "high"],
        help="Investor risk appetite: Low, Moderate, or High. If omitted, prints all three tiers.",
    )
    parser.add_argument("--top", type=int, default=3, help="Number of recommendations to display.")
    args = parser.parse_args()

    if args.risk:
        print_recommendations(args.risk, top_n=args.top)
    else:
        for tier in ["Low", "Moderate", "High"]:
            print_recommendations(tier, top_n=args.top)


if __name__ == "__main__":
    main()
