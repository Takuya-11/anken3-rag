"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import ReactMarkdown from "react-markdown";
import { createClient } from "@/lib/supabase/client";

type Message = {
  role: "user" | "assistant";
  text: string;
  citations?: string[];
};

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const router = useRouter();

  async function handleSignOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    router.push("/login");
  }

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send() {
    console.log("[send] ref:", textareaRef.current, "value:", textareaRef.current?.value);
    const question = textareaRef.current?.value.trim() ?? "";
    console.log("[send] question:", question, "loading:", loading);
    if (!question || loading) return;

    if (textareaRef.current) textareaRef.current.value = "";
    setMessages((prev) => [...prev, { role: "user", text: question }]);
    setLoading(true);

    const assistantIdx = messages.length + 1;
    setMessages((prev) => [...prev, { role: "assistant", text: "" }]);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });

      const contentType = res.headers.get("Content-Type") ?? "";

      if (!contentType.includes("text/event-stream")) {
        const data = await res.json();
        setMessages((prev) =>
          prev.map((m, i) =>
            i === assistantIdx ? { ...m, text: data.answer, citations: data.citations } : m
          )
        );
        return;
      }

      const reader = res.body!.getReader();
      const decoder = new TextDecoder();
      let buf = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split("\n\n");
        buf = lines.pop() ?? "";
        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          const payload = JSON.parse(line.slice(6));
          if (payload.text) {
            setMessages((prev) =>
              prev.map((m, i) =>
                i === assistantIdx ? { ...m, text: m.text + payload.text } : m
              )
            );
          }
          if (payload.done) {
            setMessages((prev) =>
              prev.map((m, i) =>
                i === assistantIdx ? { ...m, citations: payload.citations } : m
              )
            );
          }
        }
      }
    } catch (err) {
      setMessages((prev) =>
        prev.map((m, i) =>
          i === assistantIdx ? { ...m, text: `エラーが発生しました: ${err}` } : m
        )
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b px-6 py-4 shadow-sm flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-gray-800">社内文書検索 AI</h1>
          <p className="text-sm text-gray-500">就業規則・経費・セキュリティポリシーなどを検索できます</p>
        </div>
        <button
          type="button"
          onClick={handleSignOut}
          className="text-sm text-gray-500 hover:text-gray-700 border border-gray-300 rounded-lg px-3 py-1.5 hover:bg-gray-50 transition"
        >
          ログアウト
        </button>
      </header>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-4">
        {messages.length === 0 && (
          <div className="text-center text-gray-400 mt-20">
            <p className="text-4xl mb-3">📄</p>
            <p className="text-sm">社内文書について何でも質問してください</p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {[
                "有給休暇は何日もらえますか？",
                "経費精算の締め日はいつ？",
                "パスワードの変更頻度は？",
              ].map((q) => (
                <button
                  key={q}
                  onClick={() => {
                    if (textareaRef.current) textareaRef.current.value = q;
                    textareaRef.current?.focus();
                  }}
                  className="text-xs bg-white border border-gray-200 rounded-full px-3 py-1.5 text-gray-600 hover:bg-gray-100 transition"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                msg.role === "user"
                  ? "bg-blue-600 text-white rounded-br-sm"
                  : "bg-white text-gray-800 border border-gray-200 rounded-bl-sm shadow-sm"
              }`}
            >
              {msg.role === "assistant" && msg.text === "" && loading ? (
                <span className="inline-flex gap-1">
                  <span className="animate-bounce w-1.5 h-1.5 bg-gray-400 rounded-full" style={{ animationDelay: "0ms" }} />
                  <span className="animate-bounce w-1.5 h-1.5 bg-gray-400 rounded-full" style={{ animationDelay: "150ms" }} />
                  <span className="animate-bounce w-1.5 h-1.5 bg-gray-400 rounded-full" style={{ animationDelay: "300ms" }} />
                </span>
              ) : msg.role === "assistant" ? (
                <div className="prose prose-sm max-w-none prose-p:my-1 prose-ul:my-1 prose-li:my-0 prose-headings:my-2">
                  <ReactMarkdown>{msg.text}</ReactMarkdown>
                </div>
              ) : (
                msg.text
              )}

              {msg.citations && msg.citations.length > 0 && (
                <div className="mt-2 pt-2 border-t border-gray-100">
                  <p className="text-xs text-gray-400 mb-1">参照文書</p>
                  {msg.citations.map((c) => (
                    <p key={c} className="text-xs text-blue-500">
                      📄 {c}
                    </p>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="bg-white border-t px-4 py-4 flex gap-3 items-end">
        <textarea
          ref={textareaRef}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              send();
            }
          }}
          placeholder="質問を入力（Enter で送信 / Shift+Enter で改行）"
          rows={1}
          className="flex-1 resize-none rounded-xl border border-gray-300 px-4 py-3 text-sm text-gray-900 bg-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 max-h-32 overflow-y-auto"
          disabled={loading}
        />
        <button
          type="button"
          onClick={send}
          disabled={loading}
          className="bg-blue-600 text-white rounded-xl px-5 py-3 text-sm font-medium hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed transition"
        >
          {loading ? "..." : "送信"}
        </button>
      </div>
    </div>
  );
}
