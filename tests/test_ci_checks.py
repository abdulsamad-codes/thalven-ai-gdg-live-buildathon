"""Tests for NFR-01 model/parameter currency CI gate."""

from __future__ import annotations

from pathlib import Path

from scripts.check_model_currency import scan_directory_for_violations


def test_src_has_zero_model_currency_violations() -> None:
    src_dir = Path(__file__).resolve().parents[1] / "src"
    assert scan_directory_for_violations(src_dir) == []


def test_ci_gate_catches_deprecated_model_and_temperature(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad_agent.py"
    bad_file.write_text(
        'MODEL = "gemini-2.5-pro"\nconfig = dict(temperature=0.7)\n',
        encoding="utf-8",
    )
    violations = scan_directory_for_violations(tmp_path)
    assert len(violations) == 2
    assert any("gemini-2.5-pro" in v for v in violations)
    assert any("temperature=" in v for v in violations)
