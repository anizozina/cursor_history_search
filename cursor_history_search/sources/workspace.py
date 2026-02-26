"""Search workspace storage (state.vscdb per workspace)."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from cursor_history_search.config import WORKSPACE_STORAGE
from cursor_history_search.formatting import extract_match_context
from cursor_history_search.models import SearchHit
from cursor_history_search.registry import get_checkpoint_ids


def search(
    pattern: re.Pattern,
    context_lines: int,
    project_filter: Optional[str],
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    if not WORKSPACE_STORAGE.exists():
        return hits

    for ws_dir in WORKSPACE_STORAGE.iterdir():
        if not ws_dir.is_dir():
            continue

        state_db = ws_dir / "state.vscdb"
        workspace_json = ws_dir / "workspace.json"
        if not state_db.exists():
            continue

        workspace_folder = ""
        if workspace_json.exists():
            try:
                with open(workspace_json, "r") as f:
                    ws_data = json.load(f)
                    workspace_folder = ws_data.get("folder", "")
                    if workspace_folder.startswith("file://"):
                        workspace_folder = workspace_folder[7:]
            except (json.JSONDecodeError, OSError):
                pass

        project_name = Path(workspace_folder).name if workspace_folder else ws_dir.name
        if project_filter and project_filter.lower() not in project_name.lower():
            continue

        try:
            conn = sqlite3.connect(f"file:{state_db}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row

            composer_meta = _load_composer_meta(conn)
            checkpoint_ids = get_checkpoint_ids()
            composers_sorted = sorted(
                composer_meta.items(),
                key=lambda x: x[1].get("createdAt") or 0,
            )

            hits.extend(_search_prompts(conn, pattern, context_lines, project_name, ws_dir))
            hits.extend(
                _search_generations(
                    conn, pattern, context_lines, project_name, ws_dir,
                    composer_meta, composers_sorted, checkpoint_ids, state_db,
                )
            )
            hits.extend(_search_metadata(composer_meta, pattern, project_name, state_db))

            conn.close()
        except sqlite3.OperationalError:
            continue

    return hits


def _load_composer_meta(conn: sqlite3.Connection) -> dict[str, dict]:
    try:
        row = conn.execute(
            "SELECT value FROM ItemTable WHERE key = 'composer.composerData'"
        ).fetchone()
        if not row:
            return {}
        data = json.loads(row[0])
        return {
            c.get("composerId", ""): {
                "name": c.get("name", ""),
                "subtitle": c.get("subtitle", ""),
                "createdAt": c.get("createdAt"),
                "lastUpdatedAt": c.get("lastUpdatedAt"),
            }
            for c in data.get("allComposers", [])
            if c.get("composerId")
        }
    except (json.JSONDecodeError, sqlite3.OperationalError):
        return {}


def _find_composer_for_timestamp(
    ts_ms: int,
    composers_sorted: list[tuple[str, dict]],
    checkpoint_ids: set[str],
) -> Optional[str]:
    best_cid = None
    best_gap = float("inf")
    for cid, meta in composers_sorted:
        created = meta.get("createdAt") or 0
        updated = meta.get("lastUpdatedAt") or created
        if created <= ts_ms <= updated and cid in checkpoint_ids:
            return cid
        if cid in checkpoint_ids:
            gap = min(abs(ts_ms - created), abs(ts_ms - updated))
            if gap < best_gap and gap < 600_000:
                best_gap = gap
                best_cid = cid
    return best_cid


def _search_prompts(
    conn: sqlite3.Connection,
    pattern: re.Pattern,
    context_lines: int,
    project_name: str,
    ws_dir: Path,
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    try:
        row = conn.execute(
            "SELECT value FROM ItemTable WHERE key = 'aiService.prompts'"
        ).fetchone()
        if not row:
            return hits
        prompts = json.loads(row[0])
        for prompt in prompts:
            text = prompt.get("text", "")
            if pattern.search(text):
                hits.append(SearchHit(
                    source="workspace-prompt",
                    project=project_name,
                    conversation_id=ws_dir.name,
                    conversation_name=f"[prompt] {project_name}",
                    role="user",
                    matched_text=extract_match_context(text, pattern, context_lines * 20),
                    file_path=str(ws_dir / "state.vscdb"),
                ))
    except (json.JSONDecodeError, sqlite3.OperationalError):
        pass
    return hits


def _search_generations(
    conn: sqlite3.Connection,
    pattern: re.Pattern,
    context_lines: int,
    project_name: str,
    ws_dir: Path,
    composer_meta: dict[str, dict],
    composers_sorted: list[tuple[str, dict]],
    checkpoint_ids: set[str],
    state_db: Path,
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    try:
        row = conn.execute(
            "SELECT value FROM ItemTable WHERE key = 'aiService.generations'"
        ).fetchone()
        if not row:
            return hits
        generations = json.loads(row[0])
        for gen in generations:
            text = gen.get("textDescription", "")
            ts = gen.get("unixMs")
            if not pattern.search(text):
                continue
            timestamp = datetime.fromtimestamp(ts / 1000) if ts else None
            matched_composer = _find_composer_for_timestamp(ts, composers_sorted, checkpoint_ids) if ts else None
            conv_id = matched_composer or ws_dir.name
            conv_name = (
                composer_meta[matched_composer]["name"]
                if matched_composer and composer_meta.get(matched_composer, {}).get("name")
                else f"[gen] {project_name}"
            )
            hits.append(SearchHit(
                source="workspace-generation",
                project=project_name,
                conversation_id=conv_id,
                conversation_name=conv_name,
                role="user",
                matched_text=extract_match_context(text, pattern, context_lines * 20),
                timestamp=timestamp,
                file_path=str(state_db),
                checkpoint_composer_id=matched_composer,
            ))
    except (json.JSONDecodeError, sqlite3.OperationalError):
        pass
    return hits


def _search_metadata(
    composer_meta: dict[str, dict],
    pattern: re.Pattern,
    project_name: str,
    state_db: Path,
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    for cid, meta in composer_meta.items():
        searchable = f"{meta['name']} {meta['subtitle']}"
        if not pattern.search(searchable):
            continue
        ts = meta.get("lastUpdatedAt") or meta.get("createdAt")
        timestamp = datetime.fromtimestamp(ts / 1000) if ts else None
        hits.append(SearchHit(
            source="workspace-metadata",
            project=project_name,
            conversation_id=cid,
            conversation_name=meta["name"] or "(unnamed)",
            role="metadata",
            matched_text=f"Name: {meta['name']}\nSubtitle: {meta['subtitle']}",
            timestamp=timestamp,
            file_path=str(state_db),
        ))
    return hits
