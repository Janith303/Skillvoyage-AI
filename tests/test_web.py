"""The screens, driven the way a user would click and type. No browser needed."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "src" / "skillvoyage" / "web" / "app.py"
FINISHED = "This session is finished."


def _open() -> AppTest:
    return AppTest.from_file(str(APP), default_timeout=60).run()


def _answer(at: AppTest, text: str) -> None:
    at.text_input[0].input(text)
    next(b for b in at.button if b.label == "Send").click().run()


def _successes(at: AppTest) -> list[str]:
    return [s.value for s in at.success]


def test_app_opens_without_errors_in_offline_mode():
    at = _open()
    assert not at.exception
    assert not at.error
    assert any("offline stub" in c.value for c in at.sidebar.caption)


def test_full_offline_journey_runs_through_the_screens():
    at = _open()
    at.button(key="start_interview").click().run()
    _answer(at, "I drive a tuk-tuk in Kandy.")
    _answer(at, "Mostly German tourists in winter.")
    assert FINISHED in _successes(at)

    at.button(key="start_placement").click().run()
    _answer(at, "Guten Tag! Ich komme aus Kandy.")
    _answer(at, "Gehen Sie geradeaus zum Bahnhof.")
    assert FINISHED in _successes(at)
    assert not at.error

    # The placement check built Nimal's roadmap, so a quest can now start.
    at.button(key="start_quest").click().run()
    assert not at.error
    _answer(at, "Der Tempel ist zehn Minuten weit.")
    _answer(at, "Vierhundert Rupien, bitte.")
    assert FINISHED in _successes(at)
    assert not at.exception
    assert not at.error


def test_exam_is_refused_until_quests_are_done():
    at = _open()
    at.button(key="start_exam").click().run()
    assert any("not ready" in e.value.lower() for e in at.error)


def test_tourist_search_lists_verified_workers():
    at = _open()
    at.sidebar.radio[0].set_value("Tourist search").run()
    assert not at.exception
    assert len(at.table) == 1
    assert not any("No verified workers" in i.value for i in at.info)
