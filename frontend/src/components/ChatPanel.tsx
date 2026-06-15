"use client";

import { useEffect, useRef, useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "./AuthProvider";

interface Msg {
    role: "user" | "assistant";
    content: string;
}

const SUGGESTIONS = [
    "What appointment slots are available?",
    "Book me a slot with a cardiologist",
    "Report a problem with my referral",
];

export default function ChatPanel() {
    const { username } = useAuth();
    const [messages, setMessages] = useState<Msg[]>([]);
    const [input, setInput] = useState("");
    const [threadId, setThreadId] = useState<string | null>(null);
    const [loading, setLoading] = useState(false);
    const endRef = useRef<HTMLDivElement>(null);
    const taRef = useRef<HTMLTextAreaElement>(null);

    useEffect(() => {
        endRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages, loading]);

    function grow() {
        const ta = taRef.current;
        if (!ta) return;
        ta.style.height = "auto";
        ta.style.height = Math.min(ta.scrollHeight, 140) + "px";
    }

    async function sendText(text: string) {
        const msg = text.trim();
        if (!msg || loading) return;

        setInput("");
        if (taRef.current) taRef.current.style.height = "auto";
        setMessages((m) => [...m, { role: "user", content: msg }]);
        setLoading(true);

        try {
            const res = await apiFetch<{ reply: string; thread_id: string }>("/chat", {
                method: "POST",
                body: JSON.stringify({ message: msg, thread_id: threadId }),
            });
            setThreadId(res.thread_id);
            setMessages((m) => [...m, { role: "assistant", content: res.reply }]);
        } catch {
            setMessages((m) => [
                ...m,
                { role: "assistant", content: "That didn't go through. Please try again." },
            ]);
        } finally {
            setLoading(false);
        }
    }

    function onKey(e: React.KeyboardEvent<HTMLTextAreaElement>) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendText(input);
        }
    }

    const firstName = username ? username.charAt(0).toUpperCase() + username.slice(1) : "there";

    return (
        <div className="chat">
            <div className="chat-log">
                {messages.length === 0 && (
                    <div className="chat-empty">
                        <div className="hi">Hi {firstName} — how can I help?</div>
                        <p>Book an appointment, check available times, or raise a support request.</p>
                        <div className="chips">
                            {SUGGESTIONS.map((s) => (
                                <button key={s} className="chip" onClick={() => sendText(s)}>
                                    {s}
                                </button>
                            ))}
                        </div>
                    </div>
                )}

                {messages.map((m, i) => (
                    <div key={i} className={`row ${m.role}`}>
                        <div className={`bubble bubble-${m.role}`}>{m.content}</div>
                    </div>
                ))}

                {loading && (
                    <div className="row assistant">
                        <div className="bubble bubble-assistant typing">
                            <span /><span /><span />
                        </div>
                    </div>
                )}
                <div ref={endRef} />
            </div>

            <div className="composer">
                <textarea
                    ref={taRef}
                    value={input}
                    onChange={(e) => { setInput(e.target.value); grow(); }}
                    onKeyDown={onKey}
                    placeholder="Message the assistant…"
                    rows={1}
                />
                <button
                    className="send-btn"
                    onClick={() => sendText(input)}
                    disabled={loading || !input.trim()}
                    aria-label="Send message"
                >
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
                        <path d="M4 12l16-8-6 16-3-7-7-1z" fill="currentColor" />
                    </svg>
                </button>
            </div>
        </div>
    );
}