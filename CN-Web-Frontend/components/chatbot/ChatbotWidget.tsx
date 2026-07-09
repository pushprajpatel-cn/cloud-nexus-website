"use client";
 
/**
 * ChatbotWidget
 *
 * A floating chat widget that sits in the bottom-right corner of every page.
 * – Animated open/close toggle (framer-motion)
 * – Calls the Cloud Nexus chatbot service (POST /chat).
 * – Keyword suggestion chips for quick-start prompts
 * – Streaming "typing" indicator while awaiting the bot response
 * – Full dark-mode support via Tailwind dark: variants
 * – Accessible: keyboard-navigable, aria-labels, focus management
 */
 
import { useEffect, useRef, useState, useCallback } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  MessageCircle,
  X,
  Send,
  Bot,
  User,
  RotateCcw,
  ChevronDown,
  ChevronRight,
} from "lucide-react";
 
// ─── Types ────────────────────────────────────────────────────────────────────
 
type Role = "user" | "bot";
 
interface Message {
  id: string;
  role: Role;
  content: string;
  timestamp: Date;
  /** WhatsApp-style paragraph chunks (set when response completes) */
  paragraphs?: string[];
  sourceLabels?: string[];
  followUp?: string | null;
  isStreaming?: boolean;
}

interface ChatApiResponse {
  response: string;
  query_type: string;
  retrieved_docs: unknown[];
  sources: string;
  source_labels?: string[];
  follow_up?: string | null;
}

// ─── Constants ────────────────────────────────────────────────────────────────
 
const CHATBOT_API_BASE =
  process.env.NEXT_PUBLIC_CHATBOT_API_URL ?? "http://localhost:8000";

const LOG_PREFIX = "[ChatbotWidget]";

function chatLog(
  level: "info" | "warn" | "error",
  message: string,
  details?: Record<string, unknown>,
) {
  const payload = details ? [message, details] : [message];
  if (level === "error") {
    console.error(LOG_PREFIX, ...payload);
  } else if (level === "warn") {
    console.warn(LOG_PREFIX, ...payload);
  } else {
    console.info(LOG_PREFIX, ...payload);
  }
}
 
const WELCOME_MESSAGE: Message = {
  id: "welcome",
  role: "bot",
  content:
    "Hi! I'm the Cloud Nexus assistant. Ask me about our company, services, careers, or tech stack.",
  paragraphs: [
    "Hi! I'm the Cloud Nexus assistant.",
    "Ask me about our company, services, careers, or tech stack.",
  ],
  timestamp: new Date(),
};
 
const SUGGESTION_CHIPS = [
  "About Cloud Nexus",
  "Our services",
  "Are you hiring?",
  "Tech stack",
  "Internship openings",
  "Pricing",
  "Contact us",
  "Office hours",
];
 
// ─── Helpers ──────────────────────────────────────────────────────────────────
 
function uid(): string {
  return Math.random().toString(36).slice(2, 10);
}
 
function formatTime(d: Date): string {
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function splitParagraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);
}

/** Render **bold** markdown inline */
function FormattedText({
  text,
  className = "",
}: {
  text: string;
  className?: string;
}) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return (
    <span className={className}>
      {parts.map((part, i) =>
        part.startsWith("**") && part.endsWith("**") ? (
          <strong key={i} className="font-semibold">
            {part.slice(2, -2)}
          </strong>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </span>
  );
}

function SourcesCollapsible({ labels }: { labels: string[] }) {
  const [open, setOpen] = useState(false);
  if (!labels.length) return null;

  return (
    <div className="mt-1.5 max-w-[85%] self-start">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1 text-[11px] text-black/45 dark:text-white/40 hover:text-[#4EB3E8] transition-colors px-1"
        aria-expanded={open}
      >
        {open ? (
          <ChevronDown className="w-3 h-3" strokeWidth={2} />
        ) : (
          <ChevronRight className="w-3 h-3" strokeWidth={2} />
        )}
        Sources ({labels.length})
      </button>
      {open && (
        <ul className="mt-1 ml-4 text-[11px] text-black/50 dark:text-white/45 space-y-0.5 list-disc">
          {labels.map((label) => (
            <li key={label}>{label}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
 
// ─── Sub-components ───────────────────────────────────────────────────────────
 
function TypingIndicator() {
  return (
    <div className="flex items-end gap-2 max-w-[80%]">
      <div className="flex-shrink-0 w-7 h-7 rounded-full bg-[#4EB3E8]/15 border border-[#4EB3E8]/30 flex items-center justify-center">
        <Bot className="w-3.5 h-3.5 text-[#4EB3E8]" strokeWidth={1.5} />
      </div>
      <div className="bg-white dark:bg-[#1a1a1a] border border-black/[0.06] dark:border-white/[0.08] rounded-2xl rounded-bl-sm px-4 py-3 shadow-sm">
        <div className="flex items-center gap-1">
          {[0, 1, 2].map((i) => (
            <span
              key={i}
              className="w-1.5 h-1.5 rounded-full bg-[#4EB3E8]/60 animate-bounce"
              style={{ animationDelay: `${i * 150}ms`, animationDuration: "900ms" }}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
 
interface MessageBubbleProps {
  message: Message;
  showAvatar?: boolean;
  showTimestamp?: boolean;
}

function MessageBubble({
  message,
  showAvatar = true,
  showTimestamp = true,
}: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className={`flex items-end gap-2 ${isUser ? "flex-row-reverse" : "flex-row"} max-w-[85%] ${isUser ? "self-end" : "self-start"}`}
    >
      {showAvatar ? (
        <div
          className={`flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center ${
            isUser
              ? "bg-[#4EB3E8] shadow-sm"
              : "bg-[#4EB3E8]/15 border border-[#4EB3E8]/30"
          }`}
        >
          {isUser ? (
            <User className="w-3.5 h-3.5 text-white" strokeWidth={1.5} />
          ) : (
            <Bot className="w-3.5 h-3.5 text-[#4EB3E8]" strokeWidth={1.5} />
          )}
        </div>
      ) : (
        <div className="w-7 flex-shrink-0" aria-hidden />
      )}

      <div className="flex flex-col gap-1 min-w-0">
        <div
          className={`px-3.5 py-2 rounded-2xl text-sm leading-relaxed shadow-sm ${
            isUser
              ? "bg-[#4EB3E8] text-white rounded-br-sm"
              : "bg-white dark:bg-[#1a1a1a] text-black/80 dark:text-white/80 border border-black/[0.06] dark:border-white/[0.08] rounded-bl-sm"
          } ${message.isStreaming ? "opacity-95" : ""}`}
        >
          <FormattedText
            text={message.content}
            className={isUser ? "text-white" : ""}
          />
        </div>
        {showTimestamp && (
          <span
            className={`text-[10px] text-black/30 dark:text-white/25 ${isUser ? "text-right" : "text-left"} px-1`}
          >
            {formatTime(message.timestamp)}
          </span>
        )}
      </div>
    </motion.div>
  );
}

function BotTurn({
  message,
  onFollowUp,
}: {
  message: Message;
  onFollowUp: (text: string) => void;
}) {
  const chunks =
    message.paragraphs && message.paragraphs.length > 0
      ? message.paragraphs
      : [message.content];

  return (
    <div className="flex flex-col gap-2 self-start w-full">
      {chunks.map((chunk, index) => (
        <MessageBubble
          key={`${message.id}-${index}`}
          message={{ ...message, content: chunk, isStreaming: message.isStreaming && index === chunks.length - 1 }}
          showAvatar={index === 0}
          showTimestamp={index === chunks.length - 1 && !message.sourceLabels?.length && !message.followUp}
        />
      ))}
      {message.sourceLabels && message.sourceLabels.length > 0 && !message.isStreaming && (
        <SourcesCollapsible labels={message.sourceLabels} />
      )}
      {message.followUp && !message.isStreaming && (
        <button
          type="button"
          onClick={() => onFollowUp(message.followUp!)}
          className="self-start text-[11px] px-3 py-1.5 rounded-full border border-[#4EB3E8]/35 text-[#4EB3E8] bg-[#4EB3E8]/5 hover:bg-[#4EB3E8]/10 transition-colors ml-9 max-w-[85%] text-left"
        >
          {message.followUp}
        </button>
      )}
    </div>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────
 
export function ChatbotWidget() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([WELCOME_MESSAGE]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const [hasUnread, setHasUnread] = useState(false);
 
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
 
  // ── Auto-scroll to latest message ──
  const scrollToBottom = useCallback((smooth = true) => {
    messagesEndRef.current?.scrollIntoView({
      behavior: smooth ? "smooth" : "instant",
    });
  }, []);
 
  useEffect(() => {
    if (isOpen) {
      // Small delay so the animation settles before scrolling
      setTimeout(() => scrollToBottom(false), 50);
    }
  }, [isOpen, scrollToBottom]);
 
  useEffect(() => {
    scrollToBottom();
    if (!isOpen && messages[messages.length - 1]?.role === "bot") {
      setHasUnread(true);
    }
  }, [messages, isOpen, scrollToBottom]);
 
  // ── Scroll-to-bottom button visibility ──
  const handleScroll = useCallback(() => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    setShowScrollBtn(distFromBottom > 80);
  }, []);
 
  // ── Focus input when chat opens ──
  useEffect(() => {
    if (isOpen) {
      setHasUnread(false);
      setTimeout(() => inputRef.current?.focus(), 200);
    }
  }, [isOpen]);
 
  // ── Send message ──────────────────────────────────────────────────────────
  const sendMessage = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || isLoading) return;

      const userMsg: Message = {
        id: uid(),
        role: "user",
        content: trimmed,
        timestamp: new Date(),
      };

      setMessages((prev) => [...prev, userMsg]);
      setInput("");
      setIsLoading(true);
      setIsStreaming(false);

      const streamEndpoint = `${CHATBOT_API_BASE}/chat/stream`;
      const fallbackEndpoint = `${CHATBOT_API_BASE}/chat`;
      const startedAt = performance.now();

      chatLog("info", "Sending chat request", {
        endpoint: streamEndpoint,
        query: trimmed,
        queryLength: trimmed.length,
      });

      const appendBotMessage = (content: string) => {
        const botMsg: Message = {
          id: uid(),
          role: "bot",
          content,
          timestamp: new Date(),
        };
        setMessages((prev) => [...prev, botMsg]);
      };

      const finalizeBotTurn = (
        msgId: string,
        response: string,
        sourceLabels: string[],
        followUp: string | null | undefined,
      ) => {
        const paragraphs = splitParagraphs(response);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === msgId
              ? {
                  ...m,
                  content: response,
                  paragraphs: paragraphs.length > 0 ? paragraphs : [response],
                  sourceLabels,
                  followUp: followUp ?? null,
                  isStreaming: false,
                }
              : m,
          ),
        );
      };

      const consumeStream = async (): Promise<boolean> => {
        const res = await fetch(streamEndpoint, {
          method: "POST",
          headers: {
            accept: "text/event-stream",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ query: trimmed }),
        });

        if (!res.ok || !res.body) {
          return false;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let streamedContent = "";
        let streamMsgId: string | null = null;
        let sourceLabels: string[] = [];
        let followUp: string | null = null;
        let finalResponse = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const parts = buffer.split("\n\n");
          buffer = parts.pop() ?? "";

          for (const part of parts) {
            const line = part.trim();
            if (!line.startsWith("data: ")) continue;

            let payload: {
              type?: string;
              content?: string;
              response?: string;
              source_labels?: string[];
              follow_up?: string | null;
            };
            try {
              payload = JSON.parse(line.slice(6));
            } catch {
              continue;
            }

            if (payload.type === "token" && payload.content) {
              streamedContent += payload.content;
              setIsStreaming(true);
              if (!streamMsgId) {
                streamMsgId = uid();
                const initial: Message = {
                  id: streamMsgId,
                  role: "bot",
                  content: streamedContent,
                  timestamp: new Date(),
                  isStreaming: true,
                };
                setMessages((prev) => [...prev, initial]);
              } else {
                const content = streamedContent;
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === streamMsgId ? { ...m, content, isStreaming: true } : m,
                  ),
                );
              }
            } else if (payload.type === "done") {
              finalResponse = payload.response?.trim() || streamedContent;
              sourceLabels = payload.source_labels ?? [];
              followUp = payload.follow_up ?? null;
            }
          }
        }

        if (!streamedContent && !finalResponse) return false;

        const resolved = finalResponse || streamedContent;
        if (streamMsgId) {
          finalizeBotTurn(streamMsgId, resolved, sourceLabels, followUp);
        } else {
          appendBotMessage(resolved);
        }

        chatLog("info", "Chat stream completed", {
          endpoint: streamEndpoint,
          durationMs: Math.round(performance.now() - startedAt),
          responseLength: resolved.length,
          sourceCount: sourceLabels.length,
          hasFollowUp: Boolean(followUp),
        });
        return true;
      };

      try {
        const streamed = await consumeStream();
        if (streamed) return;

        chatLog("warn", "Stream unavailable, falling back to /chat", {
          streamEndpoint,
          fallbackEndpoint,
        });

        const res = await fetch(fallbackEndpoint, {
          method: "POST",
          headers: {
            accept: "application/json",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ query: trimmed }),
        });

        const durationMs = Math.round(performance.now() - startedAt);

        if (!res.ok) {
          const errorBody = await res.text().catch(() => "");
          chatLog("error", "Chat request failed", {
            endpoint: fallbackEndpoint,
            status: res.status,
            statusText: res.statusText,
            durationMs,
            errorBody: errorBody.slice(0, 500),
          });
          throw new Error(`Server error ${res.status}`);
        }

        const data: ChatApiResponse = await res.json();

        chatLog("info", "Chat response received", {
          endpoint: fallbackEndpoint,
          status: res.status,
          durationMs,
          query_type: data.query_type,
          responseLength: data.response?.length ?? 0,
          retrievedDocsCount: data.retrieved_docs?.length ?? 0,
          hasSources: Boolean(data.sources?.trim()),
        });

        const labels = data.source_labels ?? [];
        const followUp = data.follow_up ?? null;
        const paragraphs = splitParagraphs(data.response);

        setMessages((prev) => [
          ...prev,
          {
            id: uid(),
            role: "bot",
            content: data.response,
            paragraphs: paragraphs.length > 0 ? paragraphs : [data.response],
            sourceLabels: labels,
            followUp,
            timestamp: new Date(),
          },
        ]);
      } catch (err) {
        chatLog("error", "Chat request error", {
          endpoint: streamEndpoint,
          durationMs: Math.round(performance.now() - startedAt),
          error: err instanceof Error ? err.message : String(err),
        });
        appendBotMessage(
          "Oops, something went wrong on my end. Please try again in a moment.",
        );
      } finally {
        setIsLoading(false);
        setIsStreaming(false);
        setTimeout(() => inputRef.current?.focus(), 50);
      }
    },
    [isLoading],
  );
 
  // ── Keyboard handler for textarea ─────────────────────────────────────────
  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage(input);
      }
    },
    [input, sendMessage],
  );
 
  // ── Reset conversation ────────────────────────────────────────────────────
  const resetChat = useCallback(() => {
    chatLog("info", "Conversation reset");
    setMessages([WELCOME_MESSAGE]);
    setInput("");
    setTimeout(() => inputRef.current?.focus(), 50);
  }, []);
 
  // ─────────────────────────────────────────────────────────────────────────
  return (
    <>
      {/* ── Floating Toggle Button ── */}
      <div className="fixed bottom-20 right-7 z-50">
        <AnimatePresence>
          {!isOpen && (
            <motion.button
              key="fab"
              initial={{ scale: 0, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0, opacity: 0 }}
              transition={{ type: "spring", stiffness: 300, damping: 22 }}
              onClick={() => setIsOpen(true)}
              className="relative w-11 h-11 rounded-full bg-[#4EB3E8] shadow-lg shadow-[#4EB3E8]/30 hover:bg-[#3aa0d5] active:scale-95 transition-all duration-200 flex items-center justify-center focus:outline-none focus-visible:ring-2 focus-visible:ring-[#4EB3E8] focus-visible:ring-offset-2 animate-bounce"
              aria-label="Open chat assistant"
            >
              <MessageCircle className="w-7 h-7 text-white" strokeWidth={1.5} />
              {/* Unread indicator */}
              {hasUnread && (
                <span className="absolute top-0.5 right-0.5 w-3 h-3 rounded-full bg-red-500 border-2 border-white dark:border-[#0a0a0a]" />
              )}
            </motion.button>
          )}
        </AnimatePresence>
 
        {/* ── Chat Window ── */}
        <AnimatePresence>
          {isOpen && (
            <motion.div
              key="chat-window"
              initial={{ opacity: 0, scale: 0.92, y: 16 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.92, y: 16 }}
              transition={{ type: "spring", stiffness: 280, damping: 24 }}
              className="absolute bottom-0 right-0 w-[360px] max-w-[calc(100vw-24px)] h-[560px] max-h-[calc(100vh-80px)] flex flex-col rounded-2xl overflow-hidden shadow-2xl shadow-black/20 dark:shadow-black/50 border border-black/[0.07] dark:border-white/[0.08] bg-[#f8f9fb] dark:bg-[#0f0f0f]"
              role="dialog"
              aria-label="Chat assistant"
              aria-modal="false"
            >
              {/* ── Header ── */}
              <div className="flex-shrink-0 flex items-center gap-3 px-4 py-3.5 bg-white dark:bg-[#111] border-b border-black/[0.06] dark:border-white/[0.07]">
                <div className="w-9 h-9 rounded-full bg-[#4EB3E8]/15 border border-[#4EB3E8]/30 flex items-center justify-center flex-shrink-0">
                  <Bot className="w-4.5 h-4.5 text-[#4EB3E8]" strokeWidth={1.5} />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold text-black/80 dark:text-white/80 leading-none">
                    Cloud Nexus Assistant
                  </p>
                  <p className="text-[11px] text-[#4EB3E8] mt-0.5 flex items-center gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 inline-block" />
                    Online
                  </p>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    onClick={resetChat}
                    className="p-1.5 rounded-lg text-black/30 dark:text-white/25 hover:text-black/60 dark:hover:text-white/60 hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors"
                    aria-label="Reset conversation"
                    title="Start new conversation"
                  >
                    <RotateCcw className="w-3.5 h-3.5" strokeWidth={1.5} />
                  </button>
                  <button
                    onClick={() => setIsOpen(false)}
                    className="p-1.5 rounded-lg text-black/30 dark:text-white/25 hover:text-black/60 dark:hover:text-white/60 hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors"
                    aria-label="Close chat"
                  >
                    <X className="w-4 h-4" strokeWidth={1.5} />
                  </button>
                </div>
              </div>
 
              {/* ── Message List ── */}
              <div
                ref={scrollContainerRef}
                onScroll={handleScroll}
                className="flex-1 overflow-y-auto px-4 py-4 flex flex-col gap-4 scroll-smooth"
              >
                {messages.map((msg) =>
                  msg.role === "bot" ? (
                    <BotTurn key={msg.id} message={msg} onFollowUp={sendMessage} />
                  ) : (
                    <MessageBubble key={msg.id} message={msg} />
                  ),
                )}
                {isLoading && !isStreaming && <TypingIndicator />}
                <div ref={messagesEndRef} />
              </div>
 
              {/* ── Scroll-to-bottom button ── */}
              <AnimatePresence>
                {showScrollBtn && (
                  <motion.button
                    initial={{ opacity: 0, y: 4 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 4 }}
                    onClick={() => scrollToBottom()}
                    className="absolute bottom-[120px] right-4 w-7 h-7 rounded-full bg-white dark:bg-[#1a1a1a] border border-black/[0.08] dark:border-white/[0.1] shadow-sm flex items-center justify-center text-black/40 dark:text-white/40 hover:text-[#4EB3E8] transition-colors"
                    aria-label="Scroll to latest message"
                  >
                    <ChevronDown className="w-3.5 h-3.5" strokeWidth={2} />
                  </motion.button>
                )}
              </AnimatePresence>
 
              {/* ── Suggestion Chips (shown only when no user messages yet) ── */}
              {messages.length === 1 && (
                <div className="flex-shrink-0 px-4 pb-2 flex flex-wrap gap-1.5">
                  {SUGGESTION_CHIPS.map((chip) => (
                    <button
                      key={chip}
                      onClick={() => sendMessage(chip)}
                      disabled={isLoading}
                      className="text-[11px] px-2.5 py-1 rounded-full border border-[#4EB3E8]/30 text-[#4EB3E8] bg-[#4EB3E8]/5 hover:bg-[#4EB3E8]/10 hover:border-[#4EB3E8]/50 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              )}
 
              {/* ── Input Row ── */}
              <div className="flex-shrink-0 flex items-end gap-2 px-4 py-3 bg-white dark:bg-[#111] border-t border-black/[0.06] dark:border-white/[0.07]">
                <textarea
                  ref={inputRef}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  disabled={isLoading}
                  placeholder="Type a message…"
                  rows={1}
                  className="flex-1 resize-none bg-[#f5f5f5] dark:bg-[#1a1a1a] border border-black/[0.07] dark:border-white/[0.08] rounded-xl px-3 py-2.5 text-sm text-black/80 dark:text-white/80 placeholder:text-black/30 dark:placeholder:text-white/25 focus:outline-none focus:border-[#4EB3E8]/50 focus:ring-1 focus:ring-[#4EB3E8]/30 transition-colors disabled:opacity-50 max-h-[120px] leading-relaxed"
                  style={{
                    // Auto-expand up to ~4 lines
                    height: "auto",
                    minHeight: "40px",
                  }}
                  onInput={(e) => {
                    const el = e.currentTarget;
                    el.style.height = "auto";
                    el.style.height = `${Math.min(el.scrollHeight, 120)}px`;
                  }}
                  aria-label="Chat message input"
                />
                <button
                  onClick={() => sendMessage(input)}
                  disabled={!input.trim() || isLoading}
                  className="flex-shrink-0 w-9 h-9 rounded-xl bg-[#4EB3E8] text-white flex items-center justify-center hover:bg-[#3aa0d5] active:scale-95 transition-all duration-150 disabled:opacity-40 disabled:cursor-not-allowed disabled:active:scale-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#4EB3E8] focus-visible:ring-offset-1 "
                  aria-label="Send message"
                >
                  <Send className="w-4 h-4" strokeWidth={1.5} />
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </>
  );
}
 