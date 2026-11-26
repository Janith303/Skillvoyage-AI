import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { Turn, TurnOutcome } from "../api/types";
import ConversationMessages from "../components/ConversationMessages";
import Icon from "../components/Icon";

/** Continue the generated roadmap with the existing speaking partner and speech coach. */
export default function SessionView() {
  const { sessionId } = useParams();
  const [params] = useSearchParams();
  const conversation = params.get("conversation");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [status, setStatus] = useState("active");
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [outcome, setOutcome] = useState<TurnOutcome | null>(null);
  const [savedResult, setSavedResult] = useState<Record<string, unknown> | null>(null);
  const [guided, setGuided] = useState(false);
  const [sessionKind, setSessionKind] = useState("quest");
  const [language, setLanguage] = useState("German");
  const [level, setLevel] = useState(1);
  const [deadline, setDeadline] = useState<string | null>(null);
  const [remaining, setRemaining] = useState(45);
  const [voiceInputEnabled, setVoiceInputEnabled] = useState(false);
  const [voiceOutputEnabled, setVoiceOutputEnabled] = useState(false);
  const [recording, setRecording] = useState(false);
  const timeoutSent = useRef<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    let current = true;
    api.getSession(Number(sessionId)).then((value) => {
      if (current) {
        setTurns(value.turns);
        setStatus(value.session.status);
        setSavedResult(value.session.outcome);
        setGuided(value.mode === "guided");
        setVoiceInputEnabled(value.voice_input_enabled);
        setVoiceOutputEnabled(value.voice_output_enabled);
        setSessionKind(value.session.kind);
        setLanguage(({ de: "German", ru: "Russian", zh: "Chinese" })[value.session.language] ?? "Target language");
        setLevel(value.session.level);
        setDeadline(typeof value.session.outcome.answer_started_at === "string" ? value.session.outcome.answer_started_at : null);
      }
    }).catch(() => { if (current) setError("We couldn't load this quest. Please return to your roadmap and try again."); });
    return () => { current = false; };
  }, [sessionId]);

  useEffect(() => () => {
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.onstop = null;
      recorder.stop();
    }
    streamRef.current?.getTracks().forEach((track) => track.stop());
  }, [sessionId]);

  async function refreshAfterAnswer(next: TurnOutcome) {
    setOutcome(next);
    setStatus(next.status);
    setDraft("");
    const saved = await api.getSession(Number(sessionId));
    setTurns(saved.turns);
    setDeadline(typeof saved.session.outcome.answer_started_at === "string" ? saved.session.outcome.answer_started_at : null);
  }

  async function answer(timedOut = false) {
    if (busy || (!draft.trim() && !timedOut)) return;
    setBusy(true);
    setError("");
    try {
      const elapsed = sessionKind === "exam" && deadline ? Math.max(0, (Date.now() - Date.parse(deadline)) / 1000) : undefined;
      const next = await api.sendAnswer(Number(sessionId), draft.trim() || "[No answer in time]", elapsed);
      await refreshAfterAnswer(next);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "We couldn't send your answer. Please try again.");
    } finally { setBusy(false); }
  }

  async function sendVoiceAnswer(audio: Blob) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await api.sendVoiceAnswer(Number(sessionId), audio);
      await refreshAfterAnswer(response.outcome);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "We couldn't transcribe your recording. Please try again.");
    } finally { setBusy(false); }
  }

  async function toggleRecording() {
    if (recording) {
      recorderRef.current?.stop();
      return;
    }
    if (busy || sessionKind !== "quest") return;
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("This browser cannot record audio. Please type your answer instead.");
      return;
    }
    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const supportedTypes = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/ogg",
        "audio/mp4",
      ];
      const mimeType = supportedTypes.find((type) => MediaRecorder.isTypeSupported(type));
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onerror = () => {
        setError("Recording failed. Please try again or type your answer.");
        recorder.onstop = null;
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        recorderRef.current = null;
        setRecording(false);
      };
      recorder.onstop = () => {
        const audio = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        recorderRef.current = null;
        setRecording(false);
        if (audio.size === 0) {
          setError("No audio was recorded. Please try again.");
          return;
        }
        void sendVoiceAnswer(audio);
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      recorderRef.current = null;
      setRecording(false);
      setError("Microphone access failed. Allow access and use HTTPS or localhost, then try again.");
    }
  }

  useEffect(() => {
    if (sessionKind !== "exam" || status !== "active" || !deadline) return;
    const tick = () => {
      const seconds = Math.max(0, Math.ceil(45 - (Date.now() - Date.parse(deadline)) / 1000));
      setRemaining(seconds);
      if (seconds === 0 && !busy && timeoutSent.current !== deadline) {
        timeoutSent.current = deadline;
        void answer(true);
      }
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [sessionKind, status, deadline, busy, draft]);

  const isExam = sessionKind === "exam";
  const result = outcome?.result ?? savedResult;
  const lastTurn = turns[turns.length - 1];
  const playableTurn = voiceOutputEnabled && lastTurn?.speaker === "agent" ? lastTurn : null;
  const browserCanRecord = typeof MediaRecorder !== "undefined"
    && Boolean(navigator.mediaDevices?.getUserMedia);

  return <main id="main-content" className="content-page lesson-page">
    <div className="interview-heading"><div><p className="eyebrow">{isExam ? "SHOW WHAT YOU CAN DO" : "ONE CONVERSATION AT A TIME"}</p><h1>{isExam ? level === 3 ? "Final language assessment" : `Level ${level} assessment` : "Your speaking quest"}</h1></div><Link className="pill-link" to={conversation ? `/worker?conversation=${conversation}` : "/"}>Back to roadmap</Link></div>
    <div className="session-context"><span>{language}</span><span>Level {level}</span><span>{isExam ? "Fresh situation · no hints" : "Practice with your AI customer"}</span>{isExam && status === "active" && <span className={`exam-timer ${remaining < 10 ? "urgent" : ""}`} role="timer" aria-label="Time remaining"><Icon name="clock" />{remaining}s per answer</span>}</div>
    {guided && <p className="mode-note"><strong>Guided {isExam ? "assessment" : "practice"}.</strong> Responses and scores are examples. This mode doesn't verify language ability or issue badges.</p>}
    <section className="glass-panel interview-chat">
      {turns.length > 0 && <ConversationMessages messages={turns.map((turn) => ({ role: turn.speaker === "agent" ? "assistant" : "user", text: turn.text }))} />}
      {error && <p className="inline-error" role="alert">{error}</p>}
      {playableTurn && <div className="voice-playback"><span>Listen to the customer's line</span><audio aria-label="Play the customer's line aloud" key={`${sessionId}-${playableTurn.index}`} controls preload="none" src={api.sessionSpeechUrl(Number(sessionId), playableTurn.index)} onError={() => setError("Speech playback is unavailable right now. You can still read the line above.")} /></div>}
      {outcome?.feedback && <div className="lesson-feedback"><strong>Your coach</strong><p>{outcome.feedback.feedback}</p>{outcome.feedback.mistakes.map((mistake, index) => <p key={index}>{mistake.correct} — {mistake.explanation}</p>)}</div>}
      {status === "active" && turns.length > 0 && <form className="reply-composer" onSubmit={(event) => { event.preventDefault(); void answer(); }}>
        <label className="sr-only" htmlFor="quest-answer">Your answer</label>
        <textarea id="quest-answer" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Reply to your customer…" rows={3} maxLength={4000} disabled={busy || recording} />
        {sessionKind === "quest" && voiceInputEnabled && <div className="voice-controls">
          <button type="button" className="pill-link" disabled={busy || !browserCanRecord} onClick={() => void toggleRecording()}>{recording ? "Stop and send recording" : "Record voice answer"}</button>
          <span>{recording ? "Recording… select stop to send it for transcription." : "Your recording goes to the configured speech service; the transcript is added to the conversation."}</span>
        </div>}
        {sessionKind === "exam" && <p className="voice-note">Timed assessments use typed answers so transcription time cannot affect your limit.</p>}
        {sessionKind === "quest" && !voiceInputEnabled && <p className="voice-note">Voice answers need a configured Gemini or Groq speech-to-text provider. You can type your answer for now.</p>}
        {sessionKind === "quest" && voiceInputEnabled && !browserCanRecord && <p className="voice-note">This browser does not support microphone recording. You can type your answer instead.</p>}
        <div className="reply-actions"><span className="composer-hint" role="status">{busy ? "Your coach is thinking…" : "Practise at your own pace."}</span><button className="primary-button" disabled={busy || recording || !draft.trim()}>Send</button></div>
      </form>}
      {status === "finalized" && <div className="lesson-feedback" role="status"><h2>{isExam ? result?.passed ? "Assessment passed" : "More practice, then try again" : "Quest finished"}</h2>{isExam && typeof result?.score === "number" && <p className="assessment-result-score">{result.score}<span>/100 · pass mark 75</span></p>}<p>{isExam ? result?.practice ? "This was a practice assessment. Your verified badges are unchanged." : result?.passed ? "Your verified language badge is saved. Your next level is ready." : "Your coach can suggest focused practice before your next attempt." : result?.passed ? "Well done. This quest is complete." : "Keep practising. Your roadmap has your next step."}</p><Link className="pill-link" to={conversation ? `/worker?conversation=${conversation}` : "/"}>Continue your roadmap</Link></div>}
    </section>
  </main>;
}
