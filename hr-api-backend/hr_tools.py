"""Tools: schemas the LLM sees, input validation, and a runner that never crashes."""
import json, time
from pathlib import Path

from models.hr_models import (predict_attrition, predict_monthly_salary, explain_prediction,
                              what_if_analysis, get_feature_info, top_risk_employees,
                              VALID_JOBROLES, FEATURE_DESCRIPTIONS, PREDICTION_LOG)
from data_analysis import analyze_data, GROUP_COLUMNS, FILTER_COLUMNS, METRICS

LOG_DIR = Path(__file__).resolve().parent / "logs"
LOG_DIR.mkdir(exist_ok=True)          # open() below fails if the folder is missing


def _tool(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": required}}}


# Small helpers so each field is one line
def _int(lo, hi=None, desc=""):
    rule = {"type": "integer", "minimum": lo}
    if desc:
        rule["description"] = desc
    if hi is not None:
        rule["maximum"] = hi
    return rule


def _num(lo, hi=None, desc=""):
    rule = {"type": "number", "minimum": lo}
    if desc:
        rule["description"] = desc
    if hi is not None:
        rule["maximum"] = hi
    return rule


def _enum(values, desc=""):
    rule = {"type": "string", "enum": values}
    if desc:
        rule["description"] = desc
    return rule


# Fields of the Task 2 models. Only JobRole, JobLevel (and OverTime for attrition) are required;
# the model fills any missing field with a typical value from the training data.
# Descriptions are kept only where the name alone is not clear: every word here is sent to the
# LLM on every call, and the Groq free tier allows about 8,000 tokens per minute.
SCALE_1_4 = "1 Low - 4 Very High"
FIELDS = {
    "JobRole": _enum(VALID_JOBROLES),
    "JobLevel": _int(1, 5, "1 entry - 5 executive"),
    "OverTime": _enum(["Yes", "No"]),
    "Age": _int(18, 65),
    "MonthlyIncome": _num(0, desc="USD"),
    "YearsAtCompany": _int(0),
    "TotalWorkingYears": _int(0),
    "YearsInCurrentRole": _int(0),
    "YearsSinceLastPromotion": _int(0),
    "YearsWithCurrManager": _int(0),
    "NumCompaniesWorked": _int(0),
    "JobSatisfaction": _int(1, 4, SCALE_1_4),
    "EnvironmentSatisfaction": _int(1, 4, SCALE_1_4),
    "RelationshipSatisfaction": _int(1, 4, SCALE_1_4),
    "WorkLifeBalance": _int(1, 4, "1 Bad - 4 Best"),
    "JobInvolvement": _int(1, 4, SCALE_1_4),
    "StockOptionLevel": _int(0, 3),
    "DistanceFromHome": _int(0),
    "Education": _int(1, 5, "1 Below College - 5 Doctor"),
    "PercentSalaryHike": _num(0, 100),
    "PerformanceRating": _int(1, 4, "3 Excellent, 4 Outstanding"),
    "TrainingTimesLastYear": _int(0),
    "BusinessTravel": _enum(["Non-Travel", "Travel_Rarely", "Travel_Frequently"]),
    "Department": _enum(["Human Resources", "Research & Development", "Sales"]),
    "EducationField": _enum(["Human Resources", "Life Sciences", "Marketing", "Medical", "Other",
                             "Technical Degree"]),
    "MaritalStatus": _enum(["Single", "Married", "Divorced"]),
}

ATTRITION_FIELDS = ["JobRole", "JobLevel", "OverTime", "Age", "MonthlyIncome", "YearsAtCompany",
                    "TotalWorkingYears", "YearsInCurrentRole", "YearsSinceLastPromotion",
                    "YearsWithCurrManager", "NumCompaniesWorked", "JobSatisfaction",
                    "EnvironmentSatisfaction", "RelationshipSatisfaction", "WorkLifeBalance",
                    "JobInvolvement", "StockOptionLevel", "DistanceFromHome", "Education",
                    "PercentSalaryHike", "TrainingTimesLastYear", "BusinessTravel", "Department",
                    "EducationField", "MaritalStatus"]
SALARY_FIELDS = ["JobRole", "JobLevel", "Age", "TotalWorkingYears", "YearsAtCompany",
                 "YearsInCurrentRole", "YearsSinceLastPromotion", "YearsWithCurrManager",
                 "NumCompaniesWorked", "Education", "PercentSalaryHike", "PerformanceRating",
                 "StockOptionLevel", "BusinessTravel", "Department", "EducationField"]

TOOLS = [
    _tool("predict_attrition",
          "Risk that one employee leaves (probability). Pass every field the user mentions.",
          {k: FIELDS[k] for k in ATTRITION_FIELDS}, ["JobRole", "JobLevel", "OverTime"]),
    _tool("predict_monthly_salary",
          "Expected monthly income (USD) of one employee. Pass every field the user mentions.",
          {k: FIELDS[k] for k in SALARY_FIELDS}, ["JobRole", "JobLevel"]),
    _tool("explain_prediction",
          "Why an earlier prediction came out that way (fields that raised or lowered it most).",
          {"prediction_id": {"type": "string", "description": "e.g. ATT-0001"}},
          ["prediction_id"]),
    _tool("what_if_analysis",
          "Re-run an earlier prediction of one employee with some fields changed.",
          {"prediction_id": {"type": "string"},
           "changes": {"type": "object", "description": 'e.g. {"OverTime": "No"}'}},
          ["prediction_id", "changes"]),
    _tool("get_feature_info",
          "Meaning and range of one HR field.",
          {"feature_name": _enum(sorted(FEATURE_DESCRIPTIONS))}, ["feature_name"]),
    _tool("analyze_data",
          "Real statistics from the dataset (headcount, attrition, income, overtime, tenure), "
          "for all employees, for a filtered group, or per group (group_by).",
          {"group_by": _enum(GROUP_COLUMNS),
           "filters": {"type": "object",
                       "description": 'e.g. {"Department": "Sales", "OverTime": "Yes"}; '
                                      "keys: group_by columns or Attrition"},
           "metric": _enum(list(METRICS), "charted number")},
          []),
    _tool("top_risk_employees",
          "Current employees with the highest predicted attrition risk, each with a prediction_id.",
          {"top_n": _int(1, 20, "default 10"),
           "Department": FIELDS["Department"], "JobRole": FIELDS["JobRole"],
           "JobLevel": FIELDS["JobLevel"], "OverTime": FIELDS["OverTime"]}, []),
]
FUNCS = {"predict_attrition": predict_attrition, "predict_monthly_salary": predict_monthly_salary,
         "explain_prediction": explain_prediction, "what_if_analysis": what_if_analysis,
         "get_feature_info": get_feature_info, "analyze_data": analyze_data,
         "top_risk_employees": top_risk_employees}


# Validation
def _coerce(v, rule):
    """LLMs sometimes send numbers as text ("35"); turn them into numbers."""
    if rule.get("type") in ("integer", "number") and isinstance(v, str):
        try:
            n = float(v)
            return int(n) if rule["type"] == "integer" and n.is_integer() else n
        except ValueError:
            return v
    return v


def validate(args, props, required):
    """Check required fields and the fields that were given. Returns (error, clean_args)."""
    clean = {}
    # The model sometimes changes the letter case ("Overtime", "jobrole"); use the real name
    names = {p.lower(): p for p in props}
    args = {names.get(k.lower(), k) if isinstance(k, str) else k: v for k, v in args.items()}
    for k in required:
        if args.get(k) is None:
            return f"Missing '{k}'", None
    for k, v in args.items():
        if k not in props or v is None:
            continue                       # ignore unknown or empty fields
        rule = props[k]
        v = _coerce(v, rule)
        if "enum" in rule and v not in rule["enum"]:
            return f"'{k}' must be one of {rule['enum']}", None
        if rule.get("type") == "integer" and (isinstance(v, bool) or not isinstance(v, int)):
            return f"'{k}' must be a whole number", None
        if rule.get("type") == "number" and (isinstance(v, bool) or not isinstance(v, (int, float))):
            return f"'{k}' must be a number", None
        if rule.get("type") == "object" and not isinstance(v, dict):
            return f"'{k}' must be an object", None
        if "minimum" in rule and not (rule["minimum"] <= v <= rule.get("maximum", v)):
            if "maximum" in rule:
                return f"'{k}' must be between {rule['minimum']} and {rule['maximum']}", None
            return f"'{k}' must be at least {rule['minimum']}", None
        clean[k] = v
    return None, clean


def check_changes(prediction_id, changes):
    """Check the fields of a what-if change like any other input. Before, a wrong name
    such as "overtime_status" was ignored and the tool reported "no difference".
    Returns (error, clean_changes)."""
    entry = PREDICTION_LOG.get(prediction_id)
    if entry is None:
        return f"Unknown prediction_id {prediction_id}", None
    if not changes:
        return "'changes' is empty. Say which field to change, e.g. {\"OverTime\": \"No\"}", None
    allowed = ATTRITION_FIELDS if entry["task"] == "attrition" else SALARY_FIELDS
    names = {k.lower(): k for k in allowed}
    unknown = [k for k in changes if k.lower() not in names]
    if unknown:
        return (f"The {entry['task']} model does not use {unknown}. "
                f"Fields it uses: {allowed}"), None
    return validate(changes, {k: FIELDS[k] for k in allowed}, [])


def run_tool(name, raw_args):
    """Errors are returned as data so the model can ask the user to fix the input."""
    try:
        if name not in FUNCS:
            raise ValueError(f"Unknown tool '{name}'. Available: {list(FUNCS)}")
        args = (json.loads(raw_args) if isinstance(raw_args, str) else raw_args) or {}
        spec = next(t for t in TOOLS if t["function"]["name"] == name)["function"]["parameters"]
        err, clean = validate(args, spec["properties"], spec["required"])
        if not err and name == "what_if_analysis":
            err, clean["changes"] = check_changes(clean["prediction_id"], clean["changes"])
        result = {"status": "error", "message": err} if err else FUNCS[name](**clean)
    except Exception as e:
        result = {"status": "error", "message": f"{type(e).__name__}: {e}"}
    with open(LOG_DIR / "tool_calls.jsonl", "a") as f:
        f.write(json.dumps({"ts": time.time(), "tool": name, "args": raw_args, "result": result},
                           default=str) + "\n")
    return result
