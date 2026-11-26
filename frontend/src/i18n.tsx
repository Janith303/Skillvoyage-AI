import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

/**
 * English and Sinhala text for the worker screens. Sinhala wording is a first draft and should be
 * checked by a native speaker before the demo.
 */
export type Lang = "en" | "si";

const STRINGS = {
  en: {
    "lang.switchTo": "Switch to Sinhala",
    "lang.button": "සිං",
    "shell.skip": "Skip to content",
    "shell.footer1": "Local skills. Global connections.",
    "shell.footer2": "Made for Sri Lanka",
    "home.eyebrow": "LEARN. CONNECT. GO FURTHER.",
    "home.description": "Every conversation opens a new world.",
    "home.placeholder": "Tell me about your work and what you'd like to learn…",
    "home.inputHelp": "Write in English, Sinhala or Singlish.",
    "home.hint": "Your story. Your starting point.",
    "home.busy": "Getting your conversation ready…",
    "home.note": "We'll get to know your experience, find your starting level, and build a learning roadmap around you.",
    "home.error": "We couldn't reach your learning coach. Please try again in a moment.",
    "home.send": "Start your learning plan",
    "home.you": "You",
    "interview.eyebrow": "A PLAN THAT STARTS WITH YOU",
    "interview.stageDiscovery": "Getting to know you",
    "interview.stagePlacement": "Find your starting point",
    "interview.stageReady": "Your learning roadmap",
    "interview.newConversation": "New conversation",
    "interview.guidedTitle": "Guided preview.",
    "interview.guidedBody": "This uses a short fixed interview. Language recommendations stay provisional until an AI or instructor checks your ability.",
    "interview.coachLabel": "Your learning coach",
    "interview.answerLabel": "Your answer",
    "interview.placementPlaceholder": "Reply in {lang}, or say you don't know…",
    "interview.targetLanguage": "your target language",
    "interview.tellMore": "Tell me a little more…",
    "interview.thinking": "Your coach is thinking…",
    "interview.keyHint": "Enter to send · Shift + Enter for a new line",
    "interview.send": "Send",
    "profile.title": "Your professional profile",
    "profile.disclaimer": "Self-described · built from your answers",
    "profile.work": "Work",
    "profile.driver": "Tourism driver",
    "profile.workOther": "Tourism professional",
    "profile.workEmpty": "Let's discover your work",
    "profile.goal": "Learning goal",
    "profile.goalFor": "{lang} for your customers",
    "profile.goalEmpty": "We'll find the right language",
    "profile.experience": "Experience",
    "profile.areas": "Service areas",
    "profile.local": "Local knowledge",
    "profile.langExperience": "Your language experience",
  },
  si: {
    "lang.switchTo": "English වෙත මාරු වන්න",
    "lang.button": "EN",
    "shell.skip": "අන්තර්ගතයට යන්න",
    "shell.footer1": "දේශීය කුසලතා. ගෝලීය සම්බන්ධතා.",
    "shell.footer2": "ශ්‍රී ලංකාව සඳහා නිර්මිතයි",
    "home.eyebrow": "ඉගෙන ගන්න. සම්බන්ධ වන්න. තවත් ඉදිරියට යන්න.",
    "home.description": "සෑම සංවාදයක්ම නව ලෝකයක් විවෘත කරයි.",
    "home.placeholder": "ඔබේ වැඩ ගැන සහ ඉගෙන ගැනීමට ඔබ කැමති දේ ගැන කියන්න…",
    "home.inputHelp": "ඉංග්‍රීසියෙන්, සිංහලෙන් හෝ Singlish ලෙස ලියන්න.",
    "home.hint": "ඔබේ කතාව. ඔබේ ආරම්භක ස්ථානය.",
    "home.busy": "ඔබේ සංවාදය සූදානම් කරමින්…",
    "home.note": "ඔබේ අත්දැකීම් දැන ගෙන, ඔබේ ආරම්භක මට්ටම සොයා, ඔබ වටා ඉගෙනුම් මාර්ගයක් සාදන්නෙමු.",
    "home.error": "ඔබේ ඉගෙනුම් උපදේශකයා වෙත සම්බන්ධ විය නොහැකි විය. කරුණාකර මොහොතකින් නැවත උත්සාහ කරන්න.",
    "home.send": "ඔබේ ඉගෙනුම් සැලැස්ම ආරම්භ කරන්න",
    "home.you": "ඔබ",
    "interview.eyebrow": "ඔබ ගෙන් ආරම්භ වන සැලැස්මක්",
    "interview.stageDiscovery": "ඔබ ගැන දැන ගැනීම",
    "interview.stagePlacement": "ඔබේ ආරම්භක ස්ථානය සොයා ගැනීම",
    "interview.stageReady": "ඔබේ ඉගෙනුම් මාර්ගය",
    "interview.newConversation": "නව සංවාදයක්",
    "interview.guidedTitle": "මඟ පෙන්වන පෙරදැක්ම.",
    "interview.guidedBody": "මෙය කෙටි, ස්ථිර සම්මුඛ සාකච්ඡාවක් භාවිතා කරයි. ඔබේ හැකියාව AI හෝ උපදේශකයෙකු පරීක්ෂා කරන තෙක් භාෂා නිර්දේශ තාවකාලික වේ.",
    "interview.coachLabel": "ඔබේ ඉගෙනුම් උපදේශකයා",
    "interview.answerLabel": "ඔබේ පිළිතුර",
    "interview.placementPlaceholder": "{lang} භාෂාවෙන් පිළිතුරු දෙන්න, නැතහොත් ඔබ නොදන්නා බව කියන්න…",
    "interview.targetLanguage": "ඔබ ඉගෙන ගන්නා භාෂාව",
    "interview.tellMore": "තව ටිකක් කියන්න…",
    "interview.thinking": "ඔබේ උපදේශකයා සිතමින් සිටී…",
    "interview.keyHint": "යැවීමට Enter · නව පේළියකට Shift + Enter",
    "interview.send": "යවන්න",
    "profile.title": "ඔබේ වෘත්තීය පැතිකඩ",
    "profile.disclaimer": "ඔබ විසින්ම විස්තර කළ · ඔබේ පිළිතුරු මත ගොඩනගා ඇත",
    "profile.work": "රැකියාව",
    "profile.driver": "සංචාරක රියදුරු",
    "profile.workOther": "සංචාරක ක්ෂේත්‍රයේ වෘත්තිකයෙක්",
    "profile.workEmpty": "ඔබේ රැකියාව සොයා ගනිමු",
    "profile.goal": "ඉගෙනුම් ඉලක්කය",
    "profile.goalFor": "ඔබේ පාරිභෝගිකයන් සඳහා {lang}",
    "profile.goalEmpty": "සුදුසු භාෂාව අපි සොයා ගන්නෙමු",
    "profile.experience": "අත්දැකීම",
    "profile.areas": "සේවා ප්‍රදේශ",
    "profile.local": "දේශීය දැනුම",
    "profile.langExperience": "ඔබේ භාෂා අත්දැකීම",
  },
} as const;

export type Key = keyof typeof STRINGS.en;

const STORAGE_KEY = "skillvoyage-lang";

function readStoredLanguage(): Lang {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === "si" ? "si" : "en";
  } catch {
    return "en";
  }
}

/** Fills {name} placeholders in a translated sentence. */
function fill(text: string, vars?: Record<string, string>): string {
  if (!vars) return text;
  return Object.entries(vars).reduce((out, [name, value]) => out.split(`{${name}}`).join(value), text);
}

interface LanguageContextValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: Key, vars?: Record<string, string>) => string;
}

const LanguageContext = createContext<LanguageContextValue>({
  lang: "en",
  setLang: () => undefined,
  t: (key, vars) => fill(STRINGS.en[key], vars),
});

/** Keeps the chosen language and applies it to the whole page. The theme is not touched. */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(readStoredLanguage);

  useEffect(() => {
    document.documentElement.lang = lang === "si" ? "si" : "en";
    try {
      window.localStorage.setItem(STORAGE_KEY, lang);
    } catch {
      /* Storage is optional; the choice then lasts until the page is reloaded. */
    }
  }, [lang]);

  const value = useMemo<LanguageContextValue>(
    () => ({ lang, setLang, t: (key, vars) => fill(STRINGS[lang][key], vars) }),
    [lang],
  );
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useI18n(): LanguageContextValue {
  return useContext(LanguageContext);
}
