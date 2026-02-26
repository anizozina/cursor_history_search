"""Lazy-loaded sets of restorable composer IDs from globalStorage."""

import sqlite3
from typing import Optional

from cursor_history_search.config import GLOBAL_STORAGE

_checkpoint_ids: Optional[set[str]] = None
_bubble_composer_ids: Optional[set[str]] = None


def get_checkpoint_ids() -> set[str]:
    """Return composer IDs that have agentKv:checkpoint: entries."""
    global _checkpoint_ids
    if _checkpoint_ids is not None:
        return _checkpoint_ids
    _checkpoint_ids = set()
    if not GLOBAL_STORAGE.exists():
        return _checkpoint_ids
    try:
        conn = sqlite3.connect(f"file:{GLOBAL_STORAGE}?mode=ro", uri=True)
        rows = conn.execute(
            "SELECT key FROM cursorDiskKV WHERE key LIKE 'agentKv:checkpoint:%'"
        ).fetchall()
        for (key,) in rows:
            _checkpoint_ids.add(key.split(":")[2])
        conn.close()
    except sqlite3.OperationalError:
        pass
    return _checkpoint_ids


def get_bubble_composer_ids() -> set[str]:
    """Return composer IDs that have composerData: entries."""
    global _bubble_composer_ids
    if _bubble_composer_ids is not None:
        return _bubble_composer_ids
    _bubble_composer_ids = set()
    if not GLOBAL_STORAGE.exists():
        return _bubble_composer_ids
    try:
        conn = sqlite3.connect(f"file:{GLOBAL_STORAGE}?mode=ro", uri=True)
        rows = conn.execute(
            "SELECT key FROM cursorDiskKV WHERE key LIKE 'composerData:%'"
        ).fetchall()
        for (key,) in rows:
            _bubble_composer_ids.add(key.split(":", 1)[1])
        conn.close()
    except sqlite3.OperationalError:
        pass
    return _bubble_composer_ids


def reset() -> None:
    """Clear cached ID sets (useful for tests)."""
    global _checkpoint_ids, _bubble_composer_ids
    _checkpoint_ids = None
    _bubble_composer_ids = None
