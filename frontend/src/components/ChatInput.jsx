import { useRef, useEffect } from "react";

// Input box at the bottom of the chat
// Props: input text, function to update it, function to send it, waiting state
export default function ChatInput({ input, setInput, onSend, isLoading }) {
  const textareaRef = useRef(null);
  const canSend = input.trim() !== "" && !isLoading;

  // Grow the box with the text, up to 200px, then scroll inside it
  useEffect(() => {
    const box = textareaRef.current;
    box.style.height = "auto";
    box.style.height = `${Math.min(box.scrollHeight, 200)}px`;
  }, [input]);

  // Enter sends the message, Shift + Enter adds a new line
  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (canSend) onSend();
    }
  }

  return (
    <div className="px-4 pb-4">
      <div className="max-w-3xl mx-auto flex items-end gap-2 border border-gray-200 rounded-3xl pl-5 pr-2 py-2 shadow-sm focus-within:border-gray-400">
        <textarea
          ref={textareaRef}
          rows={1}
          autoFocus
          placeholder="Ask anything about your employees"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          className="flex-1 resize-none outline-none bg-transparent text-base py-1.5"
        />

        {/* Send button: greyed out when empty or waiting */}
        <button
          type="button"
          onClick={() => onSend()}
          disabled={!canSend}
          aria-label="Send message"
          className="w-9 h-9 shrink-0 rounded-full bg-gray-900 text-white flex items-center justify-center disabled:bg-gray-300 disabled:cursor-not-allowed"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="w-4 h-4"
          >
            <path d="M12 19V5M5 12l7-7 7 7" />
          </svg>
        </button>
      </div>

      <p className="text-center text-xs text-gray-400 mt-2">
        AI can make mistakes. Check important numbers.
      </p>
    </div>
  );
}
