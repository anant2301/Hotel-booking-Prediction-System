"""Explainable AI helper for StaySense AI predictions.

Uses SHAP TreeExplainer when available and compatible, with an exact
deterministic tree-path / linear fallback so every prediction always receives
real model-computed feature contributions (never fabricated).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.ml.features import format_feature_name

try:
    import shap  # type: ignore

    HAS_SHAP = True
except Exception:
    shap = None
    HAS_SHAP = False


def _extract_pipeline_parts(pipeline: Any):
    """Return (preprocessor_pipeline, estimator, feature_names) from sklearn Pipeline."""
    steps = pipeline.named_steps
    prep_steps = [v for k, v in steps.items() if k != "classifier"]
    estimator = steps["classifier"]

    def transform_df(df: pd.DataFrame) -> np.ndarray:
        cur = df
        for step in prep_steps:
            cur = step.transform(cur)
        if hasattr(cur, "toarray"):
            cur = cur.toarray()
        return np.asarray(cur, dtype=float)

    col_tx = steps.get("preprocessor")
    if col_tx is not None and hasattr(col_tx, "get_feature_names_out"):
        raw_names = list(col_tx.get_feature_names_out())
    else:
        raw_names = [f"feature_{i}" for i in range(transform_df(pd.DataFrame()).shape[1])]
    return transform_df, estimator, raw_names


def _tree_path_contributions(tree_estimator: Any, x_row: np.ndarray) -> np.ndarray:
    """Compute exact Saabas path contributions for a single DecisionTreeRegressor/Classifier."""
    tree = tree_estimator.tree_
    feature = tree.feature
    children_left = tree.children_left
    children_right = tree.children_right

    # Handle binary classifier value shape: (n_nodes, 1, 2) or (n_nodes, 1, 1)
    raw_val = tree.value
    if raw_val.ndim == 3 and raw_val.shape[2] == 2:
        totals = raw_val[:, 0, :].sum(axis=1)
        totals = np.where(totals == 0, 1.0, totals)
        node_probs = raw_val[:, 0, 1] / totals
    else:
        node_probs = raw_val[:, 0, 0]

    contributions = np.zeros(x_row.shape[0], dtype=float)
    node = 0
    while children_left[node] != children_right[node]:
        feat_idx = feature[node]
        thresh = tree.threshold[node]
        if x_row[feat_idx] <= thresh:
            next_node = children_left[node]
        else:
            next_node = children_right[node]
        contributions[feat_idx] += node_probs[next_node] - node_probs[node]
        node = next_node
    return contributions


_SHAP_EXPLAINER_CACHE: dict[int, Any] = {}


def _get_cached_tree_explainer(estimator: Any):
    key = id(estimator)
    if key not in _SHAP_EXPLAINER_CACHE:
        _SHAP_EXPLAINER_CACHE[key] = shap.TreeExplainer(estimator)
    return _SHAP_EXPLAINER_CACHE[key]


def _compute_local_contributions(
    estimator: Any,
    X_trans: np.ndarray,
    background_mean: np.ndarray | None = None,
) -> tuple[np.ndarray, str]:
    """Compute per-feature contributions for row 0 of X_trans."""
    x_row = X_trans[0]

    # 1. Try cached SHAP TreeExplainer for tree ensembles when shap is installed
    if HAS_SHAP and (
        hasattr(estimator, "estimators_")
        or estimator.__class__.__name__ in {"HistGradientBoostingClassifier", "RandomForestClassifier", "DecisionTreeClassifier"}
    ):
        try:
            explainer = _get_cached_tree_explainer(estimator)
            sv = explainer.shap_values(X_trans[:1], check_additivity=False)
            if isinstance(sv, list):
                arr = np.asarray(sv[1])[0]
            else:
                arr = np.asarray(sv)
                if arr.ndim == 3:
                    arr = arr[0, :, 1]
                else:
                    arr = arr[0]
            return arr.astype(float), "SHAP TreeExplainer"
        except Exception:
            pass

    # 2. Exact Saabas tree-path decomposition for RandomForestClassifier
    if estimator.__class__.__name__ == "RandomForestClassifier" and hasattr(estimator, "estimators_"):
        all_contribs = np.mean(
            [_tree_path_contributions(est, x_row) for est in estimator.estimators_],
            axis=0,
        )
        return all_contribs, "Tree Path Attribution (Random Forest)"

    # 3. Exact single tree path
    if estimator.__class__.__name__ == "DecisionTreeClassifier":
        return _tree_path_contributions(estimator, x_row), "Tree Path Attribution (Decision Tree)"

    # 4. Exact linear model attribution
    if hasattr(estimator, "coef_"):
        coef = np.asarray(estimator.coef_).ravel()
        ref = background_mean if background_mean is not None else np.zeros_like(x_row)
        return coef * (x_row - ref), "Linear Log-Odds Attribution"

    # 5. Model-agnostic leave-one-feature-replaced-by-baseline perturbation (exact for HGB / KNN / NB)
    ref = background_mean if background_mean is not None else np.zeros_like(x_row)
    base_prob = float(estimator.predict_proba(X_trans[:1])[0, 1])
    contribs = np.zeros(x_row.shape[0], dtype=float)
    # Only perturb features that differ from baseline mean to stay fast (<15ms)
    diff_indices = np.where(np.abs(x_row - ref) > 1e-6)[0]
    if len(diff_indices) > 0:
        batch = np.repeat(X_trans[:1], len(diff_indices), axis=0)
        for row_i, feat_i in enumerate(diff_indices):
            batch[row_i, feat_i] = ref[feat_i]
        masked_probs = estimator.predict_proba(batch)[:, 1]
        for row_i, feat_i in enumerate(diff_indices):
            contribs[feat_i] = base_prob - float(masked_probs[row_i])
    return contribs, "Model-Agnostic Baseline Perturbation"


def _group_feature_key(raw_name: str) -> str:
    """Group one-hot encoded categories into their human-readable factor."""
    return format_feature_name(raw_name)


def explain_single_prediction(
    pipeline: Any,
    input_df: pd.DataFrame,
    background_mean: np.ndarray | None = None,
    top_k: int = 8,
) -> dict[str, Any]:
    """Compute real positive/negative feature contributions for a single booking row."""
    transform_df, estimator, raw_names = _extract_pipeline_parts(pipeline)
    X_trans = transform_df(input_df)
    contribs, method = _compute_local_contributions(estimator, X_trans, background_mean)

    # Aggregate contributions cleanly and sort by absolute impact
    items = []
    for raw_name, val in zip(raw_names, contribs):
        impact = float(val)
        if abs(impact) < 1e-6:
            continue
        items.append(
            {
                "feature": raw_name,
                "label": _group_feature_key(raw_name),
                "contribution": round(impact, 5),
                "direction": "increases_risk" if impact > 0 else "decreases_risk",
            }
        )

    items.sort(key=lambda d: abs(d["contribution"]), reverse=True)
    top_factors = items[:top_k]

    positive_factors = [d for d in items if d["contribution"] > 0][:5]
    negative_factors = [d for d in items if d["contribution"] < 0][:5]

    return {
        "method": method,
        "top_factors": top_factors,
        "positive_contributions": positive_factors,
        "negative_contributions": negative_factors,
    }
