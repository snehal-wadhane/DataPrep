"""
AI-powered data cleaning service with plain-English explanations.
"""
import re
import numpy as np
import pandas as pd
from typing import List, Dict, Any, Optional
from datetime import datetime


# ── Validation helpers ────────────────────────────────────────────────────────

AADHAAR_RE = re.compile(r"^\d{12}$")
PAN_RE     = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
PHONE_RE   = re.compile(r"^[6-9]\d{9}$")
EMAIL_RE   = re.compile(r"^[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}$")
PIN_RE     = re.compile(r"^\d{6}$")


def verhoeff_check(number: str) -> bool:
    """Validate Aadhaar checksum using Verhoeff algorithm."""
    d = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],
         [3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],
         [6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],
         [9,8,7,6,5,4,3,2,1,0]]
    p = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],
         [8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],
         [2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]
    inv = [0,4,3,2,1,5,6,7,8,9]
    c = 0
    for i, digit in enumerate(reversed(number)):
        c = d[c][p[i % 8][int(digit)]]
    return c == 0


def validate_domain_field(col_name: str, value: Any) -> Optional[str]:
    """Return error string or None if valid."""
    col_lower = col_name.lower()
    val_str = str(value).strip().replace(" ", "")
    if "aadhaar" in col_lower or "aadhar" in col_lower or "uid" in col_lower:
        if not AADHAAR_RE.match(val_str):
            return f"Invalid Aadhaar format (expected 12 digits)"
    if "pan" in col_lower:
        if not PAN_RE.match(val_str.upper()):
            return f"Invalid PAN format (expected ABCDE1234F)"
    if "phone" in col_lower or "mobile" in col_lower:
        if not PHONE_RE.match(val_str):
            return f"Invalid Indian phone number (expected 10 digits starting with 6-9)"
    if "email" in col_lower:
        if not EMAIL_RE.match(str(value).strip()):
            return f"Invalid email format"
    if "pin" in col_lower and "code" in col_lower:
        if not PIN_RE.match(val_str):
            return f"Invalid PIN code (expected 6 digits)"
    if "age" in col_lower:
        try:
            age = float(value)
            if age < 0 or age > 120:
                return f"Age {age} outside valid range [0-120]"
        except (ValueError, TypeError):
            pass
    if any(k in col_lower for k in ["income", "salary", "wage"]):
        try:
            inc = float(value)
            if inc < 0:
                return f"Negative income/salary value"
        except (ValueError, TypeError):
            pass
    return None


# ── Cleaning actions ──────────────────────────────────────────────────────────

def _log(action_type, column, description, rows_affected, before=None, after=None, confidence=1.0):
    return {
        "action_type": action_type,
        "column": column,
        "description": description,
        "rows_affected": int(rows_affected) if rows_affected is not None else 0,
        "before_value": str(before) if before is not None else None,
        "after_value": str(after) if after is not None else None,
        "confidence": float(confidence),
        "timestamp": datetime.utcnow().isoformat(),
    }


def clean_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    """Rename columns to snake_case, replacing dots/brackets with underscores and deduplicating."""
    logs = []
    rename_map = {}
    used_names: set = set()
    final_cols = []

    for col in df.columns:
        # Replace ALL non-word chars (dots, brackets, spaces, etc.) with underscores
        new_col = re.sub(r"[^\w]", "_", str(col))
        new_col = re.sub(r"_+", "_", new_col).strip("_").lower()
        if not new_col:
            new_col = f"col_{len(final_cols)}"

        # Deduplicate: if name already used, append a counter
        base_name = new_col
        counter = 1
        while new_col in used_names:
            new_col = f"{base_name}_{counter}"
            counter += 1

        used_names.add(new_col)
        final_cols.append(new_col)

        if new_col != str(col):
            rename_map[col] = new_col

    if rename_map:
        df = df.rename(columns=rename_map)
        logs.append(_log(
            "column_rename", None,
            f"Renamed {len(rename_map)} column(s) to snake_case",
            0
        ))
    return df, logs


def remove_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    logs = []
    before = len(df)
    df = df.drop_duplicates()
    removed = before - len(df)
    if removed > 0:
        logs.append(_log(
            "deduplication", None,
            f"Removed {removed} exact duplicate rows ({removed}/{before} = {removed/before*100:.1f}%)",
            removed
        ))
    return df, logs


def impute_nulls(df: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    logs = []
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        if null_count == 0:
            continue

        col_data = df[col]
        if pd.api.types.is_numeric_dtype(col_data):
            numeric = pd.to_numeric(col_data, errors="coerce")
            skewness = float(abs(numeric.skew())) if not numeric.isna().all() else 0.0
            if skewness > 1.0:
                fill_val = float(numeric.median())
                method = "median"
            else:
                fill_val = float(numeric.mean())
                method = "mean"
            if pd.notna(fill_val):
                df[col] = col_data.fillna(fill_val)
                logs.append(_log(
                    "null_imputation", col,
                    f"Filled {null_count} missing values in '{col}' with {method} "
                    f"({fill_val:,.2f}) because distribution skewness={skewness:.2f}",
                    null_count, before=None, after=round(fill_val, 4), confidence=0.85
                ))
        else:
            mode_series = col_data.mode()
            if not mode_series.empty:
                fill_val = mode_series.iloc[0]
                df[col] = col_data.fillna(fill_val)
                logs.append(_log(
                    "null_imputation", col,
                    f"Filled {null_count} missing values in '{col}' with mode value '{fill_val}'",
                    null_count, before=None, after=fill_val, confidence=0.8
                ))
    return df, logs


def detect_outliers(df: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    """Flag outliers using IQR — does NOT remove them."""
    logs = []
    for col in df.columns:
        numeric = pd.to_numeric(df[col], errors="coerce")
        if numeric.isna().all():
            continue
        Q1 = numeric.quantile(0.25)
        Q3 = numeric.quantile(0.75)
        IQR = Q3 - Q1
        if IQR == 0:
            continue
        lower = Q1 - 1.5 * IQR
        upper = Q3 + 1.5 * IQR
        outlier_mask = (numeric < lower) | (numeric > upper)
        count = int(outlier_mask.sum())
        if count > 0:
            samples = numeric[outlier_mask].head(3).tolist()
            logs.append(_log(
                "outlier_detection", col,
                f"Flagged {count} outlier(s) in '{col}' outside [{lower:.2f}, {upper:.2f}] "
                f"(1.5×IQR). Sample values: {samples}",
                count, before=str(samples[:2]), confidence=0.9
            ))
    return df, logs


def standardize_types(df: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    logs = []
    for col in df.columns:
        if df[col].dtype == object:
            col_data = df[col].dropna()
            if len(col_data) == 0:
                continue

            # Sample 50 rows first to avoid slow full-column datetime parsing
            sample = col_data.head(50)

            # Try datetime on sample first
            try:
                sample_converted = pd.to_datetime(sample, errors="coerce")
                sample_rate = sample_converted.notna().sum() / len(sample)
                if sample_rate > 0.8:
                    # Sample passed — do full column conversion
                    converted = pd.to_datetime(df[col], errors="coerce")
                    success = int(converted.notna().sum())
                    if success / max(len(col_data), 1) > 0.8:
                        df[col] = converted
                        logs.append(_log(
                            "type_standardization", col,
                            f"Converted '{col}' to datetime ({success} values parsed successfully)",
                            success, confidence=0.9
                        ))
                        continue
            except Exception:
                pass

            # Try numeric (strip currency symbols)
            cleaned = df[col].astype(str).str.replace(r"[₹$€£,\s]", "", regex=True)
            numeric = pd.to_numeric(cleaned, errors="coerce")
            success = int(numeric.notna().sum())
            total = len(col_data)
            if total > 0 and success / total > 0.9:
                df[col] = numeric
                logs.append(_log(
                    "type_standardization", col,
                    f"Converted '{col}' to numeric after stripping currency symbols ({success}/{total} rows)",
                    success, confidence=0.85
                ))
    return df, logs


def validate_domain_rules(df: pd.DataFrame) -> list:
    """Run India-specific domain validation and return flag logs."""
    flags = []
    domain_cols = [
        c for c in df.columns
        if any(k in c.lower() for k in ["aadhaar", "aadhar", "pan", "phone", "mobile", "email", "pincode", "pin_code", "age", "income", "salary"])
    ]
    for col in domain_cols:
        col_data = df[col].dropna()
        # Cap at 500 rows per column to avoid hanging on large datasets
        if len(col_data) > 500:
            col_data = col_data.iloc[:500]
        for idx, val in col_data.items():
            err = validate_domain_field(col, val)
            if err:
                flags.append({
                    "row_index": int(idx),
                    "column": col,
                    "value": str(val),
                    "reason": err,
                    "severity": "high" if "Aadhaar" in err or "PAN" in err else "medium",
                    "anomaly_type": "domain_validation",
                    "fraud_score": 0.7 if "Aadhaar" in err else 0.4,
                })
            if len(flags) >= 200:
                return flags
    return flags


def compute_quality_score(df: pd.DataFrame, original_df: pd.DataFrame, cleaning_log: list) -> float:
    """Composite quality score 0-100."""
    if len(df) == 0:
        return 0.0

    null_pct = df.isna().mean().mean()
    null_score = max(0, 100 - null_pct * 100)

    # Dedup improvement
    dup_removed = sum(1 for l in cleaning_log if l["action_type"] == "deduplication")
    dedup_score = 100 if dup_removed == 0 else 80

    # Type consistency
    type_issues = sum(1 for l in cleaning_log if l["action_type"] == "outlier_detection")
    type_score = max(0, 100 - type_issues * 5)

    score = null_score * 0.4 + dedup_score * 0.3 + type_score * 0.3
    return round(min(100, max(0, score)), 1)


def clean_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    """Full cleaning pipeline. Returns cleaned df + metadata."""
    original_null_pct = round(float(df.isna().mean().mean() * 100), 2)
    original_df = df.copy()
    all_logs: List[Dict] = []

    df, logs = clean_columns(df); all_logs.extend(logs)
    df, logs = remove_duplicates(df); all_logs.extend(logs)
    df, logs = standardize_types(df); all_logs.extend(logs)
    df, logs = impute_nulls(df); all_logs.extend(logs)
    _, outlier_logs = detect_outliers(df); all_logs.extend(outlier_logs)

    domain_flags = validate_domain_rules(df)
    cleaned_null_pct = round(float(df.isna().mean().mean() * 100), 2)
    quality = compute_quality_score(df, original_df, all_logs)

    return {
        "df": df,
        "cleaning_log": all_logs,
        "domain_flags": domain_flags,
        "quality_score": quality,
        "null_pct_before": original_null_pct,
        "null_pct_after": cleaned_null_pct,
        "duplicate_count": sum(l["rows_affected"] for l in all_logs if l["action_type"] == "deduplication"),
    }
