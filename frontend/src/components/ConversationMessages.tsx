import { useEffect, useRef } from "react";
import Icon from "./Icon";
import { useI18n } from "../i18n";

/** Keep the current question visible while preserving the full interview transcript. */
export default function ConversationMessages({ messages, showLearningAids = false }: {
  messages: {
    role: "user" | "assistant";
    text: string;
    english_meaning?: string | null;
    sinhala_meaning?: string | null;
    pronunciation?: string | null;
  }[];
  showLearningAids?: boolean;
}) {
  const transcript = useRef<HTMLDivElement>(null);
  const { lang, t } = useI18n();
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
          {showLearningAids && message.role === "assistant" && <>
            {message.pronunciation && <p className="message-pronunciation"><strong>{t("session.pronunciation")}:</strong>{" "}<em>({message.pronunciation})</em></p>}
            {(lang === "si" ? message.sinhala_meaning : message.english_meaning) && (
              <p className="message-meaning" lang={lang}>
                <strong>{t(lang === "si" ? "session.sinhalaMeaning" : "session.englishMeaning")}:</strong>{" "}
                {lang === "si" ? message.sinhala_meaning : message.english_meaning}
              </p>
            )}
          </>}
        </article>
      ))}
    </div>
  );
}
