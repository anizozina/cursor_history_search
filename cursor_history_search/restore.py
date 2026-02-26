"""Restore and display full conversations from various sources."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Optional

from cursor_history_search import config
from cursor_history_search.db_helpers import (
    build_composer_name_map,
    parse_bubble_headers,
)
from cursor_history_search.formatting import highlight_match, show_with_pager
from cursor_history_search.registry import get_bubble_composer_ids, get_checkpoint_ids
from cursor_history_search.sources.checkpoint import decode_checkpoint_messages


def restore_conversation(
    filepath: str,
    conversation_id: str,
    search_pattern: Optional[re.Pattern] = None,
    pager: bool = True,
    source: str = "",
) -> None:
    if source == "bubble":
        _from_bubbles(conversation_id, search_pattern, pager)
        return
    if source == "checkpoint":
        _from_checkpoint(conversation_id, search_pattern, pager)
        return

    path = Path(filepath)

    if path.suffix == ".jsonl" or (path.is_dir() and any(path.glob("*.jsonl"))):
        _from_jsonl(path, filepath, conversation_id, search_pattern, pager)
    elif path.suffix == ".txt":
        _from_txt(path, filepath, conversation_id, search_pattern, pager)
    elif path.suffix == ".vscdb":
        if conversation_id in get_bubble_composer_ids():
            _from_bubbles(conversation_id, search_pattern, pager)
        elif conversation_id in get_checkpoint_ids():
            _from_checkpoint(conversation_id, search_pattern, pager)
        else:
            print(f"{config.RED}Cannot restore full conversation from workspace storage.{config.RESET}")
            print("Workspace storage only contains prompts and metadata.")
    else:
        print(f"{config.RED}Unknown file type: {path.suffix}{config.RESET}")


def _emit(output_lines: list[str], pager: bool) -> None:
    full_output = "\n".join(output_lines)
    if pager and sys.stdout.isatty():
        show_with_pager(full_output)
    else:
        print(full_output)


def _from_jsonl(
    path: Path,
    filepath: str,
    conversation_id: str,
    search_pattern: Optional[re.Pattern],
    pager: bool,
) -> None:
    jsonl_path = path if path.suffix == ".jsonl" else next(path.glob("*.jsonl"))
    lines: list[str] = [
        f"\n{config.BOLD}{'═' * 80}{config.RESET}",
        f"{config.BOLD}Full Conversation: {conversation_id}{config.RESET}",
        f"{config.BOLD}File: {filepath}{config.RESET}",
        f"{config.BOLD}{'═' * 80}{config.RESET}",
    ]
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            data = json.loads(line.strip())
            role = data.get("role", "unknown")
            content_parts = data.get("message", {}).get("content", [])
            role_color = config.ROLE_COLORS.get(role, "")
            lines.append(f"\n{role_color}{config.BOLD}[{role}]{config.RESET}")
            for part in content_parts:
                if isinstance(part, dict) and part.get("type") == "text":
                    text = part.get("text", "")
                    if search_pattern:
                        text = highlight_match(text, search_pattern)
                    lines.append(textwrap.indent(text, "  "))
            lines.append(f"\n{config.DIM}{'─' * 40}{config.RESET}")
    _emit(lines, pager)


def _from_txt(
    path: Path,
    filepath: str,
    conversation_id: str,
    search_pattern: Optional[re.Pattern],
    pager: bool,
) -> None:
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    lines: list[str] = [
        f"\n{config.BOLD}{'═' * 80}{config.RESET}",
        f"{config.BOLD}Full Conversation: {conversation_id}{config.RESET}",
        f"{config.BOLD}File: {filepath}{config.RESET}",
        f"{config.BOLD}{'═' * 80}{config.RESET}",
    ]
    blocks = re.split(r"^(user:|assistant:)\s*", content, flags=re.MULTILINE)
    i = 1
    while i < len(blocks):
        role = blocks[i].rstrip(":")
        text = blocks[i + 1].strip() if i + 1 < len(blocks) else ""
        role_color = config.ROLE_COLORS.get(role, "")
        lines.append(f"\n{role_color}{config.BOLD}[{role}]{config.RESET}")
        if search_pattern:
            text = highlight_match(text, search_pattern)
        lines.append(textwrap.indent(text, "  "))
        lines.append(f"\n{config.DIM}{'─' * 40}{config.RESET}")
        i += 2
    _emit(lines, pager)


def _from_checkpoint(
    composer_id: str,
    search_pattern: Optional[re.Pattern],
    pager: bool,
) -> None:
    if not config.GLOBAL_STORAGE.exists():
        print(f"{config.RED}Global storage not found.{config.RESET}")
        return
    try:
        conn = sqlite3.connect(f"file:{config.GLOBAL_STORAGE}?mode=ro", uri=True)
    except sqlite3.OperationalError:
        print(f"{config.RED}Cannot open global storage.{config.RESET}")
        return

    messages = decode_checkpoint_messages(conn, composer_id)
    conn.close()

    if not messages:
        print(f"{config.RED}No messages found for checkpoint {composer_id}.{config.RESET}")
        return

    name_map = build_composer_name_map()
    meta = name_map.get(composer_id, {})

    lines: list[str] = [
        f"\n{config.BOLD}{'═' * 80}{config.RESET}",
        f"{config.BOLD}Full Conversation: {meta.get('name', composer_id)}{config.RESET}",
        f"{config.BOLD}ID: {composer_id}{config.RESET}",
    ]
    if meta.get("project"):
        lines.append(f"{config.BOLD}Project: {meta['project']}{config.RESET}")
    lines.append(f"{config.BOLD}Source: globalStorage checkpoint{config.RESET}")
    lines.append(f"{config.BOLD}{'═' * 80}{config.RESET}")

    for msg in messages:
        role, text = msg["role"], msg["text"]
        if role == "system":
            lines.append(f"\n{config.DIM}[system] ({len(text)} chars, omitted){config.RESET}")
            lines.append(f"\n{config.DIM}{'─' * 40}{config.RESET}")
            continue
        role_color = config.ROLE_COLORS.get(role, "")
        lines.append(f"\n{role_color}{config.BOLD}[{role}]{config.RESET}")
        if search_pattern:
            text = highlight_match(text, search_pattern)
        lines.append(textwrap.indent(text, "  "))
        lines.append(f"\n{config.DIM}{'─' * 40}{config.RESET}")

    _emit(lines, pager)


def _from_bubbles(
    composer_id: str,
    search_pattern: Optional[re.Pattern],
    pager: bool,
) -> None:
    if not config.GLOBAL_STORAGE.exists():
        print(f"{config.RED}Global storage not found.{config.RESET}")
        return
    try:
        conn = sqlite3.connect(f"file:{config.GLOBAL_STORAGE}?mode=ro", uri=True)
    except sqlite3.OperationalError:
        print(f"{config.RED}Cannot open global storage.{config.RESET}")
        return

    row = conn.execute(
        "SELECT value FROM cursorDiskKV WHERE key = ?",
        (f"composerData:{composer_id}",),
    ).fetchone()

    if not row:
        print(f"{config.RED}No composerData found for {composer_id}.{config.RESET}")
        conn.close()
        return

    try:
        data = json.loads(row[0] if isinstance(row[0], str) else row[0].decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        print(f"{config.RED}Cannot parse composerData for {composer_id}.{config.RESET}")
        conn.close()
        return

    conv_name = data.get("name", "") or data.get("subtitle", "") or composer_id
    project = ""
    workspace_uris = data.get("workspaceUris", [])
    if isinstance(workspace_uris, str):
        try:
            workspace_uris = json.loads(workspace_uris.replace("'", '"'))
        except json.JSONDecodeError:
            workspace_uris = []
    if workspace_uris:
        uri = workspace_uris[0]
        if uri.startswith("file://"):
            uri = uri[7:]
        project = Path(uri).name

    headers = parse_bubble_headers(data)

    lines: list[str] = [
        f"\n{config.BOLD}{'═' * 80}{config.RESET}",
        f"{config.BOLD}Full Conversation: {conv_name}{config.RESET}",
        f"{config.BOLD}ID: {composer_id}{config.RESET}",
    ]
    if project:
        lines.append(f"{config.BOLD}Project: {project}{config.RESET}")
    lines.append(f"{config.BOLD}Source: globalStorage bubbles ({len(headers)} messages){config.RESET}")
    lines.append(f"{config.BOLD}{'═' * 80}{config.RESET}")

    for h in headers:
        bubble_id = h.get("bubbleId", "")
        btype = h.get("type", 0)
        if not bubble_id:
            continue

        brow = conn.execute(
            "SELECT value FROM cursorDiskKV WHERE key = ?",
            (f"bubbleId:{composer_id}:{bubble_id}",),
        ).fetchone()
        if not brow:
            continue

        try:
            bdata = json.loads(brow[0] if isinstance(brow[0], str) else brow[0].decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue

        text = bdata.get("text", "")
        thinking = bdata.get("thinking", {})
        think_text = thinking.get("text", "") if isinstance(thinking, dict) else ""
        tool_data = bdata.get("toolFormerData")
        created_at = bdata.get("createdAt", "")

        role = "user" if btype == 1 else "assistant"
        role_color = config.ROLE_COLORS.get(role, "")

        if not text and not think_text and tool_data:
            tool_name = tool_data.get("toolName", "") or f"tool#{tool_data.get('tool', '')}"
            status = tool_data.get("status", "")
            lines.append(f"\n{config.DIM}[{role} → {tool_name}] ({status}){config.RESET}")
            lines.append(f"{config.DIM}{'─' * 40}{config.RESET}")
            continue

        if not text and not think_text:
            continue

        time_str = ""
        if created_at:
            try:
                dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                time_str = f" {config.DIM}({dt.strftime('%Y-%m-%d %H:%M')}){config.RESET}"
            except (ValueError, TypeError):
                pass

        lines.append(f"\n{role_color}{config.BOLD}[{role}]{config.RESET}{time_str}")

        if think_text:
            display = think_text
            if search_pattern:
                display = highlight_match(display, search_pattern)
            lines.append(f"  {config.DIM}[thinking]{config.RESET}")
            lines.append(textwrap.indent(display, "  "))

        if text:
            display = text
            if search_pattern:
                display = highlight_match(display, search_pattern)
            lines.append(textwrap.indent(display, "  "))

        lines.append(f"\n{config.DIM}{'─' * 40}{config.RESET}")

    conn.close()
    _emit(lines, pager)
