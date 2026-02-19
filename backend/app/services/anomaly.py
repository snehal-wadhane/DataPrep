"""
Anomaly & fraud detection service.
"""
import pandas as pd
import numpy as np
from typing import List, Dict, Any


def _iqr_flags(df: pd.DataFrame) -> List[Dict]:
    flags = []
    for col in df.select_dtypes(include=[np.number]).columns:
        series = df[col].dropna()
        if len(series) < 4:
            continue
        Q1, Q3 = series.quantile(0.25), series.quantile(0.75)
        IQR = Q3 - Q1
        if IQR == 0:
            continue
        extreme_low  = Q1 - 3 * IQR
        extreme_high = Q3 + 3 * IQR
        # Vectorized: only iterate over actual outlier rows
        outlier_mask = (series < extreme_low) | (series > extreme_high)
        for idx, val in series[outlier_mask].items():
            flags.append({
                "row_index": int(idx),
                "column": col,
                "value": str(round(float(val), 4)),
                "reason": f"Extreme outlier in '{col}': {val:.2f} is outside [{extreme_low:.2f}, {extreme_high:.2f}] (3×IQR)",
                "severity": "high",
                "anomaly_type": "statistical_outlier",
                "fraud_score": 0.6,
                "status": "pending",
            })
            if len(flags) >= 200:
                return flags
    return flags


def _frequency_flags(df: pd.DataFrame) -> List[Dict]:
    flags = []
    for col in df.select_dtypes(include=["object", "category"]).columns:
        counts = df[col].value_counts(normalize=True)
        if len(counts) < 2:
            continue
        threshold = 0.01
        rare = set(counts[counts < threshold].index)
        if not rare:
            continue
        # Vectorized: filter to only rows with rare values
        rare_mask = df[col].isin(rare)
        for idx, val in df[col][rare_mask].items():
            freq = counts.get(val, 0)
            flags.append({
                "row_index": int(idx),
                "column": col,
                "value": str(val),
                "reason": f"Rare value '{val}' in '{col}' (occurs {freq*100:.2f}% of rows)",
                "severity": "low",
                "anomaly_type": "rare_value",
                "fraud_score": 0.2,
                "status": "pending",
            })
            if len(flags) >= 200:
                return flags
    return flags


def _duplicate_id_flags(df: pd.DataFrame) -> List[Dict]:
    flags = []
    id_cols = [c for c in df.columns if any(k in c.lower() for k in ["aadhaar", "aadhar", "pan", "uid", "id_no"])]
    for col in id_cols:
        dupes = df[df.duplicated(subset=[col], keep=False)][col]
        seen = set()
        for idx, val in dupes.items():
            val_str = str(val)
            if val_str not in seen:
                seen.add(val_str)
                rows_with_val = df[df[col] == val].index.tolist()
                if len(rows_with_val) > 1:
                    flags.append({
                        "row_index": int(idx),
                        "column": col,
                        "value": val_str,
                        "reason": f"Duplicate {col} '{val_str}' appears in {len(rows_with_val)} rows ({rows_with_val[:5]})",
                        "severity": "high",
                        "anomaly_type": "duplicate_id",
                        "fraud_score": 0.9,
                        "status": "pending",
                    })
    return flags


def _income_age_flags(df: pd.DataFrame) -> List[Dict]:
    flags = []
    age_col = next((c for c in df.columns if "age" in c.lower()), None)
    inc_col = next((c for c in df.columns if any(k in c.lower() for k in ["income", "salary"])), None)
    if not age_col or not inc_col:
        return flags

    age_num = pd.to_numeric(df[age_col], errors="coerce")
    inc_num = pd.to_numeric(df[inc_col], errors="coerce")

    # Vectorized: young with high income
    mask_young = (age_num < 18) & (inc_num > 100000)
    for idx in df[mask_young].index:
        flags.append({
            "row_index": int(idx),
            "column": inc_col,
            "value": str(inc_num[idx]),
            "reason": f"Income {inc_num[idx]:,.0f} suspicious for age {age_num[idx]} (below 18)",
            "severity": "high",
            "anomaly_type": "income_age_mismatch",
            "fraud_score": 0.75,
            "status": "pending",
        })

    # Vectorized: old with very high income
    mask_old = (age_num > 80) & (inc_num > 5000000)
    for idx in df[mask_old].index:
        flags.append({
            "row_index": int(idx),
            "column": inc_col,
            "value": str(inc_num[idx]),
            "reason": f"Income {inc_num[idx]:,.0f} suspicious for age {age_num[idx]} (above 80)",
            "severity": "medium",
            "anomaly_type": "income_age_mismatch",
            "fraud_score": 0.5,
            "status": "pending",
        })
    return flags


def run_anomaly_detection(df: pd.DataFrame) -> Dict[str, Any]:
    all_flags: List[Dict] = []
    all_flags.extend(_iqr_flags(df))
    all_flags.extend(_duplicate_id_flags(df))
    all_flags.extend(_income_age_flags(df))
    # Limit rare value flags to keep noise down
    freq_flags = _frequency_flags(df)
    all_flags.extend(freq_flags[:50])

    # Per-row fraud score (max of all flags for that row)
    fraud_scores: Dict[int, float] = {}
    for flag in all_flags:
        ri = flag.get("row_index")
        if ri is not None:
            fraud_scores[ri] = max(fraud_scores.get(ri, 0), flag.get("fraud_score", 0))

    # Summary
    by_type: Dict[str, int] = {}
    for f in all_flags:
        t = f.get("anomaly_type", "unknown")
        by_type[t] = by_type.get(t, 0) + 1

    return {
        "flags": all_flags,
        "total_flags": len(all_flags),
        "fraud_scores": fraud_scores,
        "by_type": by_type,
        "high_risk_rows": [ri for ri, sc in fraud_scores.items() if sc >= 0.7],
    }