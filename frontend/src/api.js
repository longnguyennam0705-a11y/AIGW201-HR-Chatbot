// Talk to the FastAPI backend (hr-api-backend/server.py)
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
// Set VITE_USE_MOCK=true in frontend/.env to work on the UI without the backend
const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";

// Server keeps the chat history; we only remember which conversation is ours
let sessionId = null;

// Send the newest user message and get the bot's reply.
// Never throws: on failure it returns the error as a bot message,
// so the UI does not get stuck on the waiting dots
export async function sendMessage(messages) {
  const text = messages[messages.length - 1].content;
  if (USE_MOCK) return mockReply(text);

  try {
    const res = await fetch(`${API_URL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: sessionId }),
    });
    const data = await res.json();
    if (data.session_id) sessionId = data.session_id;
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

    return { reply: data.reply, tool_calls: data.tool_calls || [] };
  } catch (err) {
    return {
      reply: `Could not get a reply from the server (${err.message}).`,
      tool_calls: [],
      isError: true,
    };
  }
}

// Check whether the backend is running.
// Returns { status: "mock" | "online" | "offline", model: name used by the backend }
export async function checkHealth() {
  if (USE_MOCK) return { status: "mock", model: "" };
  try {
    // Give up after 3 seconds so the status does not hang
    const res = await fetch(`${API_URL}/api/health`, {
      signal: AbortSignal.timeout(3000),
    });
    const data = await res.json().catch(() => ({}));
    return { status: res.ok ? "online" : "offline", model: data.model || "" };
  } catch {
    return { status: "offline", model: "" };
  }
}

// Start a new conversation on the server (used by "New chat")
export async function resetChat() {
  // Forget the old conversation first, so a message sent right after "New chat"
  // never goes to the old session
  const oldId = sessionId;
  sessionId = null;
  if (oldId && !USE_MOCK) {
    await fetch(`${API_URL}/api/reset`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: oldId }),
    }).catch(() => {});
  }
}

// Fake reply, same shape as the real API.
// "rate"/"department" -> fake table and chart, "leave"/"attrition" -> fake prediction,
// anything else -> plain text.
async function mockReply(text) {
  await new Promise((resolve) => setTimeout(resolve, 1000));

  if (/rate|department/i.test(text)) {
    return {
      reply:
        "Attrition rate by department (mock data):\n\n" +
        "| Department | Employees | Left | Attrition rate |\n" +
        "|---|---|---|---|\n" +
        "| Human Resources | 63 | 12 | 19.05% |\n" +
        "| Research & Development | 961 | 133 | 13.84% |\n" +
        "| Sales | 446 | 92 | 20.63% |",
      tool_calls: [
        {
          name: "analyze_data",
          args: { group_by: "Department" },
          result: {
            status: "success",
            group_by: "Department",
            chart: {
              type: "bar",
              title: "Attrition rate by Department",
              unit: "%",
              data: [
                { label: "Human Resources", value: 19.05 },
                { label: "Research & Development", value: 13.84 },
                { label: "Sales", value: 20.63 },
              ],
            },
          },
        },
      ],
    };
  }

  if (!/leave|attrition/i.test(text)) {
    return {
      reply: "Hello! I can predict whether an employee will leave and estimate monthly income. (mock reply)",
      tool_calls: [],
    };
  }

  return {
    reply:
      "Based on the model, this employee has a **high risk** of leaving (probability **72%**).\n\n" +
      "Main reasons:\n- Works overtime\n- Low job satisfaction\n- Few years at the company",
    tool_calls: [
      {
        name: "predict_attrition",
        args: { JobRole: "Laboratory Technician", JobLevel: 1, OverTime: "Yes", MonthlyIncome: 2500, YearsAtCompany: 1 },
        result: { status: "success", prediction_id: "ATT-0001", prediction: "Yes", attrition_risk_score: 0.72, risk_band: "High" },
      },
    ],
  };
}
