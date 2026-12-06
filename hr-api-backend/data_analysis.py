"""analyze_data tool: summary statistics from the cleaned HR dataset (chatbot requirement b).

Answers questions such as "attrition rate by department", "average income by job level"
or "attrition in Sales among employees who work overtime" with real numbers from
data/HR_clean.csv. Uses plain pandas, no model.

Changed on 24 Nov 2026: added filters, the metric to chart, and chart data for the front end.
"""
from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).resolve().parent / "data" / "HR_clean.csv"
df = pd.read_csv(DATA_PATH)

# Age is grouped into bands so the table stays short
df["AgeGroup"] = pd.cut(df["Age"], bins=[17, 25, 35, 45, 60],
                        labels=["18-25", "26-35", "36-45", "46-60"]).astype(str)

# Columns the manager can group by
GROUP_COLUMNS = ["Department", "JobRole", "JobLevel", "OverTime", "AgeGroup", "BusinessTravel",
                 "MaritalStatus", "EducationField", "Education", "JobSatisfaction",
                 "EnvironmentSatisfaction", "WorkLifeBalance", "StockOptionLevel", "Gender"]
# Columns the manager can filter on (the same, plus Attrition)
FILTER_COLUMNS = GROUP_COLUMNS + ["Attrition"]

# Columns whose values have a natural order: the chart keeps that order.
# Other columns (JobRole, Department...) are sorted from the highest value to the lowest.
ORDERED_COLUMNS = ["JobLevel", "Education", "AgeGroup", "JobSatisfaction",
                   "EnvironmentSatisfaction", "WorkLifeBalance", "StockOptionLevel"]

# Readable names for coded values (same meaning as get_feature_info)
_SATISFACTION = {1: "1 Low", 2: "2 Medium", 3: "3 High", 4: "4 Very High"}
VALUE_LABELS = {
    "JobLevel": {i: f"Level {i}" for i in range(1, 6)},
    "StockOptionLevel": {i: f"Level {i}" for i in range(0, 4)},
    "Education": {1: "1 Below College", 2: "2 College", 3: "3 Bachelor", 4: "4 Master",
                  5: "5 Doctor"},
    "JobSatisfaction": _SATISFACTION,
    "EnvironmentSatisfaction": _SATISFACTION,
    "WorkLifeBalance": {1: "1 Bad", 2: "2 Good", 3: "3 Better", 4: "4 Best"},
}

# Numbers given for each group; the chart shows one of them
METRICS = {
    "headcount": ("Headcount", ""),
    "attrition_count": ("Employees who left", ""),
    "attrition_rate_pct": ("Attrition rate", "%"),
    "avg_monthly_income_usd": ("Average monthly income", "USD"),
    "median_monthly_income_usd": ("Median monthly income", "USD"),
    "overtime_rate_pct": ("Overtime rate", "%"),
    "avg_years_at_company": ("Average years at company", "years"),
}


def _summary(part):
    """Numbers for one group of employees."""
    return {
        "headcount": int(len(part)),
        "attrition_count": int((part["Attrition"] == "Yes").sum()),
        "attrition_rate_pct": round(float((part["Attrition"] == "Yes").mean() * 100), 2),
        "avg_monthly_income_usd": round(float(part["MonthlyIncome"].mean()), 2),
        "median_monthly_income_usd": round(float(part["MonthlyIncome"].median()), 2),
        "overtime_rate_pct": round(float((part["OverTime"] == "Yes").mean() * 100), 2),
        "avg_years_at_company": round(float(part["YearsAtCompany"].mean()), 2),
    }


def _apply_filters(data, filters):
    """Keep the rows that match every filter. A filter value can be one value or a list.
    Returns (rows, error)."""
    for col, value in (filters or {}).items():
        if col not in FILTER_COLUMNS:
            return None, f"Cannot filter on '{col}'. Use one of {FILTER_COLUMNS}"
        values = value if isinstance(value, list) else [value]
        # The model may send numbers as text ("2"); match the column's type
        if pd.api.types.is_numeric_dtype(df[col]):
            try:
                values = [int(float(v)) for v in values]
            except (TypeError, ValueError):
                return None, f"'{col}' must be a number"
        bad = [v for v in values if v not in df[col].unique()]
        if bad:
            return None, f"'{col}' has no value {bad}. Values: {sorted(df[col].unique().tolist())}"
        data = data[data[col].isin(values)]
    return data, None


def analyze_data(group_by=None, filters=None, metric="attrition_rate_pct"):
    """Company-wide totals, or the same numbers for each value of one column.
    filters keeps only some employees first, e.g. {"Department": "Sales", "OverTime": "Yes"}."""
    if group_by and group_by not in GROUP_COLUMNS:
        return {"status": "error", "message": f"group_by must be one of {GROUP_COLUMNS}"}
    if metric not in METRICS:
        return {"status": "error", "message": f"metric must be one of {list(METRICS)}"}

    data, error = _apply_filters(df, filters)
    if error:
        return {"status": "error", "message": error}
    if data.empty:
        return {"status": "error", "message": "No employees match these filters."}

    result = {"status": "success",
              "source": "IBM HR Employee Attrition dataset (cleaned), 1,470 employees",
              "filters": filters or {},
              "overall": _summary(data)}
    if group_by:
        result["group_by"] = group_by
        labels = VALUE_LABELS.get(group_by, {})
        groups = [{"group": labels.get(value, str(value)), **_summary(part)}
                  for value, part in data.groupby(group_by, sort=True)]
        if group_by not in ORDERED_COLUMNS:
            groups.sort(key=lambda g: g[metric], reverse=True)
        result["groups"] = groups
        result["sorted_by"] = "natural order" if group_by in ORDERED_COLUMNS else f"{metric}, highest first"
        # Chart data for the front end (one bar per group)
        name, unit = METRICS[metric]
        result["chart"] = {"type": "bar", "title": f"{name} by {group_by}", "unit": unit,
                           "data": [{"label": g["group"], "value": g[metric]} for g in groups]}
    return result
