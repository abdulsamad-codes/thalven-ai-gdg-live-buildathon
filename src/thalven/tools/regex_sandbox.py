"""Sandboxed regex validation FunctionTool with input-length caps and ReDoS timeout."""

from __future__ import annotations

import multiprocessing
import re
from typing import Any

MAX_PATTERN_LENGTH = 512
MAX_TEST_STRINGS = 25
MAX_TEST_STRING_LENGTH = 2000
DEFAULT_TIMEOUT_SECONDS = 2.0

_FLAG_MAP = {
    "i": re.IGNORECASE,
    "m": re.MULTILINE,
    "s": re.DOTALL,
    "x": re.VERBOSE,
}


def _compile_and_match_worker(
    pattern: str,
    test_strings: list[str],
    flag_bits: int,
    queue: multiprocessing.Queue[dict[str, Any]],
) -> None:
    try:
        compiled = re.compile(pattern, flag_bits)
    except re.error as exc:
        queue.put({"valid": False, "error": f"Regex syntax error: {exc}", "results": []})
        return

    results: list[dict[str, Any]] = []
    for sample in test_strings:
        match = compiled.search(sample)
        results.append({
            "input": sample,
            "matched": match is not None,
            "span": list(match.span()) if match else None,
            "groups": list(match.groups()) if match else [],
        })
    queue.put({"valid": True, "error": None, "results": results})


def validate_regex(
    pattern: str,
    test_strings: list[str] | None = None,
    flags: str = "",
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Compile and test a regular expression inside a timeout-bounded subprocess.

    Protects the ADK worker from catastrophic backtracking (ReDoS) and oversized payloads.
    """
    if not isinstance(pattern, str) or not pattern:
        return {"valid": False, "error": "Pattern must be a non-empty string.", "results": []}
    if len(pattern) > MAX_PATTERN_LENGTH:
        return {
            "valid": False,
            "error": f"Pattern exceeds maximum length of {MAX_PATTERN_LENGTH} characters.",
            "results": [],
        }

    samples = list(test_strings or [])
    if len(samples) > MAX_TEST_STRINGS:
        return {
            "valid": False,
            "error": f"Too many test strings (max {MAX_TEST_STRINGS}).",
            "results": [],
        }
    for sample in samples:
        if len(sample) > MAX_TEST_STRING_LENGTH:
            return {
                "valid": False,
                "error": f"Test string exceeds maximum length of {MAX_TEST_STRING_LENGTH} characters.",
                "results": [],
            }

    flag_bits = 0
    for ch in flags.lower():
        if ch not in _FLAG_MAP:
            return {"valid": False, "error": f"Unsupported regex flag: '{ch}'.", "results": []}
        flag_bits |= _FLAG_MAP[ch]

    ctx = multiprocessing.get_context("spawn")
    queue: multiprocessing.Queue[dict[str, Any]] = ctx.Queue(maxsize=1)
    proc = ctx.Process(
        target=_compile_and_match_worker,
        args=(pattern, samples, flag_bits, queue),
        daemon=True,
    )
    proc.start()
    proc.join(timeout=timeout_seconds)

    if proc.is_alive():
        proc.terminate()
        proc.join(timeout=0.5)
        return {
            "valid": False,
            "error": f"Regex evaluation timed out after {timeout_seconds}s (potential ReDoS).",
            "results": [],
        }

    if queue.empty():
        return {"valid": False, "error": "Regex sandbox exited without output.", "results": []}

    return queue.get_nowait()
