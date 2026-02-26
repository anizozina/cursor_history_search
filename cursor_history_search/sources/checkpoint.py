"""Search globalStorage checkpoint blob trees (legacy format)."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from typing import Optional

from cursor_history_search.config import GLOBAL_STORAGE
from cursor_history_search.db_helpers import build_composer_name_map
from cursor_history_search.formatting import extract_match_context, truncate
from cursor_history_search.models import SearchHit


def _get_blob(conn: sqlite3.Connection, blob_hash: str) -> Optional[bytes]:
    row = conn.execute(
        "SELECT value FROM cursorDiskKV WHERE key = ?",
        (f"agentKv:blob:{blob_hash}",),
    ).fetchone()
    if not row:
        return None
    val = row[0]
    if isinstance(val, bytes):
        return val
    if isinstance(val, str):
        try:
            return bytes.fromhex(val)
        except ValueError:
            return val.encode("utf-8")
    return None


def _parse_child_hashes(raw: bytes) -> list[str]:
    """Parse protobuf-like blob with repeated 32-byte hash fields (tag=0x0a, len=0x20)."""
    hashes: list[str] = []
    pos = 0
    while pos < len(raw) - 33:
        if raw[pos] == 0x0A and raw[pos + 1] == 0x20:
            hashes.append(raw[pos + 2 : pos + 34].hex())
            pos += 34
        else:
            pos += 1
    return hashes


def _extract_content(data: dict) -> str:
    content = data.get("content", "")
    if isinstance(content, list):
        return "\n".join(
            p.get("text", "")
            for p in content
            if isinstance(p, dict) and p.get("type") == "text"
        )
    return content


def decode_checkpoint_messages(conn: sqlite3.Connection, composer_id: str) -> list[dict]:
    """Decode all messages for a checkpoint composer ID from the blob tree."""
    row = conn.execute(
        "SELECT value FROM cursorDiskKV WHERE key = ?",
        (f"agentKv:checkpoint:{composer_id}",),
    ).fetchone()
    if not row:
        return []

    root_blob = _get_blob(conn, row[0])
    if not root_blob:
        return []

    messages: list[dict] = []
    for h in _parse_child_hashes(root_blob):
        child_blob = _get_blob(conn, h)
        if child_blob is None:
            continue
        try:
            data = json.loads(child_blob.decode("utf-8"))
            messages.append({"role": data.get("role", "unknown"), "text": _extract_content(data)})
        except (json.JSONDecodeError, UnicodeDecodeError):
            for sh in _parse_child_hashes(child_blob):
                sub_blob = _get_blob(conn, sh)
                if sub_blob is None:
                    continue
                try:
                    data = json.loads(sub_blob.decode("utf-8"))
                    messages.append({"role": data.get("role", "unknown"), "text": _extract_content(data)})
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue
    return messages


def search(
    pattern: re.Pattern,
    context_lines: int,
    project_filter: Optional[str],
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    if not GLOBAL_STORAGE.exists():
        return hits

    name_map = build_composer_name_map()

    try:
        conn = sqlite3.connect(f"file:{GLOBAL_STORAGE}?mode=ro", uri=True)
    except sqlite3.OperationalError:
        return hits

    checkpoint_rows = conn.execute(
        "SELECT key FROM cursorDiskKV WHERE key LIKE 'agentKv:checkpoint:%'"
    ).fetchall()

    for (key,) in checkpoint_rows:
        composer_id = key.split(":")[2]
        meta = name_map.get(composer_id, {})
        project = meta.get("project", "")
        conv_name = meta.get("name", "")

        if project_filter and project_filter.lower() not in project.lower():
            continue

        messages = decode_checkpoint_messages(conn, composer_id)
        if not messages:
            continue

        ts_val = meta.get("lastUpdatedAt") or meta.get("createdAt")
        timestamp = datetime.fromtimestamp(ts_val / 1000) if ts_val else None

        for i, msg in enumerate(messages):
            if msg["role"] == "system" or not pattern.search(msg["text"]):
                continue

            ctx_before = [
                f"[{messages[j]['role']}] {truncate(messages[j]['text'], 200)}"
                for j in range(max(0, i - context_lines), i)
                if messages[j]["role"] != "system"
            ]
            ctx_after = [
                f"[{messages[j]['role']}] {truncate(messages[j]['text'], 200)}"
                for j in range(i + 1, min(len(messages), i + 1 + context_lines))
                if messages[j]["role"] != "system"
            ]

            hits.append(SearchHit(
                source="checkpoint",
                project=project,
                conversation_id=composer_id,
                conversation_name=conv_name or composer_id[:12],
                role=msg["role"],
                matched_text=extract_match_context(msg["text"], pattern, context_lines * 20),
                context_before=ctx_before,
                context_after=ctx_after,
                timestamp=timestamp,
                file_path=str(GLOBAL_STORAGE),
            ))

    conn.close()
    return hits
