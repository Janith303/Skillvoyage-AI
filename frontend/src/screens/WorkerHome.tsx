import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { IntakeConversation } from "../api/types";
import ConversationMessages from "../components/ConversationMessages";
import Icon from "../components/Icon";
import { startWavRecording, type WavRecorder } from "../audio/wavRecorder";
import { useI18n } from "../i18n";
import CareerRoadmap from "./CareerRoadmap";

const LANGUAGES = { de: "German", ru: "Russian", zh: "Chinese" };

/** Experience-led interview, knowledge check, and the saved personal learning roadmap. */
export default function WorkerHome() {
  const { t, lang } = useI18n();
  const [params] = useSearchParams();
  const id = params.get("conversation");
  const [conversation, setConversation] = useState<IntakeConversation | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [recording, setRecording] = useState(false);
  const recorderRef = useRef<WavRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  useEffect(() => {
    if (!id) return;
    let current = true;
    setError("");
    api.getOnboarding(id)
      .then((value) => { if (current) setConversation(value); })
      .catch((reason: unknown) => {
        if (current) setError(reason instanceof ApiError ? reason.message : "We couldn't load your conversation. Please try again.");
      });
    return () => { current = false; };
  }, [id, reload]);

  useEffect(() => () => {
    const recorder = recorderRef.current;
    if (recorder) void recorder.cancel();
    streamRef.current?.getTracks().forEach((track) => track.stop());
  }, [id]);

  async function answer() {
    if (!conversation || !draft.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      setConversation(await api.answerOnboarding(conversation.id, draft.trim(), conversation.revision, lang));
      setDraft("");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Your answer couldn't be sent. Please try again; your draft is still here.");
    } finally { setBusy(false); }
  }

  async function toggleRecording() {
    if (recording) {
      const recorder = recorderRef.current;
      if (!recorder) return;
      recorderRef.current = null;
      setRecording(false);
      setBusy(true);
      setError("");
      try {
        const audio = await recorder.stop();
        streamRef.current?.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        if (audio.size <= 44) {
          setError(t("interview.noAudio"));
          return;
        }
        if (!conversation) return;
        const response = await api.answerOnboardingVoice(
          conversation.id,
          audio,
          conversation.revision,
          lang,
        );
        setConversation(response.conversation);
        setDraft("");
      } catch (reason) {
        setError(reason instanceof ApiError ? reason.message : t("interview.voiceError"));
      } finally {
        setBusy(false);
        streamRef.current?.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
      return;
    }
    if (busy || conversation?.stage !== "placement") return;
    if (!navigator.mediaDevices?.getUserMedia || typeof AudioContext === "undefined") {
      setError(t("interview.micUnsupported"));
      return;
    }
    setError("");
    let audioContext: AudioContext | null = null;
    try {
      audioContext = new AudioContext();
      await audioContext.resume();
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      recorderRef.current = startWavRecording(stream, audioContext);
      audioContext = null;
      setRecording(true);
    } catch {
      if (audioContext && audioContext.state !== "closed") void audioContext.close();
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      recorderRef.current = null;
      setRecording(false);
      setError(t("interview.micUnsupported"));
    }
  }

  if (!id) return <main id="main-content" className="content-page"><h1>Start with your story</h1><p>Tell us about your work and learning goal to build your personal roadmap.</p><Link className="pill-link" to="/">Start a conversation</Link></main>;
  if (!conversation) return <main id="main-content" className="content-page"><div className="glass-panel search-state" role="status"><p>{error || t("home.busy")}</p>{error && <button onClick={() => setReload((value) => value + 1)}>Try again</button>}</div></main>;
  if (conversation.stage === "ready") return <CareerRoadmap conversation={conversation} />;

  const { profile, stage } = conversation;
  const labels = {
    discovery: t("interview.stageDiscovery"),
    placement: t("interview.stagePlacement"),
    ready: t("interview.stageReady"),
  };
  const targetLanguage = profile.language ? LANGUAGES[profile.language] : t("interview.targetLanguage");
  const browserCanRecord = typeof AudioContext !== "undefined"
    && Boolean(navigator.mediaDevices?.getUserMedia);

  return (
    <main id="main-content" className="content-page interview-page">
      <div className="interview-heading">
        <div><p className="eyebrow">{t("interview.eyebrow")}</p><h1>{labels[stage]}</h1></div>
        <Link className="pill-link" to="/">{t("interview.newConversation")}</Link>
      </div>
      {conversation.mode === "guided" && <p className="mode-note"><strong>{t("interview.guidedTitle")}</strong> {t("interview.guidedBody")}</p>}
      <div className="interview-grid">
        <section className="glass-panel interview-chat" aria-label={t("interview.coachLabel")}>
          <ConversationMessages messages={conversation.messages} />
          {error && <div className="inline-error" role="alert">{error}<button className="text-button" type="button" onClick={() => setReload((value) => value + 1)}>Reload conversation</button></div>}
          {stage === "placement" && <>
            {conversation.voice_output_enabled && <div className="voice-playback">
              <span>{t("interview.listenPrompt")}</span>
              <audio
                aria-label={t("interview.listenPrompt")}
                key={`${conversation.id}-${conversation.revision}`}
                controls
                preload="none"
                src={api.onboardingPromptAudioUrl(conversation.id, conversation.revision)}
                onError={() => setError(t("interview.playbackError"))}
              />
            </div>}
            <div className="voice-controls placement-voice-controls">
              <button
                type="button"
                className="pill-link"
                disabled={busy || (!recording && (!conversation.voice_input_enabled || !browserCanRecord))}
                onClick={() => void toggleRecording()}
              >
                {recording ? t("interview.stopRecording") : t("interview.recordAnswer")}
              </button>
              <span role="status">
                {recording
                  ? t("interview.recording")
                  : !conversation.voice_input_enabled
                    ? t("interview.voiceSetup")
                    : !browserCanRecord
                      ? t("interview.micUnsupported")
                      : t("interview.voiceReady", { lang: targetLanguage })}
              </span>
            </div>
          </>}
          <form className="reply-composer" aria-busy={busy} onSubmit={(event) => { event.preventDefault(); void answer(); }}>
            <label className="sr-only" htmlFor="interview-answer">{t("interview.answerLabel")}</label>
            <textarea id="interview-answer" placeholder={stage === "placement" ? t("interview.placementPlaceholder", { lang: targetLanguage }) : t("interview.tellMore")} value={draft} onChange={(event) => setDraft(event.target.value)} rows={3} maxLength={4000} disabled={busy || recording} onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void answer(); }
            }} />
            <div className="reply-actions"><span className="composer-hint" role="status">{busy ? t("interview.thinking") : t("interview.keyHint")}</span><button className="primary-button" disabled={busy || recording || !draft.trim()} type="submit">{t("interview.send")}</button></div>
          </form>
        </section>
        <aside className="profile-column">
          <section className="glass-panel profile-card">
            <h2><Icon name="compass" />{t("profile.title")}</h2>
            <p className="profile-disclaimer">{t("profile.disclaimer")}</p>
            <dl>
              <dt>{t("profile.work")}</dt><dd>{profile.custom_job || (profile.job === "driver" ? t("profile.driver") : profile.job === "other" ? t("profile.workOther") : profile.job || t("profile.workEmpty"))}</dd>
              <dt>{t("profile.goal")}</dt><dd>{profile.language ? t("profile.goalFor", { lang: LANGUAGES[profile.language] }) : t("profile.goalEmpty")}</dd>
              {profile.experience && <><dt>{t("profile.experience")}</dt><dd>{profile.experience}</dd></>}
              {profile.areas.length > 0 && <><dt>{t("profile.areas")}</dt><dd>{profile.areas.join(", ")}</dd></>}
              {profile.local_knowledge && <><dt>{t("profile.local")}</dt><dd>{profile.local_knowledge}</dd></>}
              {profile.knowledge_note && <><dt>{t("profile.langExperience")}</dt><dd>{profile.knowledge_note}</dd></>}
            </dl>
          </section>

        </aside>
      </div>
    </main>
  );
}
