import pytest

from skillvoyage.agents import build_coach_planner
from skillvoyage.audio import AudioClip, FallbackSTT, Transcript
from skillvoyage.audio.gtts_tts import GttsSpeaker
from skillvoyage.config import Settings
from skillvoyage.errors import AudioError, ConfigurationError
from skillvoyage.llm import say
from skillvoyage.tuning import AgentTuning, Tuning


def write_toml(tmp_path, text):
    path = tmp_path / "agents.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_missing_tuning_file_means_defaults(tmp_path):
    tuning = Tuning.load(tmp_path / "nope.toml")
    assert tuning.for_agent("coach_planner") == AgentTuning()


def test_agent_values_override_defaults_and_instructions_stack(tmp_path):
    path = write_toml(
        tmp_path,
        """
[defaults]
temperature = 0.3
extra_instructions = "Be brief."

[agents.speech_coach]
temperature = 0.0
extra_instructions = "Use simple words."
""",
    )
    coach = Tuning.load(path).for_agent("speech_coach")
    assert coach.temperature == 0.0
    assert coach.extra_instructions == "Be brief.\nUse simple words."
    assert Tuning.load(path).for_agent("other").temperature == 0.3


@pytest.mark.parametrize(
    "body",
    [
        "[defaults]\ntemperatur = 0.3",  # typo: unknown key
        "[defaults]\ntemperature = 5",  # out of range
        "[agents.x]\nmax_steps = 0",
        "this is not toml",
    ],
)
def test_bad_tuning_is_rejected(tmp_path, body):
    with pytest.raises(ConfigurationError):
        Tuning.load(write_toml(tmp_path, body))


def test_project_agents_toml_is_valid():
    tuning = Tuning.load("agents.toml")
    assert tuning.for_agent("speech_coach").temperature == 0.0
    assert tuning.for_agent("speaking_partner").temperature == 0.7


def test_tuning_reaches_the_model_and_prompt(make_ctx, tmp_path):
    from dataclasses import replace

    ctx = make_ctx([say("ok")])
    tuning = Tuning(
        agents={"coach_planner": AgentTuning(temperature=0.15, extra_instructions="Be kind.")}
    )
    ctx = replace(ctx, tuning=tuning)
    build_coach_planner(ctx).run("hi")
    assert ctx.llm.temperatures == [0.15]
    assert "Be kind." in ctx.llm.requests[0][0][0].content


def test_settings_read_stt_models(monkeypatch):
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "DASHSCOPE_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("GROQ_API_KEY", "q")
    monkeypatch.setattr("skillvoyage.config.load_dotenv", lambda: None)
    settings = Settings.from_env()
    gemini, groq = settings.providers
    assert (gemini.stt_kind, gemini.stt_model) == ("chat", gemini.model)
    assert (groq.stt_kind, groq.stt_model) == ("whisper", "whisper-large-v3-turbo")


class FakeSTT:
    def __init__(self, name, result=None):
        self.name = name
        self._result = result

    def transcribe(self, clip, language=None):
        if self._result is None:
            raise AudioError(f"{self.name} down")
        return Transcript(self._result, self.name)


def test_stt_falls_back_to_next_provider():
    stt = FallbackSTT([FakeSTT("a"), FakeSTT("b", "guten tag")])
    assert stt.transcribe(AudioClip(b"x")).provider == "b"


def test_stt_raises_when_all_fail():
    with pytest.raises(AudioError):
        FallbackSTT([FakeSTT("a"), FakeSTT("b")]).transcribe(AudioClip(b"x"))


def test_tts_rejects_empty_and_unknown_language(tmp_path):
    speaker = GttsSpeaker(tmp_path)
    with pytest.raises(AudioError):
        speaker.synthesize("  ", "de")
    with pytest.raises(AudioError):
        speaker.synthesize("hi", "xx")


def test_tts_serves_repeat_lines_from_cache(tmp_path, monkeypatch):
    calls = []

    class FakeGTTS:
        def __init__(self, text, lang):
            calls.append((text, lang))

        def write_to_fp(self, fp):
            fp.write(b"MP3DATA")

    monkeypatch.setattr("skillvoyage.audio.gtts_tts.gTTS", FakeGTTS)
    speaker = GttsSpeaker(tmp_path)
    first = speaker.synthesize("Guten Tag", "de")
    second = speaker.synthesize("Guten Tag", "de")
    assert first.data == second.data == b"MP3DATA"
    assert calls == [("Guten Tag", "de")]  # second call hit the cache
    speaker.synthesize("你好", "zh")
    assert calls[-1] == ("你好", "zh-CN")  # Chinese maps to gTTS's regional code
