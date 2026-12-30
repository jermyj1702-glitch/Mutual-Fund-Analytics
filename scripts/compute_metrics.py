"""Performance & Advanced Financial Analytics Engine for Bluestock Mutual Fund Analytics.

Computes mathematically rigorous metrics directly from cleaned daily NAVs,
benchmarks, investor transactions, and equity portfolio holdings:
- Daily returns, 1Y/3Y CAGR (252 trading days; 5Y omitted where history < 1,260 trading days)
- Sharpe Ratio (Rf = 6.5%), Sortino Ratio (negative returns downside std dev)
- Jensen's Alpha & Beta vs NIFTY100 (scipy.stats.linregress) & Tracking Error
- Maximum Drawdown & worst drawdown window
- Composite 0-100 Fund Scorecard (30/25/20/15/10 weighted normalized ranks)
- 95% Historical VaR & CVaR (both return-threshold and positive-loss conventions)
- Rolling 90-day Sharpe ratio
- Investor Cohort Analysis & SIP Continuity Analysis (>=6 SIPs, >35 day avg gap)
- Equity Sector HHI Concentration (both decimal 0-1 and percentage 0-10,000 scales)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT_DIR / "Data" / "Processed"

TRADING_DAYS_PER_YEAR = 252
RISK_FREE_RATE_ANN = 0.065  # 6.5% annual risk-free rate
RISK_FREE_RATE_DAILY = RISK_FREE_RATE_ANN / TRADING_DAYS_PER_YEAR


def load_clean_inputs(processed_dir: Path = PROCESSED_DIR) -> dict[str, pd.DataFrame]:
    master = pd.read_csv(processed_dir / "01_fund_master_clean.csv")
    nav = pd.read_csv(processed_dir / "02_nav_history_clean.csv")
    nav["date"] = pd.to_datetime(nav["date"])
    perf = pd.read_csv(processed_dir / "07_scheme_performance_clean.csv")
    tx = pd.read_csv(processed_dir / "08_investor_transactions_clean.csv")
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"])
    holdings = pd.read_csv(processed_dir / "09_portfolio_holdings_clean.csv")
    bench = pd.read_csv(processed_dir / "10_benchmark_indices_clean.csv")
    bench["date"] = pd.to_datetime(bench["date"])
    return {
        "master": master,
        "nav": nav,
        "perf": perf,
        "tx": tx,
        "holdings": holdings,
        "bench": bench,
    }


def compute_nav_and_benchmark_returns(
    nav: pd.DataFrame, bench: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return wide NAV levels, wide fund daily returns, and wide benchmark daily returns."""
    nav_wide = nav.pivot(index="date", columns="amfi_code", values="nav").sort_index()
    fund_returns = nav_wide.pct_change().dropna(how="all")

    bench_wide = bench.pivot(index="date", columns="index_name", values="close_value").sort_index()
    bench_returns = bench_wide.pct_change().dropna(how="all")
    return nav_wide, fund_returns, bench_returns


def _trailing_cagr(series: pd.Series, trading_days: int) -> float:
    """Compute CAGR using exact trading-day window (returns NaN if history insufficient)."""
    s = series.dropna()
    if len(s) < trading_days + 1:
        return float("nan")
    start_val = float(s.iloc[-(trading_days + 1)])
    end_val = float(s.iloc[-1])
    if start_val <= 0 or end_val <= 0:
        return float("nan")
    years = trading_days / TRADING_DAYS_PER_YEAR
    return (end_val / start_val) ** (1.0 / years) - 1.0


def _max_drawdown_details(series: pd.Series) -> tuple[float, str, str]:
    s = series.dropna()
    running_max = s.cummax()
    dd = s / running_max - 1.0
    trough_date = dd.idxmin()
    max_dd = float(dd.loc[trough_date])
    peak_val = running_max.loc[trough_date]
    peak_candidates = s.loc[:trough_date]
    peak_date = peak_candidates[peak_candidates == peak_val].index[0]
    return max_dd, peak_date.strftime("%Y-%m-%d"), trough_date.strftime("%Y-%m-%d")


def compute_performance_and_scorecard(
    master: pd.DataFrame,
    perf: pd.DataFrame,
    nav_wide: pd.DataFrame,
    fund_returns: pd.DataFrame,
    bench_returns: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute fund-level performance metrics, alpha/beta table, and 0-100 composite scorecard."""
    nifty100_ret = bench_returns["NIFTY100"].dropna()
    nifty50_ret = bench_returns["NIFTY50"].dropna()

    meta = master.merge(
        perf[["amfi_code", "aum_crore", "morningstar_rating", "risk_grade", "return_5yr_pct", "sharpe_ratio", "sortino_ratio", "alpha", "beta"]],
        on="amfi_code",
        how="left",
        suffixes=("", "_source"),
    )

    perf_rows = []
    ab_rows = []

    for _, row in meta.iterrows():
        code = int(row["amfi_code"])
        nav_s = nav_wide[code].dropna()
        ret_s = fund_returns[code].dropna()

        n_obs = len(nav_s)
        n_years_trading = (n_obs - 1) / TRADING_DAYS_PER_YEAR

        cagr_1y = _trailing_cagr(nav_s, 252)
        cagr_3y = _trailing_cagr(nav_s, 756)
        cagr_5y = _trailing_cagr(nav_s, 1260)  # NaN because dataset has ~4.56 trading years
        cagr_full = (float(nav_s.iloc[-1]) / float(nav_s.iloc[0])) ** (1.0 / n_years_trading) - 1.0

        ann_return_arith = float(ret_s.mean() * TRADING_DAYS_PER_YEAR)
        ann_vol = float(ret_s.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))

        # Sharpe ratio: (Rp - Rf) / Std(Rp) * sqrt(252) on consistent daily frequency
        daily_std = float(ret_s.std(ddof=1))
        sharpe = (
            float(((ret_s.mean() - RISK_FREE_RATE_DAILY) / daily_std) * np.sqrt(TRADING_DAYS_PER_YEAR))
            if daily_std > 0
            else float("nan")
        )

        # Sortino ratio: downside deviation using negative daily returns only
        neg_rets = ret_s[ret_s < 0]
        downside_std_daily = float(neg_rets.std(ddof=1)) if len(neg_rets) > 1 else float("nan")
        sortino = (
            float(((ret_s.mean() - RISK_FREE_RATE_DAILY) / downside_std_daily) * np.sqrt(TRADING_DAYS_PER_YEAR))
            if downside_std_daily and downside_std_daily > 0
            else float("nan")
        )

        # Regression vs NIFTY100 (aligned dates, no missing values)
        aligned_100 = pd.concat([ret_s.rename("fund"), nifty100_ret.rename("bench")], axis=1).dropna()
        reg = stats.linregress(aligned_100["bench"].to_numpy(), aligned_100["fund"].to_numpy())
        beta = float(reg.slope)
        alpha_daily = float(reg.intercept)
        alpha_ann = alpha_daily * TRADING_DAYS_PER_YEAR
        r_squared = float(reg.rvalue ** 2)
        te_nifty100 = float((aligned_100["fund"] - aligned_100["bench"]).std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))

        aligned_50 = pd.concat([ret_s.rename("fund"), nifty50_ret.rename("bench")], axis=1).dropna()
        te_nifty50 = float((aligned_50["fund"] - aligned_50["bench"]).std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))

        # 3-year tracking error (756 trading days)
        aligned_100_3y = aligned_100.iloc[-756:]
        aligned_50_3y = aligned_50.iloc[-756:]
        te_nifty100_3y = float((aligned_100_3y["fund"] - aligned_100_3y["bench"]).std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))
        te_nifty50_3y = float((aligned_50_3y["fund"] - aligned_50_3y["bench"]).std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))

        # Max drawdown
        max_dd, dd_peak_dt, dd_trough_dt = _max_drawdown_details(nav_s)

        perf_rows.append(
            {
                "amfi_code": code,
                "scheme_name": row["scheme_name"],
                "fund_house": row["fund_house"],
                "category": row["category"],
                "sub_category": row["sub_category"],
                "plan": row["plan"],
                "risk_grade": row["risk_grade"],
                "morningstar_rating": int(row["morningstar_rating"]),
                "aum_crore": float(row["aum_crore"]),
                "expense_ratio_pct": float(row["expense_ratio_pct"]),
                "trading_days": n_obs,
                "cagr_1yr_pct": round(cagr_1y * 100, 2) if np.isfinite(cagr_1y) else np.nan,
                "cagr_3yr_pct": round(cagr_3y * 100, 2) if np.isfinite(cagr_3y) else np.nan,
                "cagr_5yr_pct": round(cagr_5y * 100, 2) if np.isfinite(cagr_5y) else np.nan,
                "cagr_full_pct": round(cagr_full * 100, 2),
                "ann_return_arith_pct": round(ann_return_arith * 100, 2),
                "ann_volatility_pct": round(ann_vol * 100, 2),
                "sharpe_ratio": round(sharpe, 4),
                "sortino_ratio": round(sortino, 4),
                "beta_nifty100": round(beta, 4),
                "alpha_daily_pct": round(alpha_daily * 100, 5),
                "alpha_ann_pct": round(alpha_ann * 100, 2),
                "max_drawdown_pct": round(max_dd * 100, 2),
                "dd_peak_date": dd_peak_dt,
                "dd_trough_date": dd_trough_dt,
                "tracking_error_nifty100_pct": round(te_nifty100 * 100, 2),
                "tracking_error_nifty50_pct": round(te_nifty50 * 100, 2),
                "tracking_error_nifty100_3yr_pct": round(te_nifty100_3y * 100, 2),
                "tracking_error_nifty50_3yr_pct": round(te_nifty50_3y * 100, 2),
                "source_sharpe_ratio": float(row["sharpe_ratio"]),
                "source_return_5yr_pct": float(row["return_5yr_pct"]),
            }
        )

        ab_rows.append(
            {
                "amfi_code": code,
                "scheme_name": row["scheme_name"],
                "fund_house": row["fund_house"],
                "category": row["category"],
                "sub_category": row["sub_category"],
                "benchmark_regressed": "NIFTY100",
                "aligned_obs": len(aligned_100),
                "beta": round(beta, 4),
                "alpha_daily": round(alpha_daily, 6),
                "alpha_daily_pct": round(alpha_daily * 100, 5),
                "alpha_ann_pct": round(alpha_ann * 100, 2),
                "r_squared": round(r_squared, 4),
                "p_value": float(reg.pvalue),
                "std_err": round(float(reg.stderr), 6),
                "tracking_error_nifty100_pct": round(te_nifty100 * 100, 2),
                "tracking_error_nifty50_pct": round(te_nifty50 * 100, 2),
                "tracking_error_nifty100_3yr_pct": round(te_nifty100_3y * 100, 2),
                "tracking_error_nifty50_3yr_pct": round(te_nifty50_3y * 100, 2),
            }
        )

    scorecard = pd.DataFrame(perf_rows)
    alpha_beta = pd.DataFrame(ab_rows).sort_values("alpha_ann_pct", ascending=False).reset_index(drop=True)

    # Composite scorecard (0 to 100):
    # Higher 3Y return, Sharpe, Alpha -> better (ascending=True rank pct)
    # Lower Expense Ratio -> better (ascending=False rank pct)
    # Less negative Max Drawdown (higher value closer to 0) -> better (ascending=True rank pct)
    scorecard["rank_3yr_return_pct"] = scorecard["cagr_3yr_pct"].rank(pct=True, ascending=True) * 100.0
    scorecard["rank_sharpe_pct"] = scorecard["sharpe_ratio"].rank(pct=True, ascending=True) * 100.0
    scorecard["rank_alpha_pct"] = scorecard["alpha_ann_pct"].rank(pct=True, ascending=True) * 100.0
    scorecard["rank_expense_inv_pct"] = scorecard["expense_ratio_pct"].rank(pct=True, ascending=False) * 100.0
    scorecard["rank_mdd_inv_pct"] = scorecard["max_drawdown_pct"].rank(pct=True, ascending=True) * 100.0

    scorecard["composite_score"] = (
        0.30 * scorecard["rank_3yr_return_pct"]
        + 0.25 * scorecard["rank_sharpe_pct"]
        + 0.20 * scorecard["rank_alpha_pct"]
        + 0.15 * scorecard["rank_expense_inv_pct"]
        + 0.10 * scorecard["rank_mdd_inv_pct"]
    ).round(2)

    scorecard = scorecard.sort_values("composite_score", ascending=False).reset_index(drop=True)
    scorecard.insert(0, "overall_rank", np.arange(1, len(scorecard) + 1))
    scorecard["sharpe_rank"] = scorecard["sharpe_ratio"].rank(ascending=False, method="min").astype("int64")
    scorecard["sortino_rank"] = scorecard["sortino_ratio"].rank(ascending=False, method="min").astype("int64")
    return scorecard, alpha_beta


def compute_var_cvar(master: pd.DataFrame, fund_returns: pd.DataFrame, alpha: float = 0.05) -> pd.DataFrame:
    """Compute 95% Historical VaR and CVaR (Expected Shortfall) for all 40 schemes."""
    rows = []
    for _, row in master.iterrows():
        code = int(row["amfi_code"])
        ret_s = fund_returns[code].dropna()
        var_return = float(np.percentile(ret_s, alpha * 100))
        tail = ret_s[ret_s <= var_return]
        cvar_return = float(tail.mean())
        rows.append(
            {
                "amfi_code": code,
                "scheme_name": row["scheme_name"],
                "fund_house": row["fund_house"],
                "category": row["category"],
                "sub_category": row["sub_category"],
                "risk_category": row["risk_category"],
                "observations": len(ret_s),
                "var_95_return_pct": round(var_return * 100, 3),   # Signed return threshold (negative = loss)
                "cvar_95_return_pct": round(cvar_return * 100, 3), # Signed tail mean return (negative = loss)
                "var_95_loss_pct": round(-var_return * 100, 3),    # Positive loss magnitude convention
                "cvar_95_loss_pct": round(-cvar_return * 100, 3),  # Positive expected shortfall magnitude
                "tail_days": int(len(tail)),
                "worst_daily_return_pct": round(float(ret_s.min()) * 100, 3),
                "best_daily_return_pct": round(float(ret_s.max()) * 100, 3),
            }
        )
    return pd.DataFrame(rows).sort_values("var_95_loss_pct", ascending=False).reset_index(drop=True)


def compute_rolling_sharpe(fund_returns: pd.DataFrame, amfi_codes: list[int], window: int = 90) -> pd.DataFrame:
    """Rolling 90-day Sharpe ratio: (rolling mean / rolling std) * sqrt(252)."""
    out = pd.DataFrame(index=fund_returns.index)
    for code in amfi_codes:
        r = fund_returns[code]
        out[code] = (r.rolling(window).mean() / r.rolling(window).std()) * np.sqrt(TRADING_DAYS_PER_YEAR)
    return out.dropna(how="all")


def compute_investor_cohorts(tx: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    """Group investors by their first transaction year and compute cohort metrics."""
    valid_tx = tx[tx["is_valid"] == 1].copy()
    valid_tx = valid_tx.merge(master[["amfi_code", "scheme_name"]], on="amfi_code", how="left")
    first_yr = valid_tx.groupby("investor_id")["transaction_date"].min().dt.year.rename("cohort_year")
    valid_tx = valid_tx.merge(first_yr, on="investor_id", how="left")

    rows = []
    for yr, grp in valid_tx.groupby("cohort_year", sort=True):
        sips = grp[grp["transaction_type"] == "SIP"]
        inflows = grp[grp["transaction_type"].isin(["SIP", "Lumpsum"])]
        redemptions = grp[grp["transaction_type"] == "Redemption"]
        pref_scheme = grp.groupby("scheme_name")["amount_inr"].sum().idxmax()
        # Most frequent scheme; ties are broken by total value so the result is deterministic
        pref_count_scheme = (
            grp.groupby("scheme_name")["amount_inr"].agg(["size", "sum"])
            .sort_values(["size", "sum"], ascending=False).index[0]
        )
        rows.append(
            {
                "cohort_year": int(yr),
                "unique_investors": int(grp["investor_id"].nunique()),
                "total_transactions": int(len(grp)),
                "sip_transactions": int(len(sips)),
                "avg_sip_amount_inr": round(float(sips["amount_inr"].mean()), 2) if len(sips) else np.nan,
                "total_invested_crore": round(float(inflows["amount_inr"].sum() / 1e7), 2),
                "total_redemption_crore": round(float(redemptions["amount_inr"].sum() / 1e7), 2),
                "net_invested_crore": round(float((inflows["amount_inr"].sum() - redemptions["amount_inr"].sum()) / 1e7), 2),
                "preferred_fund_by_value": pref_scheme,
                "preferred_fund_by_tx_count": pref_count_scheme,
            }
        )
    return pd.DataFrame(rows)


def compute_sip_continuity(tx: pd.DataFrame, min_sips: int = 6, gap_threshold_days: float = 35.0) -> pd.DataFrame:
    """Identify at-risk SIP investors (>=6 SIPs and avg inter-transaction gap > 35 days)."""
    sips = tx[(tx["is_valid"] == 1) & (tx["transaction_type"] == "SIP")].copy()
    sips = sips.sort_values(["investor_id", "transaction_date"])

    rows = []
    for inv_id, grp in sips.groupby("investor_id"):
        count = len(grp)
        if count < min_sips:
            continue
        gaps = grp["transaction_date"].diff().dt.days.dropna()
        avg_gap = float(gaps.mean())
        rows.append(
            {
                "investor_id": inv_id,
                "sip_count": int(count),
                "first_sip_date": grp["transaction_date"].min().strftime("%Y-%m-%d"),
                "last_sip_date": grp["transaction_date"].max().strftime("%Y-%m-%d"),
                "avg_gap_days": round(avg_gap, 2),
                "max_gap_days": int(gaps.max()),
                "total_sip_inr": round(float(grp["amount_inr"].sum()), 2),
                "at_risk": int(avg_gap > gap_threshold_days),
                "continuity_status": "At-Risk" if avg_gap > gap_threshold_days else "Consistent",
            }
        )
    return pd.DataFrame(rows).sort_values("avg_gap_days", ascending=False).reset_index(drop=True)


def compute_sector_hhi(holdings: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    """Calculate Herfindahl-Hirschman Index (HHI = sum(w_i^2)) for equity funds.

    Convention documented explicitly:
    - `hhi_pct_scale` uses percentage weights (0 to 10,000; <1,500 diversified, >2,500 concentrated).
    - `hhi_decimal_scale` uses decimal weights (0 to 1; HHI_decimal = HHI_pct / 10,000).
    """
    eq_codes = set(master.loc[master["category"] == "Equity", "amfi_code"])
    eq_holdings = holdings[holdings["amfi_code"].isin(eq_codes)].copy()

    # Aggregate sector weights per fund first (multiple stocks can share a sector)
    sec_w = eq_holdings.groupby(["amfi_code", "sector"], as_index=False)["weight_pct"].sum()

    rows = []
    for code, grp in sec_w.groupby("amfi_code"):
        w_pct = grp["weight_pct"].to_numpy()
        w_dec = w_pct / 100.0
        hhi_pct = float(np.sum(w_pct ** 2))
        hhi_dec = float(np.sum(w_dec ** 2))
        top_row = grp.loc[grp["weight_pct"].idxmax()]
        level = "Diversified" if hhi_pct < 1500 else ("Moderate" if hhi_pct <= 2500 else "Concentrated")
        meta_row = master.loc[master["amfi_code"] == code].iloc[0]
        rows.append(
            {
                "amfi_code": int(code),
                "scheme_name": meta_row["scheme_name"],
                "fund_house": meta_row["fund_house"],
                "sub_category": meta_row["sub_category"],
                "num_sectors": int(len(grp)),
                "weight_sum_pct": round(float(w_pct.sum()), 2),
                "top_sector": top_row["sector"],
                "top_sector_weight_pct": round(float(top_row["weight_pct"]), 2),
                "hhi_pct_scale": round(hhi_pct, 2),
                "hhi_decimal_scale": round(hhi_dec, 4),
                "concentration_level": level,
            }
        )
    return pd.DataFrame(rows).sort_values("hhi_pct_scale", ascending=False).reset_index(drop=True)


def run_all_metrics(processed_dir: Path = PROCESSED_DIR) -> dict[str, pd.DataFrame]:
    inputs = load_clean_inputs(processed_dir)
    nav_wide, fund_returns, bench_returns = compute_nav_and_benchmark_returns(inputs["nav"], inputs["bench"])

    scorecard, alpha_beta = compute_performance_and_scorecard(
        inputs["master"], inputs["perf"], nav_wide, fund_returns, bench_returns
    )
    var_cvar = compute_var_cvar(inputs["master"], fund_returns)
    cohorts = compute_investor_cohorts(inputs["tx"], inputs["master"])
    continuity = compute_sip_continuity(inputs["tx"])
    hhi = compute_sector_hhi(inputs["holdings"], inputs["master"])

    outputs = {
        "fund_scorecard.csv": scorecard,
        "alpha_beta.csv": alpha_beta,
        "var_cvar_report.csv": var_cvar,
        "investor_cohorts.csv": cohorts,
        "sip_continuity.csv": continuity,
        "sector_hhi.csv": hhi,
    }
    for fname, df in outputs.items():
        df.to_csv(processed_dir / fname, index=False)
        print(f"Saved {(processed_dir / fname).relative_to(ROOT_DIR)} ({len(df)} rows)")
    return outputs


if __name__ == "__main__":
    run_all_metrics()
