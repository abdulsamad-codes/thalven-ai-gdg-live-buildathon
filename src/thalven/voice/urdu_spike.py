"""Phase 1 Risk Spike: Pakistani Urdu & English-Urdu code-switching evaluation harness.

Compares gemini-3.8-live against cascaded gemini-3.5-transcribe / Chirp 3 + gemini-3.8-flash-lite-tts
to determine routing policy before SLA commitments.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VoiceSpikeSample:
    """Single Urdu or Urdu-English code-switched test prompt."""

    sample_id: str
    language_profile: str  # "ur-PK" | "ur-en-code-switch"
    reference_text: str
    live_transcript: str
    cascaded_transcript: str
    live_latency_ms: float
    cascaded_latency_ms: float


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Compute normalized Word Error Rate (WER) via Levenshtein distance on word tokens."""
    ref_words = reference.strip().lower().split()
    hyp_words = hypothesis.strip().lower().split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0

    dp = [[0] * (len(hyp_words) + 1) for _ in range(len(ref_words) + 1)]
    for i in range(len(ref_words) + 1):
        dp[i][0] = i
    for j in range(len(hyp_words) + 1):
        dp[0][j] = j

    for i in range(1, len(ref_words) + 1):
        for j in range(1, len(hyp_words) + 1):
            cost = 0 if ref_words[i - 1] == hyp_words[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,
                dp[i][j - 1] + 1,
                dp[i - 1][j - 1] + cost,
            )
    return dp[len(ref_words)][len(hyp_words)] / len(ref_words)


def recommend_voice_route(
    samples: list[VoiceSpikeSample],
    max_live_wer: float = 0.20,
    regulated_tenant: bool = False,
) -> str:
    """Select 'live' or 'cascaded' based on Phase 1 empirical WER and regulatory policy."""
    if regulated_tenant:
        return "cascaded"
    if not samples:
        return "cascaded"
    avg_live_wer = sum(word_error_rate(s.reference_text, s.live_transcript) for s in samples) / len(samples)
    avg_cascaded_wer = (
        sum(word_error_rate(s.reference_text, s.cascaded_transcript) for s in samples) / len(samples)
    )
    if avg_live_wer > max_live_wer and avg_cascaded_wer < avg_live_wer:
        return "cascaded"
    return "live"
