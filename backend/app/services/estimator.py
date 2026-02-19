"""
ML estimation service: regression, time-series, statistical, BOQ.
"""
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional


# ── Regression ────────────────────────────────────────────────────────────────

def run_regression(df: pd.DataFrame, target_col: str, feature_cols: List[str], config: Dict) -> Dict[str, Any]:
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.linear_model import LinearRegression, Ridge
    from sklearn.model_selection import cross_val_score
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

    # Prep
    df_model = df[feature_cols + [target_col]].dropna()
    if len(df_model) < 10:
        raise ValueError(f"Insufficient data rows ({len(df_model)}) for regression")

    X = pd.get_dummies(df_model[feature_cols], drop_first=True).astype(float)
    y = pd.to_numeric(df_model[target_col], errors="coerce")
    valid = y.notna()
    X, y = X[valid], y[valid]

    if len(X) < 5:
        raise ValueError("Not enough valid numeric rows for regression")

    # Auto-select best model via CV
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    models = {
        "linear": LinearRegression(),
        "ridge": Ridge(alpha=1.0),
        "random_forest": RandomForestRegressor(n_estimators=100, random_state=42),
        "gradient_boosting": GradientBoostingRegressor(n_estimators=100, random_state=42),
    }
    best_name, best_score, best_model = None, -np.inf, None
    for name, model in models.items():
        try:
            scores = cross_val_score(model, X_scaled, y, cv=min(5, len(X)), scoring="r2")
            mean_score = scores.mean()
            if mean_score > best_score:
                best_score = mean_score
                best_name = name
                best_model = model
        except Exception:
            continue

    if best_model is None:
        best_model = LinearRegression()
        best_name = "linear"

    best_model.fit(X_scaled, y)
    y_pred = best_model.predict(X_scaled)

    r2   = round(float(r2_score(y, y_pred)), 4)
    rmse = round(float(np.sqrt(mean_squared_error(y, y_pred))), 4)
    mae  = round(float(mean_absolute_error(y, y_pred)), 4)

    # Feature importance
    if hasattr(best_model, "feature_importances_"):
        imp = dict(zip(X.columns.tolist(), best_model.feature_importances_.tolist()))
        imp = dict(sorted(imp.items(), key=lambda x: -x[1]))
    elif hasattr(best_model, "coef_"):
        imp = dict(zip(X.columns.tolist(), np.abs(best_model.coef_).tolist()))
        total = sum(imp.values()) or 1
        imp = {k: round(v / total, 4) for k, v in sorted(imp.items(), key=lambda x: -x[1])}
    else:
        imp = {}

    # Confidence intervals via bootstrap (quick)
    residuals = y.values - y_pred
    std_err = residuals.std()
    ci_lower = (y_pred - 1.96 * std_err).tolist()
    ci_upper = (y_pred + 1.96 * std_err).tolist()

    # Scenario analysis
    mean_pred = float(np.mean(y_pred))
    scenario = {
        "pessimistic": round(mean_pred * 0.8, 4),
        "base": round(mean_pred, 4),
        "optimistic": round(mean_pred * 1.2, 4),
    }

    predictions = []
    for i, (actual, pred) in enumerate(zip(y[:100].tolist(), y_pred[:100].tolist())):
        predictions.append({"index": i, "actual": round(actual, 4), "predicted": round(pred, 4)})

    return {
        "model_used": best_name,
        "metrics": {"r2": r2, "rmse": rmse, "mae": mae, "cv_r2": round(best_score, 4)},
        "feature_importance": imp,
        "scenario_analysis": scenario,
        "predictions": predictions,
        "ci_lower": ci_lower[:100],
        "ci_upper": ci_upper[:100],
        "sample_size": len(y),
        "confidence_level": 0.95,
        "status": "done",
    }


# ── Time Series ───────────────────────────────────────────────────────────────

def run_time_series(df: pd.DataFrame, target_col: str, config: Dict) -> Dict[str, Any]:
    periods = int(config.get("forecast_periods", 12))
    series = pd.to_numeric(df[target_col], errors="coerce").dropna().reset_index(drop=True)
    if len(series) < 4:
        raise ValueError("Need at least 4 data points for time series forecasting")

    n = len(series)
    t = np.arange(n)

    # Linear trend
    coeffs = np.polyfit(t, series, 1)
    slope, intercept = coeffs
    trend = slope * t + intercept

    # Seasonal residual (simple)
    residuals = series.values - trend
    seasonal_period = min(12, n // 2) if n >= 8 else 1
    seasonal = np.zeros(n)
    if seasonal_period > 1:
        for i in range(seasonal_period):
            idx = list(range(i, n, seasonal_period))
            if idx:
                seasonal[idx] = np.mean(residuals[idx])

    # Forecast
    t_future = np.arange(n, n + periods)
    forecast_trend = slope * t_future + intercept
    seasonal_future = [seasonal[i % seasonal_period] for i in range(periods)]
    forecast = forecast_trend + seasonal_future

    std_err = float(np.std(residuals))
    lower = (forecast - 1.96 * std_err).tolist()
    upper = (forecast + 1.96 * std_err).tolist()

    historical = [{"index": int(i), "value": round(float(v), 4)} for i, v in enumerate(series)]
    forecast_out = [
        {"index": int(n + i), "value": round(float(v), 4),
         "lower": round(float(lower[i]), 4), "upper": round(float(upper[i]), 4)}
        for i, v in enumerate(forecast)
    ]

    last = float(series.iloc[-1])
    scenario = {
        "pessimistic": round(float(forecast[-1]) * 0.85, 4),
        "base": round(float(forecast[-1]), 4),
        "optimistic": round(float(forecast[-1]) * 1.15, 4),
    }

    return {
        "model_used": "linear_trend_seasonal",
        "historical": historical,
        "forecast": forecast_out,
        "metrics": {"trend_slope": round(float(slope), 4), "std_error": round(std_err, 4)},
        "scenario_analysis": scenario,
        "predictions": forecast_out[:100],
        "sample_size": n,
        "forecast_periods": periods,
        "status": "done",
    }


# ── Statistical Analysis ──────────────────────────────────────────────────────

def run_statistical(df: pd.DataFrame, config: Dict) -> Dict[str, Any]:
    numeric_df = df.select_dtypes(include=[np.number])
    if numeric_df.empty:
        raise ValueError("No numeric columns found for statistical analysis")

    # Descriptive stats
    desc = numeric_df.describe().round(4).to_dict()

    # Skewness & kurtosis
    skew = {col: round(float(numeric_df[col].skew()), 4) for col in numeric_df}
    kurt = {col: round(float(numeric_df[col].kurt()), 4) for col in numeric_df}

    # Normality test
    normality = {}
    for col in numeric_df.columns:
        series = numeric_df[col].dropna()
        if len(series) >= 8:
            try:
                from scipy.stats import normaltest
                stat, p = normaltest(series)
                normality[col] = {"statistic": round(float(stat), 4), "p_value": round(float(p), 4), "is_normal": p > 0.05}
            except Exception:
                pass

    # Correlation
    if len(numeric_df.columns) > 1:
        corr = numeric_df.corr().round(4).to_dict()
    else:
        corr = {}

    # Build a row-per-column summary for the predictions table
    summary_rows = []
    for col in numeric_df.columns:
        row = {"column": col}
        row.update({k: round(v, 4) if isinstance(v, float) else v for k, v in desc.get(col, {}).items()})
        row["skewness"] = skew.get(col)
        row["kurtosis"] = kurt.get(col)
        norm = normality.get(col, {})
        row["is_normal"] = norm.get("is_normal")
        summary_rows.append(row)

    return {
        "model_used": "statistical_analysis",
        "predictions": summary_rows,       # one row per column — shown in UI table
        "descriptive_stats": desc,
        "skewness": skew,
        "kurtosis": kurt,
        "normality_tests": normality,
        "correlation_matrix": corr,
        "metrics": {"columns_analyzed": len(numeric_df.columns), "rows": len(numeric_df)},
        "status": "done",
    }


# ── BOQ Estimation ────────────────────────────────────────────────────────────

def run_boq(df: pd.DataFrame, config: Dict) -> Dict[str, Any]:
    qty_col  = config.get("qty_column")
    rate_col = config.get("rate_column")
    desc_col = config.get("description_column")
    contingency_pct = float(config.get("contingency_pct", 10))
    overhead_pct    = float(config.get("overhead_pct", 15))

    if not qty_col or qty_col not in df.columns:
        qty_col = next((c for c in df.columns if "qty" in c.lower() or "quantity" in c.lower()), None)
    if not rate_col or rate_col not in df.columns:
        rate_col = next((c for c in df.columns if "rate" in c.lower() or "unit" in c.lower() or "price" in c.lower()), None)

    if not qty_col or not rate_col:
        raise ValueError("Could not identify quantity and rate columns. Specify them in config.")

    qty  = pd.to_numeric(df[qty_col], errors="coerce").fillna(0)
    rate = pd.to_numeric(df[rate_col], errors="coerce").fillna(0)
    amounts = qty * rate

    items = []
    for i in range(len(df)):
        desc = str(df[desc_col].iloc[i]) if desc_col and desc_col in df.columns else f"Item {i+1}"
        items.append({
            "item": i + 1,
            "description": desc[:80],
            "qty": round(float(qty.iloc[i]), 2),
            "unit_rate": round(float(rate.iloc[i]), 2),
            "amount": round(float(amounts.iloc[i]), 2),
        })

    base_total      = float(amounts.sum())
    contingency     = base_total * contingency_pct / 100
    overhead        = base_total * overhead_pct / 100
    grand_total     = base_total + contingency + overhead

    scenario = {
        "pessimistic": round(grand_total * 1.2, 2),
        "base": round(grand_total, 2),
        "optimistic": round(grand_total * 0.9, 2),
    }

    return {
        "model_used": "boq_estimation",
        "items": items,
        "predictions": items,          # alias so UI can access via est.predictions
        "base_total": round(base_total, 2),
        "contingency": round(contingency, 2),
        "contingency_pct": contingency_pct,
        "overhead": round(overhead, 2),
        "overhead_pct": overhead_pct,
        "grand_total": round(grand_total, 2),
        "scenario_analysis": scenario,
        "metrics": {"line_items": len(items), "base_total": round(base_total, 2), "grand_total": round(grand_total, 2)},
        "status": "done",
    }


# ── Main dispatcher ───────────────────────────────────────────────────────────

def run_estimation(df: pd.DataFrame, model_type: str, target_col: Optional[str],
                   feature_cols: Optional[List[str]], config: Optional[Dict]) -> Dict[str, Any]:
    config = config or {}
    if model_type == "regression":
        if not target_col:
            raise ValueError("target_column is required for regression")
        feats = feature_cols or [c for c in df.columns if c != target_col]
        return run_regression(df, target_col, feats, config)
    elif model_type == "time_series":
        if not target_col:
            raise ValueError("target_column is required for time_series")
        return run_time_series(df, target_col, config)
    elif model_type == "statistical":
        return run_statistical(df, config)
    elif model_type == "boq":
        return run_boq(df, config)
    else:
        raise ValueError(f"Unknown model_type: {model_type}")
