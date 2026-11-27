r"""Basic worker and tourist screens for SkillVoyage AI. Plain on purpose: styling comes later.

Run from the project folder:

    $env:PYTHONPATH = "src"
    .\\.venv\\Scripts\\python.exe -m streamlit run src/skillvoyage/web/app.py

With no API key it uses the offline stub model, so every screen works without internet.
"""

from collections.abc import Callable
from typing import Any

import streamlit as st

from skillvoyage.domain.learning import SessionStatus, Speaker
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import SkillVoyageError
from skillvoyage.orchestrator import TurnOutcome
from skillvoyage.web.state import AppState, build_state, live_available

_STATE_KEY = "state"
_BUILT_FOR_KEY = "built_for_live"
_LIVE_KEY = "use_live"
_ACTIVE_KEY = "active_session"
_LANGUAGE_CODES = [m.value for m in TargetLanguage]
_RATINGS = [1, 2, 3, 4, 5]


def _language_label(code: str) -> str:
    return TargetLanguage(code).name.title()


def _current_state() -> AppState:
    """Return the app state, rebuilding it only when the live or offline choice changes."""
    use_live = bool(st.session_state.get(_LIVE_KEY, False))
    state: AppState | None = st.session_state.get(_STATE_KEY)
    if state is None or st.session_state.get(_BUILT_FOR_KEY) != use_live:
        try:
            state = build_state(use_live=use_live)
        except SkillVoyageError as exc:
            st.error(f"Live model unavailable ({exc}). Using the offline model instead.")
            state = build_state(use_live=False)
        st.session_state[_STATE_KEY] = state
        st.session_state[_BUILT_FOR_KEY] = use_live
        st.session_state.pop(_ACTIVE_KEY, None)
    return state


def _start(open_session: Callable[[], TurnOutcome], worker_id: int) -> None:
    """Open a session and remember it, so the transcript shows below the buttons."""
    try:
        outcome = open_session()
    except SkillVoyageError as exc:
        st.error(str(exc))
        return
    st.session_state[_ACTIVE_KEY] = {
        "session_id": outcome.session_id,
        "worker_id": worker_id,
        "last": outcome,
    }


def _show_outcome(last: TurnOutcome | None) -> None:
    if last is None:
        return
    if last.result:
        st.write("Result:")
        st.json(last.result)
    if last.plan_summary:
        st.info(f"Coach Planner: {last.plan_summary}")


def _active_session(state: AppState, worker_id: int) -> None:
    """Show the open session's transcript, and the answer box while it is still running."""
    active: dict[str, Any] | None = st.session_state.get(_ACTIVE_KEY)
    if not active or active["worker_id"] != worker_id:
        return
    session_id = int(active["session_id"])
    session = state.ctx.sessions.get(session_id)
    st.subheader(f"{session.kind.value.title()} session {session_id}")

    for turn in state.ctx.sessions.turns(session_id):
        role = "assistant" if turn.speaker is Speaker.AGENT else "user"
        with st.chat_message(role):
            if turn.timed_out:
                st.write("(answer discarded: too slow)")
            else:
                st.write(turn.text or "(no text)")
            if turn.assessment is not None:
                a = turn.assessment
                st.caption(
                    f"Coach: {a.feedback}  |  understandable {a.understandable:.2f}, "
                    f"correct {a.correct:.2f}, polite {a.polite:.2f}"
                )

    if session.status is SessionStatus.ACTIVE:
        with st.form(f"answer_{session_id}", clear_on_submit=True):
            answer = st.text_input("Your answer")
            sent = st.form_submit_button("Send")
        if sent:
            try:
                active["last"] = state.platform.reply(session_id, answer)
            except SkillVoyageError as exc:
                st.error(str(exc))
            else:
                st.rerun()
    else:
        st.success("This session is finished.")
    _show_outcome(active.get("last"))


def worker_screen(state: AppState) -> None:
    """Pick a worker, see their roadmap and badges, and run sessions with them."""
    st.header("Worker")
    workers = state.ctx.repos.workers.list_all()
    choices = {
        f"{w.name} ({w.job_description or w.job.value}, {w.town})": w.id for w in workers
    }
    label = st.selectbox("Worker", list(choices), key="worker")
    worker_id = choices[label]
    language = TargetLanguage(
        st.selectbox("Language", _LANGUAGE_CODES, format_func=_language_label, key="language")
    )

    roadmap_col, badge_col = st.columns(2)
    with roadmap_col:
        st.subheader("Roadmap")
        rows = state.ctx.roadmap.summary(worker_id, language)
        if rows:
            st.table(rows)
        else:
            st.info("No roadmap yet. Run an interview, then a placement check.")
    with badge_col:
        st.subheader("Badges")
        badges = state.ctx.repos.badges.list_for_worker(worker_id)
        if badges:
            st.table(
                [
                    {
                        "language": b.language.value,
                        "level": int(b.level),
                        "score": b.score,
                        "expires": b.expires_on.isoformat(),
                    }
                    for b in badges
                ]
            )
        else:
            st.write("No badges yet.")

    st.subheader("Start a session")
    buttons = st.columns(4)
    if buttons[0].button("Interview", key="start_interview"):
        _start(lambda: state.platform.start_interview(worker_id), worker_id)
    if buttons[1].button("Placement check", key="start_placement"):
        _start(lambda: state.platform.start_placement(worker_id, language), worker_id)
    if buttons[2].button("Next quest", key="start_quest"):
        _start(lambda: state.platform.start_quest(worker_id, language), worker_id)
    if buttons[3].button("Exam (level 2)", key="start_exam"):
        _start(
            lambda: state.platform.start_exam(worker_id, language, SpeakingLevel.HELPER),
            worker_id,
        )
    _active_session(state, worker_id)


def tourist_screen(state: AppState) -> None:
    """Search verified workers for a language and town, and leave a review."""
    st.header("Find a local who speaks your language")
    language = TargetLanguage(
        st.selectbox(
            "Language", _LANGUAGE_CODES, format_func=_language_label, key="tourist_language"
        )
    )
    town = st.text_input("Town (optional)", key="tourist_town").strip()
    matches = state.ctx.ranking.rank(language, town or None)
    if not matches:
        st.info("No verified workers match yet. Badges come from passed exams.")
    else:
        st.table(
            [
                {
                    "name": m.worker.name,
                    "job": m.worker.job_description or m.worker.job.value,
                    "town": m.worker.town,
                    "verified level": int(m.verified_level),
                    "score": m.score,
                    "strengths": ", ".join(m.worker.strengths)
                    + ("" if m.worker.strengths_confirmed else " (self-described)"),
                }
                for m in matches
            ]
        )

    st.subheader("Leave a review")
    st.caption(
        "In the real app, reviews come only from completed bookings. Booking is not built yet."
    )
    names = {f"{w.name} ({w.town})": w.id for w in state.ctx.repos.workers.list_all()}
    with st.form("review_form"):
        pick = st.selectbox("Worker", list(names), key="review_worker")
        rating = st.selectbox("Rating", _RATINGS, index=4, key="review_rating")
        comment = st.text_area("Comment", key="review_comment")
        submitted = st.form_submit_button("Submit review")
    if submitted:
        try:
            summary = state.platform.submit_review(names[pick], language, int(rating), comment)
        except SkillVoyageError as exc:
            st.error(str(exc))
        else:
            st.success("Review saved.")
            st.info(f"Coach Planner: {summary}")


def main() -> None:
    """Draw the sidebar and the chosen screen."""
    st.set_page_config(page_title="SkillVoyage AI", layout="wide")
    st.sidebar.title("SkillVoyage AI")
    st.sidebar.toggle(
        "Use live model",
        key=_LIVE_KEY,
        disabled=not live_available(),
        help="Needs API keys in .env. Changing this resets the demo data.",
    )
    state = _current_state()
    st.sidebar.caption("Model: " + ("live" if state.live else "offline stub (no API key needed)"))
    screen = st.sidebar.radio("Screen", ["Worker", "Tourist search"], key="screen")
    if screen == "Worker":
        worker_screen(state)
    else:
        tourist_screen(state)


main()
