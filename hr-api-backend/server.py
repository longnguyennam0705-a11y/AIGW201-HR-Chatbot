"""FastAPI wrapper: lets the React front end talk to the tool-calling chatbot in chat_app.py.

Run (from this folder):  uvicorn server:app --reload --port 8000
"""
import json
import os
import uuid

# Run from this file's folder so relative paths in hr_tools.py (logs/, models/) work
os.chdir(os.path.dirname(os.path.abspath(__file__)))
# hr_tools.py writes to logs/tool_calls.jsonl and crashes if the folder is missing
os.makedirs("logs", exist_ok=True)

# Load GROQ_API_KEY from a .env file if python-dotenv is installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from chat_app import run_turn, MODEL  # agent loop (changes are listed in CHANGES.md)

app = FastAPI(title="HR Chatbot API")

# CORS: allow the Vite dev server to call this API.
# Any local port is allowed: Vite moves to 5174, 5175... when 5173 is already in use.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)

# Chat history per browser session, kept in memory (cleared on server restart)
SESSIONS: dict[str, list] = {}


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ResetRequest(BaseModel):
    session_id: str


def _parse(text):
    """Turn a JSON string into a Python object; keep the raw text if it is not JSON."""
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return text


def extract_tool_calls(turn_messages):
    """List the tools the model called in this turn, with arguments and results."""
    results = {m["tool_call_id"]: m["content"]
               for m in turn_messages if m.get("role") == "tool"}
    calls = []
    for m in turn_messages:
        for c in m.get("tool_calls") or []:
            calls.append({
                "name": c["function"]["name"],
                "args": _parse(c["function"]["arguments"]),
                "result": _parse(results.get(c["id"])),
            })
    return calls


@app.get("/api/health")
def health():
    return {"status": "ok", "model": MODEL}


@app.post("/api/chat")
def chat(req: ChatRequest):
    text = req.message.strip()
    if not text:
        return JSONResponse(status_code=400,
                            content={"error": "Message cannot be empty."})

    session_id = req.session_id or uuid.uuid4().hex
    history = SESSIONS.get(session_id, [])

    try:
        reply, new_history = run_turn(history, text)
    except Exception as e:  # e.g. missing API key, Groq rate limit, network error
        if type(e).__name__ == "RateLimitError":
            message = ("Groq free-tier rate limit reached. "
                       "Wait about one minute, then send the message again.")
        elif "tool_use_failed" in str(e):
            message = ("The model could not prepare the tool call. "
                       "Please send the question again, or say it a little differently.")
        elif type(e).__name__ == "NotFoundError" and "model" in str(e):
            message = (f"Your Groq key cannot use the model '{MODEL}'. Set GROQ_MODEL in "
                       "hr-api-backend/.env to a model your key can use, then restart the server.")
        elif isinstance(e, RuntimeError):
            message = str(e)
        else:
            message = f"{type(e).__name__}: {e}"
        return JSONResponse(status_code=500, content={
            "error": message, "session_id": session_id})

    SESSIONS[session_id] = new_history
    # This turn starts at its user message (the last one). Older turns may have
    # been trimmed by run_turn, so the old history length cannot be used here.
    last_user = max(i for i, m in enumerate(new_history) if m["role"] == "user")
    turn_messages = new_history[last_user:]

    return {
        "session_id": session_id,
        "reply": reply or "",
        "tool_calls": extract_tool_calls(turn_messages),
    }


@app.post("/api/reset")
def reset(req: ResetRequest):
    """Start a new conversation (used by a 'New chat' button)."""
    SESSIONS.pop(req.session_id, None)
    return {"status": "cleared"}
