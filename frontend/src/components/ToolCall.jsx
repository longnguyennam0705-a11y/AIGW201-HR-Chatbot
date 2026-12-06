import { useState } from "react";

// Label for one tool the bot called (Task 3: function calling)
// Click it to show the input sent to the tool and the result it returned
// Props: tool = { name, args, result }
export default function ToolCall({ tool }) {
  const [open, setOpen] = useState(false);

  // Older API replies may only have the name, so details are optional
  const hasDetails = tool.args !== undefined || tool.result !== undefined;
  // hr_tools.py returns { status: "error", message: "..." } when the input is wrong
  const failed =
    tool.result !== null &&
    typeof tool.result === "object" &&
    (tool.result.status === "error" || "error" in tool.result);

  return (
    <div className="not-prose mb-2">
      <button
        type="button"
        onClick={() => hasDetails && setOpen(!open)}
        className="inline-flex items-center gap-1.5 text-sm text-gray-500 border border-gray-200 rounded-full px-3 py-1 hover:bg-gray-50"
      >
        {/* Green dot = tool worked, red dot = tool returned an error */}
        <span
          className={`w-1.5 h-1.5 rounded-full ${failed ? "bg-red-500" : "bg-green-500"}`}
        />
        Used tool <span className="font-mono text-gray-800">{tool.name}</span>
        {hasDetails && (
          <span className={`text-xs transition-transform ${open ? "rotate-180" : ""}`}>
            ▾
          </span>
        )}
      </button>

      {open && (
        <div className="mt-2 rounded-xl bg-gray-50 border border-gray-200 p-3 space-y-3">
          <Detail label="Input" value={tool.args} />
          <Detail label="Output" value={tool.result} />
        </div>
      )}
    </div>
  );
}

// One labelled block of JSON
function Detail({ label, value }) {
  return (
    <div>
      <div className="text-xs text-gray-500 mb-1">{label}</div>
      <pre className="text-xs font-mono text-gray-800 whitespace-pre-wrap break-words">
        {value === undefined ? "-" : JSON.stringify(value, null, 2)}
      </pre>
    </div>
  );
}
