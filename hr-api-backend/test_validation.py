"""Input validation test: send wrong inputs straight to the tool layer (no LLM, no API key).

Run from the hr-api-backend folder:  python test_validation.py
The LLM usually catches wrong values itself, so these cases check the second layer:
every tool call is checked in hr_tools.validate() before any model runs.
"""
from hr_tools import run_tool

ok = run_tool("predict_attrition", {"JobRole": "Laboratory Technician", "JobLevel": 1, "OverTime": "Yes"})
pid = ok["prediction_id"]

CASES = [
    ("Missing required field", "predict_attrition", {"JobRole": "Manager", "JobLevel": 3}),
    ("Value out of range", "predict_attrition", {"JobRole": "Manager", "JobLevel": 9, "OverTime": "Yes"}),
    ("Unknown category", "predict_attrition", {"JobRole": "Pilot", "JobLevel": 2, "OverTime": "Yes"}),
    ("Wrong type", "predict_monthly_salary", {"JobRole": "Manager", "JobLevel": "three"}),
    ("Number sent as text (accepted)", "predict_monthly_salary", {"JobRole": "Manager", "JobLevel": "3"}),
    ("Field name in wrong case (accepted)", "predict_attrition", {"jobrole": "Manager", "JobLevel": 3, "overtime": "No"}),
    ("What-if: field the model does not use", "what_if_analysis", {"prediction_id": pid, "changes": {"Salary": 9000}}),
    ("What-if: value out of range", "what_if_analysis", {"prediction_id": pid, "changes": {"JobSatisfaction": 9}}),
    ("Unknown prediction ID", "explain_prediction", {"prediction_id": "ATT-9999"}),
    ("Filter on an unknown value", "analyze_data", {"filters": {"Department": "Marketing"}}),
    ("Unknown tool", "delete_employee", {"row": 1}),
    ("Broken JSON from the model", "predict_attrition", "{JobRole: Manager"),
]

for name, tool, args in CASES:
    result = run_tool(tool, args)
    shown = result.get("message") or (
        f"success: risk {result['attrition_risk_score']}" if "attrition_risk_score" in result
        else f"success: income {result.get('predicted_monthly_income_usd')}")
    print(f"{name:40} | {result['status']:7} | {shown}")
