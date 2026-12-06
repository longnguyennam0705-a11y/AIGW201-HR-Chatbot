"""Task 2 evaluation: reproduce the EDA charts and model comparison from the saved files.

Run from the hr-api-backend folder:  python task2_evaluation.py
(needs matplotlib as well as the backend packages:  pip install matplotlib)
Inputs:  data/HR_clean.csv, models/attrition_model.joblib, models/salary_model.joblib
Outputs: printed metric tables and PNG charts in the folder "figures".

Each saved bundle holds two trained pipelines (attrition: 'lr' and 'rf'; salary: 'ridge'
and 'rf'). The pipelines are cloned (same settings, not trained) and trained again on an
80/20 split with random_state=42, so every number below can be reproduced.
"""
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")                      # save charts to files, no window
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, r2_score, recall_score,
                             roc_auc_score)
from sklearn.model_selection import train_test_split

BASE = Path(__file__).resolve().parent
OUT = BASE / "figures"
OUT.mkdir(exist_ok=True)
df = pd.read_csv(BASE / "data" / "HR_clean.csv")
ATT = joblib.load(BASE / "models" / "attrition_model.joblib")
SAL = joblib.load(BASE / "models" / "salary_model.joblib")
NAMES = {"lr": "Logistic regression", "rf": "Random forest", "ridge": "Ridge regression"}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

# ---------- 1. Exploratory data analysis ----------
print("Rows, columns:", df.shape)
print("Missing values:", int(df.isna().sum().sum()))
print("Attrition:", df["Attrition"].value_counts().to_dict(),
      f"rate = {df['AttritionFlag'].mean() * 100:.2f}%")

# 1a. Attrition rate by overtime and department
rate = df.groupby(["Department", "OverTime"])["AttritionFlag"].mean().unstack() * 100
print("\nAttrition rate (%) by department and overtime:\n", rate.round(1))
ax = rate.plot(kind="bar", figsize=(6, 3.2), color=["#9db4c8", "#2b4c6f"], rot=0)
ax.set_ylabel("Attrition rate (%)")
ax.set_xlabel("")
ax.set_title("Attrition rate by department and overtime")
ax.legend(title="OverTime", frameon=False)
plt.tight_layout()
plt.savefig(OUT / "eda_attrition_overtime.png", dpi=150)
plt.close()

# 1b. Monthly income by job level
levels = sorted(df["JobLevel"].unique())
plt.figure(figsize=(6, 3.2))
plt.boxplot([df.loc[df["JobLevel"] == lv, "MonthlyIncome"] for lv in levels],
            tick_labels=[f"Level {lv}" for lv in levels])
plt.ylabel("Monthly income (USD)")
plt.title("Monthly income by job level")
plt.tight_layout()
plt.savefig(OUT / "eda_income_joblevel.png", dpi=150)
plt.close()
print("\nMedian monthly income by job level:\n",
      df.groupby("JobLevel")["MonthlyIncome"].median().round(0))

# 1c. Correlation of numeric features with attrition (top 8 by size)
num = df.select_dtypes("number").drop(columns=["AttritionFlag"])
corr = num.corrwith(df["AttritionFlag"]).sort_values(key=abs, ascending=False).head(8)
print("\nStrongest correlations with attrition:\n", corr.round(3))
plt.figure(figsize=(6, 3.2))
corr.iloc[::-1].plot(kind="barh", color=["#b5524a" if v > 0 else "#2b4c6f" for v in corr.iloc[::-1]])
plt.xlabel("Correlation with attrition (Pearson)")
plt.title("Numeric features most linked to attrition")
plt.tight_layout()
plt.savefig(OUT / "eda_correlation.png", dpi=150)
plt.close()


# ---------- 2. Classification: will the employee leave? ----------
def attrition_features(data):
    """The four engineered features of Part A, then the model's column order."""
    x = data.copy()
    sat = ["EnvironmentSatisfaction", "JobSatisfaction", "RelationshipSatisfaction", "WorkLifeBalance"]
    x["CompositeSatisfaction"] = x[sat].mean(axis=1)
    x["TenureRatio"] = x["YearsAtCompany"] / (x["TotalWorkingYears"] + 1)
    x["PromotionStagnationRatio"] = x["YearsSinceLastPromotion"] / (x["YearsAtCompany"] + 1)
    x["IncomePerWorkingYear"] = x["MonthlyIncome"] / (x["TotalWorkingYears"] + 1)
    return x[ATT["features"]]


X, y = attrition_features(df), df["AttritionFlag"]
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
print(f"\nClassification split: {len(X_tr)} train, {len(X_te)} test "
      f"({y_te.sum()} leavers in test)")
rows, fitted = [], {}
for key, pipe in ATT["models"].items():
    model = clone(pipe).fit(X_tr, y_tr)
    fitted[key] = model
    prob = model.predict_proba(X_te)[:, 1]
    pred = (prob >= 0.5).astype(int)
    rows.append({"Model": NAMES[key], "Accuracy": accuracy_score(y_te, pred),
                 "Precision (Yes)": precision_score(y_te, pred), "Recall (Yes)": recall_score(y_te, pred),
                 "F1 (Yes)": f1_score(y_te, pred), "ROC AUC": roc_auc_score(y_te, prob)})
print("\nClassification results (test set, threshold 0.5):")
print(pd.DataFrame(rows).round(3).to_string(index=False))
print("Final model chosen by the team:", NAMES[ATT["final"]])

cm = confusion_matrix(y_te, fitted[ATT["final"]].predict(X_te))
print("Confusion matrix of the final model [[TN, FP], [FN, TP]]:", cm.tolist())
fig, ax = plt.subplots(figsize=(3.4, 3))
ax.imshow(cm, cmap="Blues")
for (i, j), v in np.ndenumerate(cm):
    ax.text(j, i, str(v), ha="center", va="center", color="white" if v > cm.max() / 2 else "black")
ax.set_xticks([0, 1], ["Stay", "Leave"])
ax.set_yticks([0, 1], ["Stay", "Leave"])
ax.set_xlabel("Predicted")
ax.set_ylabel("Actual")
ax.set_title(f"Confusion matrix: {NAMES[ATT['final']]}")
plt.tight_layout()
plt.savefig(OUT / "confusion_matrix.png", dpi=150)
plt.close()

# ---------- 3. Regression: monthly income ----------
Xs, ys = df[SAL["features"]], df["MonthlyIncome"]
Xs_tr, Xs_te, ys_tr, ys_te = train_test_split(Xs, ys, test_size=0.2, random_state=42)
rows, preds = [], {}
for key, pipe in SAL["models"].items():
    model = clone(pipe).fit(Xs_tr, ys_tr)
    preds[key] = model.predict(Xs_te)
    rows.append({"Model": NAMES[key], "MAE (USD)": mean_absolute_error(ys_te, preds[key]),
                 "RMSE (USD)": mean_squared_error(ys_te, preds[key]) ** 0.5,
                 "R2": r2_score(ys_te, preds[key]),
                 "Saved test MAE": SAL["test_mae"][key]})
print("\nRegression results (test set):")
print(pd.DataFrame(rows).round(2).to_string(index=False))
print("Final model chosen by the team:", NAMES[SAL["final"]])

final = preds[SAL["final"]]
plt.figure(figsize=(4, 3.4))
plt.scatter(ys_te, final, s=8, alpha=0.6, color="#2b4c6f")
lim = [0, max(ys_te.max(), final.max()) * 1.05]
plt.plot(lim, lim, color="grey", linewidth=1, linestyle="--")
plt.xlabel("Actual monthly income (USD)")
plt.ylabel("Predicted (USD)")
plt.title(f"{NAMES[SAL['final']]}: predicted vs actual")
plt.tight_layout()
plt.savefig(OUT / "salary_pred_vs_actual.png", dpi=150)
plt.close()
print("\nCharts saved in", OUT)
