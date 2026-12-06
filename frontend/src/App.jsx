// Main page: holds the conversation state and connects the sidebar, message list and input box to the API
import { useState, useRef, useEffect } from "react";
import { sendMessage, resetChat, checkHealth } from "./api";
import MessageList from "./components/MessageList";
import Sidebar from "./components/Sidebar";
import ChatInput from "./components/ChatInput";

export default function App() {
  // Text currently typed in the input box
  const [input, setInput] = useState("");
  // All messages in the conversation
  const [messages, setMessages] = useState([]);
  // True while waiting for the bot's reply
  const [isLoading, setIsLoading] = useState(false);
  // Backend status shown in the sidebar: checking / online / offline / mock
  const [status, setStatus] = useState("checking");
  // Model name reported by the backend (from GROQ_MODEL in its .env)
  const [model, setModel] = useState("");
  // Invisible marker placed after the last message
  const bottomRef = useRef(null);

  // Check the backend when the page opens, then every 10 seconds
  useEffect(() => {
    const update = () =>
      checkHealth().then((health) => {
        setStatus(health.status);
        setModel(health.model);
      });
    update();
    const timer = setInterval(update, 10000);
    return () => clearInterval(timer); // stop checking when the app closes
  }, []);

  // Scroll to the newest message whenever the list changes
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  // Show the question right away, then wait for the bot's reply.
  // text defaults to the input box; example buttons pass their own text.
  async function handleSend(text = input) {
    // Ignore empty messages, and block sending while waiting for a reply
    if (text.trim() === "" || isLoading) return;

    // Step 1: show the user's question and clear the input box
    const userMessage = { role: "user", content: text.trim() };
    const newMessages = [...messages, userMessage];
    setMessages(newMessages);
    setInput("");

    // Step 2: wait for the reply, then add it under the question
    setIsLoading(true);
    const start = performance.now(); // measure response time for testing
    const data = await sendMessage(newMessages);
    setMessages([
      ...newMessages,
      {
        role: "assistant",
        content: data.reply,
        toolCalls: data.tool_calls || [],
        isError: data.isError || false,
        seconds: (performance.now() - start) / 1000,
      },
    ]);
    setIsLoading(false);
  }

  // Clear the screen and start a new conversation on the server
  function handleNewChat() {
    if (isLoading) return;
    resetChat();
    setMessages([]);
    setInput("");
  }

  return (
    <div className="flex h-screen bg-white text-gray-900">
      <Sidebar onNewChat={handleNewChat} status={status} model={model} />

      {/* Main chat area */}
      <main className="flex-1 flex flex-col min-w-0">
        <MessageList
          messages={messages}
          isLoading={isLoading}
          bottomRef={bottomRef}
          onExample={handleSend}
        />
        <ChatInput
          input={input}
          setInput={setInput}
          onSend={handleSend}
          isLoading={isLoading}
        />
      </main>
    </div>
  );
}
