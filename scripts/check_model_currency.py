"""CI Gate (NFR-01): Reject deprecated Gemini model IDs and banned sampling parameters in src/."""

from __future__ import annotations

import re
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from thalven.config import DEPRECATED_MODELS

BANNED_ARG_PATTERN = re.compile(r"\b(temperature|top_p|top_k|task_type)\s*=")
ALLOWLIST_FILES = {"config.py"}


def scan_directory_for_violations(root: Path) -> list[str]:
    """Return human-readable violation strings for any deprecated model or banned parameter."""
    violations: list[str] = []
    for py_file in sorted(root.rglob("*.py")):
        if py_file.name in ALLOWLIST_FILES:
            continue
        text = py_file.read_text(encoding="utf-8")
        for line_no, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            for model in DEPRECATED_MODELS:
                if re.search(rf"(?<![\w-]){re.escape(model)}(?![\w-])", line):
                    violations.append(f"{py_file}:{line_no}: deprecated model '{model}'")
            match = BANNED_ARG_PATTERN.search(line)
            if match:
                violations.append(f"{py_file}:{line_no}: banned parameter '{match.group(1)}='")
    return violations


def main() -> int:
    violations = scan_directory_for_violations(SRC_DIR)
    if violations:
        for v in violations:
            print(f"ERROR: {v}", file=sys.stderr)
        return 1
    print("NFR-01 check passed: zero deprecated models or banned sampling parameters in src/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
