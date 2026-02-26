"""Shared database scanning utilities used by multiple sources and restore."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from cursor_history_search.config import GLOBAL_STORAGE, WORKSPACE_STORAGE


def parse_bubble_headers(data: dict) -> list[dict]:
    """Parse fullConversationHeadersOnly from composerData into a list of dicts."""
    raw = data.get("fullConversationHeadersOnly", "[]")
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        safe = (
            raw.replace("'", '"')
            .replace("True", "true")
            .replace("False", "false")
            .replace("None", "null")
        )
        try:
            return json.loads(safe)
        except json.JSONDecodeError:
            return []
    return []


def _resolve_project_from_workspace_json(ws_dir: Path) -> str:
    workspace_json = ws_dir / "workspace.json"
    if not workspace_json.exists():
        return ""
    try:
        with open(workspace_json, "r") as f:
            wd = json.load(f)
            folder = wd.get("folder", "")
            if folder.startswith("file://"):
                folder = folder[7:]
            return Path(folder).name
    except (json.JSONDecodeError, OSError):
        return ""


def _parse_timestamp(val: str | int | float | None) -> Optional[int]:
    """Coerce various timestamp formats to epoch-ms int."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str) and val:
        try:
            return int(datetime.fromisoformat(val.replace("Z", "+00:00")).timestamp() * 1000)
        except (ValueError, TypeError):
            try:
                return int(val)
            except (ValueError, TypeError):
                return None
    return None


def build_workspace_project_map() -> dict[str, str]:
    """Map composerId -> project name using workspace storage composer.composerData."""
    result: dict[str, str] = {}
    if not WORKSPACE_STORAGE.exists():
        return result
    for ws_dir in WORKSPACE_STORAGE.iterdir():
        if not ws_dir.is_dir():
            continue
        state_db = ws_dir / "state.vscdb"
        if not state_db.exists():
            continue
        project_name = _resolve_project_from_workspace_json(ws_dir)
        if not project_name:
            continue
        try:
            conn = sqlite3.connect(f"file:{state_db}?mode=ro", uri=True)
            row = conn.execute(
                "SELECT value FROM ItemTable WHERE key = 'composer.composerData'"
            ).fetchone()
            if row:
                data = json.loads(row[0])
                for c in data.get("allComposers", []):
                    cid = c.get("composerId", "")
                    if cid:
                        result[cid] = project_name
            conn.close()
        except (sqlite3.OperationalError, json.JSONDecodeError):
            continue
    return result


def build_composer_name_map() -> dict[str, dict]:
    """Scan workspace state.vscdb files to map composerId -> {name, project, timestamp}."""
    name_map: dict[str, dict] = {}
    if not WORKSPACE_STORAGE.exists():
        return name_map

    for ws_dir in WORKSPACE_STORAGE.iterdir():
        if not ws_dir.is_dir():
            continue
        state_db = ws_dir / "state.vscdb"
        if not state_db.exists():
            continue

        project_name = _resolve_project_from_workspace_json(ws_dir)

        try:
            ws_conn = sqlite3.connect(f"file:{state_db}?mode=ro", uri=True)
            row = ws_conn.execute(
                "SELECT value FROM ItemTable WHERE key = 'composer.composerData'"
            ).fetchone()
            if row:
                data = json.loads(row[0])
                for c in data.get("allComposers", []):
                    cid = c.get("composerId", "")
                    if cid:
                        name_map[cid] = {
                            "name": c.get("name", ""),
                            "subtitle": c.get("subtitle", ""),
                            "project": project_name or ws_dir.name,
                            "createdAt": c.get("createdAt"),
                            "lastUpdatedAt": c.get("lastUpdatedAt"),
                        }
            ws_conn.close()
        except (sqlite3.OperationalError, json.JSONDecodeError):
            continue

    return name_map


def build_bubble_name_map() -> dict[str, dict]:
    """Build composerId -> {name, project, timestamp} from globalStorage composerData."""
    name_map: dict[str, dict] = {}
    if not GLOBAL_STORAGE.exists():
        return name_map

    ws_project_map = build_workspace_project_map()

    try:
        conn = sqlite3.connect(f"file:{GLOBAL_STORAGE}?mode=ro", uri=True)
        rows = conn.execute(
            "SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%'"
        ).fetchall()
        for key, val in rows:
            cid = key.split(":", 1)[1]
            if val is None:
                continue
            try:
                data = json.loads(val if isinstance(val, str) else val.decode("utf-8"))

                workspace_uris = data.get("workspaceUris", [])
                project = ""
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

                if not project:
                    project = ws_project_map.get(cid, "")

                name_map[cid] = {
                    "name": data.get("name", "") or data.get("subtitle", ""),
                    "subtitle": data.get("subtitle", ""),
                    "project": project,
                    "createdAt": _parse_timestamp(data.get("createdAt")),
                    "lastUpdatedAt": _parse_timestamp(data.get("lastUpdatedAt"))
                    or _parse_timestamp(data.get("createdAt")),
                }
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
        conn.close()
    except sqlite3.OperationalError:
        pass
    return name_map
