import { useState, useRef, useEffect, useCallback } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { sendMessage } from "../api/client";
import type { ChatMessage, ChatResponse } from "../api/client";

interface ChatWidgetProps {
  municipalityId: string;
  initialSystemId?: string;
}

interface MessageWithMeta {
  message: ChatMessage;
  referencedSystems?: ChatResponse["referencedSystems"];
  suggestedActions?: ChatResponse["suggestedActions"];
}

export default function ChatWidget({
  municipalityId,
  initialSystemId,
}: ChatWidgetProps) {
  const { t, i18n } = useTranslation();
  const [messages, setMessages] = useState<MessageWithMeta[]>([]);
  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const scrollToBottom = useCallback(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, isTyping, scrollToBottom]);

  const handleSend = async () => {
    const text = input.trim();
    if (!text || isTyping) return;

    const userMsg: MessageWithMeta = {
      message: {
        role: "user",
        content: text,
        timestamp: new Date().toISOString(),
      },
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsTyping(true);
    setError(null);

    try {
      const response = await sendMessage(
        municipalityId,
        text,
        sessionId,
        i18n.language
      );
      setSessionId(response.sessionId);
      setMessages((prev) => [
        ...prev,
        {
          message: response.message,
          referencedSystems: response.referencedSystems,
          suggestedActions: response.suggestedActions,
        },
      ]);
    } catch {
      setError(t("chat.errorSending"));
      // Remove optimistic user message on error
      setMessages((prev) => prev.slice(0, -1));
    } finally {
      setIsTyping(false);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSend();
    }
  };

  const handleQuickQuestion = (question: string) => {
    setInput(question);
    inputRef.current?.focus();
  };

  const handleNewSession = () => {
    setMessages([]);
    setSessionId(undefined);
    setError(null);
    inputRef.current?.focus();
  };

  const quickQuestions = [
    initialSystemId
      ? `${t("system.askAbout")}: ${initialSystemId}`
      : t("chat.q1"),
    t("chat.q2"),
    t("chat.q3"),
    t("chat.q4"),
  ];

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 bg-gray-50">
        <div>
          <h2 className="font-semibold text-gray-800">{t("chat.title")}</h2>
        </div>
        <button
          onClick={handleNewSession}
          className="text-sm text-accent hover:text-primary font-medium px-3 py-1 rounded hover:bg-gray-100 transition-colors"
        >
          {t("chat.newSession")}
        </button>
      </div>

      {/* Messages */}
      <div
        className="flex-1 overflow-y-auto px-4 py-4 space-y-4 bg-white"
        role="log"
        aria-live="polite"
        aria-label="Chat messages"
      >
        {/* Welcome */}
        {messages.length === 0 && (
          <div className="text-center py-6">
            <div
              className="inline-flex items-center justify-center w-14 h-14 rounded-full bg-primary/10 mb-4"
              aria-hidden
            >
              <svg
                className="w-7 h-7 text-primary"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={1.5}
                  d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                />
              </svg>
            </div>
            <h3 className="font-semibold text-gray-800 mb-2">
              {t("chat.welcomeTitle")}
            </h3>
            <p className="text-sm text-gray-600 max-w-md mx-auto mb-6">
              {t("chat.welcomeText")}
            </p>
            <div className="text-left space-y-2 max-w-sm mx-auto">
              <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
                {t("chat.quickQuestions")}
              </p>
              {quickQuestions.map((q, i) => (
                <button
                  key={i}
                  onClick={() => handleQuickQuestion(q)}
                  className="w-full text-left text-sm px-4 py-2.5 rounded-lg border border-gray-200
                             text-gray-700 hover:border-accent hover:text-accent hover:bg-blue-50
                             transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Message list */}
        {messages.map((item, idx) => (
          <div key={idx}>
            <div
              className={[
                "flex message-bubble",
                item.message.role === "user" ? "justify-end" : "justify-start",
              ].join(" ")}
            >
              {item.message.role === "assistant" && (
                <div
                  className="w-7 h-7 rounded-full bg-primary flex-shrink-0 flex items-center justify-center mr-2 mt-0.5"
                  aria-hidden
                >
                  <span className="text-white text-xs font-bold">AI</span>
                </div>
              )}
              <div
                className={[
                  "max-w-[80%] rounded-2xl px-4 py-3 text-sm",
                  item.message.role === "user"
                    ? "bg-primary text-white rounded-br-sm"
                    : "bg-gray-100 text-gray-800 rounded-bl-sm",
                ].join(" ")}
              >
                <p className="whitespace-pre-wrap leading-relaxed">
                  {item.message.content}
                </p>
                <time
                  className={[
                    "text-xs mt-1 block",
                    item.message.role === "user"
                      ? "text-white/60 text-right"
                      : "text-gray-500",
                  ].join(" ")}
                  dateTime={item.message.timestamp}
                >
                  {new Date(item.message.timestamp).toLocaleTimeString(
                    i18n.language,
                    { hour: "2-digit", minute: "2-digit" }
                  )}
                </time>
              </div>
            </div>

            {/* Referenced systems */}
            {item.referencedSystems && item.referencedSystems.length > 0 && (
              <div className="ml-9 mt-2">
                <p className="text-xs text-gray-500 mb-1">
                  {t("chat.referencedSystems")}:
                </p>
                <div className="flex flex-wrap gap-2">
                  {item.referencedSystems.map((sys) => (
                    <Link
                      key={sys.id}
                      to={`/registry/${sys.municipalityId}/system/${sys.id}`}
                      className="text-xs px-2 py-1 rounded-full bg-blue-50 text-accent
                                 border border-blue-100 hover:bg-blue-100 transition-colors"
                    >
                      {sys.name}
                    </Link>
                  ))}
                </div>
              </div>
            )}

            {/* Suggested actions */}
            {item.suggestedActions && item.suggestedActions.length > 0 && (
              <div className="ml-9 mt-2">
                <p className="text-xs text-gray-500 mb-1">
                  {t("chat.suggestedActions")}:
                </p>
                <div className="flex flex-wrap gap-2">
                  {item.suggestedActions.map((action, i) => (
                    <Link
                      key={i}
                      to={action.href}
                      className="text-xs px-3 py-1.5 rounded-lg bg-primary text-white
                                 hover:bg-primary-light transition-colors font-medium"
                    >
                      {action.label}
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}

        {/* Typing indicator */}
        {isTyping && (
          <div className="flex justify-start message-bubble">
            <div className="w-7 h-7 rounded-full bg-primary flex-shrink-0 flex items-center justify-center mr-2 mt-0.5">
              <span className="text-white text-xs font-bold" aria-hidden>
                AI
              </span>
            </div>
            <div className="bg-gray-100 rounded-2xl rounded-bl-sm px-4 py-3">
              <div
                className="flex gap-1 items-center h-5"
                aria-label={t("chat.typing")}
              >
                <span className="typing-dot w-2 h-2 rounded-full bg-gray-400" />
                <span className="typing-dot w-2 h-2 rounded-full bg-gray-400" />
                <span className="typing-dot w-2 h-2 rounded-full bg-gray-400" />
              </div>
            </div>
          </div>
        )}

        {/* Error */}
        {error && (
          <div
            role="alert"
            className="text-center text-sm text-danger bg-red-50 border border-red-200 rounded-lg px-4 py-3"
          >
            {error}
          </div>
        )}

        <div ref={endRef} />
      </div>

      {/* Disclaimer */}
      <div className="px-4 py-2 bg-amber-50 border-t border-amber-100">
        <p className="text-xs text-amber-700">{t("chat.disclaimer")}</p>
      </div>

      {/* Input */}
      <div className="px-4 py-3 border-t border-gray-200 bg-white">
        <div className="flex items-end gap-2">
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t("chat.inputPlaceholder")}
            rows={1}
            className="flex-1 resize-none rounded-xl border border-gray-300 px-4 py-2.5 text-sm
                       focus:outline-none focus:ring-2 focus:ring-accent focus:border-transparent
                       placeholder-gray-400 min-h-[44px] max-h-32 overflow-y-auto"
            style={{
              height: "auto",
            }}
            aria-label={t("chat.inputPlaceholder")}
            disabled={isTyping}
          />
          <button
            onClick={() => void handleSend()}
            disabled={!input.trim() || isTyping}
            className="flex-shrink-0 w-11 h-11 rounded-xl bg-primary text-white
                       flex items-center justify-center
                       hover:bg-primary-light disabled:opacity-40 disabled:cursor-not-allowed
                       transition-colors"
            aria-label={t("chat.send")}
          >
            <svg
              className="w-5 h-5"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              aria-hidden
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"
              />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
}
