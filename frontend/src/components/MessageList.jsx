// Message area: welcome screen with example questions, then user and bot messages (tables, tool labels, charts)
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm"; // adds tables, strikethrough, task lists
import BotAvatar from "./BotAvatar";
import ToolCall from "./ToolCall";
import CopyButton from "./CopyButton";
import BarChart from "./BarChart";

// Example questions on the welcome screen.
// They include the job role and level the models need, so the bot can answer at once.
const EXAMPLES = [
  "Will this employee leave? A Laboratory Technician, job level 1, works overtime, earns $2,500 a month, 1 year at the company.",
  "Predict the monthly income of a Sales Executive at job level 2 with 8 working years, 5 of them at this company.",
  "Show the attrition rate by job role.",
  "Who are the 5 current employees most at risk of leaving?",
  "What is the attrition rate in Sales for employees who work overtime?",
  "Hi! What can you help me with?",
];

// Scrollable area: welcome screen, all messages, waiting indicator
// Props: message list, waiting state, scroll marker, function to send an example
export default function MessageList({ messages, isLoading, bottomRef, onExample }) {
  return (
    <div className="flex-1 overflow-y-auto px-4">
      <div className="max-w-3xl mx-auto min-h-full py-8 flex flex-col gap-6">
        {/* Welcome screen: only shown before the first message */}
        {messages.length === 0 && (
          <div className="m-auto w-full text-center">
            <div className="flex justify-center mb-4">
              <BotAvatar large />
            </div>
            <h1 className="text-3xl font-medium">How can I help you today?</h1>
            <p className="mt-2 text-gray-500">
              I can analyze your HR data, find employees at risk of leaving and estimate
              monthly income.
            </p>

            <div className="mt-8 grid gap-3 sm:grid-cols-2">
              {EXAMPLES.map((question) => (
                <button
                  key={question}
                  type="button"
                  onClick={() => onExample(question)}
                  className="text-left text-sm text-gray-700 border border-gray-200 rounded-2xl px-4 py-3 hover:bg-gray-50"
                >
                  {question}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Message list */}
        {messages.map((msg, index) =>
          msg.role === "user" ? (
            // User: grey bubble on the right, plain text
            <div
              key={index}
              className="self-end max-w-[70%] bg-gray-100 rounded-3xl px-5 py-2.5 break-words whitespace-pre-wrap"
            >
              {msg.content}
            </div>
          ) : (
            // Bot: icon on the left, tools used, then the markdown reply
            <div key={index} className="flex gap-3 items-start">
              <BotAvatar />
              <div className="flex-1 min-w-0 pt-1">
                {msg.toolCalls?.map((tool, i) => (
                  <ToolCall key={i} tool={tool} />
                ))}

                {/* Charts from tools that returned chart data */}
                {msg.toolCalls?.map(
                  (tool, i) => tool.result?.chart && <BarChart key={`chart-${i}`} chart={tool.result.chart} />
                )}

                {msg.isError ? (
                  <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-4 py-3">
                    {msg.content}
                  </div>
                ) : (
                  <div className="prose prose-gray max-w-none break-words overflow-x-auto">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                  </div>
                )}

                {/* Under the reply: response time, copy button */}
                <div className="mt-1 flex items-center gap-2 text-xs text-gray-400">
                  {msg.seconds !== undefined && <span>{msg.seconds.toFixed(1)}s</span>}
                  {!msg.isError && <CopyButton text={msg.content} />}
                </div>
              </div>
            </div>
          )
        )}

        {/* Waiting indicator: three bouncing dots */}
        {isLoading && (
          <div className="flex gap-3 items-center">
            <BotAvatar />
            <div className="flex gap-1">
              {[0, 0.15, 0.3].map((delay) => (
                <span
                  key={delay}
                  className="w-2 h-2 rounded-full bg-gray-400 animate-bounce"
                  style={{ animationDelay: `${delay}s` }}
                />
              ))}
            </div>
          </div>
        )}

        {/* Scroll target */}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
