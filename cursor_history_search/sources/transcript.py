"""Search agent transcript files (.txt / .jsonl)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from cursor_history_search.config import PROJECTS_DIR
from cursor_history_search.formatting import extract_match_context, truncate
from cursor_history_search.models import SearchHit


def _search_jsonl(
    filepath: Path,
    pattern: re.Pattern,
    context_lines: int,
    project_name: str,
) -> list[SearchHit]:
    messages: list[dict] = []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    role = data.get("role", "unknown")
                    content_parts = data.get("message", {}).get("content", [])
                    text_parts = [
                        p.get("text", "")
                        for p in content_parts
                        if isinstance(p, dict) and p.get("type") == "text"
                    ]
                    messages.append({"role": role, "text": "\n".join(text_parts)})
                except json.JSONDecodeError:
                    continue
    except (OSError, UnicodeDecodeError):
        return []

    return _collect_hits(messages, filepath, pattern, context_lines, project_name, "transcript-jsonl")


def _search_txt(
    filepath: Path,
    pattern: re.Pattern,
    context_lines: int,
    project_name: str,
) -> list[SearchHit]:
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except (OSError, UnicodeDecodeError):
        return []

    blocks = re.split(r"^(user:|assistant:)\s*", content, flags=re.MULTILINE)
    messages: list[dict] = []
    i = 1
    while i < len(blocks):
        role = blocks[i].rstrip(":")
        text = blocks[i + 1].strip() if i + 1 < len(blocks) else ""
        messages.append({"role": role, "text": text})
        i += 2

    return _collect_hits(messages, filepath, pattern, context_lines, project_name, "transcript-txt")


def _collect_hits(
    messages: list[dict],
    filepath: Path,
    pattern: re.Pattern,
    context_lines: int,
    project_name: str,
    source: str,
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    conversation_id = filepath.stem

    for idx, msg in enumerate(messages):
        if not pattern.search(msg["text"]):
            continue

        ctx_before = [
            f"[{messages[j]['role']}] {truncate(messages[j]['text'], 200)}"
            for j in range(max(0, idx - context_lines), idx)
        ]
        ctx_after = [
            f"[{messages[j]['role']}] {truncate(messages[j]['text'], 200)}"
            for j in range(idx + 1, min(len(messages), idx + 1 + context_lines))
        ]

        hits.append(SearchHit(
            source=source,
            project=project_name,
            conversation_id=conversation_id,
            conversation_name=conversation_id[:12],
            role=msg["role"],
            matched_text=extract_match_context(msg["text"], pattern, context_lines * 20),
            context_before=ctx_before,
            context_after=ctx_after,
            file_path=str(filepath),
        ))
    return hits


def search(
    pattern: re.Pattern,
    context_lines: int,
    project_filter: Optional[str],
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    if not PROJECTS_DIR.exists():
        return hits

    for project_dir in PROJECTS_DIR.iterdir():
        if not project_dir.is_dir():
            continue
        project_name = project_dir.name
        if project_filter and project_filter.lower() not in project_name.lower():
            continue

        transcripts_dir = project_dir / "agent-transcripts"
        if not transcripts_dir.exists():
            continue

        for item in transcripts_dir.iterdir():
            if item.suffix == ".txt":
                hits.extend(_search_txt(item, pattern, context_lines, project_name))
            elif item.is_dir():
                for jsonl_file in item.glob("*.jsonl"):
                    hits.extend(_search_jsonl(jsonl_file, pattern, context_lines, project_name))
    return hits
