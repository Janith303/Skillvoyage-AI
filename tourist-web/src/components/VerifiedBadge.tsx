import { LANGUAGE_LABELS, LEVEL_LABELS, type Language } from "../types";

interface Props {
  language: Language;
  level: number;
  /** ISO date the badge stops being valid; shown when given. */
  expires?: string;
  source?: "exam" | "admin";
}

/** Distinguish exam-earned credentials from administrator-approved language levels. */
export default function VerifiedBadge({ language, level, expires, source = "exam" }: Props) {
  return (
    <span className="verified" title={source === "admin" ? "Verification granted by a platform administrator" : "Verified by a passed spoken exam"}>
      <svg viewBox="0 0 24 24" aria-hidden="true" className="verified-icon">
        <path d="M12 2.5l2.6 2 3.2-.2 1 3 2.6 1.8-.9 3.1.9 3.1-2.6 1.8-1 3-3.2-.2L12 21.5l-2.6-2-3.2.2-1-3-2.6-1.8.9-3.1-.9-3.1 2.6-1.8 1-3 3.2.2z" />
        <path d="M8.2 12.2l2.5 2.5 5-5.2" className="verified-tick" />
      </svg>
      <span>
        {source === "admin" ? "Admin verified" : "Verified"} · {LANGUAGE_LABELS[language]} L{level} {LEVEL_LABELS[level]}
        {expires ? <span className="verified-expiry"> · until {expires}</span> : null}
      </span>
    </span>
  );
}
