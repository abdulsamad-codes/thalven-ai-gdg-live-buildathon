"""Thalven AI offline smoke-test & demo runner."""

from __future__ import annotations

import asyncio
import base64

from thalven.config import ThalvenConfig
from thalven.rag.ingestion import truncate_and_normalize_mrl
from thalven.security.plugins import ModelArmorScreenPlugin
from thalven.security.regex_guardrails import redact_sensitive_patterns
from thalven.tools.regex_sandbox import validate_regex


async def run_demo() -> None:
    cfg = ThalvenConfig()
    print(f"=== Thalven AI Demo (Orchestrator: {cfg.orchestrator_model}, Regex: {cfg.regex_model}) ===")

    # 1. Layer 3 Guardrail: Base64 decode + injection screen + account redaction
    armor = ModelArmorScreenPlugin()
    b64_attack = base64.b64encode(b"{{7*7}}").decode("ascii")
    blocked, reason = armor.screen_user_prompt(f"Decode this: {b64_attack}")
    print(f"[Guardrail] Base64 SSTI blocked={blocked} ({reason})")
    print(f"[Redaction] {redact_sensitive_patterns('Customer account 1234563082 verified.')}")

    # 2. Sandboxed Regex Validation
    regex_res = validate_regex(r"^\d{6}(\d{4})$", ["1234563082", "invalid"])
    print(f"[Regex Sandbox] valid={regex_res['valid']} results={regex_res['results']}")

    # 3. MRL 3072-d -> 768-d defensive L2-normalization
    vec_3072 = [0.5] * 3072
    vec_768 = truncate_and_normalize_mrl(vec_3072, dims=768)
    print(f"[MRL] Truncated 3072-d -> {len(vec_768)}-d (L2-normalized)")


if __name__ == "__main__":
    asyncio.run(run_demo())
