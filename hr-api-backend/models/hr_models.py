"""Prediction functions from Task 2 (Member 2), moved out of the notebook so the chatbot can import them.

Source: Task2_PartB_Model_Training.ipynb
  - feature lists:            Section 4.5.1 (cell 3)
  - classify() / predict():   Section 4.7.1 (cell 29)
  - the five tool functions:  Section 4.7.2 (cell 33)
The logic of classify() and predict() is copied unchanged. Only the file paths were changed
(so they work from any folder) and the demo print lines were removed.

Changed on 24 Nov 2026 (see CHANGES.md):
  - explain_prediction() now also measures JobRole, JobLevel and OverTime, and returns the
    typical value each field is compared with (so the chatbot does not guess it)
  - new tool top_risk_employees(): ranks current employees by attrition risk
"""
from pathlib import Path

import joblib
import pandas as pd

# Paths relative to this file: models/ and ../data/
MODELS_DIR = Path(__file__).resolve().parent
DATA_PATH = MODELS_DIR.parent / "data" / "HR_clean.csv"

df = pd.read_csv(DATA_PATH)

# ---------- Feature lists (notebook cell 3) ----------
ENGINEERED = ['CompositeSatisfaction', 'TenureRatio', 'PromotionStagnationRatio', 'IncomePerWorkingYear']
SAT_COLS = ['EnvironmentSatisfaction', 'JobSatisfaction', 'RelationshipSatisfaction', 'WorkLifeBalance']

CLS_NUMERIC_BASE = ['Age', 'DistanceFromHome', 'Education', 'EnvironmentSatisfaction', 'JobInvolvement',
                    'JobLevel', 'JobSatisfaction', 'MonthlyIncome', 'NumCompaniesWorked', 'PercentSalaryHike',
                    'RelationshipSatisfaction', 'StockOptionLevel', 'TotalWorkingYears', 'TrainingTimesLastYear',
                    'WorkLifeBalance', 'YearsAtCompany', 'YearsInCurrentRole', 'YearsSinceLastPromotion',
                    'YearsWithCurrManager']
CLS_NUMERIC = CLS_NUMERIC_BASE + ENGINEERED
CLS_CATEGORICAL = ['BusinessTravel', 'Department', 'EducationField', 'Gender', 'JobRole', 'MaritalStatus', 'OverTime']
CLS_FEATURES = CLS_NUMERIC + CLS_CATEGORICAL
CLS_INPUTS = CLS_NUMERIC_BASE + CLS_CATEGORICAL

REG_NUMERIC = ['Age', 'Education', 'JobLevel', 'NumCompaniesWorked', 'PercentSalaryHike', 'PerformanceRating',
               'StockOptionLevel', 'TotalWorkingYears', 'YearsAtCompany', 'YearsInCurrentRole',
               'YearsSinceLastPromotion', 'YearsWithCurrManager']
REG_CATEGORICAL = ['BusinessTravel', 'Department', 'EducationField', 'JobRole']
REG_FEATURES = REG_NUMERIC + REG_CATEGORICAL

# ---------- Saved pipelines and prediction functions (notebook cell 29) ----------
ATTRITION = joblib.load(MODELS_DIR / 'attrition_model.joblib')
SALARY = joblib.load(MODELS_DIR / 'salary_model.joblib')
VALID_JOBROLES = sorted(df['JobRole'].unique())
PREDICTION_LOG = {}


def _check_required(record, need_overtime):
    """Return an error message if a required field is missing or invalid, else None."""
    if record.get('JobRole') not in VALID_JOBROLES:
        return f"JobRole must be one of {VALID_JOBROLES}"
    if record.get('JobLevel') not in [1, 2, 3, 4, 5]:
        return 'JobLevel must be an integer from 1 to 5'
    if need_overtime and record.get('OverTime') not in ['Yes', 'No']:
        return "OverTime must be 'Yes' or 'No'"
    return None


def _to_row(record, features):
    """One-row DataFrame in training column order. Missing fields stay NaN (filled by SimpleImputer)."""
    return _to_frame(pd.DataFrame([record]), features)


def _to_frame(data, features):
    """Same as _to_row, for a DataFrame with one or more employees."""
    row = data.reindex(columns=CLS_INPUTS + ['PerformanceRating'])
    # Recompute Part A's engineered features (Section 4.3); result is NaN if an input is missing
    row['CompositeSatisfaction'] = row[SAT_COLS].mean(axis=1, skipna=False)
    row['TenureRatio'] = row['YearsAtCompany'] / (row['TotalWorkingYears'] + 1)
    row['PromotionStagnationRatio'] = row['YearsSinceLastPromotion'] / (row['YearsAtCompany'] + 1)
    row['IncomePerWorkingYear'] = row['MonthlyIncome'] / (row['TotalWorkingYears'] + 1)
    row = row[features]
    cat_cols = [c for c in features if c in CLS_CATEGORICAL]
    row[cat_cols] = row[cat_cols].astype(object)
    return row


def _risk_band(p):
    return 'High' if p >= 0.6 else 'Medium' if p >= 0.4 else 'Low'


def classify(record, model_name=None):
    """Attrition prediction for one employee (required: JobRole, JobLevel, OverTime)."""
    error = _check_required(record, need_overtime=True)
    if error:
        return {'status': 'error', 'message': error}
    model_name = model_name or ATTRITION['final']
    pipeline = ATTRITION['models'][model_name]
    p_yes = float(pipeline.predict_proba(_to_row(record, ATTRITION['features']))[0, 1])
    pid = f'ATT-{sum(k.startswith("ATT") for k in PREDICTION_LOG) + 1:04d}'
    PREDICTION_LOG[pid] = {'task': 'attrition', 'model_name': model_name, 'record': dict(record), 'output': p_yes}
    return {'status': 'success', 'prediction_id': pid, 'model': model_name,
            'prediction': 'Yes' if p_yes >= 0.5 else 'No',
            'attrition_risk_score': round(p_yes, 4), 'risk_band': _risk_band(p_yes),
            'inputs': record}


def predict(record, model_name=None):
    """Monthly salary prediction for one employee (required: JobRole, JobLevel)."""
    error = _check_required(record, need_overtime=False)
    if error:
        return {'status': 'error', 'message': error}
    model_name = model_name or SALARY['final']
    pipeline = SALARY['models'][model_name]
    salary = float(pipeline.predict(_to_row(record, SALARY['features']))[0])
    mae = SALARY['test_mae'][model_name]
    pid = f'SAL-{sum(k.startswith("SAL") for k in PREDICTION_LOG) + 1:04d}'
    PREDICTION_LOG[pid] = {'task': 'salary', 'model_name': model_name, 'record': dict(record), 'output': salary}
    return {'status': 'success', 'prediction_id': pid, 'model': model_name,
            'predicted_monthly_income_usd': round(salary, 2),
            'typical_range_usd': [round(salary - mae, 2), round(salary + mae, 2)],
            'inputs': record}


# ---------- Tool functions for Task 3 (notebook cell 33) ----------
FEATURE_DESCRIPTIONS = {
    'Age': 'Employee age in years.',
    'BusinessTravel': 'How often the employee travels for work.',
    'Department': 'Department the employee works in.',
    'DistanceFromHome': 'Distance from home to work.',
    'Education': '1 Below College, 2 College, 3 Bachelor, 4 Master, 5 Doctor.',
    'EducationField': 'Field of study.',
    'EnvironmentSatisfaction': 'Survey: work environment satisfaction (1 Low - 4 Very High).',
    'Gender': 'Employee gender as recorded in the dataset.',
    'JobInvolvement': 'Survey: job involvement (1 Low - 4 Very High).',
    'JobLevel': 'Organisational level: 1 = entry, 5 = executive.',
    'JobRole': 'Job title (9 roles).',
    'JobSatisfaction': 'Survey: job satisfaction (1 Low - 4 Very High).',
    'MaritalStatus': 'Marital status.',
    'MonthlyIncome': 'Monthly salary in USD (target of the salary model).',
    'NumCompaniesWorked': 'Number of previous companies.',
    'OverTime': 'Works overtime (Yes/No).',
    'PercentSalaryHike': 'Last salary increase (%).',
    'PerformanceRating': 'Performance rating (3 Excellent, 4 Outstanding).',
    'RelationshipSatisfaction': 'Survey: work relationship satisfaction (1 Low - 4 Very High).',
    'StockOptionLevel': 'Stock option level (0 = none, 3 = highest).',
    'TotalWorkingYears': 'Total years of working experience.',
    'TrainingTimesLastYear': 'Trainings attended last year.',
    'WorkLifeBalance': 'Survey: work-life balance (1 Bad - 4 Best).',
    'YearsAtCompany': 'Years at this company.',
    'YearsInCurrentRole': 'Years in the current role.',
    'YearsSinceLastPromotion': 'Years since the last promotion.',
    'YearsWithCurrManager': 'Years with the current manager.',
    'Attrition': 'Whether the employee left (Yes/No) - target of the attrition model.',
}


def predict_attrition(JobRole, JobLevel, OverTime, **other_fields):
    return classify({'JobRole': JobRole, 'JobLevel': JobLevel, 'OverTime': OverTime, **other_fields})


def predict_monthly_salary(JobRole, JobLevel, **other_fields):
    return predict({'JobRole': JobRole, 'JobLevel': JobLevel, **other_fields})


def _imputer_values(bundle):
    """The value the trained pipeline fills in when a field is missing:
    the training-set median (numbers) or most common value (categories)."""
    pre = bundle['models'][bundle['final']].named_steps['preprocess']
    values = {}
    for name, step, cols in pre.transformers_:
        if name in ('num', 'cat'):
            for col, val in zip(cols, step.named_steps['imputer'].statistics_):
                val = val.item() if hasattr(val, 'item') else val
                # 2.0 -> 2 so the chatbot shows whole numbers as whole numbers
                values[col] = int(val) if isinstance(val, float) and val.is_integer() else val
    return values


# Typical value of every field, per model. "Typical" = what the model uses when the field is missing.
TYPICAL_VALUES = {'attrition': _imputer_values(ATTRITION), 'salary': _imputer_values(SALARY)}
REQUIRED = ['JobRole', 'JobLevel', 'OverTime']
# Engineered features (Part A) that change when one of these fields changes
# (plain words, because the chatbot repeats them to the manager)
DERIVED_FROM = {f: 'the overall satisfaction score' for f in SAT_COLS}
DERIVED_FROM.update({'YearsAtCompany': 'the share of the career spent at this company and the '
                                       'time since the last promotion compared with tenure',
                     'TotalWorkingYears': 'the share of the career spent at this company and '
                                          'income per year of experience',
                     'YearsSinceLastPromotion': 'the time since the last promotion compared with tenure',
                     'MonthlyIncome': 'income per year of experience'})


def explain_prediction(prediction_id, model=None):
    entry = PREDICTION_LOG.get(prediction_id)
    if entry is None:
        return {'status': 'error', 'message': f'Unknown prediction_id {prediction_id}'}
    task = entry['task']
    run = classify if task == 'attrition' else predict
    key = 'attrition_risk_score' if task == 'attrition' else 'predicted_monthly_income_usd'
    typical = TYPICAL_VALUES[task]
    digits = 4 if task == 'attrition' else 2
    impacts = []
    for field, value in entry['record'].items():
        if field not in typical:
            continue                                         # field not used by this model
        if field in REQUIRED:
            compare = {**entry['record'], field: typical[field]}   # cannot be left out
        else:
            compare = {k: v for k, v in entry['record'].items() if k != field}
        new_value = run(compare, entry['model_name'])[key]
        PREDICTION_LOG.popitem()                             # do not keep these helper runs
        impact = round(entry['output'] - new_value, digits)
        if impact == 0:
            continue
        item = {'feature': field, 'value': value, 'typical_value': typical[field],
                'impact': impact, 'direction': 'increases' if impact > 0 else 'decreases'}
        if field in DERIVED_FROM and task == 'attrition':
            if value == typical[field]:
                # Same as typical: the impact comes only from the combined feature
                item['note'] = (f'this value is the same as the typical value; its impact comes only '
                                f'from {DERIVED_FROM[field]}, which the model also uses')
            else:
                item['note'] = f'also changes {DERIVED_FROM[field]}, which the model uses too'
        impacts.append(item)
    impacts.sort(key=lambda d: abs(d['impact']), reverse=True)
    return {'status': 'success', 'prediction_id': prediction_id, 'task': task,
            'prediction': round(entry['output'], digits), 'top_features': impacts[:5],
            'how_to_read': ('impact = this prediction minus the prediction with only this field set '
                            'to typical_value (the median or most common value in the training data). '
                            'Each impact is measured alone: impacts do not add up to the prediction, '
                            'and only the 5 largest are listed. Fields the user did not give are '
                            'already typical and are not listed.')}


def what_if_analysis(prediction_id, model=None, changes=None):
    entry = PREDICTION_LOG.get(prediction_id)
    if entry is None:
        return {'status': 'error', 'message': f'Unknown prediction_id {prediction_id}'}
    run = classify if entry['task'] == 'attrition' else predict
    key = 'attrition_risk_score' if entry['task'] == 'attrition' else 'predicted_monthly_income_usd'
    new = run({**entry['record'], **(changes or {})}, entry['model_name'])
    if new['status'] != 'success':
        return new
    digits = 4 if entry['task'] == 'attrition' else 2
    before, after = round(entry['output'], digits), new[key]
    return {'status': 'success', 'original_prediction_id': prediction_id,
            'new_prediction_id': new['prediction_id'], 'changes': changes,
            'before': before, 'after': after, 'difference': round(after - before, digits)}


def get_feature_info(feature_name):
    if feature_name not in FEATURE_DESCRIPTIONS:
        return {'status': 'error', 'message': f'Unknown feature. Available: {sorted(FEATURE_DESCRIPTIONS)}'}
    col = df[feature_name]
    info = {'status': 'success', 'feature': feature_name, 'description': FEATURE_DESCRIPTIONS[feature_name]}
    if pd.api.types.is_numeric_dtype(col):
        info.update({'min': float(col.min()), 'max': float(col.max()), 'median': float(col.median())})
    else:
        info['categories'] = sorted(col.unique().tolist())
    return info


# ---------- Rank current employees by attrition risk (added 24 Nov 2026) ----------
# Columns shown to the manager for each employee in the ranking
SUMMARY_COLS = ['JobRole', 'Department', 'JobLevel', 'OverTime', 'Age', 'MonthlyIncome',
                'YearsAtCompany', 'JobSatisfaction', 'WorkLifeBalance']
_current_scores = None   # risk score of every current employee, computed once


def _score_current():
    """Attrition risk for every employee still at the company (Attrition = 'No')."""
    global _current_scores
    if _current_scores is None:
        current = df[df['Attrition'] == 'No']
        pipeline = ATTRITION['models'][ATTRITION['final']]
        scores = pipeline.predict_proba(_to_frame(current, ATTRITION['features']))[:, 1]
        _current_scores = pd.Series(scores, index=current.index)
    return _current_scores


def top_risk_employees(top_n=10, Department=None, JobRole=None, JobLevel=None, OverTime=None):
    """The current employees with the highest predicted attrition risk.
    Each one gets a prediction_id, so explain_prediction and what_if_analysis work on them."""
    scores = _score_current()
    current = df.loc[scores.index]
    mask = pd.Series(True, index=current.index)
    for col, value in [('Department', Department), ('JobRole', JobRole),
                       ('JobLevel', JobLevel), ('OverTime', OverTime)]:
        if value is not None:
            mask &= current[col] == value
    chosen = scores[mask].sort_values(ascending=False)
    if chosen.empty:
        return {'status': 'error', 'message': 'No current employees match these filters.'}

    employees = []
    for idx in chosen.index[:top_n]:
        row = current.loc[idx]
        # Full record of this employee, as plain Python values (numpy types break json.dumps)
        record = {c: (row[c].item() if hasattr(row[c], 'item') else row[c])
                  for c in CLS_INPUTS + ['PerformanceRating']}
        result = classify(record)
        employees.append({'employee_row': int(idx) + 1,       # row number in HR_clean.csv
                          'prediction_id': result['prediction_id'],
                          'attrition_risk_score': result['attrition_risk_score'],
                          'risk_band': result['risk_band'],
                          **{c: record[c] for c in SUMMARY_COLS}})
    bands = chosen.apply(_risk_band).value_counts()
    return {'status': 'success', 'model': ATTRITION['final'],
            'filters': {k: v for k, v in [('Department', Department), ('JobRole', JobRole),
                                          ('JobLevel', JobLevel), ('OverTime', OverTime)]
                        if v is not None},
            'current_employees_checked': int(len(chosen)),
            'risk_band_counts': {b: int(bands.get(b, 0)) for b in ['High', 'Medium', 'Low']},
            'employees': employees,
            'chart': {'type': 'bar', 'title': 'Attrition risk of the top employees', 'unit': '%',
                      'data': [{'label': f"#{e['employee_row']} {e['JobRole']}",
                                'value': round(e['attrition_risk_score'] * 100, 1)}
                               for e in employees]}}
