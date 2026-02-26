"""Display formatting: highlight, truncate, group, pager."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from datetime import datetime

from cursor_history_search import config
from cursor_history_search.models import ConversationGroup, SearchHit


def highlight_match(text: str, pattern: re.Pattern) -> str:
    return pattern.sub(lambda m: f"{config.HIGHLIGHT_BG}{m.group()}{config.RESET}", text)


def extract_match_context(text: str, pattern: re.Pattern, max_chars: int = 400) -> str:
    match = pattern.search(text)
    if not match:
        return truncate(text, max_chars)
    half = max_chars // 2
    ctx_start = max(0, match.start() - half)
    ctx_end = min(len(text), match.end() + half)
    result = text[ctx_start:ctx_end]
    if ctx_start > 0:
        result = "..." + result
    if ctx_end < len(text):
        result = result + "..."
    return result


def truncate(text: str, max_len: int = 200) -> str:
    text = text.replace("\n", " ").strip()
    if len(text) > max_len:
        return text[:max_len] + "..."
    return text


def group_hits(hits: list[SearchHit]) -> list[ConversationGroup]:
    groups: dict[str, ConversationGroup] = {}
    for hit in hits:
        key = f"{hit.source}::{hit.file_path}::{hit.conversation_id}"
        if key not in groups:
            groups[key] = ConversationGroup(
                conversation_id=hit.conversation_id,
                conversation_name=hit.conversation_name,
                project=hit.project,
                source=hit.source,
                file_path=hit.file_path,
                timestamp=hit.timestamp,
                checkpoint_composer_id=hit.checkpoint_composer_id,
            )
        group = groups[key]
        group.hits.append(hit)
        if hit.timestamp and (group.timestamp is None or hit.timestamp > group.timestamp):
            group.timestamp = hit.timestamp
        if hit.conversation_name and hit.conversation_name != hit.conversation_id[:12]:
            group.conversation_name = hit.conversation_name
        if hit.checkpoint_composer_id and not group.checkpoint_composer_id:
            group.checkpoint_composer_id = hit.checkpoint_composer_id

    result = list(groups.values())
    result.sort(key=lambda g: (g.timestamp or datetime.min), reverse=True)
    return result


def format_group(group: ConversationGroup, pattern: re.Pattern, index: int) -> str:
    lines: list[str] = []
    lines.append(f"\n{config.BOLD}{'─' * 80}{config.RESET}")

    tag = (
        f" {config.GREEN}[restorable]{config.RESET}"
        if group.restorable
        else f" {config.DIM}[metadata only]{config.RESET}"
    )

    lines.append(
        f"{config.BOLD}#{index}{config.RESET}{tag}  "
        f"{config.MAGENTA}[{group.source}]{config.RESET}  "
        f"{config.GREEN}{group.project}{config.RESET}  "
        f"{config.DIM}({group.hit_count} matches){config.RESET}"
    )

    if group.timestamp:
        lines.append(f"  {config.DIM}Time: {group.timestamp.strftime('%Y-%m-%d %H:%M:%S')}{config.RESET}")
    if group.conversation_name:
        lines.append(f"  {config.DIM}Name: {group.conversation_name}{config.RESET}")
    lines.append(f"  {config.DIM}ID:   {group.conversation_id}{config.RESET}")

    preview_count = min(3, len(group.hits))
    for i, hit in enumerate(group.hits[:preview_count]):
        if hit.context_before:
            lines.append(f"\n  {config.DIM}--- context before ---{config.RESET}")
            for ctx in hit.context_before:
                lines.append(f"  {config.DIM}{truncate(ctx, 120)}{config.RESET}")

        role_color = config.ROLE_COLORS.get(hit.role, "")
        lines.append(f"\n  {role_color}{config.BOLD}[{hit.role}]{config.RESET}")

        highlighted = highlight_match(hit.matched_text, pattern)
        for line in highlighted.split("\n"):
            lines.append(f"  {line}")

        if hit.context_after:
            lines.append(f"\n  {config.DIM}--- context after ---{config.RESET}")
            for ctx in hit.context_after:
                lines.append(f"  {config.DIM}{truncate(ctx, 120)}{config.RESET}")

        if i < preview_count - 1:
            lines.append(f"\n  {config.DIM}  ···{config.RESET}")

    remaining = len(group.hits) - preview_count
    if remaining > 0:
        lines.append(f"\n  {config.DIM}  ... and {remaining} more matches in this conversation{config.RESET}")

    return "\n".join(lines)


def show_with_pager(text: str) -> None:
    less_path = shutil.which("less")
    if not less_path:
        print(text)
        return
    try:
        proc = subprocess.Popen(
            [less_path, "-R", "-S", "+G"],
            stdin=subprocess.PIPE,
            encoding="utf-8",
        )
        proc.communicate(input=text)
    except (OSError, KeyboardInterrupt):
        print(text)
