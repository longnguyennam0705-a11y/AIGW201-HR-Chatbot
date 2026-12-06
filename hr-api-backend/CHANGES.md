# Changes to the backend (23 Nov 2026)

The original files are kept unchanged in `../original_backup/backend/`.
The Task 2 notebooks and folder (Task2_AIGW201) were not changed; only the two saved models and `HR_clean.csv` were copied here.

## New files

`models/hr_models.py`
- The prediction code of Member 2, moved out of `Task2_PartB_Model_Training.ipynb` so Python can import it.
- Copied from notebook cells 3 (feature lists), 29 (`classify`, `predict`) and 33 (the five tool functions).
- Logic unchanged. Only the file paths were changed and the demo `print` lines removed.
- Checked: the notebook demo (Section 4.7.3) gives exactly the same numbers here (risk 0.5791, what-if 0.3231, salary 4434.98).

`data_analysis.py`
- New tool `analyze_data` for chatbot requirement (b), data analysis.
- Gives headcount, attrition count and rate, average and median income, overtime rate and average years at company, for the whole company or grouped by one column (Department, JobRole, JobLevel, OverTime, AgeGroup...).
- Checked: the numbers by department match `reports/department_summary.csv` from Member 1.

`server.py`
- FastAPI layer between the React front end and `run_turn()`. Keeps chat history per session and returns the reply plus the tools used (name, arguments, result).
- Temporary: replace it with the group's API when it is ready, if needed.

`requirements.txt`, `.env.example`, `.gitignore`

## Changed files

`hr_tools.py`
- Import fixed. Before: `import models.attrition_model as predict_attrition` imported a module (not a function) from a file that does not exist, so every tool call failed with `'module' object is not callable`.
- The tool list now matches the five tools of Member 2 and the Task 3 table in the report, plus `analyze_data`: `predict_attrition`, `predict_monthly_salary`, `explain_prediction`, `what_if_analysis`, `get_feature_info`, `analyze_data`.
- Required fields now match the models: JobRole, JobLevel, OverTime for attrition; JobRole, JobLevel for salary. All other fields are optional (the model fills missing ones with typical values). Before, Age, JobSatisfaction, MonthlyIncome and YearsAtCompany were required and JobRole was missing.
- `validate()` keeps the same idea (errors returned as data), and now: checks required fields, ignores unknown fields, accepts numbers sent as text ("35"), gives clearer messages.
- The `logs/` folder is created automatically (before, the program crashed if it was missing).

`chat_app.py`
- New system prompt: lists the tools, says when to ask for missing values, how to use prediction_id for "why" and "what if", and how to answer unclear or out-of-scope questions.
- Only the last 6 user turns of history are sent to the model, to stay under the Groq free-tier limit (about 12,000 tokens per minute).
- Reads `GROQ_API_KEY` from a `.env` file. Comment "GROK" corrected to Groq.
- The agent loop (`run_turn`, `MAX_STEPS = 5`) is unchanged.

## Not tested here

The calls to Groq (Llama 3.3 70B) need an API key, so they were not run here. Everything else was tested: each tool with the real models, error cases, and the full chain API -> `run_turn` -> tools -> models with a fake LLM in place of Groq.

# Changes on 24 Nov 2026

The original files in `../original_backup/` were not touched.

## Fixed

`hr_tools.py` (what_if_analysis)
- The fields inside `changes` were not checked. A wrong name such as `"Overtime"` or
  `"overtime_status"` was ignored and the tool reported "difference: 0".
- Now: names are matched without caring about letter case (`"Overtime"` becomes `OverTime`),
  values are checked like any other input (e.g. JobSatisfaction 1-4), an empty change is refused,
  and a field the model does not use gives a clear error (e.g. OverTime for the salary model).
- Field names are now matched without caring about letter case for all tools.

`models/hr_models.py` (explain_prediction)
- Before, JobRole, JobLevel and OverTime were skipped. OverTime is the strongest factor, and when the
  user gave only the three required fields the explanation was empty.
- Now each required field is compared with the typical value in the data (OverTime "No",
  JobRole "Sales Executive", JobLevel 2). Other fields are compared as before (left out, so the
  imputer fills a typical value). Fields with no effect are not listed.
- Example: Laboratory Technician, level 1, overtime: OverTime raises the risk by 0.2459.

`chat_app.py`
- Llama on Groq sometimes writes a tool call that Groq cannot read (error 400 `tool_use_failed`).
  `call_model()` now tries again up to 2 times before giving up.
- Without `GROQ_API_KEY` the server could not even start (Groq() fails at import). Now it starts,
  and the chat shows "GROQ_API_KEY is missing...".
- Tool results from earlier turns are sent to the model without chart data and cut to 1,500
  characters, to stay under the Groq free-tier limit.

`frontend/.env`
- Was `VITE_USE_MOCK=true`, so the page showed fake replies and never called the backend.
  Now `VITE_USE_MOCK=false`.

## New

`analyze_data` (data_analysis.py), for requirement (b)
- `filters`: keep only some employees first, e.g. `{"Department": "Sales", "OverTime": "Yes"}`
  (Sales overtime workers: 128 employees, attrition 37.5%).
- `metric`: which number the chart shows (attrition rate, headcount, average income...).
- With `group_by` the result includes `chart` data; the front end draws it as a bar chart.

`top_risk_employees` (models/hr_models.py), for requirements (b) and (c)
- Ranks the 1,233 employees still at the company (Attrition = "No") by predicted risk, using the
  final attrition model. Optional filters: Department, JobRole, JobLevel, OverTime.
- Each employee gets a prediction_id, so "why is this person at risk?" (explain_prediction) and
  "what if they stop overtime?" (what_if_analysis) work on them.
- `employee_row` is the row number in `data/HR_clean.csv` (the dataset has no employee ID).

System prompt (chat_app.py)
- Lists the 7 tools and when to use filters, group_by and top_risk_employees.
- Small talk and general HR advice are now allowed (requirement a: chat like a human). The bot
  must say when advice is general and not from the data. Requests far outside HR are still refused.

Front end
- `components/BarChart.jsx`: bar chart drawn with plain divs (no new package to install).
- `MessageList.jsx`: shows the chart of any tool result that has `chart`; new example questions;
  welcome text mentions data analysis.
- `api.js`: mock reply for "rate"/"department" now includes chart data.

## Settings in the code (for the report)
- `HISTORY_TURNS = 6`: the model sees the last 6 user turns.
- `MAX_STEPS = 5`: up to 5 model calls per user message.
- The Task 3 table in the report says "10 turns" and "up to 6 times"; it should be updated.

## Tested here
- Every tool with the real models, including error cases.
- Full chain API -> run_turn -> tools -> models with a fake LLM, including a broken tool call
  (retry works) and two tools in one turn.
- Front end: `npm run lint` and `npm run build` pass; chart checked in the browser (mock mode).

## Not tested here
- Real calls to Groq (needs your API key). Known limit: prediction IDs are shared by all chat
  sessions and are lost when the server restarts.

## Model name in .env (24 Nov 2026, later)
- Long's Groq key cannot use any Llama model (error 404 `model_not_found`), although Groq still
  lists them. The models his key can use include `openai/gpt-oss-120b`, `openai/gpt-oss-20b`
  and `qwen/qwen3.8-27b`.
- `chat_app.py`: `MODEL` now comes from `GROQ_MODEL` in `.env` (default `llama-3.3-70b-versatile`).
- `server.py`: `/api/health` also returns the model name; a 404 model error gives a clear message.
- Front end: the sidebar shows the model reported by the backend instead of a fixed "Llama 3.3".

## Fixes after the first live test with gpt-oss-120b (24 Nov 2026, evening)
15 test questions were run. Every tool was called correctly and every number was right.
These problems were found in how the answers were written, and fixed:

`models/hr_models.py` (explain_prediction)
- The chatbot guessed the "typical" values and got them wrong (it said $2,500 was above
  typical income; the median is about $5,000). Each factor now comes with `typical_value`: the
  exact value the trained model fills in for a missing field (training median or most common
  value, read from the pipeline's imputer).
- A `note` says when a field also changes a combined feature (e.g. JobSatisfaction ->
  CompositeSatisfaction), which explains an impact even when the value equals the typical one.
- `how_to_read` tells the model that impacts are measured one at a time and do not add up.
- Chart labels of top_risk_employees are shorter: "#857 Laboratory Technician".

`data_analysis.py`
- Groups of columns without a natural order (JobRole, Department...) are sorted from highest
  to lowest; ordered columns (JobLevel, Education, satisfaction...) keep their order.
- Coded values get readable names: "Level 1", "3 Bachelor", "1 Low"...

`chat_app.py`
- Timing log in the uvicorn terminal: time of each model call (and Groq queue time), tokens
  in/out, time of each tool, and any retry. Used to find where slow answers lose time.
- System prompt: analyze_data numbers are real counts, not predictions; compare with
  typical_value and never add impacts up; never show tool names or function calls; at most
  6 columns when listing employees; do not mention the chart; general advice in 3-5 points;
  only offer follow-ups the tools can do (what-if works on one employee, not a team).

`frontend/src/components/BarChart.jsx`
- Same decimals on every bar (1 for %, 2 for USD); wider label column.

## Slow answers and rate-limit errors: fewer tokens per call (24 Nov 2026, evening)
- Cause found in the live test: answers took 40-60 s and then failed with "rate limit". The Groq
  free tier gives gpt-oss-120b about 8,000 tokens per minute and 200,000 per day. Each model call
  sent about 3,700 tokens of fixed text (system prompt + 7 tool schemas), and one question with a
  tool needs at least 2 calls, so one question used most of a minute's budget.
- `hr_tools.py`: tool schemas shortened (descriptions only where a field name is not clear).
  Validation is unchanged (it uses types, ranges and enums, not descriptions).
- `chat_app.py`: `reasoning_effort="low"` for gpt-oss models (shorter hidden reasoning, fewer
  tokens, faster); history 6 -> 4 user turns; old tool results cut to 800 characters.
- Prompt: report "increases"/"decreases" exactly as the tool gives it (the bot had reversed
  YearsAtCompany); general advice only when the user asks for advice.
- Testing tip: about 200,000 tokens per day is roughly a few dozen questions. Test in short
  sessions and wait a minute if the rate-limit message appears.
- Second live test: answers correct; the bot still wrote "the chart is shown automatically"
  because the tool list said "a chart is shown". That phrase is removed, and notes in
  explain_prediction use plain words instead of feature names such as IncomePerWorkingYear.
- Third live test (run in Chrome): 14 questions, all tools and numbers correct, no
  rate-limit error when questions are 15-30 s apart. Two small fixes: when a value equals the
  typical value, the note in explain_prediction says so (the bot had called JobSatisfaction 3
  "lower than typical"); general advice is written as a list, not a table (a table column came
  out empty).

## Final code check (25 Nov 2026)
- `server.py`: CORS now accepts any local port (`allow_origin_regex` for localhost and 127.0.0.1). Vite moves to 5174, 5175... when 5173 is busy, and the page then showed "Server offline". Other sites are still refused.
- `chat_app.py`: comments no longer say Llama; the default model (used when `.env` has no `GROQ_MODEL`) is now `openai/gpt-oss-120b`. `.env.example` updated the same way.
- Front end: one-line header comments in `App.jsx`, `MessageList.jsx` and `main.jsx`.
- All tests run again: API chain with a fake LLM, 12 validation cases, lint and build.

## Report check (25 Nov 2026)
- `server.py`: the comment on the `chat_app` import said "used unchanged"; `chat_app.py` was changed (system prompt, history, retries), so the comment now points to this file. No code change.

## Fixes after code review (29 Nov 2026)
- `chat_app.py`: old tool results are now cut to 4000 characters instead of 800. With 800, a
  top-10 list from `top_risk_employees` kept only 2 of the 10 prediction IDs, so "Why is the
  4th employee at risk?" could not be answered. Tested with Groq: the bot used the right ID.
- `frontend/src/api.js`: "New chat" forgets the old session ID before calling `/api/reset`, so a
  message sent right after "New chat" never goes to the old conversation. Tested in the browser.
- `chat_app.py` system prompt: one more rule, "When you have them [job role, job level, overtime],
  call the tool at once: never ask for other fields, the model fills them with typical values."
  While retaking the report screenshots, the bot asked for age, education or travel before
  predicting in 2 of 5 tries. After the change: 5 of 5 tries predicted at once, and "Will a
  Manager leave?" still asks for the job level and overtime.

## Report scripts added (6 Dec 2026)
- `task2_evaluation.py` and `test_validation.py` copied here from the Report folder, so the
  commands in the report (Appendix B) work as written. No other file changed. Both run again:
  12 validation cases as in Table 6; MAE 892.03 (ridge) and 800.71 (random forest), confusion
  matrix [[195, 52], [14, 33]] as in Section 4. `task2_evaluation.py` saves its charts in `figures/`.

## Folder clean-up (6 Dec 2026)
- Removed files nothing uses: the Vite template leftovers `frontend/README.md`,
  `frontend/src/assets/` (hero.png, react.svg, vite.svg) and `frontend/public/icons.svg`;
  `__pycache__` folders; `figures/` (made again by `python task2_evaluation.py`).
  The front end still builds. No code changed.
