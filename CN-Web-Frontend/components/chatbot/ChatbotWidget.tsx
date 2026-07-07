"use client";
 
/**
 * ChatbotWidget
 *
 * A floating chat widget that sits in the bottom-right corner of every page.
 * – Animated open/close toggle (framer-motion)
 * – Persists sessionId in sessionStorage so the conversation survives page
 *   navigation within the same tab, but resets on a new tab.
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
} from "lucide-react";
 
// ─── Types ────────────────────────────────────────────────────────────────────
 
type Role = "user" | "bot";
 
interface Message {
  id: string;
  role: Role;
  content: string;
  timestamp: Date;
}
 
interface ApiResponse {
  sessionId: string;
  intent: string | null;
  answer: string;
  meta?: Record<string, unknown>;
}
 
// ─── Constants ────────────────────────────────────────────────────────────────
 
const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:4000";
 
const SESSION_KEY = "chatbot_session_id";
 
const WELCOME_MESSAGE: Message = {
  id: "welcome",
  role: "bot",
  content:
    "Hi there! 👋 I'm the Cloud Nexus assistant. Ask me anything about our company, services, careers, technologies, or pricing!",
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
}
 
function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === "user";
 
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className={`flex items-end gap-2 ${isUser ? "flex-row-reverse" : "flex-row"} max-w-[85%] ${isUser ? "self-end" : "self-start"}`}
    >
      {/* Avatar */}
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
 
      {/* Bubble */}
      <div className="flex flex-col gap-1">
        <div
          className={`px-4 py-2.5 rounded-2xl text-sm leading-relaxed shadow-sm ${
            isUser
              ? "bg-[#4EB3E8] text-white rounded-br-sm"
              : "bg-white dark:bg-[#1a1a1a] text-black/80 dark:text-white/80 border border-black/[0.06] dark:border-white/[0.08] rounded-bl-sm"
          }`}
        >
          {/* Render newlines as <br /> */}
          {message.content.split("\n").map((line, i) => (
            <span key={i}>
              {line}
              {i < message.content.split("\n").length - 1 && <br />}
            </span>
          ))}
        </div>
        <span
          className={`text-[10px] text-black/30 dark:text-white/25 ${isUser ? "text-right" : "text-left"} px-1`}
        >
          {formatTime(message.timestamp)}
        </span>
      </div>
    </motion.div>
  );
}
 
// ─── Main Component ───────────────────────────────────────────────────────────
 
export function ChatbotWidget() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([WELCOME_MESSAGE]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const [hasUnread, setHasUnread] = useState(false);
 
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
 
  // ── Restore sessionId from sessionStorage ──
  useEffect(() => {
    const stored = sessionStorage.getItem(SESSION_KEY);
    if (stored) setSessionId(stored);
  }, []);
 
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
 
      try {
        const res = await fetch(`${API_BASE}/chatbot/message`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: trimmed, sessionId }),
        });
 
        if (!res.ok) {
          throw new Error(`Server error ${res.status}`);
        }
 
        const data: ApiResponse = await res.json();
 
        // Persist sessionId for the duration of the tab session
        if (data.sessionId && data.sessionId !== sessionId) {
          setSessionId(data.sessionId);
          sessionStorage.setItem(SESSION_KEY, data.sessionId);
        }
 
        const botMsg: Message = {
          id: uid(),
          role: "bot",
          content: data.answer,
          timestamp: new Date(),
        };
        setMessages((prev) => [...prev, botMsg]);
      } catch {
        const errMsg: Message = {
          id: uid(),
          role: "bot",
          content:
            "Oops, something went wrong on my end. Please try again in a moment.",
          timestamp: new Date(),
        };
        setMessages((prev) => [...prev, errMsg]);
      } finally {
        setIsLoading(false);
        setTimeout(() => inputRef.current?.focus(), 50);
      }
    },
    [isLoading, sessionId],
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
    setMessages([WELCOME_MESSAGE]);
    setSessionId(null);
    sessionStorage.removeItem(SESSION_KEY);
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
                {messages.map((msg) => (
                  <MessageBubble key={msg.id} message={msg} />
                ))}
                {isLoading && <TypingIndicator />}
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
 