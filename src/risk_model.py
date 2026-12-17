"""Step 3: train a predictive risk model on the SQL indicators.

Two models are compared with stratified 5-fold cross-validation:
    logistic regression  (scaled features, class-weighted) - easy to explain
    random forest        (class-weighted)                  - catches interactions

Every company is scored by a model that never saw it during training
(out-of-fold predictions), so the probabilities in the dashboard are honest.

Caveat worth saying out loud: the target is the set of problems we planted
ourselves, so the model is learning to rediscover our own rules. The point of
this step is to show the workflow (features -> validation -> calibrated scores
-> explanation), not to claim real-world accuracy. With real data the target
would come from past audit outcomes, which carry their own selection bias
(you only learn the outcome for companies someone chose to audit).

    python src/risk_model.py
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from config import AS_OF_DATE, DB_PATH, OUTPUT_DIR, SEED

FEATURES = [
    "vat_dev_latest", "vat_dev_last2", "vat_ratio_shift_vs_own_history",
    "worst_turnover_vs_sector", "worst_ct_vs_sector",
    "late_or_unfiled_count", "seriously_late_count", "not_filed_count", "max_days_late",
    "benford_chi_square", "benford_mad",
    "log_turnover", "company_age_years",
]
TOP_K = 50  # roughly one caseworker team's review capacity


def load(conn) -> pd.DataFrame:
    df = pd.read_sql("SELECT * FROM v_company_risk_indicators", conn)
    truth = pd.read_sql("SELECT company_num, GROUP_CONCAT(anomaly_type, ', ') AS planted_anomalies "
                        "FROM anomaly_truth GROUP BY company_num", conn)
    df = df.merge(truth, on="company_num", how="left")
    df["is_anomalous"] = df["planted_anomalies"].notna().astype(int)
    df["log_turnover"] = np.log10(df["latest_turnover"].clip(lower=1))
    df["company_age_years"] = (pd.Timestamp(AS_OF_DATE) - pd.to_datetime(df["company_reg_date"])).dt.days / 365.25
    return df


def reasons(r: pd.Series) -> str:
    out = []
    if r.pts_vat > 0:
        out.append(f"VAT/turnover {-r.vat_dev_last2:.0%} below sector median (last 2 yrs)")
    if r.pts_turnover > 0:
        out.append(f"turnover fell {-r.worst_turnover_vs_sector:.0%} more than sector in {int(r.worst_turnover_year)}")
    if r.pts_ct > 0:
        out.append(f"CT paid fell {-r.worst_ct_vs_sector:.0%} more than sector")
    if r.pts_late > 0:
        nf = f", {int(r.not_filed_count)} not filed" if r.not_filed_count else ""
        out.append(f"{int(r.late_or_unfiled_count)} late returns{nf}")
    if r.pts_benford > 0:
        out.append(f"invoice digits fail Benford test (p={r.benford_p_value:.1e})")
    return "; ".join(out) if out else "no indicator above threshold"


def precision_recall_at_k(y, score, k):
    top = np.argsort(-score)[:k]
    hits = y[top].sum()
    return hits / k, hits / y.sum()


def main():
    conn = sqlite3.connect(DB_PATH)
    df = load(conn)
    X = df[FEATURES].fillna(0).to_numpy()
    y = df["is_anomalous"].to_numpy()
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)

    models = {
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000)),
        "random_forest": RandomForestClassifier(n_estimators=400, min_samples_leaf=3, class_weight="balanced_subsample",
                                                random_state=SEED, n_jobs=-1),
    }
    results, oof = [], {}
    for name, model in models.items():
        p = cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1]
        oof[name] = p
        prec, rec = precision_recall_at_k(y, p, TOP_K)
        results.append(dict(model=name, roc_auc=roc_auc_score(y, p), pr_auc=average_precision_score(y, p),
                            **{f"precision_at_{TOP_K}": prec, f"recall_at_{TOP_K}": rec}))
    best = max(oof, key=lambda m: average_precision_score(y, oof[m]))
    rule = df["rule_risk_score"].to_numpy()
    for name, s in [("rule_based_score", rule), ("combined (0.5 rule + 0.5 model)", 0.5 * rule / 100 + 0.5 * oof[best])]:
        prec, rec = precision_recall_at_k(y, s, TOP_K)
        results.append(dict(model=name, roc_auc=roc_auc_score(y, s), pr_auc=average_precision_score(y, s),
                            **{f"precision_at_{TOP_K}": prec, f"recall_at_{TOP_K}": rec}))
    results = pd.DataFrame(results)
    df["model_risk_probability"] = oof[best]
    df["model_used"] = best

    # Feature importance / coefficients from a fit on all data (for explanation only).
    rf = models["random_forest"].fit(X, y)
    lr = models["logistic_regression"].fit(X, y)
    importance = pd.DataFrame({
        "feature": FEATURES,
        "random_forest_importance": rf.feature_importances_,
        "logistic_coefficient_std": lr[-1].coef_[0],
    }).sort_values("random_forest_importance", ascending=False)

    df["risk_reasons"] = df.apply(reasons, axis=1)
    # Case-queue priority: half transparent rules, half model. The rules keep every
    # flag explainable; the model adds signals the rules miss (e.g. a VAT ratio that
    # fell against the company's own history while staying near the sector median).
    df["combined_risk_score"] = (0.5 * df["rule_risk_score"] + 50 * df["model_risk_probability"]).round(1)
    df["combined_risk_band"] = pd.cut(df["combined_risk_score"], [-1, 15, 35, 101], labels=["Low", "Medium", "High"]).astype(str)
    df = df.sort_values(["combined_risk_score", "rule_risk_score"], ascending=False)
    df["priority_rank"] = np.arange(1, len(df) + 1)

    score_cols = ["company_num", "priority_rank", "combined_risk_score", "combined_risk_band",
                  "rule_risk_score", "rule_risk_band", "model_risk_probability",
                  "model_used", "risk_reasons", "pts_vat", "pts_turnover", "pts_ct", "pts_late", "pts_benford"]
    df[score_cols].to_sql("model_score", conn, if_exists="replace", index=False)
    conn.close()

    OUTPUT_DIR.mkdir(exist_ok=True)
    df.to_csv(OUTPUT_DIR / "company_risk_scores.csv", index=False)
    importance.to_csv(OUTPUT_DIR / "feature_importance.csv", index=False)
    write_report(results, importance, df, best)
    print(results.round(3).to_string(index=False))
    print(f"\nscores -> {OUTPUT_DIR / 'company_risk_scores.csv'}")


def write_report(results, importance, df, best):
    top = df.head(15)[["priority_rank", "company_num", "company_name", "sector_name", "combined_risk_score",
                       "rule_risk_score", "model_risk_probability", "planted_anomalies", "risk_reasons"]]
    band = pd.crosstab(df.combined_risk_band, df.is_anomalous.map({0: "no planted problem", 1: "planted problem"}))
    lines = [
        "# Model report",
        "",
        "_All data is synthetic. 'Planted problem' = an anomaly deliberately injected by `generate_data.py`._",
        "",
        f"Companies: {len(df):,}  |  with planted problems: {int(df.is_anomalous.sum())}  |  "
        f"5-fold stratified cross-validation, out-of-fold scores  |  model used for dashboard: **{best}**",
        "",
        "## Validation",
        "",
        results.round(3).to_markdown(index=False),
        "",
        f"Precision@{TOP_K}: of the {TOP_K} companies ranked riskiest, the share that really had a planted problem. "
        f"Recall@{TOP_K}: the share of all planted problems that made the top {TOP_K}.",
        "",
        "## Combined risk band vs planted problems",
        "",
        band.to_markdown(),
        "",
        "## What drives the model",
        "",
        importance.round(3).to_markdown(index=False),
        "",
        "## Top 15 of the case queue",
        "",
        top.assign(model_risk_probability=top.model_risk_probability.round(2)).to_markdown(index=False),
        "",
    ]
    (OUTPUT_DIR / "model_report.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
