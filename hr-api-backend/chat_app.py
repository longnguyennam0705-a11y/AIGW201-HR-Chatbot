"""Agent loop for the HR chatbot: an LLM on Groq (openai/gpt-oss-120b by default) that calls the HR tools"""
import json, logging, os, time
import groq
from groq import Groq
from hr_tools import TOOLS, run_tool

# Load GROQ_API_KEY from a .env file if python-dotenv is installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Step 1. Groq API key (Groq hosts open-weight models such as gpt-oss)
# Timing log printed in the uvicorn terminal, e.g.
#   [chatbot] model call 1: 2.31s (queue 0.05s), 3120 tokens in, 210 out -> 1 tool call
#   [chatbot] tool analyze_data: 0.01s
# Retries by the Groq library (rate limit) are printed too, as "Retrying request ...".
log = logging.getLogger("chatbot")
if not log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("[%(name)s] %(message)s"))
    for name in ("chatbot", "groq"):
        logging.getLogger(name).addHandler(_handler)
        logging.getLogger(name).setLevel(logging.INFO)

# Without a key, Groq() fails at import and the server cannot even start.
# Create the client only when there is a key, and give a clear message otherwise.
API_KEY = os.getenv("GROQ_API_KEY")
client = Groq(api_key=API_KEY) if API_KEY else None
# Model name comes from .env (GROQ_MODEL), so the group can change it without editing code.
# Check which models your key can use:  python -c "from dotenv import load_dotenv; load_dotenv(); from groq import Groq; print([m.id for m in Groq().models.list().data])"
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
MAX_STEPS = 5      # model calls per user message (one call can ask for several tools)
RETRIES = 2        # extra tries when the model writes a broken tool call (Groq error "tool_use_failed")
OLD_TOOL_CHARS = 4000   # tool results from earlier turns are cut to this size (big enough to keep all 10 prediction_ids of a top-10 list)
# gpt-oss models "think" before answering; "low" keeps that short (fewer tokens, faster answers).
# The Groq free tier allows about 8,000 tokens per minute and 200,000 per day for these models.
EXTRA = {"reasoning_effort": "low"} if MODEL.startswith("openai/gpt-oss") else {}

# 2. Create a system prompt to enhance a better prediction context for the chat bot
SYSTEM = """You are an HR analytics assistant for a company manager. You talk like a friendly,
helpful colleague, in English. You work with the IBM HR dataset of 1,470 employees and two
trained machine learning models.

Your tools:
- predict_attrition: will one employee leave? (risk score)
- predict_monthly_salary: expected monthly income of one employee
- explain_prediction: why a prediction came out that way
- what_if_analysis: re-run a prediction with some fields changed
- top_risk_employees: current employees with the highest risk of leaving
- analyze_data: statistics from the dataset, for everyone, for one group (filters),
  or for each group (group_by)
- get_feature_info: what an HR field means and its range

Rules for data and predictions:
- Use the tools for every prediction and every statistic. Never invent numbers.
- Two kinds of numbers, never mix them up:
  - analyze_data gives real counts and rates from the dataset (what happened). Do not call
    them predictions or probabilities.
  - predict_attrition, predict_monthly_salary and top_risk_employees give model predictions.
    A risk score is a probability, not a certainty. Say so when it matters.
- Before a single-employee prediction you need the job role and job level (and overtime for
  attrition). If any of these is missing, ask the user. Do not guess them. When you have them,
  call the tool at once: never ask for other fields, the model fills them with typical values.
- Pass every other detail the user gives (age, income, years at company...) to the tool.
- For "why" questions, call explain_prediction with the prediction_id of that prediction.
  For "what if" questions, call what_if_analysis with that prediction_id.
  Employees from top_risk_employees have their own prediction_id.
- When you explain a prediction, compare each value with the typical_value the tool returns.
  Do not guess typical values. Each impact is measured alone; never say the impacts add up to
  the prediction. If a field has a "note", mention it in simple words.
- Report every direction exactly as the tool gives it ("increases" or "decreases"), even when
  it looks surprising. You may say "the model learned this pattern from the data".
- For questions about a group ("in Sales", "who work overtime") use the filters of
  analyze_data. To compare groups, use group_by and choose the metric that fits the question.
- If a tool returns an error, explain it in simple words and ask for a correct value.

Rules for conversation:
- Answer greetings and small talk naturally and briefly, then offer help.
- Give general HR and management advice only when the user asks for advice (for example,
  how to reduce overtime). Write it as a short bulleted list of 3-5 points (not a table), and
  say it is general advice, not a result from the data.
- If the message is unclear or meaningless, say you did not understand and ask the user to
  rephrase.
- If a request is far outside HR and management (for example, writing code or medical advice),
  say politely that you are an HR assistant and list what you can do.
- If you do not know, say "I don't know".
- Only offer follow-ups your tools can do. what_if_analysis changes one employee's prediction;
  it cannot model a whole team or department.

Rules for format:
- The user is a manager, not a programmer. Never show tool names, function calls, JSON or
  field names in code style. Say "I can show the attrition rate by job role", not the call.
- Use short, clear sentences. Use a markdown table when you compare groups.
- When you list employees, use at most 6 columns: row, job role, department, overtime,
  risk score, risk band. The user can ask for more details about one employee.
- The app draws charts by itself from the tool results. Never write about charts: no
  "the chart above", no "a chart is shown", no chart drawn in text.
- Never show internal names such as IncomePerWorkingYear or attrition_rate_pct; use plain words."""
HISTORY_TURNS = 4   # how many earlier user turns the model sees (keeps requests small)


def trim_history(history, turns=HISTORY_TURNS):
    """Keep the last few user turns. Cut only at a user message, so a tool
    result is never separated from the assistant message that asked for it."""
    user_idx = [i for i, m in enumerate(history) if m["role"] == "user"]
    return history if len(user_idx) <= turns else history[user_idx[-turns]:]


def shorten_tool_result(content):
    """Earlier tool results are only background for the model: drop the chart data
    (only the front end needs it) and cut long results, to keep requests small."""
    try:
        data = json.loads(content)
        if isinstance(data, dict):
            data.pop("chart", None)
        content = json.dumps(data)
    except (TypeError, ValueError):
        pass
    return content if len(content) <= OLD_TOOL_CHARS else content[:OLD_TOOL_CHARS] + " ...(cut)"


# 1. prepare
def prepare_context(history, user_msg):
    old = [{**m, "content": shorten_tool_result(m["content"])} if m["role"] == "tool" else m
           for m in trim_history(history)]
    return [{"role": "system", "content": SYSTEM}, *old,
            {"role": "user", "content": user_msg}]

# 2. call model
def call_model(messages):
    if client is None:
        raise RuntimeError("GROQ_API_KEY is missing. Copy .env.example to .env and put your key in it.")
    for attempt in range(RETRIES + 1):
        start = time.perf_counter()
        try:
            response = client.chat.completions.create(
                model=MODEL, messages=messages, tools=TOOLS, tool_choice="auto",
                extra_body=EXTRA or None)
        except groq.BadRequestError as e:
            # The model sometimes writes a tool call Groq cannot read; asking again usually works
            if "tool_use_failed" not in str(e) or attempt == RETRIES:
                raise
            log.info("broken tool call from the model, trying again (%d/%d)", attempt + 1, RETRIES)
            continue
        reply = response.choices[0].message
        usage = response.usage
        log.info("model call: %.2fs (queue %.2fs), %s tokens in, %s out -> %s",
                 time.perf_counter() - start, getattr(usage, "queue_time", 0) or 0,
                 usage.prompt_tokens, usage.completion_tokens,
                 f"{len(reply.tool_calls)} tool call(s)" if reply.tool_calls else "final answer")
        return reply

def run_turn(history, user_msg):
    messages = prepare_context(history, user_msg)
    # 4. iterate
    for _ in range(MAX_STEPS):
        reply = call_model(messages)
        # 3. handle: text = final answer
        if not reply.tool_calls:
            messages.append({"role": "assistant", "content": reply.content})
            # 5. return
            return reply.content, messages[1:]

        # 3. handle: model asked for tools
        messages.append({
            "role": "assistant", "content": reply.content or "",
            "tool_calls": [{"id": c.id, "type": "function",
                            "function": {"name": c.function.name,
                                         "arguments": c.function.arguments}}
                           for c in reply.tool_calls]})
        for c in reply.tool_calls:
            start = time.perf_counter()
            result = run_tool(c.function.name, c.function.arguments)
            log.info("tool %s: %.2fs", c.function.name, time.perf_counter() - start)
            messages.append({"role": "tool", "tool_call_id": c.id,
                             "content": json.dumps(result, default=str)})
    return "Sorry, I couldn't finish that request.", messages[1:]


# terminal test: python chat_app.py
if __name__ == "__main__":
    history = []
    while q := input("You: "):
        answer, history = run_turn(history, q)
        print("Bot:", answer)