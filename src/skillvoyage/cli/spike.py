"""Phase 0 spike tool: test each configured provider with your own keys and audio.

Commands (all read keys from ``.env``)::

    python -m skillvoyage.cli.spike check-llm
    python -m skillvoyage.cli.spike stt sample_de.wav --lang de
    python -m skillvoyage.cli.spike tts "Guten Tag!" --lang de
"""

import argparse
import io
import json
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from skillvoyage.agents.tools import object_schema
from skillvoyage.audio import AudioClip, build_stt_clients, build_tts
from skillvoyage.config import Settings
from skillvoyage.errors import ConfigurationError, SkillVoyageError
from skillvoyage.llm.base import ChatMessage, LLMClient, ToolSpec
from skillvoyage.llm.openai_compat import OpenAICompatClient

_ADD_TOOL = ToolSpec(
    "add_numbers",
    "Add two integers and return the sum.",
    object_schema({"a": {"type": "integer"}, "b": {"type": "integer"}}, ["a", "b"]),
)
_SPIKE_DIR = Path("cache/spike")


def _report(label: str, passed: bool, detail: str = "") -> bool:
    print(f"    [{'PASS' if passed else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    return passed


def _check_plain(llm: LLMClient) -> bool:
    reply = llm.chat([ChatMessage("user", "Reply with the single word: ready")])
    return _report("plain chat", "ready" in reply.content.lower(), repr(reply.content[:40]))


def _check_tool_round_trip(llm: LLMClient) -> bool:
    messages = [ChatMessage("user", "What is 17 plus 25? Use the add_numbers tool.")]
    first = llm.chat(messages, [_ADD_TOOL])
    if not first.tool_calls or first.tool_calls[0].name != "add_numbers":
        return _report("tool calling", False, "model did not call add_numbers")
    call = first.tool_calls[0]
    messages += [
        ChatMessage("assistant", first.content, first.tool_calls),
        ChatMessage("tool", json.dumps({"sum": 42}), tool_call_id=call.id),
    ]
    second = llm.chat(messages, [_ADD_TOOL])
    return _report("tool calling round trip", "42" in second.content, repr(second.content[:60]))


def _check_json_mode(llm: LLMClient) -> bool:
    reply = llm.chat(
        [ChatMessage("user", 'Return only this JSON: {"language": "german", "level": 2}')],
        json_mode=True,
    )
    try:
        data = json.loads(reply.content)
    except json.JSONDecodeError:
        return _report("JSON mode", False, repr(reply.content[:60]))
    return _report("JSON mode", isinstance(data, dict) and "level" in data, str(data))


def check_llm(settings: Settings) -> int:
    """Run the same three checks against every configured provider, one at a time."""
    if not settings.providers:
        print("No providers configured. Add a key to .env first.", file=sys.stderr)
        return 2
    failures = 0
    checks: Sequence[Callable[[LLMClient], bool]] = (
        _check_plain,
        _check_tool_round_trip,
        _check_json_mode,
    )
    for provider in settings.providers:
        print(f"\n{provider.name} (model {provider.model})")
        client = OpenAICompatClient(provider)
        for check in checks:
            try:
                ok = check(client)
            except SkillVoyageError as exc:
                ok = _report(check.__name__.removeprefix("_check_"), False, str(exc)[:120])
            failures += 0 if ok else 1
    return 1 if failures else 0


def run_stt(settings: Settings, path: Path, language: str | None) -> int:
    """Transcribe one file with every configured speech-to-text provider and compare."""
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        return 2
    clip = AudioClip(path.read_bytes(), path.suffix.lstrip(".").lower() or "wav")
    clients = build_stt_clients(settings)
    if not clients:
        print("No speech-to-text provider configured. Add a key to .env first.", file=sys.stderr)
        return 2
    print(f"Transcribing {path.name} ({len(clip.data)} bytes), language hint: {language}")
    for client in clients:
        started = time.perf_counter()
        try:
            transcript = client.transcribe(clip, language)
        except SkillVoyageError as exc:
            print(f"  {client.name}: FAILED  {str(exc)[:150]}")
            continue
        print(f"  {client.name}: {time.perf_counter() - started:.1f}s  {transcript.text!r}")
    return 0


def run_tts(settings: Settings, text: str, language: str, out: Path | None) -> int:
    """Speak text and save it as an MP3 you can play."""
    target = out or _SPIKE_DIR / f"tts-{language}.mp3"
    try:
        clip = build_tts(settings).synthesize(text, language)
    except SkillVoyageError as exc:
        print(f"TTS failed: {exc}", file=sys.stderr)
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(clip.data)
    print(f"Saved {len(clip.data)} bytes to {target}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for ``python -m skillvoyage.cli.spike``."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Test providers with your own keys and audio.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check-llm", help="chat, tool calling and JSON mode per provider")
    stt = commands.add_parser("stt", help="transcribe an audio file with every provider")
    stt.add_argument("file", type=Path)
    stt.add_argument("--lang", help="expected language code, e.g. de, ru, zh, ta, si")
    tts = commands.add_parser("tts", help="speak text and save an MP3")
    tts.add_argument("text")
    tts.add_argument("--lang", required=True)
    tts.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    try:
        settings = Settings.from_env()
    except ConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    if args.command == "check-llm":
        return check_llm(settings)
    if args.command == "stt":
        return run_stt(settings, args.file, args.lang)
    return run_tts(settings, args.text, args.lang, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
