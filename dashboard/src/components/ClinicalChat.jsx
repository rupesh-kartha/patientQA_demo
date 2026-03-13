import { useState, useRef, useEffect } from "react";
import { sendChatMessage } from "../api";

export default function ClinicalChat({ patientId }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    setMessages([]);
  }, [patientId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSend(e) {
    e.preventDefault();
    const text = input.trim();
    if (!text || !patientId) return;

    setMessages((prev) => [...prev, { role: "user", text }]);
    setInput("");
    setLoading(true);

    try {
      const data = await sendChatMessage(text, patientId);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: data.answer,
          toolCalls: data.tool_calls,
          rawResults: data.raw_results,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: "Sorry, something went wrong." },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-white rounded-lg shadow flex flex-col h-full">
      <div className="px-4 py-3 border-b">
        <h2 className="text-lg font-semibold">Clinical Chat</h2>
        {patientId ? (
          <p className="text-xs text-gray-400 truncate">Patient: {patientId}</p>
        ) : (
          <p className="text-xs text-orange-400">Select a patient first</p>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
        {messages.length === 0 && (
          <p className="text-sm text-gray-300 text-center mt-8">
            Ask a question about this patient
          </p>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[85%] rounded-lg px-3 py-2 text-sm leading-relaxed ${
                m.role === "user"
                  ? "bg-blue-600 text-white"
                  : "bg-gray-100 text-gray-800"
              }`}
            >
              <p className="whitespace-pre-wrap">{m.text}</p>
              {m.toolCalls && m.toolCalls.length > 0 && (
                <details className="mt-2 text-xs opacity-70">
                  <summary className="cursor-pointer">Tool calls used</summary>
                  <pre className="mt-1 whitespace-pre-wrap">
                    {JSON.stringify(m.toolCalls, null, 2)}
                  </pre>
                </details>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-gray-100 rounded-lg px-3 py-2 text-sm text-gray-400 animate-pulse">
              Thinking...
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <form onSubmit={handleSend} className="px-4 py-3 border-t flex gap-2">
        <input
          type="text"
          className="flex-1 border rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
          placeholder={patientId ? "Ask about this patient..." : "Select a patient first"}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={!patientId || loading}
        />
        <button
          type="submit"
          disabled={!patientId || loading || !input.trim()}
          className="bg-blue-600 text-white px-4 py-2 rounded text-sm font-medium hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed transition"
        >
          Send
        </button>
      </form>
    </div>
  );
}
