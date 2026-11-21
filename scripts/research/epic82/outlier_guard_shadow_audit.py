"""
SALMO.DEV — EPIC 82: Historical Shadow Audit for FeedOutlierGuard
Evaluates:
1. Mathematical bounds: |ln(Os / Osharp)| <= 0.35 and |1/Os - 1/Osharp| <= 0.25
2. Shadow comparison on historical data: Before Guard vs After Guard
3. Rejected quote counts & reasons
4. Impact on coverage, calibration (ECE, Brier), and Net-CLV
"""

import math
import pandas as pd
import numpy as np

def validate_quote(odds_exec: float, odds_sharp: float, max_log_ratio: float = 0.35, max_prob_diff: float = 0.25):
    if pd.isna(odds_exec) or pd.isna(odds_sharp) or odds_exec <= 1.0 or odds_sharp <= 1.0:
        return False, "INVALID_ODDS", np.nan, np.nan
    log_ratio = abs(math.log(odds_exec / odds_sharp))
    prob_diff = abs(1.0 / odds_exec - 1.0 / odds_sharp)
    if log_ratio > max_log_ratio:
        return False, f"LOG_RATIO_EXCEEDED (|ln|={log_ratio:.4f} > {max_log_ratio})", log_ratio, prob_diff
    if prob_diff > max_prob_diff:
        return False, f"PROB_DIFF_EXCEEDED (|diff|={prob_diff:.4f} > {max_prob_diff})", log_ratio, prob_diff
    return True, "PASS", log_ratio, prob_diff

def calculate_ece(probs, outcomes, n_bins=10):
    bin_boundaries = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    n = len(probs)
    if n == 0:
        return np.nan
    for i in range(n_bins):
        bin_mask = (probs > bin_boundaries[i]) & (probs <= bin_boundaries[i+1])
        bin_n = np.sum(bin_mask)
        if bin_n > 0:
            bin_acc = np.mean(outcomes[bin_mask])
            bin_conf = np.mean(probs[bin_mask])
            ece += (bin_n / n) * abs(bin_acc - bin_conf)
    return ece

def main():
    df = pd.read_csv("data/research/epic81/EPIC81_QUALIFIED_BETS.csv")
    print(f"Loaded {len(df):,} total prediction rows from EPIC 81.")

    # Filter to exact line matches where closing sharp odds are available
    df_eval = df[df["line_status"] == "EXACT_MATCH"].copy()
    print(f"Exact line matches with valid closing odds: {len(df_eval):,}")

    guard_results = []
    for _, row in df_eval.iterrows():
        o_exec = row["exec_odds"]
        o_sharp = row["close_odds"]
        passed, reason, log_r, p_diff = validate_quote(o_exec, o_sharp)
        guard_results.append({
            "guard_pass": passed,
            "rejection_reason": reason,
            "log_ratio": log_r,
            "prob_diff": p_diff
        })

    df_guard = pd.DataFrame(guard_results, index=df_eval.index)
    df_eval = pd.concat([df_eval, df_guard], axis=1)

    # Breakdown by market
    markets = ["1X2", "AH", "OU"]
    summary_records = []

    for mkt in markets:
        sub = df_eval[df_eval["market"] == mkt].copy()
        if len(sub) == 0:
            continue
        
        # Qualified bets only (as per production threshold)
        sub_qual = sub[sub["is_qualified"] == True].copy()
        
        # Before Guard metrics
        n_before = len(sub_qual)
        clv_before = sub_qual["exact_clv_pct"].mean()
        roi_before = (sub_qual["pnl"].sum() / n_before) * 100.0 if n_before > 0 else np.nan
        brier_before = np.mean((sub_qual["model_prob"] - sub_qual["outcome"])**2) if n_before > 0 else np.nan
        ece_before = calculate_ece(sub_qual["model_prob"].values, sub_qual["outcome"].values) if n_before > 0 else np.nan

        # Apply Guard
        sub_after = sub_qual[sub_qual["guard_pass"] == True].copy()
        n_after = len(sub_after)
        n_rejected = n_before - n_after
        rejection_pct = (n_rejected / n_before * 100.0) if n_before > 0 else 0.0

        clv_after = sub_after["exact_clv_pct"].mean() if n_after > 0 else np.nan
        roi_after = (sub_after["pnl"].sum() / n_after) * 100.0 if n_after > 0 else np.nan
        brier_after = np.mean((sub_after["model_prob"] - sub_after["outcome"])**2) if n_after > 0 else np.nan
        ece_after = calculate_ece(sub_after["model_prob"].values, sub_after["outcome"].values) if n_after > 0 else np.nan

        summary_records.append({
            "market": mkt,
            "total_candidates": len(sub),
            "qual_before": n_before,
            "qual_after": n_after,
            "rejected_count": n_rejected,
            "rejection_pct": round(rejection_pct, 2),
            "clv_before": round(clv_before, 2),
            "clv_after": round(clv_after, 2),
            "roi_before": round(roi_before, 2),
            "roi_after": round(roi_after, 2),
            "brier_before": round(brier_before, 4),
            "brier_after": round(brier_after, 4),
            "ece_before": round(ece_before, 4),
            "ece_after": round(ece_after, 4)
        })

    df_sum = pd.DataFrame(summary_records)
    print("\n--- FEED OUTLIER GUARD HISTORICAL COMPARISON SUMMARY ---")
    print(df_sum.to_string(index=False))

    # Rejection reasons breakdown
    rejections = df_eval[df_eval["guard_pass"] == False]
    print(f"\nTotal Outlier Quotes Rejected across all exact matches: {len(rejections)}")
    print(rejections["rejection_reason"].value_counts().to_string())

if __name__ == "__main__":
    main()
