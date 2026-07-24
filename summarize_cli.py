"""
CLI tool for EasyTravel Summarizer.

Paste or type a call transcript to summarize. The bot replies in a single
turn, then saves the result to conversation.md for RAGAS / DeepEval evaluation.
Type 'exit' or '0' at the prompt to cancel without saving.

Usage:
    python summarize_cli.py
    python summarize_cli.py --url http://localhost:8002
    python summarize_cli.py --timeout 90
"""
from __future__ import annotations

import argparse
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

BACKEND_URL = "http://localhost:8002"
DEFAULT_TIMEOUT = 60
EXIT_TOKENS = {"exit", "0"}
MARKDOWN_PATH = Path(__file__).resolve().parent / "conversation.md"

SEPARATOR = "─" * 60


def _summarize(base_url: str, text: str, timeout: int) -> dict:
    r = requests.post(f"{base_url}/summarize", json={"transcript": text}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _check_health(base_url: str) -> None:
    try:
        r = requests.get(f"{base_url}/health", timeout=10)
        r.raise_for_status()
    except requests.exceptions.ConnectionError:
        print(f"\n[ERROR] Cannot reach backend at {base_url}")
        print("        Make sure the server is running: python run.py")
        sys.exit(1)
    except Exception as exc:
        print(f"\n[WARN] Health check failed: {exc}")


def _write_markdown(
    input_text: str,
    summary: str,
    ground_truth: str,
    session_id: str,
    timestamp: str,
) -> None:
    human_content = input_text.replace('"', '\\"')
    ai_content = summary.replace('"', '\\"')
    gt_escaped = ground_truth.replace('"', '\\"')

    lines = [
        "# EasyTravel Summarizer",
        "",
        "---",
        "",
        "## RAGAS — Input / Output",
        "",
        "**Input:**",
        "",
        input_text,
        "",
        "**Output:**",
        "",
        summary,
        "",
        "---",
        "",
        "## RAGAS — Ground Truth",
        "",
        ground_truth,
        "",
        "---",
        "",
        "## DeepEval — LLMTestCase",
        "",
        'LLMTestCase(',
        f'    input="{human_content}",',
        f'    actual_output="{ai_content}",',
        f'    expected_output="{gt_escaped}",',
        '),',
        "",
        "---",
        "",
        f"**Session ID:** `{session_id}`  ",
        f"**Date:** {timestamp}  ",
        "",
        "*Exported for RAGAS / DeepEval evaluation*",
    ]

    MARKDOWN_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nConversation saved to: {MARKDOWN_PATH}")


def run(base_url: str, timeout: int) -> None:
    print(f"\n{SEPARATOR}")
    print("  Paste or type the call transcript to summarize.")
    print(f"{SEPARATOR}\n")

    timestamp = datetime.now(timezone.utc).isoformat()

    print("(Type 'exit' or '0' to cancel before submitting.)\n")
    try:
        text = input("You: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return

    if not text or text.lower() in EXIT_TOKENS:
        print("Cancelled.")
        return

    print("\nThinking…")
    try:
        data = _summarize(base_url, text, timeout)
    except Exception:
        print("\nCould not generate summary.\n")
        return

    summary = data.get("call_summary") or data.get("summary", "")
    ground_truth = data.get("ground_truth", "")
    session_id = data.get("session_id") or str(uuid.uuid4())

    print(f"\nBot: {summary}\n")

    _write_markdown(text, summary, ground_truth, session_id, timestamp)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="EasyTravel Summarizer CLI – single-turn summarization with RAGAS / DeepEval export",
    )
    parser.add_argument(
        "--url",
        default=BACKEND_URL,
        help=f"Backend base URL (default: {BACKEND_URL})",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"Request timeout in seconds (default: {DEFAULT_TIMEOUT})",
    )
    args = parser.parse_args()

    print(f"\n{'═' * 60}")
    print("  EasyTravel Summarizer CLI")
    print(f"{'═' * 60}")
    print(f"  Backend : {args.url}")
    _check_health(args.url)
    print(f"{'═' * 60}")

    run(args.url, args.timeout)


if __name__ == "__main__":
    main()
