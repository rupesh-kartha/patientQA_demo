import { useState, useRef, useEffect, useCallback } from "react";
import { sendChatMessage } from "../api";
import { getSpeechRecognitionConstructor } from "../speechRecognition";

export default function ClinicalChat({ patientId }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [speechError, setSpeechError] = useState(null);
  const messagesEndRef = useRef(null);
  const recognitionRef = useRef(null);
  const finalsRef = useRef([]);

  /** Detect after mount — avoids false negatives; mic always visible (disabled if unsupported). */
  const [speechSupported, setSpeechSupported] = useState(false);
  useEffect(() => {
    setSpeechSupported(Boolean(getSpeechRecognitionConstructor()));
  }, []);

  useEffect(() => {
    setMessages([]);
  }, [patientId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const stopListening = useCallback(() => {
    const rec = recognitionRef.current;
    if (rec) {
      try {
        rec.stop();
      } catch {
        /* ignore */
      }
    }
    setListening(false);
  }, []);

  useEffect(() => {
    return () => {
      stopListening();
    };
  }, [stopListening]);

  function startListening() {
    const Ctor = getSpeechRecognitionConstructor();
    if (!Ctor || !patientId || loading) return;

    setSpeechError(null);
    finalsRef.current = [];

    const rec = new Ctor();
    recognitionRef.current = rec;
    rec.lang = "en-US";
    rec.continuous = true;
    rec.interimResults = false;

    rec.onresult = (event) => {
      for (let i = event.resultIndex; i < event.results.length; i++) {
        if (event.results[i].isFinal) {
          const t = event.results[i][0]?.transcript?.trim();
          if (t) finalsRef.current.push(t);
        }
      }
    };

    rec.onerror = (event) => {
      finalsRef.current = [];
      setSpeechError(event.error || "speech-error");
      stopListening();
    };

    rec.onend = () => {
      recognitionRef.current = null;
      const joined = finalsRef.current.join(" ").trim();
      finalsRef.current = [];
      setListening(false);
      if (joined) {
        setInput((prev) => (prev.trim() ? `${prev.trim()} ${joined}` : joined));
      }
    };

    try {
      rec.start();
      setListening(true);
    } catch {
      setSpeechError("start-failed");
      setListening(false);
    }
  }

  function toggleMic(e) {
    e.preventDefault();
    if (!speechSupported || !patientId || loading) return;
    if (listening) {
      stopListening();
    } else {
      startListening();
    }
  }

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

      <form onSubmit={handleSend} className="px-4 py-3 border-t flex flex-col gap-2">
        {speechError && (
          <p className="text-xs text-amber-700" role="status">
            Voice input:{" "}
            {speechError === "not-allowed"
              ? "microphone permission denied"
              : speechError}
          </p>
        )}
        {listening && (
          <p className="text-xs text-blue-600" role="status">
            Listening… speak now. Click the mic again to stop and insert text.
          </p>
        )}
        <div className="flex gap-2 items-center">
          <input
            type="text"
            className="flex-1 border rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
            placeholder={patientId ? "Ask about this patient…" : "Select a patient first"}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={!patientId || loading}
            aria-label="Chat message"
          />
          <button
            type="button"
            onClick={toggleMic}
            disabled={!patientId || loading || !speechSupported}
            aria-pressed={listening}
            aria-disabled={!speechSupported}
            title={
              !speechSupported
                ? "Voice input needs Chrome or Edge (Web Speech API). Use https:// or localhost."
                : listening
                  ? "Stop dictation"
                  : "Dictate with microphone"
            }
            className={`shrink-0 rounded p-2 border transition ${
              listening
                ? "bg-red-50 border-red-300 text-red-700 animate-pulse"
                : "bg-gray-50 border-gray-200 text-gray-700 hover:bg-gray-100"
            } disabled:opacity-40 disabled:cursor-not-allowed`}
          >
            <span className="sr-only">{listening ? "Stop dictation" : "Start dictation"}</span>
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden
            >
              <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
              <line x1="12" y1="19" x2="12" y2="23" />
              <line x1="8" y1="23" x2="16" y2="23" />
            </svg>
          </button>
          <button
            type="submit"
            disabled={!patientId || loading || !input.trim()}
            className="bg-blue-600 text-white px-4 py-2 rounded text-sm font-medium hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed transition"
          >
            Send
          </button>
        </div>
      </form>
    </div>
  );
}
