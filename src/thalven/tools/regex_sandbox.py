"""Sandboxed regex validation FunctionTool with input-length caps and ReDoS timeout."""

from __future__ import annotations

import multiprocessing
import re
from typing import Any

MAX_PATTERN_LENGTH = 200
MAX_TEST_STRINGS = 25
MAX_TEST_STRING_LENGTH = 2000
DEFAULT_TIMEOUT_SECONDS = 2.0

_FLAG_MAP = {
    "i": re.IGNORECASE,
    "m": re.MULTILINE,
    "s": re.DOTALL,
    "x": re.VERBOSE,
}

_NESTED_QUANTIFIER = re.compile(
    r"\((?:\\.|[^()])*(?:[+*]|\{\d+(?:,\d*)?\})(?:\\.|[^()])*\)(?:[+*]|\{\d+(?:,\d*)?\})"
)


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
    if _NESTED_QUANTIFIER.search(pattern):
        return {
            "valid": False,
            "error": "Pattern contains a nested quantifier that can cause catastrophic backtracking.",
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


_EXTRACTOR_PATTERNS: dict[str, re.Pattern[str]] = {
    "currency_fees": re.compile(r"(?:PKR|Rs\.?|\$)\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?"),
    "dates": re.compile(
        r"\b(?:\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})\b",
        re.IGNORECASE,
    ),
    "reference_codes": re.compile(r"\b[A-Z]{2,6}-\d{2,6}(?:-\d{2,6})?\b"),
    "thresholds": re.compile(r"(?:\b\d+(?:\.\d+)?%|\bCGPA\s*\d\.\d+\b)", re.IGNORECASE),
}


def extract_structured_entities(
    text: str,
    custom_pattern: str | None = None,
) -> dict[str, Any]:
    """Deterministically extract fees, dates, policy/challan codes, and GPA/percentage thresholds."""
    sliced = text[:MAX_TEST_STRING_LENGTH]
    extracted: dict[str, list[str]] = {
        key: list(dict.fromkeys(pat.findall(sliced)))
        for key, pat in _EXTRACTOR_PATTERNS.items()
    }
    if custom_pattern:
        if len(custom_pattern) > 120:
            extracted["custom_error"] = ["Custom pattern exceeds 120 character cap."]
        else:
            res = validate_regex(custom_pattern, [sliced])
            if res["valid"]:
                extracted["custom_matches"] = [
                    r["input"][r["span"][0] : r["span"][1]]
                    for r in res["results"]
                    if r["matched"] and r["span"]
                ]
            else:
                extracted["custom_error"] = [str(res["error"])]
    return extracted
