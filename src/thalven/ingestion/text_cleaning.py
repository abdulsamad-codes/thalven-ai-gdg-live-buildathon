"""Normalize GitLab Handbook markdown before indexing or showing excerpts."""

from __future__ import annotations

import re

_FRONTMATTER = re.compile(r"\A\ufeff?---\s*\n.*?\n---\s*(?:\n|\Z)", re.DOTALL)
_SHORTCODE = re.compile(r"\{\{[<%].*?[>%]\}\}", re.DOTALL)
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_TAG = re.compile(r"</?[A-Za-z][^>]*>")
_ANCHOR = re.compile(r"\s*\{#[^}]+\}")
_RELATIVE_LINK = re.compile(r"\[([^\]]+)\]\((/handbook/[^)\s]+)(?:\s+[^)]*)?\)")


def clean_handbook_text(raw: str) -> str:
    """Remove template artifacts and normalize markdown without discarding prose."""
    text = _FRONTMATTER.sub("", raw or "", count=1)
    text = _COMMENT.sub(" ", text)
    text = _SHORTCODE.sub(" ", text)
    text = _RELATIVE_LINK.sub(lambda match: f"{match.group(1)} (https://handbook.gitlab.com{match.group(2)})", text)
    text = _TAG.sub(" ", text)
    text = _ANCHOR.sub("", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = text.strip(" \t\r\n|;,:-")
    return text
