"""Discovery flow: explicit facts, experience, knowledge check, then a real roadmap."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import date
from typing import Any
from uuid import uuid4

from skillvoyage.domain.intake import (
    IntakeConversation,
    IntakeMessage,
    PlacementAdvice,
    ProfileInterpreter,
)
from skillvoyage.domain.models import (
    JobType,
    NextStep,
    SpeakingLevel,
    SupportLanguage,
    TargetLanguage,
)
from skillvoyage.errors import ValidationError
from skillvoyage.services.intake_copy import SINHALA, ReplyLanguage, writes_sinhala
from skillvoyage.services.roadmap import RoadmapService
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.storage.repositories import Repositories

_LANGUAGES = {
    TargetLanguage.GERMAN: "German",
    TargetLanguage.RUSSIAN: "Russian",
    TargetLanguage.CHINESE: "Chinese",
}
_CHECKS = {
    TargetLanguage.GERMAN: (
        "Guten Tag! Wie heißen Sie, und woher kommen Sie?",
        "Wie komme ich zum Bahnhof, und was kostet die Fahrt?",
        "Der Fahrpreis ist höher als vereinbart. Können Sie mir das erklären?",
    ),
    TargetLanguage.RUSSIAN: (
        "Здравствуйте! Как вас зовут и откуда вы?",
        "Как добраться до вокзала и сколько стоит поездка?",
        "Цена выше, чем мы договорились. Можете объяснить почему?",
    ),
    TargetLanguage.CHINESE: (
        "你好！你叫什么名字？你来自哪里？",  # noqa: RUF001
        "请问去火车站怎么走？车费多少钱？",  # noqa: RUF001
        "车费比我们说好的贵。你可以解释一下吗？",  # noqa: RUF001
    ),
}
_MAX_CUSTOM_JOB_LENGTH = 120


def _answer(text: str) -> str:
    text = text.strip()
    if not text or len(text) > 4000:
        msg = "Please enter a message between 1 and 4,000 characters."
        raise ValidationError(msg)
    return text


def _copy(conversation: IntakeConversation, key: str, english: str, **values: str | int) -> str:
    """Coach wording in the worker's language; English stays exactly as written."""
    if conversation.reply_language != "si":
        return english
    return SINHALA[key].format(**values)


def _choose_reply_language(
    conversation: IntakeConversation, text: str, language: ReplyLanguage | None
) -> None:
    """Sinhala when the worker writes Sinhala or Singlish, or the Sinhala switch is on."""
    if language == "si" or writes_sinhala(text):
        conversation.reply_language = "si"
    elif language == "en":
        conversation.reply_language = "en"


class IntakeService:
    """Keep required interview steps and placement decisions outside model instructions."""

    def __init__(
        self,
        repository: IntakeRepository,
        repos: Repositories,
        roadmap: RoadmapService,
        interpreter: ProfileInterpreter,
        clock: Callable[[], date],
        *,
        live: bool,
    ) -> None:
        self._repository = repository
        self._repos = repos
        self._roadmap = roadmap
        self._interpreter = interpreter
        self._clock = clock
        self.live = live

    def start(
        self, prompt: str, language: ReplyLanguage | None = None, *, worker_id: int | None = None
    ) -> dict[str, Any]:
        """Understand the opening prompt and ask only for information still missing."""
        conversation = IntakeConversation(id=uuid4().hex, worker_id=worker_id)
        conversation.messages.append(IntakeMessage("user", _answer(prompt)))
        _choose_reply_language(conversation, prompt, language)
        conversation.profile = self._interpreter.extract(
            conversation.profile,
            conversation.messages,
            "",
        )
        self._advance(conversation, opening=True)
        self._repository.save(conversation)
        return self._view(conversation)

    def get(self, conversation_id: str) -> dict[str, Any]:
        """Resume the conversation, profile, and roadmap from shared memory."""
        return self._view(self._repository.get(conversation_id))

    def save_coaching(self, conversation_id: str, message: str, reply: str) -> None:
        """Remember level-aware coaching separately from the initial discovery interview."""
        conversation = self._repository.get(conversation_id)
        conversation.coach_messages.extend(
            [
                IntakeMessage("user", message),
                IntakeMessage("assistant", reply),
            ]
        )
        conversation.coach_messages = conversation.coach_messages[-40:]
        self._repository.save(conversation)

    def reply(
        self,
        conversation_id: str,
        text: str,
        revision: int,
        language: ReplyLanguage | None = None,
    ) -> dict[str, Any]:
        """Save successful turns only; reject duplicated or stale submissions."""
        conversation = self._repository.get(conversation_id)
        if conversation.revision != revision:
            msg = "This conversation has changed. Reload it before sending another answer."
            raise ValidationError(msg)
        if conversation.stage == "ready":
            msg = "Your starting roadmap is ready. Continue with your next quest."
            raise ValidationError(msg)
        answer = _answer(text)
        if conversation.awaiting == "custom_job" and len(answer) > _MAX_CUSTOM_JOB_LENGTH:
            msg = f"Please keep your occupation to {_MAX_CUSTOM_JOB_LENGTH} characters or fewer."
            raise ValidationError(msg)
        conversation.messages.append(IntakeMessage("user", answer))
        _choose_reply_language(conversation, text, language)
        if len(conversation.messages) > 64:
            msg = "Please start a fresh interview to continue."
            raise ValidationError(msg)
        if conversation.stage == "placement":
            conversation.placement_answers.append(answer)
        elif conversation.awaiting == "custom_job":
            conversation.profile.custom_job = answer
        elif conversation.awaiting == "job" and answer.casefold().rstrip(".!") == "other":
            conversation.profile.job = JobType.OTHER
        else:
            conversation.profile = self._interpreter.extract(
                conversation.profile,
                conversation.messages,
                conversation.awaiting,
            )
        self._advance(conversation)
        conversation.revision += 1
        self._repository.save(conversation)
        return self._view(conversation)

    def _advance(self, conversation: IntakeConversation, *, opening: bool = False) -> None:
        profile = conversation.profile
        if conversation.stage == "placement":
            if len(conversation.placement_answers) == 3:
                self._finish(conversation, self._interpreter.assess(conversation))
                return
            self._placement_question(conversation)
            return
        language_name = _LANGUAGES[profile.language] if profile.language else "the language"
        questions = [
            (
                "job",
                bool(profile.job),
                "What kind of work do you do with tourists: driver, market seller, homestay host, "
                "restaurant worker, tour guide, or another role? If none fit, answer Other.",
            ),
            (
                "custom_job",
                profile.job is not JobType.OTHER or bool(profile.custom_job),
                "What is your occupation? Please enter a short job title.",
            ),
            (
                "language",
                bool(profile.language),
                "Which language would help with your customers: German, Russian, or Chinese?",
            ),
            (
                "experience",
                bool(profile.experience),
                "How long have you been doing this work? Tell me a little about your experience.",
            ),
            (
                "areas",
                bool(profile.areas),
                "Which areas do you usually work in? What local places or routes do you know well?",
            ),
            (
                "local_knowledge",
                bool(profile.local_knowledge),
                "What routes, places, or local knowledge could you share with your customers?",
            ),
            (
                "knowledge",
                profile.knowledge is not None,
                f"How much {language_name} do you already know? It's fine to be completely new, "
                "know a few phrases, or already have conversations.",
            ),
        ]
        for field, known, english in questions:
            if not known:
                clarifying_job = field == "job" and not opening and conversation.awaiting == "job"
                conversation.awaiting = field
                copy_key = field
                if clarifying_job:
                    english = (
                        "I couldn't match that role yet. Which is closest: driver, market seller, "
                        "homestay host, restaurant worker, or tour guide? "
                        "If none fit, answer Other."
                    )
                    copy_key = "job_clarify"
                prefix = ""
                if (
                    opening
                    and profile.job
                    and profile.language
                    and (profile.job is not JobType.OTHER or profile.custom_job)
                ):
                    role = (
                        profile.custom_job
                        if profile.job is JobType.OTHER
                        else "tuk-tuk / tourism driver"
                        if profile.job.value == "driver"
                        else profile.job.value
                    )
                    if conversation.reply_language == "si":
                        role = SINHALA["role_driver"] if profile.job.value == "driver" else role
                    prefix = _copy(
                        conversation,
                        "opening",
                        f"Let's build a {_LANGUAGES[profile.language]} learning plan for your work "
                        f"as a {role}. I'll also capture your work experience.\n\n",
                        language=_LANGUAGES[profile.language],
                        role=role,
                    )
                question = _copy(conversation, copy_key, english, language=language_name)
                conversation.messages.append(IntakeMessage("assistant", prefix + question))
                return
        if profile.knowledge == "none":
            self._finish(
                conversation,
                PlacementAdvice(
                    SpeakingLevel.WELCOME,
                    0.0,
                    _copy(
                        conversation,
                        "welcome",
                        "You said you are new to this language, so start with Level 1: Welcome. "
                        "This is a starting recommendation, not a verified speaking qualification.",
                    ),
                ),
            )
        else:
            conversation.stage = "placement"
            self._placement_question(conversation)

    @staticmethod
    def _placement_question(conversation: IntakeConversation) -> None:
        language = conversation.profile.language
        if language is None:
            msg = "Choose a target language before the knowledge check."
            raise ValidationError(msg)
        index = len(conversation.placement_answers)
        prefix = (
            _copy(
                conversation,
                "placement_intro",
                f"Let's check what you can use in {_LANGUAGES[language]}. Answer as you would to a "
                "customer. If you don't know, just say so; there is no penalty.\n\n",
                language=_LANGUAGES[language],
            )
            if index == 0
            else ""
        )
        conversation.awaiting = "placement"
        conversation.messages.append(IntakeMessage("assistant", prefix + _CHECKS[language][index]))

    def _finish(self, conversation: IntakeConversation, advice: PlacementAdvice) -> None:
        profile = conversation.profile
        if profile.job is None or profile.language is None or not profile.areas:
            msg = "Work, language, and service area are needed before creating a roadmap."
            raise ValidationError(msg)
        strengths = [f"Work experience: {profile.experience}", profile.local_knowledge]
        worker = (
            self._repos.workers.get(conversation.worker_id)
            if conversation.worker_id
            else self._repos.workers.add(
                "Your worker profile",
                profile.job,
                profile.areas[0],
                SupportLanguage.ENGLISH,
                strengths,
                job_description=profile.custom_job or None,
            )
        )
        self._repos.progress.set_placement(worker.id, profile.language, advice.level)
        items = self._roadmap.build(
            worker.id,
            profile.language,
            advice.level,
            advice.evidence,
            "skill_profiler",
        )
        self._repos.memory.save_next_step(
            NextStep(
                worker.id,
                profile.language,
                advice.level,
                items[0].quest_id,
                advice.evidence,
                self._clock(),
            )
        )
        conversation.worker_id = worker.id
        conversation.placement = advice
        conversation.stage = "ready"
        conversation.awaiting = ""
        ready = _copy(
            conversation,
            "roadmap_ready",
            f"Your {_LANGUAGES[profile.language]} roadmap is ready. "
            f"I suggest starting at Level {int(advice.level)}. {advice.evidence}\n\n",
            language=_LANGUAGES[profile.language],
            level=int(advice.level),
            evidence=advice.evidence,
        )
        saved = _copy(
            conversation,
            "profile_saved",
            "Your work experience and local knowledge are saved as self-described profile "
            "details. Your first quest is below. A verified badge requires a passed exam.",
        )
        conversation.messages.append(IntakeMessage("assistant", ready + saved))

    def _view(self, conversation: IntakeConversation) -> dict[str, Any]:
        result = asdict(conversation)
        result["mode"] = "live" if self.live else "guided"
        result["roadmap"] = (
            self._roadmap.summary(conversation.worker_id, conversation.profile.language)
            if conversation.worker_id and conversation.profile.language
            else []
        )
        return result
