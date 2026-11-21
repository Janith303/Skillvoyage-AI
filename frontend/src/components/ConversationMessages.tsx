import { useEffect, useRef } from "react";
import Icon from "./Icon";

/** Keep the current question visible while preserving the full interview transcript. */
export default function ConversationMessages({ messages }: {
  messages: { role: "user" | "assistant"; text: string }[];
}) {
  const transcript = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight;
  }, [messages.length]);
  return (
    <div className="chat-transcript" ref={transcript} role="log" aria-label="Conversation" aria-live="polite" aria-relevant="additions">
      {messages.map((message, index) => (
        <article className={`chat-message ${message.role}`} key={`${index}-${message.role}`}>
          <div className="message-author">
            {message.role === "assistant" && <Icon name="compass" />}
            {message.role === "assistant" ? "SkillVoyageAI" : "You"}
          </div>
          <p>{message.text}</p>
        </article>
      ))}
    </div>
  );
}
