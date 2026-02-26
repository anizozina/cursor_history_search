"""Search globalStorage bubble data (composerData + bubbleId entries)."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from typing import Optional

from cursor_history_search.config import GLOBAL_STORAGE
from cursor_history_search.db_helpers import build_bubble_name_map
from cursor_history_search.formatting import extract_match_context
from cursor_history_search.models import SearchHit


def search(
    pattern: re.Pattern,
    context_lines: int,
    project_filter: Optional[str],
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    if not GLOBAL_STORAGE.exists():
        return hits

    name_map = build_bubble_name_map()

    if project_filter:
        eligible_cids = {
            cid
            for cid, meta in name_map.items()
            if project_filter.lower() in meta.get("project", "").lower()
        }
    else:
        eligible_cids = set(name_map.keys())

    if not eligible_cids:
        return hits

    try:
        conn = sqlite3.connect(f"file:{GLOBAL_STORAGE}?mode=ro", uri=True)
    except sqlite3.OperationalError:
        return hits

    search_literal = pattern.pattern
    if not search_literal:
        conn.close()
        return hits

    rows = conn.execute(
        "SELECT key, value FROM cursorDiskKV WHERE key LIKE 'bubbleId:%' AND value LIKE ?",
        (f"%{search_literal}%",),
    ).fetchall()

    for bkey, bval in rows:
        parts = bkey.split(":", 2)
        if len(parts) < 3:
            continue
        cid = parts[1]
        if cid not in eligible_cids:
            continue

        try:
            bdata = json.loads(bval if isinstance(bval, str) else bval.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
            continue

        btype = bdata.get("type", 0)
        role = "user" if btype == 1 else "assistant"

        text = bdata.get("text", "")
        thinking = bdata.get("thinking", {})
        think_text = thinking.get("text", "") if isinstance(thinking, dict) else ""
        searchable = text or think_text

        if not searchable or not pattern.search(searchable):
            continue

        meta = name_map.get(cid, {})
        conv_name = meta.get("name", "") or cid[:12]
        ts_val = meta.get("lastUpdatedAt") or meta.get("createdAt")
        timestamp = datetime.fromtimestamp(ts_val / 1000) if ts_val else None

        hits.append(SearchHit(
            source="bubble",
            project=meta.get("project", ""),
            conversation_id=cid,
            conversation_name=conv_name,
            role=role,
            matched_text=extract_match_context(searchable, pattern, context_lines * 20),
            timestamp=timestamp,
            file_path=str(GLOBAL_STORAGE),
        ))

    conn.close()
    return hits
