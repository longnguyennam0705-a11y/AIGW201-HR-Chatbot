import { useState } from "react";

// Small button that copies a bot reply to the clipboard
// Props: text to copy
export default function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      // Show "Copied" for 1.5 seconds, then go back to the icon
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard can be blocked by the browser; nothing else to do
    }
  }

  return (
    <button
      type="button"
      onClick={handleCopy}
      aria-label="Copy reply"
      className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 hover:bg-gray-100 hover:text-gray-700"
    >
      {copied ? (
        "Copied"
      ) : (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="w-3.5 h-3.5"
        >
          <rect x="9" y="9" width="11" height="11" rx="2" />
          <path d="M5 15V5a2 2 0 0 1 2-2h10" />
        </svg>
      )}
    </button>
  );
}
