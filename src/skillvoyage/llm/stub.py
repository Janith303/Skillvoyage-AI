"""Offline stand-in for a language model, so the whole app runs with no API key.

It follows each agent's obvious next step, using only the tools that agent was given. Its words
are canned, so it proves the wiring, not the quality of the language. Real keys in ``.env``
replace it. It deliberately depends on nothing above the ``llm`` layer.
"""

import json
import re
from collections.abc import Sequence
from typing import Any, Final, cast

from skillvoyage.llm.base import ChatMessage, LLMResponse, ToolCall, ToolSpec

_RATING: Final[float] = 0.8
_RUBRIC: Final[tuple[str, ...]] = (
    "comprehensibility",
    "accuracy",
    "politeness",
    "task_completion",
    "fluency",
)
_SESSION_RE: Final = re.compile(r"[Ss]ession (\d+)")
_WORKER_RE: Final = re.compile(r"[Ww]orker (\d+)")
_LANGUAGE_RE: Final = re.compile(r'"language": "(\w+)"')
_LEVEL_RE: Final = re.compile(r'"level": (\d)')
_SPOKEN: Final[dict[str, tuple[str, ...]]] = {
    "interview": (
        "Erzählen Sie mir von Ihrer Arbeit.",
        "Welche Touristen treffen Sie am häufigsten?",
    ),
    "placement": (
        "Guten Tag! Woher kommen Sie?",
        "Können Sie mir den Weg zum Bahnhof erklären?",
    ),
    "quest": (
        "Entschuldigung, wie komme ich zum Zahntempel?",
        "Und wie weit ist das? Was kostet die Fahrt?",
    ),
    "exam": (
        "Guten Tag! Ich habe meinen Hut vergessen. Können Sie helfen?",
        "Danke! Was schulde ich Ihnen?",
    ),
}
_PRACTICE_MEANINGS: Final[dict[str, tuple[str, str]]] = {
    "Guten Tag! Wie heißen Sie?": ("Hello! What is your name?", "ආයුබෝවන්! ඔබේ නම කුමක්ද?"),
    "Freut mich! Woher kommen Sie?": (
        "Nice to meet you! Where are you from?",
        "ඔබ හමුවීම සතුටක්! ඔබ කොහෙන්ද?",
    ),
    "Wie komme ich zum Bahnhof?": ("How do I get to the train station?", "දුම්රිය ස්ථානයට යන්නේ කෙසේද?"),
    "Wie weit ist das? Was kostet die Fahrt?": (
        "How far is it? How much does the ride cost?",
        "එය කොපමණ දුරද? ගමන් ගාස්තුව කොපමණද?",
    ),
    "Ich bin mit der Fahrt unzufrieden. Können Sie helfen?": (
        "I am unhappy with the ride. Can you help?",
        "ගමන ගැන මට සෑහීමකට පත් නොවේ. ඔබට උදව් කළ හැකිද?",
    ),
    "Vielen Dank. Können Sie mir eine andere Lösung anbieten?": (
        "Thank you. Can you offer me another solution?",
        "බොහොම ස්තුතියි. ඔබට වෙනත් විසඳුමක් යෝජනා කළ හැකිද?",
    ),
    "Guten Tag! Was kostet die Fahrt?": (
        "Hello! How much does the ride cost?",
        "ආයුබෝවන්! ගමන් ගාස්තුව කොපමණද?",
    ),
    "Ist das der Preis für die ganze Fahrt?": (
        "Is that the price for the whole ride?",
        "එය මුළු ගමනටම ඇති මිලද?",
    ),
    "Здравствуйте! Как вас зовут?": ("Hello! What is your name?", "ආයුබෝවන්! ඔබේ නම කුමක්ද?"),
    "Очень приятно! Откуда вы?": (
        "Nice to meet you! Where are you from?",
        "ඔබ හමුවීම සතුටක්! ඔබ කොහෙන්ද?",
    ),
    "Как добраться до вокзала?": (
        "How do I get to the train station?",
        "දුම්රිය ස්ථානයට යන්නේ කෙසේද?",
    ),
    "Это далеко? Сколько стоит поездка?": (
        "Is it far? How much does the trip cost?",
        "එය දුරද? ගමනට කොපමණ මුදලක් වැය වේද?",
    ),
    "Я недоволен поездкой. Вы можете помочь?": (
        "I am unhappy with the trip. Can you help?",
        "ගමන ගැන මට සෑහීමකට පත් නොවේ. ඔබට උදව් කළ හැකිද?",
    ),
    "Можете предложить другое решение?": (
        "Can you suggest another solution?",
        "ඔබට වෙනත් විසඳුමක් යෝජනා කළ හැකිද?",
    ),
    "Здравствуйте! Сколько стоит поездка?": (
        "Hello! How much does the trip cost?",
        "ආයුබෝවන්! ගමන් ගාස්තුව කොපමණද?",
    ),
    "Это цена за всю поездку?": (
        "Is this the price for the whole trip?",
        "මෙය මුළු ගමනටම ඇති මිලද?",
    ),
    "你好! 你叫什么名字?": ("Hello! What is your name?", "ආයුබෝවන්! ඔබේ නම කුමක්ද?"),
    "很高兴认识你! 你来自哪里?": (
        "Nice to meet you! Where are you from?",
        "ඔබ හමුවීම සතුටක්! ඔබ කොහෙන්ද?",
    ),
    "请问去火车站怎么走?": (
        "How do I get to the train station?",
        "දුම්රිය ස්ථානයට යන්නේ කෙසේද?",
    ),
    "远吗? 车费多少钱?": (
        "Is it far? How much is the fare?",
        "එය දුරද? ගාස්තුව කොපමණද?",
    ),
    "我对这次行程不满意。你可以帮忙吗?": (
        "I am unhappy with this trip. Can you help?",
        "මෙම ගමන ගැන මට සෑහීමකට පත් නොවේ. ඔබට උදව් කළ හැකිද?",
    ),
    "你可以提供其他解决办法吗?": (
        "Can you offer another solution?",
        "ඔබට වෙනත් විසඳුමක් ඉදිරිපත් කළ හැකිද?",
    ),
    "你好! 车费多少钱?": ("Hello! How much is the fare?", "ආයුබෝවන්! ගාස්තුව කොපමණද?"),
    "这是整个行程的价格吗?": (
        "Is this the price for the whole trip?",
        "මෙය මුළු ගමනටම ඇති මිලද?",
    ),
}
_PRACTICE_PRONUNCIATIONS: Final[dict[str, str]] = {
    "Guten Tag! Wie heißen Sie?": "Goo-ten tahk! Vee high-sen zee?",
    "Freut mich! Woher kommen Sie?": "Froit mikh! Voh-hair kom-en zee?",
    "Wie komme ich zum Bahnhof?": "Vee kom-uh ikh tsoom bahn-hohf?",
    "Wie weit ist das? Was kostet die Fahrt?": "Vee vite ist dahs? Vahs kos-tet dee Fahrt?",
    "Ich bin mit der Fahrt unzufrieden. Können Sie helfen?": (
        "Ikh bin mit dair Fahrt oon-tsoo-free-den. Kurn-en zee hel-fen?"
    ),
    "Vielen Dank. Können Sie mir eine andere Lösung anbieten?": (
        "Fee-len dahnk. Kurn-en zee meer eye-nuh ahn-duh-ruh lur-zoong ahn-bee-ten?"
    ),
    "Guten Tag! Was kostet die Fahrt?": "Goo-ten tahk! Vahs kos-tet dee Fahrt?",
    "Ist das der Preis für die ganze Fahrt?": "Ist dahs dair price fyr dee gahn-tsuh Fahrt?",
    "Здравствуйте! Как вас зовут?": "Zdravstvuyte! Kak vas zovut?",
    "Очень приятно! Откуда вы?": "Ochen' priyatno! Otkuda vy?",
    "Как добраться до вокзала?": "Kak dobrat'sya do vokzala?",
    "Это далеко? Сколько стоит поездка?": "Eto daleko? Skol'ko stoit poyezdka?",
    "Я недоволен поездкой. Вы можете помочь?": "Ya nedovolen poyezdkoy. Vy mozhete pomoch'?",
    "Можете предложить другое решение?": "Mozhete predlozhit' drugoye resheniye?",
    "Здравствуйте! Сколько стоит поездка?": "Zdravstvuyte! Skol'ko stoit poyezdka?",
    "Это цена за всю поездку?": "Eto tsena za vsyu poyezdku?",
    "你好! 你叫什么名字?": "Nǐ hǎo! Nǐ jiào shénme míngzi?",
    "很高兴认识你! 你来自哪里?": "Hěn gāoxìng rènshi nǐ! Nǐ láizì nǎlǐ?",
    "请问去火车站怎么走?": "Qǐngwèn qù huǒchēzhàn zěnme zǒu?",
    "远吗? 车费多少钱?": "Yuǎn ma? Chēfèi duōshao qián?",
    "我对这次行程不满意。你可以帮忙吗?": "Wǒ duì zhè cì xíngchéng bù mǎnyì. Nǐ kěyǐ bāngmáng ma?",
    "你可以提供其他解决办法吗?": "Nǐ kěyǐ tígōng qítā jiějué bànfǎ ma?",
    "你好! 车费多少钱?": "Nǐ hǎo! Chēfèi duōshao qián?",
    "这是整个行程的价格吗?": "Zhè shì zhěnggè xíngchéng de jiàgé ma?",
}
_FINAL_TEXT: Final[str] = "(offline stub model) Done."


def _call(name: str, **arguments: Any) -> ToolCall:
    return ToolCall(f"stub-{name}", name, dict(arguments))


def _first_int(pattern: re.Pattern[str], text: str) -> int:
    match = pattern.search(text)
    return int(match.group(1)) if match else 0


def _last_result(messages: Sequence[ChatMessage]) -> dict[str, Any]:
    for message in reversed(messages):
        if message.role == "tool":
            return cast("dict[str, Any]", json.loads(message.content))
    return {}


def _act_on_session(names: set[str], result: dict[str, Any]) -> ToolCall | None:
    """Choose the next action for a session agent, from the session's state."""
    view = result.get("session")
    if not isinstance(view, dict):
        return None
    session_id = int(view["id"])
    kind = str(view["kind"])
    status = str(view["status"])
    answers = int(view["answers_so_far"])

    if "assess_turn" in names:  # the Speech Coach
        if kind == "exam" and status == "ended" and "grade_exam" in names:
            ratings = dict.fromkeys(_RUBRIC, _RATING)
            return _call("grade_exam", session_id=session_id, ratings=ratings)
        if kind == "quest":
            return _call(
                "assess_turn",
                session_id=session_id,
                understandable=_RATING,
                correct=_RATING,
                polite=_RATING,
                feedback="Thanks for practising. This is an example response, "
                "not a language assessment.",
                mistakes=[],
                weak_areas=[],
            )
        return None

    if kind == "interview" and answers >= 2 and "finish_interview" in names:
        return _call(
            "finish_interview",
            session_id=session_id,
            strengths=["storytelling", "local knowledge"],
            goal="Become a guide",
        )
    if kind == "placement" and answers >= 2 and "assess_placement" in names:
        return _call(
            "assess_placement",
            session_id=session_id,
            level=2,
            confidence=0.7,
            evidence="offline stub model",
        )
    if kind in {"quest", "exam"} and answers >= 2 and "end_session" in names:
        return _call("end_session", session_id=session_id, reason="enough answers")
    if "say_to_worker" in names and kind in _SPOKEN:
        lines = _SPOKEN[kind]
        if kind in {"quest", "exam"}:
            examples = {
                "de": {
                    1: ("Guten Tag! Wie heißen Sie?", "Freut mich! Woher kommen Sie?"),
                    2: ("Wie komme ich zum Bahnhof?", "Wie weit ist das? Was kostet die Fahrt?"),
                    3: (
                        "Ich bin mit der Fahrt unzufrieden. Können Sie helfen?",
                        "Vielen Dank. Können Sie mir eine andere Lösung anbieten?",
                    ),
                },
                "ru": {
                    1: ("Здравствуйте! Как вас зовут?", "Очень приятно! Откуда вы?"),
                    2: ("Как добраться до вокзала?", "Это далеко? Сколько стоит поездка?"),
                    3: (
                        "Я недоволен поездкой. Вы можете помочь?",
                        "Можете предложить другое решение?",
                    ),
                },
                "zh": {
                    1: ("你好! 你叫什么名字?", "很高兴认识你! 你来自哪里?"),
                    2: ("请问去火车站怎么走?", "远吗? 车费多少钱?"),
                    3: ("我对这次行程不满意。你可以帮忙吗?", "你可以提供其他解决办法吗?"),
                },
            }
            language = str(view.get("language", "de"))
            level = int(view.get("level") or 1)
            lines = examples.get(language, examples["de"]).get(level, examples["de"][1])
            quest = result.get("quest") or {}
            if kind == "quest" and "prices" in quest.get("skills", []):
                prices = {
                    "de": (
                        "Guten Tag! Was kostet die Fahrt?",
                        "Ist das der Preis für die ganze Fahrt?",
                    ),
                    "ru": ("Здравствуйте! Сколько стоит поездка?", "Это цена за всю поездку?"),
                    "zh": ("你好! 车费多少钱?", "这是整个行程的价格吗?"),
                }
                lines = prices.get(language, prices["de"])
        text = lines[min(answers, len(lines) - 1)]
        if kind == "quest":
            english_meaning, sinhala_meaning = _PRACTICE_MEANINGS[text]
            return _call(
                "say_to_worker",
                session_id=session_id,
                text=text,
                english_meaning=english_meaning,
                sinhala_meaning=sinhala_meaning,
                pronunciation=_PRACTICE_PRONUNCIATIONS[text],
            )
        return _call("say_to_worker", session_id=session_id, text=text)
    return None


def _plan_after_placement(names: set[str], text: str) -> ToolCall | None:
    """The Coach Planner builds a roadmap once a placement check has finished."""
    if "build_roadmap" not in names or "placement" not in text:
        return None
    worker = _WORKER_RE.search(text)
    language = _LANGUAGE_RE.search(text)
    level = _LEVEL_RE.search(text)
    if worker is None or language is None or level is None:
        return None
    return _call(
        "build_roadmap",
        worker_id=int(worker.group(1)),
        language=language.group(1),
        start_level=int(level.group(1)),
        reason="Placed by the offline stub model.",
    )


def _next_call(names: set[str], messages: Sequence[ChatMessage]) -> ToolCall | None:
    """Pick the next tool call from the conversation so far, or None to finish."""
    made = [c.name for m in messages if m.role == "assistant" for c in m.tool_calls]
    text = "\n".join(m.content for m in messages if m.role == "user")
    if not made:
        if "get_learning_plan" in names:
            return _call("get_learning_plan")
        if "get_session" in names:
            return _call("get_session", session_id=_first_int(_SESSION_RE, text))
        if "get_worker_state" in names:
            return _call("get_worker_state", worker_id=_first_int(_WORKER_RE, text))
        return None
    if made[-1] == "get_learning_plan":
        data = _last_result(messages)
        current = re.search(
            r'<untrusted_data label="worker_message">\n(.*?)\n</untrusted_data>',
            text,
            re.S,
        )
        request = current.group(1) if current else text
        plan = data.get("plan", {})
        options = [q for level in plan.get("levels", []) for q in level["quests"] if q["available"]]
        catalogue = data.get("practice_catalogue", [])
        keywords = re.findall(
            r"greet\w*|price\w*|number\w*|direction\w*|complaint\w*", request.lower()
        )
        if re.search(r"extra|repeat|more practice", request, re.I) and catalogue:
            chosen = next(
                (q for q in catalogue if any(k[:5] in q["title"].lower() for k in keywords)),
                catalogue[0],
            )
            return _call("add_focused_practice", quest_id=chosen["quest_id"])
        if options:
            selected = next(
                (q for q in options if any(k[:5] in q["title"].lower() for k in keywords)),
                options[0],
            )
            return _call("recommend_quest", item_id=selected["id"])
        return None
    if made[-1] == "get_session":
        return _act_on_session(names, _last_result(messages))
    if made[-1] == "get_worker_state":
        return _plan_after_placement(names, text)
    return None


class StubLLM:
    """Follows each agent's obvious next step with canned words. Implements ``LLMClient``."""

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec] = (),
        *,
        json_mode: bool = False,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Return the next obvious tool call, or a plain final line when nothing is left."""
        call = _next_call({t.name for t in tools}, messages)
        if call is None:
            if any(t.name == "get_learning_plan" for t in tools):
                sinhala = any(
                    message.role == "system"
                    and "write all explanations and learner-facing text in Sinhala"
                    in message.content
                    for message in messages
                )
                data = _last_result(messages)
                if "title" in data:
                    phrases = {"de": "Guten Tag!", "ru": "Здравствуйте!", "zh": "你好!"}
                    action = "Added focused practice" if data.get("added") else "Try"
                    greeting = phrases.get(str(data.get("language")), "Hello!")
                    topic = str(data["title"]).lower()
                    if "price" in topic or "number" in topic:
                        greeting = {
                            "de": "Die Fahrt kostet 400 Rupien. (The ride costs 400 rupees.)",
                            "ru": "Поездка стоит четыреста рупий. (The ride costs 400 rupees.)",
                            "zh": "车费是四百卢比。(The ride costs 400 rupees.)",
                        }.get(str(data.get("language")), greeting)
                    if sinhala:
                        if "price" in topic or "number" in topic:
                            greeting = {
                                "de": "Die Fahrt kostet 400 Rupien. (ගමන් ගාස්තුව රුපියල් 400යි.)",
                                "ru": "Поездка стоит четыреста рупий. (ගමන් ගාස්තුව රුපියල් 400යි.)",
                                "zh": "车费是四百卢比。(ගමන් ගාස්තුව රුපියල් 400යි.)",
                            }.get(str(data.get("language")), "මිල රුපියල් 400යි.")
                        else:
                            greeting = {
                                "de": "Guten Tag! (සුභ දවසක්!)",
                                "ru": "Здравствуйте! (ආයුබෝවන්!)",
                                "zh": "你好! (ආයුබෝවන්!)",
                            }.get(str(data.get("language")), "ආයුබෝවන්!")
                        action = "අමතර පුහුණුව එක් කළා" if data.get("added") else "පුහුණු වන්න"
                        return LLMResponse(
                            content=(
                                f"{action}. මෙය ඔබේ භාෂා ඉගෙනුම් මාර්ගයේ {data['level']} මට්ටමට "
                                f"ගැළපේ. පුහුණු වීමට කෙටි වාක්‍යයක්: {greeting} "
                                "දිගටම යාමට නිර්දේශිත මෙහෙයුම විවෘත කරන්න."
                            )
                        )
                    return LLMResponse(
                        content=(
                            f"{action}: {data['title']}. "
                            f"This fits your Level {data['level']} language path. "
                            f"A short phrase to practise: {greeting} "
                            "Open the recommended quest to continue at your own pace."
                        )
                    )
                if sinhala:
                    return LLMResponse(
                        content=(
                            "ඔබට ලබාගත හැකි පුහුණු මෙහෙයුම් සම්පූර්ණයි. ඊළඟ පියවර සඳහා "
                            "ඇගයීම් කාඩ්පත බලන්න. ඊට පෙර අමතර පුහුණුවක් ඉල්ලන්නත් පුළුවන්."
                        )
                    )
                return LLMResponse(
                    content=(
                        "Your available practice is complete. Check your assessment card "
                        "for the next step. You can also ask for extra practice before it."
                    )
                )
            return LLMResponse(content=_FINAL_TEXT)
        return LLMResponse(tool_calls=(call,))
