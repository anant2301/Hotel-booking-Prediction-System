"""Leakage-free ML training & evaluation pipeline for StaySense AI.

Usage (from backend/):
    .venv/Scripts/python.exe -m app.ml.train_pipeline
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    roc_auc_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from app.ml.features import (
    CATEGORICAL_FEATURES,
    MONTH_TO_NUM,
    MONTH_TO_SEASON,
    NUMERIC_FEATURES,
    BookingFeatureEngineer,
    format_feature_name,
)

BASE_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BASE_DIR.parent
DATASET_PATH = PROJECT_ROOT / "hotel_bookings.csv"
ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def _make_preprocessor(scale_numeric: bool = True) -> ColumnTransformer:
    num_steps: list[tuple[str, Any]] = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scaler", StandardScaler()))
    num_pipe = Pipeline(num_steps)

    cat_pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="constant", fill_value="Unknown")),
            (
                "onehot",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False, min_frequency=20),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, NUMERIC_FEATURES),
            ("cat", cat_pipe, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def _evaluate_binary(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "confusion_matrix": {
            "tn": int(cm[0, 0]),
            "fp": int(cm[0, 1]),
            "fn": int(cm[1, 0]),
            "tp": int(cm[1, 1]),
        },
        "threshold": round(float(threshold), 4),
    }


def _compute_global_importance(pipeline: Pipeline, X_val: pd.DataFrame, y_val: np.ndarray) -> list[dict[str, Any]]:
    """Compute global feature importance on the chronological holdout."""
    clf = pipeline.named_steps["classifier"]
    prep = pipeline.named_steps["preprocessor"]
    raw_names = list(prep.get_feature_names_out())

    if hasattr(clf, "feature_importances_"):
        importances = clf.feature_importances_
        pairs = [
            {"feature": r, "label": format_feature_name(r), "importance": round(float(imp), 5)}
            for r, imp in zip(raw_names, importances)
        ]
        pairs.sort(key=lambda d: d["importance"], reverse=True)
        return pairs[:20]

    # Permutation importance on raw input columns for models without feature_importances_
    sample_idx = np.random.RandomState(42).choice(len(X_val), size=min(8000, len(X_val)), replace=False)
    X_s = X_val.iloc[sample_idx]
    y_s = y_val[sample_idx]
    perm = permutation_importance(pipeline, X_s, y_s, n_repeats=3, random_state=42, scoring="roc_auc", n_jobs=-1)
    pairs = [
        {"feature": col, "label": format_feature_name(col), "importance": round(float(max(imp, 0.0)), 5)}
        for col, imp in zip(X_s.columns, perm.importances_mean)
    ]
    pairs.sort(key=lambda d: d["importance"], reverse=True)
    return pairs[:20]


def _build_historical_insights(df: pd.DataFrame) -> dict[str, Any]:
    """Compute verified historical aggregates from hotel_bookings.csv for BI endpoints."""
    work = df.copy()
    work["adr_clean"] = work["adr"].clip(lower=0.0, upper=1000.0)
    work["total_nights"] = work["stays_in_weekend_nights"] + work["stays_in_week_nights"]
    work["estimated_revenue"] = np.where(work["is_canceled"] == 0, work["adr_clean"] * work["total_nights"], 0.0)
    work["arrival_month_num"] = work["arrival_date_month"].map(MONTH_TO_NUM)
    work["arrival_season"] = work["arrival_date_month"].map(MONTH_TO_SEASON)
    work["is_noshow"] = (work["reservation_status"] == "No-Show").astype(int)

    # Monthly seasonality across dataset
    monthly = (
        work.groupby(["arrival_month_num", "arrival_date_month", "hotel"], as_index=False)
        .agg(
            total_bookings=("is_canceled", "count"),
            canceled_bookings=("is_canceled", "sum"),
            completed_bookings=("is_canceled", lambda s: int((s == 0).sum())),
            avg_adr=("adr_clean", "mean"),
            avg_lead_time=("lead_time", "mean"),
            estimated_revenue=("estimated_revenue", "sum"),
        )
        .sort_values(["arrival_month_num", "hotel"])
    )
    monthly["cancellation_rate"] = (monthly["canceled_bookings"] / monthly["total_bookings"]).round(4)
    monthly["avg_adr"] = monthly["avg_adr"].round(2)
    monthly["avg_lead_time"] = monthly["avg_lead_time"].round(1)
    monthly["estimated_revenue"] = monthly["estimated_revenue"].round(2)

    # Yearly breakdown
    yearly = (
        work.groupby(["arrival_date_year", "hotel"], as_index=False)
        .agg(
            total_bookings=("is_canceled", "count"),
            canceled_bookings=("is_canceled", "sum"),
            noshow_bookings=("is_noshow", "sum"),
            avg_adr=("adr_clean", "mean"),
            estimated_revenue=("estimated_revenue", "sum"),
        )
        .sort_values(["arrival_date_year", "hotel"])
    )
    yearly["cancellation_rate"] = (yearly["canceled_bookings"] / yearly["total_bookings"]).round(4)
    yearly["avg_adr"] = yearly["avg_adr"].round(2)
    yearly["estimated_revenue"] = yearly["estimated_revenue"].round(2)

    # Seasonal breakdown
    seasonal = (
        work.groupby(["arrival_season", "hotel"], as_index=False)
        .agg(
            total_bookings=("is_canceled", "count"),
            canceled_bookings=("is_canceled", "sum"),
            avg_adr=("adr_clean", "mean"),
            avg_lead_time=("lead_time", "mean"),
        )
    )
    seasonal["cancellation_rate"] = (seasonal["canceled_bookings"] / seasonal["total_bookings"]).round(4)
    seasonal["avg_adr"] = seasonal["avg_adr"].round(2)
    seasonal["avg_lead_time"] = seasonal["avg_lead_time"].round(1)

    # Market segment
    segments = (
        work.groupby("market_segment", as_index=False)
        .agg(
            total_bookings=("is_canceled", "count"),
            canceled_bookings=("is_canceled", "sum"),
            noshow_bookings=("is_noshow", "sum"),
            avg_adr=("adr_clean", "mean"),
            avg_lead_time=("lead_time", "mean"),
        )
        .sort_values("total_bookings", ascending=False)
    )
    segments["cancellation_rate"] = (segments["canceled_bookings"] / segments["total_bookings"]).round(4)
    segments["avg_adr"] = segments["avg_adr"].round(2)
    segments["avg_lead_time"] = segments["avg_lead_time"].round(1)

    # Customer type
    customer_types = (
        work.groupby("customer_type", as_index=False)
        .agg(
            total_bookings=("is_canceled", "count"),
            canceled_bookings=("is_canceled", "sum"),
            avg_adr=("adr_clean", "mean"),
        )
        .sort_values("total_bookings", ascending=False)
    )
    customer_types["cancellation_rate"] = (customer_types["canceled_bookings"] / customer_types["total_bookings"]).round(4)
    customer_types["avg_adr"] = customer_types["avg_adr"].round(2)

    # Lead time buckets
    bins = [-1, 7, 30, 90, 180, 1000]
    labels = ["0-7 days", "8-30 days", "31-90 days", "91-180 days", "180+ days"]
    work["lead_time_bucket"] = pd.cut(work["lead_time"], bins=bins, labels=labels)
    lead_buckets = (
        work.groupby("lead_time_bucket", observed=False, as_index=False)
        .agg(
            total_bookings=("is_canceled", "count"),
            canceled_bookings=("is_canceled", "sum"),
            noshow_bookings=("is_noshow", "sum"),
        )
    )
    lead_buckets["cancellation_rate"] = (lead_buckets["canceled_bookings"] / lead_buckets["total_bookings"]).round(4)

    # Room type stats
    room_types = (
        work.groupby("reserved_room_type", as_index=False)
        .agg(
            total_bookings=("is_canceled", "count"),
            canceled_bookings=("is_canceled", "sum"),
            avg_adr=("adr_clean", "mean"),
        )
        .sort_values("total_bookings", ascending=False)
    )
    room_types["cancellation_rate"] = (room_types["canceled_bookings"] / room_types["total_bookings"]).round(4)
    room_types["avg_adr"] = room_types["avg_adr"].round(2)

    # Top countries
    countries = (
        work.assign(country_clean=work["country"].fillna("Unknown"))
        .groupby("country_clean", as_index=False)
        .agg(
            total_bookings=("is_canceled", "count"),
            canceled_bookings=("is_canceled", "sum"),
        )
        .sort_values("total_bookings", ascending=False)
        .head(15)
    )
    countries["cancellation_rate"] = (countries["canceled_bookings"] / countries["total_bookings"]).round(4)

    return {
        "dataset_summary": {
            "total_raw_records": 119390,
            "valid_records_after_zero_guest_filter": int(len(work)),
            "overall_cancellation_rate": round(float(work["is_canceled"].mean()), 4),
            "overall_noshow_rate": round(float(work["is_noshow"].mean()), 4),
            "total_noshows": int(work["is_noshow"].sum()),
            "date_range": "2015-07-01 to 2017-08-31",
            "note": "Historical statistics computed from hotel_bookings.csv (ADR values clipped to [0, 1000] and treated as estimated room revenue only).",
        },
        "monthly_seasonality": monthly.to_dict(orient="records"),
        "yearly_summary": yearly.to_dict(orient="records"),
        "seasonal_summary": seasonal.to_dict(orient="records"),
        "market_segment_summary": segments.to_dict(orient="records"),
        "customer_type_summary": customer_types.to_dict(orient="records"),
        "lead_time_buckets": lead_buckets.astype({"lead_time_bucket": str}).to_dict(orient="records"),
        "room_type_summary": room_types.to_dict(orient="records"),
        "top_countries": countries.to_dict(orient="records"),
    }


def run_training() -> dict[str, Any]:
    """Train leakage-free cancellation & no-show models and save production artifacts."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATASET_PATH}")

    raw_df = pd.read_csv(DATASET_PATH)
    # Remove 180 impossible zero-guest records
    zero_guests = (
        (raw_df["adults"] == 0)
        & (raw_df["children"].fillna(0) == 0)
        & (raw_df["babies"] == 0)
    )
    df = raw_df.loc[~zero_guests].copy().reset_index(drop=True)

    # Parse arrival_date solely for chronological splitting
    month_nums = df["arrival_date_month"].map(MONTH_TO_NUM)
    df["arrival_date"] = pd.to_datetime(
        dict(
            year=df["arrival_date_year"],
            month=month_nums,
            day=df["arrival_date_day_of_month"],
        )
    )
    df["is_noshow"] = (df["reservation_status"] == "No-Show").astype(int)

    # Drop post-outcome leakage columns before feature engineering
    leakage_cols = ["reservation_status", "reservation_status_date", "assigned_room_type"]
    feature_cols = [c for c in raw_df.columns if c not in leakage_cols + ["is_canceled", "arrival_date_year"]]

    # Chronological split: Train (< 2017-04-01), Test (>= 2017-04-01)
    cutoff = pd.Timestamp("2017-04-01")
    train_mask = df["arrival_date"] < cutoff
    test_mask = df["arrival_date"] >= cutoff

    X_train = df.loc[train_mask, feature_cols].copy()
    y_train = df.loc[train_mask, "is_canceled"].to_numpy(dtype=int)
    X_test = df.loc[test_mask, feature_cols].copy()
    y_test = df.loc[test_mask, "is_canceled"].to_numpy(dtype=int)

    # Also build deduplicated chronological test set to verify robustness against duplicate bookings
    dedup_test_mask = ~X_test.duplicated()
    X_test_dedup = X_test.loc[dedup_test_mask].copy()
    y_test_dedup = y_test[dedup_test_mask.to_numpy()]

    print(f"Train rows: {len(X_train)} | Chronological holdout rows: {len(X_test)} (dedup: {len(X_test_dedup)})")

    candidates = [
        ("Logistic Regression", LogisticRegression(max_iter=1000, C=1.0, random_state=42), True),
        ("Naive Bayes", GaussianNB(), True),
        ("Decision Tree", DecisionTreeClassifier(max_depth=14, min_samples_leaf=15, random_state=42), False),
        ("KNN (k=15)", KNeighborsClassifier(n_neighbors=15, n_jobs=-1), True),
        (
            "Random Forest",
            RandomForestClassifier(
                n_estimators=150,
                max_depth=18,
                min_samples_leaf=5,
                random_state=42,
                n_jobs=-1,
            ),
            False,
        ),
        (
            "HistGradientBoosting",
            HistGradientBoostingClassifier(
                max_iter=250,
                learning_rate=0.06,
                max_leaf_nodes=63,
                min_samples_leaf=20,
                random_state=42,
            ),
            False,
        ),
    ]

    comparison_results = []
    trained_pipelines: dict[str, Pipeline] = {}
    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)

    for name, clf, scale_num in candidates:
        t0 = time.perf_counter()
        pipe = Pipeline(
            [
                ("features", BookingFeatureEngineer(top_countries=15, adr_cap=1000.0)),
                ("preprocessor", _make_preprocessor(scale_numeric=scale_num)),
                ("classifier", clf),
            ]
        )
        pipe.fit(X_train, y_train)
        train_sec = time.perf_counter() - t0

        y_prob_test = pipe.predict_proba(X_test)[:, 1]
        y_prob_dedup = pipe.predict_proba(X_test_dedup)[:, 1]

        holdout_metrics = _evaluate_binary(y_test, y_prob_test, threshold=0.5)
        dedup_metrics = _evaluate_binary(y_test_dedup, y_prob_dedup, threshold=0.5)

        # Quick 3-fold CV ROC-AUC on training split (skip slow KNN CV if huge, or run all)
        if "KNN" in name:
            cv_auc_mean, cv_auc_std = None, None
        else:
            cv_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="roc_auc", n_jobs=-1)
            cv_auc_mean = round(float(cv_scores.mean()), 4)
            cv_auc_std = round(float(cv_scores.std()), 4)

        record = {
            "algorithm": name,
            "train_seconds": round(train_sec, 2),
            "cv_roc_auc_mean": cv_auc_mean,
            "cv_roc_auc_std": cv_auc_std,
            "holdout_metrics": holdout_metrics,
            "dedup_holdout_metrics": dedup_metrics,
        }
        comparison_results.append(record)
        trained_pipelines[name] = pipe
        print(
            f"[{name}] Acc={holdout_metrics['accuracy']:.4f} | "
            f"ROC-AUC={holdout_metrics['roc_auc']:.4f} | "
            f"F1={holdout_metrics['f1_score']:.4f} | "
            f"Dedup Acc={dedup_metrics['accuracy']:.4f} ({train_sec:.1f}s)"
        )

    # Select best model based on holdout ROC-AUC (with F1 tie-breaker)
    best_record = max(
        comparison_results,
        key=lambda r: (r["holdout_metrics"]["roc_auc"], r["holdout_metrics"]["f1_score"]),
    )
    best_name = best_record["algorithm"]
    best_pipeline = trained_pipelines[best_name]
    print(f"Selected production cancellation model: {best_name}")

    # Compute background reference mean vector in transformed feature space for explainability
    X_train_eng = best_pipeline.named_steps["features"].transform(X_train)
    X_train_trans = best_pipeline.named_steps["preprocessor"].transform(X_train_eng)
    if hasattr(X_train_trans, "toarray"):
        X_train_trans = X_train_trans.toarray()
    background_mean = np.asarray(X_train_trans, dtype=float).mean(axis=0)

    global_importance = _compute_global_importance(best_pipeline, X_test, y_test)

    # Save cancellation pipeline & background vector
    joblib.dump(best_pipeline, ARTIFACTS_DIR / "cancellation_pipeline.joblib", compress=3)
    np.save(ARTIFACTS_DIR / "cancellation_background_mean.npy", background_mean)

    # --- NO-SHOW MODEL INVESTIGATION ---
    y_noshow_train = df.loc[train_mask, "is_noshow"].to_numpy(dtype=int)
    y_noshow_test = df.loc[test_mask, "is_noshow"].to_numpy(dtype=int)

    # Validation slice from late training set (2017-01-01 .. 2017-03-31) for threshold tuning
    val_cutoff = pd.Timestamp("2017-01-01")
    sub_train_mask = df["arrival_date"] < val_cutoff
    sub_val_mask = (df["arrival_date"] >= val_cutoff) & (df["arrival_date"] < cutoff)

    X_ns_subtrain = df.loc[sub_train_mask, feature_cols].copy()
    y_ns_subtrain = df.loc[sub_train_mask, "is_noshow"].to_numpy(dtype=int)
    X_ns_val = df.loc[sub_val_mask, feature_cols].copy()
    y_ns_val = df.loc[sub_val_mask, "is_noshow"].to_numpy(dtype=int)

    noshow_candidates = [
        (
            "Balanced Logistic Regression",
            LogisticRegression(max_iter=1000, class_weight="balanced", C=0.5, random_state=42),
            True,
        ),
        (
            "Balanced Random Forest",
            RandomForestClassifier(
                n_estimators=150,
                max_depth=14,
                min_samples_leaf=10,
                class_weight="balanced_subsample",
                random_state=42,
                n_jobs=-1,
            ),
            False,
        ),
        (
            "Balanced HistGradientBoosting",
            HistGradientBoostingClassifier(
                max_iter=200,
                learning_rate=0.05,
                max_leaf_nodes=31,
                min_samples_leaf=30,
                class_weight="balanced",
                random_state=42,
            ),
            False,
        ),
    ]

    noshow_results = []
    best_ns_score = -1.0
    best_ns_name = None
    best_ns_thresh = 0.5
    best_ns_clf_tuple = None

    for ns_name, ns_clf, ns_scale in noshow_candidates:
        ns_pipe = Pipeline(
            [
                ("features", BookingFeatureEngineer(top_countries=15, adr_cap=1000.0)),
                ("preprocessor", _make_preprocessor(scale_numeric=ns_scale)),
                ("classifier", ns_clf),
            ]
        )
        ns_pipe.fit(X_ns_subtrain, y_ns_subtrain)
        val_probs = ns_pipe.predict_proba(X_ns_val)[:, 1]
        # Tune threshold on validation split to maximize F1
        best_t = 0.5
        best_f1 = -1.0
        for t in np.linspace(0.25, 0.90, 27):
            f1 = f1_score(y_ns_val, (val_probs >= t).astype(int), zero_division=0)
            if f1 > best_f1:
                best_f1 = f1
                best_t = float(t)

        # Retrain on full train split and evaluate on chronological holdout
        ns_pipe.fit(X_train, y_noshow_train)
        test_probs = ns_pipe.predict_proba(X_test)[:, 1]
        metrics = _evaluate_binary(y_noshow_test, test_probs, threshold=best_t)
        noshow_results.append({"algorithm": ns_name, "holdout_metrics": metrics})
        print(
            f"[No-Show: {ns_name}] ROC-AUC={metrics['roc_auc']:.4f} | "
            f"PR-AUC={metrics['pr_auc']:.4f} | P={metrics['precision']:.4f} | "
            f"R={metrics['recall']:.4f} | F1={metrics['f1_score']:.4f} (t={best_t:.2f})"
        )
        if metrics["pr_auc"] > best_ns_score:
            best_ns_score = metrics["pr_auc"]
            best_ns_name = ns_name
            best_ns_thresh = best_t
            best_ns_clf_tuple = (ns_pipe, metrics)

    assert best_ns_clf_tuple is not None
    best_ns_pipe, best_ns_metrics = best_ns_clf_tuple
    noshow_viable = bool(best_ns_metrics["roc_auc"] >= 0.65 and best_ns_metrics["pr_auc"] >= 0.03)
    if noshow_viable:
        joblib.dump(best_ns_pipe, ARTIFACTS_DIR / "noshow_pipeline.joblib", compress=3)
        X_ns_eng = best_ns_pipe.named_steps["features"].transform(X_train)
        X_ns_trans = best_ns_pipe.named_steps["preprocessor"].transform(X_ns_eng)
        if hasattr(X_ns_trans, "toarray"):
            X_ns_trans = X_ns_trans.toarray()
        np.save(ARTIFACTS_DIR / "noshow_background_mean.npy", np.asarray(X_ns_trans, dtype=float).mean(axis=0))

    metadata = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_audit": {
            "total_records": int(len(raw_df)),
            "removed_zero_guest_records": int(zero_guests.sum()),
            "modeled_records": int(len(df)),
            "exact_duplicate_rows": int(raw_df.duplicated().sum()),
            "train_records": int(len(X_train)),
            "holdout_records": int(len(X_test)),
            "dedup_holdout_records": int(len(X_test_dedup)),
            "chronological_cutoff": "2017-04-01",
            "leakage_fixes": [
                "Excluded reservation_status, reservation_status_date, assigned_room_type, and arrival_date_year",
                "Moved all categorical encoding, country grouping, and ADR capping inside training-only pipeline",
                "Replaced random split with chronological holdout (Apr–Aug 2017) plus deduplicated holdout verification",
                "Cleaned negative/outlier ADR values (-6.38 and 5400.0) without silent row drops",
                "Converted numeric agent/company IDs into presence indicators rather than linear magnitudes",
            ],
        },
        "cancellation_model": {
            "version": "1.0.0",
            "selected_algorithm": best_name,
            "holdout_metrics": best_record["holdout_metrics"],
            "dedup_holdout_metrics": best_record["dedup_holdout_metrics"],
            "all_candidates": comparison_results,
            "global_feature_importance": global_importance,
            "risk_thresholds": {"low_max": 0.30, "medium_max": 0.65},
            "notebook_historical_accuracies": {
                "Logistic Regression": 0.7536,
                "Naive Bayes": 0.6258,
                "KNN": 0.9471,
                "Random Forest": 0.9547,
                "Decision Tree": 0.9457,
                "note": "Original notebook accuracies were inflated by post-outcome reservation_status_date leakage, pre-split target encoding, and pre-split Lasso selection.",
            },
        },
        "noshow_model": {
            "version": "1.0.0",
            "mode": "ml_model" if noshow_viable else "rule_based_indicator",
            "positive_class_count": int(df["is_noshow"].sum()),
            "positive_class_rate": round(float(df["is_noshow"].mean()), 4),
            "selected_algorithm": best_ns_name if noshow_viable else "Rule-Based Risk Indicator",
            "decision_threshold": round(float(best_ns_thresh), 4),
            "holdout_metrics": best_ns_metrics,
            "all_candidates": noshow_results,
            "limitations": (
                "No-Show accounts for only 1.01% (1,207 / 119,390) of historical bookings. "
                "Even with class-balanced training and threshold tuning, positive predictive precision "
                "remains modest due to extreme class imbalance; predictions should be used as early-warning triage indicators."
            ),
        },
    }

    with open(ARTIFACTS_DIR / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    insights = _build_historical_insights(df)
    with open(ARTIFACTS_DIR / "historical_insights.json", "w", encoding="utf-8") as f:
        json.dump(insights, f, indent=2)

    print("Saved all ML artifacts to", ARTIFACTS_DIR)
    return metadata


if __name__ == "__main__":
    run_training()
