import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import type { Route } from "../types";

interface Message {
  role: "user" | "assistant";
  text: string;
  routes?: Route[];
}

const SUGGESTIONS = [
  "Temple tour in Kandy",
  "A train ride to Ella",
  "Safari for wildlife",
];

/** Travel assistant. It answers from checked local knowledge only, and says so when it has nothing. */
export default function Assistant() {
  const [open, setOpen] = useState(false);

  // The header's "AI Travel Assistant" link opens this panel.
  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener("lanka-assistant-open", show);
    return () => window.removeEventListener("lanka-assistant-open", show);
  }, []);
  const [messages, setMessages] = useState<Message[]>([
    { role: "assistant", text: "Hello! Ask me about routes, places or what to expect. I only answer from checked local knowledge." },
  ]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);

  async function ask(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    setDraft("");
    setMessages((list) => [...list, { role: "user", text: question }]);
    setBusy(true);
    try {
      const reply = await api.ask(question);
      setMessages((list) => [...list, { role: "assistant", text: reply.reply, routes: reply.routes }]);
    } catch (reason) {
      const text = reason instanceof ApiError ? reason.message : "The assistant is unavailable right now.";
      setMessages((list) => [...list, { role: "assistant", text }]);
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ask(draft);
  }

  return (
    <div className="assistant">
      {open && (
        <section className="assistant-panel" aria-label="Travel assistant">
          <header className="assistant-head">
            <strong>Travel assistant</strong>
            <button type="button" className="btn-ghost" onClick={() => setOpen(false)} aria-label="Close assistant">×</button>
          </header>
          <div className="assistant-body" role="log" aria-live="polite">
            {messages.map((message, index) => (
              <div key={index} className={`bubble bubble-${message.role}`}>
                <p>{message.text}</p>
                {message.routes?.map((route) => (
                  <Link key={route.id} to="/routes" className="route-mini">
                    <strong>{route.title}</strong>
                    <span className="muted">{route.region} · {route.days} day{route.days > 1 ? "s" : ""}</span>
                  </Link>
                ))}
              </div>
            ))}
            {busy && <p className="muted">Checking local knowledge…</p>}
          </div>
          {messages.length === 1 && (
            <div className="chips">
              {SUGGESTIONS.map((suggestion) => (
                <button key={suggestion} type="button" className="chip chip-button" onClick={() => void ask(suggestion)}>
                  {suggestion}
                </button>
              ))}
            </div>
          )}
          <form className="assistant-form" onSubmit={submit}>
            <label className="sr-only" htmlFor="assistant-input">Your question</label>
            <input
              id="assistant-input"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Ask about a place or route…"
              maxLength={500}
              disabled={busy}
            />
            <button className="btn btn-primary" type="submit" disabled={busy || !draft.trim()}>Ask</button>
          </form>
        </section>
      )}
      <button type="button" className="assistant-fab" onClick={() => setOpen((value) => !value)} aria-expanded={open}>
        {open ? "Close" : "Ask a question"}
      </button>
    </div>
  );
}
