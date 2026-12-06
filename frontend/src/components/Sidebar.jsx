import BotAvatar from "./BotAvatar";


// Dot colour and text for each backend status
const STATUS = {
  checking: { dot: "bg-gray-400", text: "Checking…" },
  online: { dot: "bg-green-500", text: "Connected" },
  offline: { dot: "bg-red-500", text: "Server offline" },
  mock: { dot: "bg-yellow-400", text: "Mock mode (fake replies)" },
};

// Left sidebar: app name, "New chat" button, backend status, model info
// Props: function that clears the conversation, backend status,
// model name from the backend (empty when offline or in mock mode)
export default function Sidebar({ onNewChat, status, model }) {
  const current = STATUS[status] || STATUS.checking;

  return (
    <aside className="w-64 shrink-0 flex flex-col bg-gray-50 border-r border-gray-200 p-3">
      {/* App name */}
      <div className="flex items-center gap-2 px-2 py-2 mb-4">
        <BotAvatar />
        <span className="font-semibold">HR Assistant</span>
      </div>

      {/* New chat */}
      <button
        type="button"
        onClick={onNewChat}
        className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm hover:bg-gray-200"
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="w-4 h-4"
        >
          <path d="M12 5v14M5 12h14" />
        </svg>
        New chat
      </button>

      {/* Bottom: backend status, then model info */}
      <div className="mt-auto px-2 text-xs text-gray-500 space-y-1">
        <div className="flex items-center gap-2 text-gray-700">
          <span className={`w-2 h-2 rounded-full ${current.dot}`} />
          {current.text}
        </div>
        {model && <div>{model} · Groq</div>}
        <div>AIGW201 coursework</div>
      </div>
    </aside>
  );
}
