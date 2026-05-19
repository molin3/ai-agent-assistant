import { useState, useRef, useEffect, useCallback } from "react";

function cleanText(text) {
  // Replace all line breaks with spaces, collapse whitespace
  return text.replace(/\r\n|\r|\n/g, " ").replace(/\s+/g, " ").trim();
}

const TOOL_LABELS = {
  web_search: "搜索中",
  python_exec: "执行代码",
  calculator: "计算中",
  file_read: "读取文件",
  file_write: "写入文件",
};

export default function ChatWindow({ disabled }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const messagesEnd = useRef(null);
  const abortRef = useRef(null);

  useEffect(() => {
    messagesEnd.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = useCallback(async () => {
    const task = input.trim();
    if (!task || loading || disabled) return;

    const userMsg = { role: "user", content: task };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify({ task }),
        signal: controller.signal,
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "请求失败");
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let thinking = [];

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const payload = line.slice(6);
            if (payload === "[DONE]") break;
            try {
              const event = JSON.parse(payload);
              if (event.type === "error") {
                setMessages((prev) => [
                  ...prev,
                  { role: "answer", content: cleanText(`错误: ${event.content}`) },
                ]);
              } else if (event.type === "answer") {
                setMessages((prev) => [
                  ...prev,
                  { role: "answer", content: cleanText(event.content), thinking },
                ]);
              } else {
                thinking = [...thinking, event];
              }
            } catch {}
          }
        }
      }
    } catch (e) {
      if (e.name !== "AbortError") {
        setMessages((prev) => [
          ...prev,
          { role: "answer", content: cleanText(`错误: ${e.message}`) },
        ]);
      }
    } finally {
      setLoading(false);
      abortRef.current = null;
    }
  }, [input, loading, disabled]);

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleClearHistory = () => {
    if (messages.length === 0) return;
    if (window.confirm("确定清空所有对话记录？")) {
      setMessages([]);
    }
  };

  const formatArgs = (args) => {
    if (typeof args !== "object") return String(args);
    return Object.entries(args)
      .map(([k, v]) => {
        const value = typeof v === "string" && v.length > 80 ? v.substring(0, 80) + "..." : v;
        return `${k}: ${value}`;
      })
      .join("\n");
  };

  const renderThinking = (thinking) => {
    if (!thinking || thinking.length === 0) return null;

    return (
      <details className="thinking-details">
        <summary className="thinking-summary">
          思考过程（{thinking.filter((s) => s.type === "tool_call").length} 步）
        </summary>
        <div className="thinking-content">
          {thinking.map((step, i) => {
            if (step.type === "tool_call") {
              return (
                <div key={i} className="thinking-step">
                  <span className="thinking-step-label">
                    {TOOL_LABELS[step.tool] || step.tool}
                  </span>
                  <span className="thinking-step-args">{formatArgs(step.args)}</span>
                </div>
              );
            }
            if (step.type === "tool_result") {
              const content = cleanText(step.content || step.result || "").substring(0, 200);
              return (
                <div key={i} className="thinking-result">
                  {content}
                </div>
              );
            }
            return null;
          })}
        </div>
      </details>
    );
  };

  return (
    <div className="chat-container">
      {disabled ? (
        <div className="chat-placeholder">请先配置 API Key</div>
      ) : (
        <>
          <div className="chat-header">
            <button
              className="btn-clear"
              onClick={handleClearHistory}
              disabled={messages.length === 0}
            >
              清空对话
            </button>
          </div>
          <div className="chat-messages">
            {messages.length === 0 && (
              <div className="chat-welcome">
                <p>你好！我是AI智能助手，可以帮你：</p>
                <ul>
                  <li>搜索实时信息</li>
                  <li>执行Python代码</li>
                  <li>数学计算</li>
                  <li>读写文件</li>
                </ul>
              </div>
            )}
            {messages.map((msg, i) => {
              if (msg.role === "user") {
                return (
                  <div key={i} className="message user">
                    {msg.content}
                  </div>
                );
              }
              if (msg.role === "answer") {
                return (
                  <div key={i} className="message-wrapper">
                    {msg.thinking && msg.thinking.length > 0 && renderThinking(msg.thinking)}
                    <div className="message answer">{msg.content}</div>
                  </div>
                );
              }
              return null;
            })}
            {loading && (
              <div className="thinking-indicator">
                <span className="thinking-dot"></span>
                思考中...
              </div>
            )}
            <div ref={messagesEnd} />
          </div>
          <div className="chat-input-area">
            <textarea
              placeholder="输入任务... (Enter发送)"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={loading}
              rows={1}
            />
            <button onClick={handleSend} disabled={loading || !input.trim()}>
              发送
            </button>
          </div>
        </>
      )}
    </div>
  );
}
