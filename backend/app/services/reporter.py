"""
Report generation service: PDF, DOCX, PPTX + data storytelling narrative.
"""
import os
from typing import Dict, Any, Optional, List
from datetime import datetime


# ── Domain Detection ─────────────────────────────────────────────────────────

_DOMAIN_SIGNALS = {
    "retail_customer": ["customer", "spending", "purchase", "loyalty", "spend", "shop",
                        "product", "category", "discount", "basket", "cart", "order",
                        "score", "mall", "store"],
    "hr_employee":     ["employee", "emp_id", "salary", "department", "hire", "position",
                        "performance", "attrition", "designation", "joining", "payroll",
                        "grade", "band", "appraisal", "leave"],
    "healthcare":      ["patient", "diagnosis", "treatment", "medication", "disease",
                        "bmi", "blood", "pressure", "glucose", "hospital", "doctor",
                        "appointment", "symptom", "clinical", "icd"],
    "finance_banking": ["account", "transaction", "balance", "loan", "credit", "debit",
                        "fraud", "payment", "amount", "interest", "emi", "bank",
                        "ifsc", "upi", "wallet"],
    "real_estate":     ["property", "price", "area", "bedroom", "sqft", "location",
                        "floor", "bhk", "rent", "flat", "house", "plot", "builder"],
    "education":       ["student", "marks", "grade", "attendance", "subject", "teacher",
                        "exam", "pass", "fail", "school", "college", "cgpa", "score"],
    "government_census":["state", "district", "population", "household", "literacy",
                         "village", "block", "ward", "scheme", "beneficiary", "ration"],
    "logistics":       ["delivery", "shipment", "weight", "distance", "vehicle",
                        "warehouse", "dispatch", "tracking", "courier", "route"],
    "sales_crm":       ["lead", "opportunity", "revenue", "deal", "pipeline",
                        "conversion", "campaign", "contact", "prospect", "crm"],
}

_DOMAIN_LABELS = {
    "retail_customer":  ("Retail / Customer Analytics", "customer or consumer"),
    "hr_employee":      ("HR / People Analytics",       "employee or staff member"),
    "healthcare":       ("Healthcare / Clinical Data",   "patient or clinical record"),
    "finance_banking":  ("Finance / Banking",            "financial transaction or account"),
    "real_estate":      ("Real Estate",                  "property listing"),
    "education":        ("Education / Academic",         "student or academic record"),
    "government_census":("Government / Census Data",     "household or administrative unit"),
    "logistics":        ("Logistics / Supply Chain",     "shipment or delivery"),
    "sales_crm":        ("Sales / CRM",                  "lead or sales opportunity"),
}

def _detect_domain(schema_info: List[Dict]) -> tuple:
    """Return (domain_key, domain_label, row_entity) based on column name signals."""
    all_names = " ".join(c.get("name", "").lower() for c in schema_info)
    scores: Dict[str, int] = {}
    for domain, keywords in _DOMAIN_SIGNALS.items():
        scores[domain] = sum(1 for kw in keywords if kw in all_names)
    best = max(scores, key=lambda d: scores[d])
    if scores[best] == 0:
        return ("generic", "General Dataset", "record")
    label, entity = _DOMAIN_LABELS[best]
    return (best, label, entity)


# ── Numeric column interpretation ────────────────────────────────────────────

def _interpret_numeric(col: Dict, domain: str, rows: int) -> str:
    """Return a data-analyst-style insight for a numeric column."""
    name  = col.get("name", "")
    mn    = col.get("min",  0) or 0
    mx    = col.get("max",  0) or 0
    mean  = col.get("mean", 0) or 0
    std   = col.get("std",  0) or 0
    rng   = mx - mn if mx != mn else 1

    n_lower = name.lower()

    # Coefficient of variation → spread label
    cv = std / abs(mean) if mean else 0
    spread = "highly variable" if cv > 0.5 else "moderately spread" if cv > 0.2 else "fairly consistent"

    # Skew hint: if mean is much closer to min than max, distribution is right-skewed
    skew_hint = ""
    if rng > 0:
        relative_mean = (mean - mn) / rng
        if relative_mean < 0.35:
            skew_hint = " The distribution is right-skewed — most values are low with a few very high outliers."
        elif relative_mean > 0.65:
            skew_hint = " The distribution is left-skewed — most values are high with a few very low ones."

    # Domain-aware label
    if any(k in n_lower for k in ["age", "year", "yrs"]):
        age_group = (
            "predominantly young (under 30)" if mean < 30 else
            "working-age adults (30–55)"     if mean < 55 else
            "senior population (55+)"
        )
        return (
            f"**{name}**: Ranges {mn:.0f}–{mx:.0f} years, averaging **{mean:.1f} years**. "
            f"This is a {age_group} dataset.{skew_hint}"
        )

    if any(k in n_lower for k in ["income", "salary", "wage", "earning", "ctc", "pay"]):
        return (
            f"**{name}**: Spans {mn:,.0f}–{mx:,.0f}, average **{mean:,.0f}**. "
            f"The {spread} spread (σ={std:,.0f}) indicates {'a wide economic mix — from lower-income to high-income individuals' if cv > 0.4 else 'a relatively uniform income band'}."
            f"{skew_hint}"
        )

    if any(k in n_lower for k in ["score", "rating", "rank", "grade", "index", "percentile"]):
        low_pct  = round((mean - mn) / rng * 100) if rng else 50
        interpretation = (
            "Most scores are low — there is significant room for improvement." if low_pct < 40 else
            "Scores cluster in the mid range — performance is average overall." if low_pct < 65 else
            "Scores skew high — this is a high-performing or well-rated group."
        )
        return (
            f"**{name}**: Scale {mn:.0f}–{mx:.0f}, average **{mean:.1f}**. "
            f"{interpretation}{skew_hint}"
        )

    if any(k in n_lower for k in ["price", "cost", "amount", "value", "revenue", "sales", "spend"]):
        return (
            f"**{name}**: Values range {mn:,.2f}–{mx:,.2f}, with a mean of **{mean:,.2f}**. "
            f"The {spread} values suggest {'diverse transaction sizes — worth segmenting into tiers' if cv > 0.4 else 'relatively uniform transaction values'}."
            f"{skew_hint}"
        )

    if any(k in n_lower for k in ["count", "quantity", "units", "num_", "no_of", "number"]):
        return (
            f"**{name}**: Ranges {mn:.0f}–{mx:.0f}, average **{mean:.1f}**. "
            f"{'High variance suggests irregular volumes — check for outlier events.' if cv > 0.5 else 'Volume is relatively stable across records.'}"
        )

    if any(k in n_lower for k in ["percent", "pct", "rate", "ratio", "proportion"]):
        return (
            f"**{name}**: Ranges {mn:.1f}%–{mx:.1f}%, averaging **{mean:.1f}%**. "
            f"{'A wide range suggests significant disparity across records.' if rng > 30 else 'Values are relatively concentrated.'}"
        )

    # Generic fallback with analyst tone
    return (
        f"**{name}**: Ranges {mn:,.2f}–{mx:,.2f}, mean **{mean:,.2f}** (σ={std:,.2f}, {spread})."
        f"{skew_hint}"
    )


# ── Relationship detection ────────────────────────────────────────────────────

def _find_relationships(schema_info: List[Dict]) -> List[str]:
    """Suggest likely variable relationships an analyst should investigate."""
    insights = []
    names    = [c.get("name", "").lower() for c in schema_info]
    numeric  = [c for c in schema_info if c.get("dtype") == "numeric"]

    def has(keywords):
        return any(any(kw in n for kw in keywords) for n in names)

    def col_mean(keywords):
        for c in numeric:
            if any(kw in c.get("name","").lower() for kw in keywords):
                return c.get("mean")
        return None

    # Age + income
    if has(["age", "year"]) and has(["income", "salary", "earn"]):
        insights.append(
            "**Age vs Income**: Older employees/customers typically earn more. "
            "Analyse whether income grows linearly with age or plateaus after a certain point."
        )

    # Income + spending/score
    if has(["income", "salary"]) and has(["spend", "score", "purchase", "amount"]):
        insights.append(
            "**Income vs Spending**: High income does not always mean high spending. "
            "Customers with moderate income but high spending scores are often the most valuable segment — identify them."
        )

    # Age + score/performance
    if has(["age"]) and has(["score", "rating", "grade", "performance"]):
        insights.append(
            "**Age vs Performance/Score**: Check whether younger or older groups score differently — "
            "this can reveal experience effects or generational patterns."
        )

    # Date + amount (trend)
    if has(["date", "time", "month", "year"]) and has(["amount", "revenue", "sales", "count"]):
        insights.append(
            "**Time Trend**: With a date and a value column, you can plot **trends over time** — "
            "identify seasonality, growth periods, or sudden drops."
        )

    # Gender/category + numeric
    if has(["gender", "sex"]) and numeric:
        insights.append(
            "**Gender Split**: Compare key numeric metrics (income, score, spending) "
            "across gender groups to identify potential disparities or targeting opportunities."
        )

    # Location + amount
    if has(["state", "city", "district", "region", "zone", "location"]) and has(["amount", "count", "income", "sales"]):
        insights.append(
            "**Geographic Analysis**: Map values across regions to identify **top-performing** "
            "and **underperforming** areas — useful for resource allocation and market expansion."
        )

    # Multiple scores → composite index
    score_cols = [c for c in numeric if any(kw in c.get("name","").lower() for kw in ["score","rating","index","rank"])]
    if len(score_cols) >= 2:
        names_str = " and ".join(f"**{c['name']}**" for c in score_cols[:3])
        insights.append(
            f"**Multiple Score Columns** ({names_str}): Consider building a **composite index** "
            f"by combining these scores — it gives a single ranking metric per record."
        )

    # High cardinality categorical + numeric → group analysis
    high_cat = [c for c in schema_info if c.get("dtype") == "categorical" and c.get("unique_count", 0) > 3]
    if high_cat and numeric:
        cat_name = high_cat[0].get("name", "")
        num_name = numeric[0].get("name", "")
        insights.append(
            f"**{cat_name} vs {num_name}**: Group the data by **{cat_name}** and compare "
            f"average **{num_name}** per group — this can reveal which category performs best."
        )

    return insights[:5]  # cap at 5 relationship insights


# ── What can you do with this data ───────────────────────────────────────────

_DOMAIN_ACTIONS = {
    "retail_customer": [
        "**Customer Segmentation**: Use clustering (K-Means) to group customers by spending behaviour and income — target each segment differently.",
        "**Churn Prediction**: Build a model to predict which customers will stop visiting based on past spending patterns.",
        "**Personalised Offers**: Identify low-income/high-spending customers — they are highly price-sensitive and respond well to targeted discounts.",
        "**Basket Analysis**: If product data is present, use association rules (Apriori) to find which products are bought together.",
        "**Loyalty Programme Optimisation**: Customers with high scores but low visits may respond to loyalty rewards.",
    ],
    "hr_employee": [
        "**Attrition Prediction**: Train a model to predict which employees are at risk of leaving — enabling proactive retention.",
        "**Pay Equity Analysis**: Compare salaries across gender, department, and tenure to identify potential pay gaps.",
        "**Performance Driver Analysis**: Understand which factors (department, experience, age) most influence performance scores.",
        "**Workforce Planning**: Analyse age and experience distribution to plan for retirements and skill gaps.",
        "**Recruitment Optimisation**: Use hiring channel and performance data to identify which sources produce the best performers.",
    ],
    "healthcare": [
        "**Risk Stratification**: Segment patients by risk level using clinical indicators to prioritise care resources.",
        "**Readmission Prediction**: Identify which patients are likely to be readmitted within 30 days.",
        "**Treatment Outcome Analysis**: Compare outcomes across treatment types, dosages, and patient demographics.",
        "**Disease Prevalence Mapping**: If location data is present, map disease concentration geographically.",
        "**Resource Utilisation**: Analyse appointment patterns to optimise doctor schedules and bed availability.",
    ],
    "finance_banking": [
        "**Fraud Detection**: Use anomaly detection and classification models to flag unusual transactions in real time.",
        "**Credit Scoring**: Build a model to assess credit risk based on transaction history and account behaviour.",
        "**Customer Lifetime Value**: Identify high-value customers based on transaction frequency and amounts.",
        "**Default Prediction**: Predict loan defaults before they occur using payment history patterns.",
        "**Spend Category Analysis**: Group transactions by category to understand where money flows.",
    ],
    "real_estate": [
        "**Price Prediction**: Build a regression model to predict property prices based on area, location, and amenities.",
        "**Investment Hotspots**: Identify localities where price-per-sqft is rising fastest.",
        "**Demand Forecasting**: Use listing activity over time to predict future demand by area.",
        "**Value Gap Analysis**: Find underpriced properties compared to similar listings in the same area.",
        "**Rental Yield Calculation**: Compare rental prices to purchase prices to identify high-yield investment zones.",
    ],
    "education": [
        "**Early Warning System**: Identify students at risk of failing based on attendance, marks, and behaviour.",
        "**Subject Performance Analysis**: Compare average scores across subjects to find curriculum weak spots.",
        "**Teacher Effectiveness**: If teacher IDs are present, correlate teacher assignments with student outcomes.",
        "**Cohort Tracking**: Follow a batch of students over time to measure learning progression.",
        "**Dropout Prediction**: Build a model to predict which students are likely to drop out.",
    ],
    "government_census": [
        "**Resource Allocation**: Identify districts or villages with the highest need for government schemes.",
        "**Beneficiary Targeting**: Match scheme eligibility criteria against census data to identify unreached populations.",
        "**Development Index**: Build a composite Human Development Index from available socio-economic variables.",
        "**Gap Analysis**: Compare actual vs expected beneficiary counts to find under-served areas.",
        "**Trend Monitoring**: Track how key indicators (literacy, income, population) have changed across survey periods.",
    ],
    "logistics": [
        "**Delivery Time Optimisation**: Identify routes or locations with consistently delayed deliveries.",
        "**Demand Forecasting**: Predict shipment volumes by region and time period for better warehouse planning.",
        "**Cost Driver Analysis**: Understand which factors (distance, weight, vehicle type) most drive shipping costs.",
        "**Anomaly Detection**: Flag unusually delayed or expensive shipments for investigation.",
        "**Carrier Performance**: Compare on-time delivery rates across different logistics partners.",
    ],
    "sales_crm": [
        "**Lead Scoring**: Build a model to rank leads by their likelihood to convert based on historical patterns.",
        "**Sales Forecasting**: Predict next quarter's revenue from current pipeline data.",
        "**Win/Loss Analysis**: Understand why deals are won or lost — identify patterns in deal size, industry, and sales rep.",
        "**Customer Acquisition Cost**: Calculate CAC by campaign type and optimise marketing spend.",
        "**Upsell/Cross-sell Opportunities**: Identify customers ready for upsell based on usage or purchase history.",
    ],
    "generic": [
        "**Descriptive Analysis**: Compute summary statistics to understand the distribution of each variable.",
        "**Correlation Analysis**: Check which numeric variables are correlated — this guides feature selection for ML.",
        "**Segmentation**: Use clustering to group similar records — even without domain context, this reveals natural patterns.",
        "**Outlier Investigation**: Review flagged anomalies — they often represent the most interesting or informative records.",
        "**Predictive Modelling**: Choose a target variable and build a regression or classification model.",
    ],
}


# ── Main storytelling engine ──────────────────────────────────────────────────

def build_story(
    dataset_info: Dict,
    schema_info: List[Dict],
    cleaning_log: List[Dict],
    anomaly_flags: List[Dict],
    estimation: Optional[Dict],
) -> Dict[str, Any]:
    """
    Build a data-analyst-style story. Returns:
      { "narrative": str, "sections": [ {title, body, icon}, ... ] }
    """
    name        = dataset_info.get("name", "Dataset")
    rows        = dataset_info.get("row_count", 0)
    cols        = dataset_info.get("column_count", 0)
    quality     = dataset_info.get("quality_score", 0)
    null_before = dataset_info.get("null_pct_before", 0)
    null_after  = dataset_info.get("null_pct_after", 0)

    numeric_cols  = [c for c in schema_info if c.get("dtype") == "numeric"]
    cat_cols      = [c for c in schema_info if c.get("dtype") == "categorical"]
    datetime_cols = [c for c in schema_info if c.get("dtype") == "datetime"]

    domain_key, domain_label, row_entity = _detect_domain(schema_info)
    quality_word = (
        "excellent" if quality >= 85 else
        "good"      if quality >= 70 else
        "moderate"  if quality >= 50 else "needs attention"
    )

    sections = []

    # ── 1. What is this dataset? ──────────────────────────────────────────────
    data_type_desc = []
    if numeric_cols:
        data_type_desc.append(f"{len(numeric_cols)} measurable/numeric attributes")
    if cat_cols:
        data_type_desc.append(f"{len(cat_cols)} categorical attributes")
    if datetime_cols:
        data_type_desc.append(f"{len(datetime_cols)} date/time fields")

    completeness = 100 - null_before
    completeness_note = (
        f"The data is **{completeness:.0f}% complete** before cleaning — "
        + ("excellent completeness." if completeness >= 95 else
           "good but some gaps were present." if completeness >= 80 else
           "notable gaps existed and were addressed during cleaning.")
    )

    what_body = (
        f"This is a **{domain_label}** dataset. Each of the **{rows:,} rows** represents a {row_entity}, "
        f"described by **{cols} attributes** — {', '.join(data_type_desc)}.\n\n"
        f"{completeness_note}\n\n"
        f"Overall data quality scored **{quality:.1f}/100** ({quality_word}), "
        f"{'making it ready for analysis with minimal caveats.' if quality >= 80 else 'meaning some care is needed when drawing conclusions.'}"
    )
    sections.append({"title": "What Is This Dataset?", "body": what_body, "icon": "database"})

    # ── 2. Key Numbers — what stands out ─────────────────────────────────────
    key_lines = []
    for col in numeric_cols[:6]:
        key_lines.append(_interpret_numeric(col, domain_key, rows))

    for col in cat_cols[:3]:
        n     = col.get("name", "")
        uniq  = col.get("unique_count", 0)
        samp  = col.get("sample_values", [])
        if uniq <= 10 and samp:
            key_lines.append(
                f"**{n}**: {uniq} distinct categories — {', '.join(str(s) for s in samp[:5])}."
            )
        elif uniq > 10:
            key_lines.append(
                f"**{n}**: High-cardinality field with {uniq} unique values — "
                f"consider grouping into broader categories for analysis."
            )

    if not key_lines:
        key_lines.append("No numeric columns detected — this dataset is primarily descriptive/text-based.")

    sections.append({
        "title": "Key Metrics at a Glance",
        "body": "\n\n".join(key_lines),
        "icon": "chart",
    })

    # ── 3. What the data quality journey tells us ─────────────────────────────
    action_types: Dict[str, int] = {}
    for entry in cleaning_log:
        t = entry.get("action_type", "other")
        action_types[t] = action_types.get(t, 0) + 1

    quality_lines = []
    if null_before == 0:
        quality_lines.append(
            "**No missing values** were present — this dataset arrived in excellent condition. "
            "This suggests a well-maintained data collection process."
        )
    elif null_before > 20:
        quality_lines.append(
            f"The raw data had **{null_before:.1f}% missing values** — a significant gap. "
            f"This could indicate incomplete data collection, optional fields, or data entry issues at the source. "
            f"After automated imputation, missing values were brought down to **{null_after:.1f}%**."
        )
    else:
        quality_lines.append(
            f"The raw data had **{null_before:.1f}% missing values**, which is manageable. "
            f"These were filled automatically using statistical methods (median for skewed fields, mean for symmetric ones)."
        )

    if "deduplication" in action_types:
        dupe_rows = sum(e.get("rows_affected", 0) for e in cleaning_log if e.get("action_type") == "deduplication")
        pct = round(dupe_rows / rows * 100, 1) if rows else 0
        quality_lines.append(
            f"**{dupe_rows} duplicate records** ({pct}% of total) were found and removed. "
            f"{'This is a moderate duplication rate — investigate the data entry process.' if pct > 5 else 'This is a low duplication rate — data entry appears disciplined.'}"
        )

    imp_cols = [e.get("column") for e in cleaning_log if e.get("action_type") == "null_imputation" and e.get("column")]
    if imp_cols:
        quality_lines.append(
            f"Missing values were imputed in: **{', '.join(imp_cols[:5])}**. "
            f"Review these columns carefully — imputed values are estimates, not actual observations."
        )

    type_cols = [e.get("column") for e in cleaning_log if e.get("action_type") == "type_standardization" and e.get("column")]
    if type_cols:
        quality_lines.append(
            f"Data types were automatically corrected for: **{', '.join(type_cols[:5])}**. "
            f"This often happens when numeric values are stored as text in source systems."
        )

    sections.append({
        "title": "Data Quality: What Was Fixed and Why It Matters",
        "body": "\n\n".join(quality_lines),
        "icon": "sparkles",
    })

    # ── 4. Patterns & Relationships to Explore ────────────────────────────────
    relationships = _find_relationships(schema_info)
    if relationships:
        rel_body = (
            "Based on the column structure, the following **variable relationships** are worth exploring:\n\n"
            + "\n\n".join(relationships)
        )
    else:
        rel_body = (
            "The dataset has a straightforward structure. "
            "Start by computing correlations between numeric variables and comparing group averages across categorical fields."
        )
    sections.append({"title": "Patterns & Relationships to Explore", "body": rel_body, "icon": "columns"})

    # ── 5. Anomalies — what they mean ─────────────────────────────────────────
    if anomaly_flags:
        total   = len(anomaly_flags)
        high    = sum(1 for f in anomaly_flags if f.get("severity") == "high")
        medium  = sum(1 for f in anomaly_flags if f.get("severity") == "medium")
        low_cnt = sum(1 for f in anomaly_flags if f.get("severity") == "low")

        anom_by_type: Dict[str, int] = {}
        for f in anomaly_flags:
            t = f.get("anomaly_type", "unknown")
            anom_by_type[t] = anom_by_type.get(t, 0) + 1

        risk_pct = round(total / rows * 100, 1) if rows else 0
        risk_level = (
            "a **low-risk dataset** — anomalies are rare and likely data entry noise" if risk_pct < 2 else
            "a **moderate-risk dataset** — anomalies deserve investigation"           if risk_pct < 10 else
            "a **high-risk dataset** — a significant share of records have issues"
        )
        anom_lines = [
            f"**{total} records** ({risk_pct}% of data) were flagged — this is {risk_level}.",
            f"Severity: **{high} high** · {medium} medium · {low_cnt} low.",
        ]

        if "statistical_outlier" in anom_by_type:
            n = anom_by_type["statistical_outlier"]
            anom_lines.append(
                f"**{n} statistical outliers** were found (values beyond 3×IQR). "
                "These may be genuine extreme cases (e.g., a very high-earning customer) or data entry errors. "
                "Do not automatically remove them — investigate first."
            )
        if "duplicate_id" in anom_by_type:
            n = anom_by_type["duplicate_id"]
            anom_lines.append(
                f"**{n} duplicate identity records** — the same ID appears in multiple rows. "
                "This is a serious data integrity issue that could lead to double-counting in reports."
            )
        if "domain_validation" in anom_by_type:
            n = anom_by_type["domain_validation"]
            anom_lines.append(
                f"**{n} records failed domain validation** (Aadhaar, PAN, phone, email formats). "
                "These cannot be used in official submissions until corrected at the source."
            )
        if "income_age_mismatch" in anom_by_type:
            n = anom_by_type["income_age_mismatch"]
            anom_lines.append(
                f"**{n} income-age inconsistencies** — high income for very young or very old individuals. "
                "These may represent data entry errors or genuinely unusual cases worth investigating."
            )
        if high > 0:
            anom_lines.append(
                f"**Action required**: The {high} high-severity flag(s) must be resolved before "
                "this dataset is used for any official report, model training, or policy decision."
            )

        sections.append({"title": "Anomalies: What They Mean for Your Analysis", "body": "\n\n".join(anom_lines), "icon": "alert"})
    else:
        sections.append({
            "title": "Anomalies: What They Mean for Your Analysis",
            "body": (
                "**No anomalies were detected** — all records passed statistical and domain checks. "
                "This is a clean, reliable dataset ready for analysis and reporting."
            ),
            "icon": "check",
        })

    # ── 6. Estimation results ─────────────────────────────────────────────────
    if estimation:
        metrics  = estimation.get("metrics", {})
        model    = estimation.get("model_used", "ML model")
        scenario = estimation.get("scenario_analysis", {})
        fi       = estimation.get("feature_importance", {})
        r2       = metrics.get("r2")
        rmse     = metrics.get("rmse")
        mae      = metrics.get("mae")

        est_lines = [f"A **{model}** model was trained and evaluated on this dataset."]

        if r2 is not None:
            r2f = float(r2)
            r2_interp = (
                f"The model explains **{r2f*100:.1f}%** of the variance in the target variable — "
                + ("an excellent predictive fit." if r2f > 0.9 else
                   "a good fit, suitable for business use." if r2f > 0.75 else
                   "a moderate fit — the model captures the main trends but misses nuances." if r2f > 0.5 else
                   "a weak fit — consider adding more features or trying a different model.")
            )
            est_lines.append(r2_interp)
            if rmse:
                est_lines.append(
                    f"The average prediction error is **{rmse}** (RMSE)"
                    + (f", or **{mae}** (MAE)" if mae else "") + ". "
                    "A smaller error means predictions are closer to actual values."
                )

        if fi:
            top = sorted(fi.items(), key=lambda x: abs(float(x[1])), reverse=True)[:3]
            fi_str = ", ".join(f"**{k}** ({float(v):.3f})" for k, v in top)
            est_lines.append(
                f"**What drives the prediction most**: {fi_str}. "
                "Focus data collection efforts on improving the quality of these variables."
            )

        if scenario:
            est_lines.append(
                f"**Scenario Planning**: Under a pessimistic scenario → **{scenario.get('pessimistic','N/A')}**, "
                f"base case → **{scenario.get('base','N/A')}**, "
                f"optimistic → **{scenario.get('optimistic','N/A')}**."
            )

        sections.append({"title": "Modelling Results & What They Mean", "body": "\n\n".join(est_lines), "icon": "chart"})

    # ── 7. What can you do with this data ────────────────────────────────────
    actions = _DOMAIN_ACTIONS.get(domain_key, _DOMAIN_ACTIONS["generic"])
    action_body = (
        f"Based on this **{domain_label}** dataset, here are the most valuable analyses you can perform:\n\n"
        + "\n\n".join(f"{i+1}. {a}" for i, a in enumerate(actions))
    )
    sections.append({"title": "What Can You Do With This Data?", "body": action_body, "icon": "lightbulb"})

    # ── 8. Analyst recommendations ────────────────────────────────────────────
    recs = []
    if anomaly_flags and any(f.get("severity") == "high" for f in anomaly_flags):
        recs.append("**Fix high-severity anomalies first.** Do not use this data for official reporting until those records are verified or corrected.")
    if null_before > 15:
        recs.append(f"**Investigate the source of missing data.** {null_before:.0f}% null rate suggests a collection or systems issue — fixing it upstream is better than imputing forever.")
    if quality < 70:
        recs.append(f"**Quality score is {quality:.0f}/100.** Establish a data quality SLA at the source system to prevent repeated cleaning overhead.")
    if any(c.get("dtype") == "categorical" and c.get("unique_count", 0) > 50 for c in schema_info):
        recs.append("**Recode high-cardinality columns.** Fields with 50+ unique text values are hard to use in models — group them into meaningful buckets.")
    if datetime_cols:
        recs.append("**Leverage the time dimension.** Date/time columns enable trend analysis, seasonality detection, and cohort studies — don't ignore them.")
    recs.append("**Document business rules** for any imputed or corrected columns so future analysts understand what was changed and why.")
    recs.append("**Version this dataset.** Save both the raw and cleaned files so you can always trace back to the original source data.")

    rec_body = "\n\n".join(f"{i+1}. {r}" for i, r in enumerate(recs))
    sections.append({"title": "Analyst Recommendations", "body": rec_body, "icon": "lightbulb"})

    # ── Combine into narrative text ───────────────────────────────────────────
    narrative_parts = [f"# Data Story: {name} ({domain_label})\n"]
    for sec in sections:
        narrative_parts.append(f"## {sec['title']}\n\n{sec['body']}")
    narrative = "\n\n".join(narrative_parts)

    return {"narrative": narrative, "sections": sections}


# ── PDF Generation ────────────────────────────────────────────────────────────

def generate_pdf(output_path: str, dataset_info: Dict, schema_info: List[Dict],
                 cleaning_log: list, anomaly_flags: list,
                 estimation: Optional[Dict], template: str, language: str,
                 story: Dict) -> str:
    import re
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                    TableStyle, HRFlowable, PageBreak)

    # ── Colour palette (all readable on white paper) ──────────────────────────
    C_TEAL    = colors.HexColor("#007a62")
    C_BLUE    = colors.HexColor("#1d4ed8")
    C_RED     = colors.HexColor("#b91c1c")
    C_AMBER   = colors.HexColor("#92400e")
    C_BLACK   = colors.HexColor("#111827")
    C_GREY    = colors.HexColor("#374151")
    C_LGREY   = colors.HexColor("#f3f4f6")   # light grey row background
    C_LGREY2  = colors.HexColor("#e5e7eb")   # slightly darker alt row
    C_HDRFILL = colors.HexColor("#1e3a5f")   # dark navy header fill
    C_WHITE   = colors.white

    # ── Paragraph styles — explicit fontName/fontSize/textColor, no inheritance ─
    def _ps(name, font="Helvetica", size=10, color=C_BLACK, leading=14, space_after=4):
        return ParagraphStyle(name, fontName=font, fontSize=size,
                              textColor=color, leading=leading, spaceAfter=space_after)

    title_style = _ps("T", "Helvetica-Bold", 22, C_TEAL,  26, 6)
    sub_style   = _ps("S", "Helvetica",      13, C_GREY,  16, 4)
    h2_style    = _ps("H", "Helvetica-Bold", 13, C_BLUE,  16, 4)
    body_style  = _ps("B", "Helvetica",      10, C_BLACK, 14, 3)

    def _esc(text: str) -> str:
        """Escape XML special characters so ReportLab doesn't choke."""
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def render_body(text: str):
        """Render paragraph with **bold** markers as proper ReportLab XML."""
        parts = re.split(r"\*\*(.+?)\*\*", text)
        xml_parts = []
        for i, part in enumerate(parts):
            safe = _esc(part)
            xml_parts.append(f"<b>{safe}</b>" if i % 2 == 1 else safe)
        # Wrap entire paragraph in explicit black font tag so colour is never white
        xml = f'<font color="#111827">{"".join(xml_parts)}</font>'
        return Paragraph(xml, body_style)

    doc = SimpleDocTemplate(output_path, pagesize=A4,
                            rightMargin=2*cm, leftMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    flow = []

    # ── Cover ─────────────────────────────────────────────────────────────────
    flow.append(Spacer(1, 1*cm))
    flow.append(Paragraph("AI DataPrep Platform", title_style))
    flow.append(Paragraph("Data Analysis &amp; Storytelling Report", sub_style))
    flow.append(HRFlowable(width="100%", thickness=2, color=C_TEAL))
    flow.append(Spacer(1, 0.5*cm))

    meta = [
        ["Dataset",       dataset_info.get("name", "N/A")],
        ["Generated",     datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")],
        ["Template",      template.capitalize()],
        ["Language",      language.upper()],
        ["Rows",          f"{dataset_info.get('row_count', 0):,}"],
        ["Columns",       str(dataset_info.get('column_count', 0))],
        ["Quality Score", f"{dataset_info.get('quality_score', 0):.1f}/100"],
    ]
    t = Table(meta, colWidths=[4*cm, 12*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (0, -1), C_HDRFILL),
        ("TEXTCOLOR",     (0, 0), (0, -1), C_WHITE),
        ("FONTNAME",      (0, 0), (0, -1), "Helvetica-Bold"),
        ("TEXTCOLOR",     (1, 0), (1, -1), C_BLACK),
        ("FONTNAME",      (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 0), (-1, -1), 10),
        ("ROWBACKGROUNDS",(1, 0), (1, -1), [C_LGREY, C_LGREY2]),
        ("GRID",          (0, 0), (-1, -1), 0.5, C_BLUE),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    flow.append(t)
    flow.append(Spacer(1, 1*cm))

    # ── Story sections ────────────────────────────────────────────────────────
    for sec in story.get("sections", []):
        flow.append(PageBreak())
        flow.append(Paragraph(_esc(sec["title"]), h2_style))
        flow.append(HRFlowable(width="100%", thickness=1, color=C_BLUE))
        flow.append(Spacer(1, 0.3*cm))
        for para in sec["body"].split("\n\n"):
            para = para.strip()
            if para:
                flow.append(render_body(para))
                flow.append(Spacer(1, 0.2*cm))

    # ── Cleaning log table ────────────────────────────────────────────────────
    if cleaning_log:
        flow.append(PageBreak())
        flow.append(Paragraph("Data Cleaning Log", h2_style))
        flow.append(HRFlowable(width="100%", thickness=1, color=C_BLUE))
        flow.append(Spacer(1, 0.3*cm))
        log_data = [["Action", "Column", "Description", "Rows"]]
        for entry in cleaning_log[:30]:
            log_data.append([
                entry.get("action_type", "")[:20],
                entry.get("column", "—") or "—",
                entry.get("description", "")[:60],
                str(entry.get("rows_affected", 0)),
            ])
        lt = Table(log_data, colWidths=[3*cm, 3*cm, 9*cm, 2.5*cm])
        lt.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), C_HDRFILL),
            ("TEXTCOLOR",     (0, 0), (-1, 0), C_WHITE),
            ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [C_LGREY, C_LGREY2]),
            ("TEXTCOLOR",     (0, 1), (-1, -1), C_BLACK),
            ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
            ("GRID",          (0, 0), (-1, -1), 0.3, C_BLUE),
            ("LEFTPADDING",   (0, 0), (-1, -1), 4),
            ("TOPPADDING",    (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        flow.append(lt)

    # ── Anomaly table ─────────────────────────────────────────────────────────
    if anomaly_flags:
        flow.append(PageBreak())
        flow.append(Paragraph("Anomaly Detection Report", h2_style))
        flow.append(HRFlowable(width="100%", thickness=1, color=C_RED))
        flow.append(Spacer(1, 0.3*cm))
        flow.append(Paragraph(f"Total anomalies flagged: {len(anomaly_flags)}", body_style))
        flow.append(Spacer(1, 0.3*cm))
        anom_data = [["Row", "Column", "Value", "Reason", "Severity"]]
        for flag in anomaly_flags[:20]:
            anom_data.append([
                str(flag.get("row_index", "")),
                str(flag.get("column", "")),
                str(flag.get("value", ""))[:20],
                str(flag.get("reason", ""))[:50],
                str(flag.get("severity", "")),
            ])
        at = Table(anom_data, colWidths=[1.5*cm, 3*cm, 2.5*cm, 8*cm, 2.5*cm])
        at.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), C_HDRFILL),
            ("TEXTCOLOR",     (0, 0), (-1, 0), C_WHITE),
            ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, -1), 7),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [C_LGREY, C_LGREY2]),
            ("TEXTCOLOR",     (0, 1), (-1, -1), C_BLACK),
            ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
            ("GRID",          (0, 0), (-1, -1), 0.3, C_RED),
            ("LEFTPADDING",   (0, 0), (-1, -1), 3),
            ("TOPPADDING",    (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        flow.append(at)

    doc.build(flow)
    return output_path


# ── DOCX Generation ───────────────────────────────────────────────────────────

def generate_docx(output_path: str, dataset_info: Dict, schema_info: List[Dict],
                  cleaning_log: list, anomaly_flags: list,
                  estimation: Optional[Dict], template: str, language: str,
                  story: Dict) -> str:
    import re
    from docx import Document
    from docx.shared import Pt, RGBColor

    doc = Document()

    def add_heading(text, level=1, rgb=(0, 212, 170)):
        h = doc.add_heading(text, level=level)
        if h.runs:
            h.runs[0].font.color.rgb = RGBColor(*rgb)

    def add_story_para(text: str):
        """Add paragraph, stripping **bold** markers (Word handles bold natively)."""
        clean = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
        doc.add_paragraph(clean)

    add_heading("AI DataPrep Platform — Data Analysis Report", 1)
    doc.add_paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    doc.add_paragraph(f"Dataset: {dataset_info.get('name', 'N/A')}")
    doc.add_paragraph(f"Quality Score: {dataset_info.get('quality_score', 0):.1f}/100")

    for sec in story.get("sections", []):
        doc.add_page_break()
        add_heading(sec["title"], 2, rgb=(79, 156, 249))
        for para in sec["body"].split("\n\n"):
            para = para.strip()
            if para:
                add_story_para(para)

    if cleaning_log:
        doc.add_page_break()
        add_heading("Data Cleaning Log", 2)
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        hdr = table.rows[0].cells
        hdr[0].text = "Action"; hdr[1].text = "Column"
        hdr[2].text = "Description"; hdr[3].text = "Rows"
        for entry in cleaning_log[:30]:
            row = table.add_row().cells
            row[0].text = entry.get("action_type", "")
            row[1].text = entry.get("column", "") or ""
            row[2].text = entry.get("description", "")[:80]
            row[3].text = str(entry.get("rows_affected", 0))

    if estimation:
        doc.add_page_break()
        add_heading("Estimation Results", 2)
        for k, v in estimation.get("metrics", {}).items():
            doc.add_paragraph(f"{k}: {v}")

    doc.save(output_path)
    return output_path


# ── PPTX Generation ───────────────────────────────────────────────────────────

def generate_pptx(output_path: str, dataset_info: Dict, schema_info: List[Dict],
                  cleaning_log: list, anomaly_flags: list,
                  estimation: Optional[Dict], template: str, language: str,
                  story: Dict) -> str:
    import re
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor

    prs = Presentation()
    prs.slide_width  = Inches(13.33)
    prs.slide_height = Inches(7.5)

    TEAL  = RGBColor(0x00, 0xD4, 0xAA)
    GOLD  = RGBColor(0xF5, 0xC8, 0x42)
    WHITE = RGBColor(0xFF, 0xFF, 0xFF)

    title_layout   = prs.slide_layouts[0]
    content_layout = prs.slide_layouts[1]

    def clean_text(text: str) -> str:
        return re.sub(r"\*\*(.+?)\*\*", r"\1", text)

    def add_slide(title_text: str, body_text: str):
        slide = prs.slides.add_slide(content_layout)
        title = slide.shapes.title
        body  = slide.placeholders[1]
        title.text = title_text
        title.text_frame.paragraphs[0].font.color.rgb = TEAL
        title.text_frame.paragraphs[0].font.size = Pt(26)
        body.text = clean_text(body_text[:1200])
        body.text_frame.word_wrap = True
        for para in body.text_frame.paragraphs:
            para.font.color.rgb = WHITE
            para.font.size = Pt(13)

    # Title slide
    s1 = prs.slides.add_slide(title_layout)
    s1.shapes.title.text = "AI DataPrep Platform"
    s1.placeholders[1].text = (
        f"Data Story: {dataset_info.get('name', 'N/A')}\n"
        f"Quality Score: {dataset_info.get('quality_score', 0):.1f}/100\n"
        f"Generated: {datetime.utcnow().strftime('%Y-%m-%d')}"
    )

    # One slide per story section
    for sec in story.get("sections", []):
        # Condense body to first 800 chars for slide
        body = clean_text(sec["body"])
        lines = [l.strip() for l in body.split("\n\n") if l.strip()]
        slide_body = "\n• ".join(lines[:6])
        if lines:
            slide_body = "• " + slide_body
        add_slide(sec["title"], slide_body)

    prs.save(output_path)
    return output_path


# ── Main Entry Point ──────────────────────────────────────────────────────────

def generate_report(output_dir: str, report_id: int,
                    dataset_info: Dict, schema_info: List[Dict],
                    cleaning_log: list, anomaly_flags: list,
                    estimation: Optional[Dict],
                    template: str, language: str) -> Dict[str, Any]:
    os.makedirs(output_dir, exist_ok=True)
    base = os.path.join(output_dir, f"report_{report_id}")

    # Build story first (shared across all formats)
    story = build_story(dataset_info, schema_info, cleaning_log, anomaly_flags, estimation)

    paths: Dict[str, Any] = {"narrative": story["narrative"], "sections": story["sections"]}

    try:
        paths["pdf"] = generate_pdf(
            f"{base}.pdf", dataset_info, schema_info,
            cleaning_log, anomaly_flags, estimation, template, language, story
        )
    except Exception as e:
        paths["pdf_error"] = str(e)

    try:
        paths["docx"] = generate_docx(
            f"{base}.docx", dataset_info, schema_info,
            cleaning_log, anomaly_flags, estimation, template, language, story
        )
    except Exception as e:
        paths["docx_error"] = str(e)

    try:
        paths["pptx"] = generate_pptx(
            f"{base}.pptx", dataset_info, schema_info,
            cleaning_log, anomaly_flags, estimation, template, language, story
        )
    except Exception as e:
        paths["pptx_error"] = str(e)

    return paths