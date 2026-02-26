"""Shared test fixtures: in-memory SQLite databases, temp transcript files."""

from __future__ import annotations

import json
import sqlite3
import textwrap
from pathlib import Path

import pytest


@pytest.fixture()
def workspace_db(tmp_path: Path):
    """Create a fake workspace state.vscdb with composer metadata."""
    ws_dir = tmp_path / "ws1"
    ws_dir.mkdir()

    ws_json = ws_dir / "workspace.json"
    ws_json.write_text(json.dumps({"folder": "file:///Users/test/projects/my-project"}))

    db_path = ws_dir / "state.vscdb"
    conn = sqlite3.connect(str(db_path))
    conn.execute("CREATE TABLE ItemTable (key TEXT PRIMARY KEY, value TEXT)")

    composers = {
        "allComposers": [
            {
                "composerId": "abc-111",
                "name": "Fix authentication bug",
                "subtitle": "Updated auth middleware",
                "createdAt": 1700000000000,
                "lastUpdatedAt": 1700001000000,
            },
            {
                "composerId": "abc-222",
                "name": "Add prisma migration",
                "subtitle": "New user table",
                "createdAt": 1700002000000,
                "lastUpdatedAt": 1700003000000,
            },
        ]
    }
    conn.execute(
        "INSERT INTO ItemTable VALUES (?, ?)",
        ("composer.composerData", json.dumps(composers)),
    )

    prompts = [
        {"text": "Fix the authentication flow"},
        {"text": "How does prisma handle migrations?"},
    ]
    conn.execute(
        "INSERT INTO ItemTable VALUES (?, ?)",
        ("aiService.prompts", json.dumps(prompts)),
    )

    generations = [
        {"textDescription": "Updated auth middleware to handle JWT", "unixMs": 1700000500000},
        {"textDescription": "Added prisma schema for user table", "unixMs": 1700002500000},
    ]
    conn.execute(
        "INSERT INTO ItemTable VALUES (?, ?)",
        ("aiService.generations", json.dumps(generations)),
    )

    conn.commit()
    conn.close()
    return ws_dir


@pytest.fixture()
def global_db(tmp_path: Path):
    """Create a fake globalStorage state.vscdb with composerData + bubbleId entries."""
    db_path = tmp_path / "state.vscdb"
    conn = sqlite3.connect(str(db_path))
    conn.execute("CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value TEXT)")

    cid = "test-composer-001"
    composer_data = {
        "name": "Debug auth flow",
        "subtitle": "Fixed JWT validation",
        "workspaceUris": ["file:///Users/test/projects/my-project"],
        "createdAt": "2026-01-15T10:00:00.000Z",
        "lastUpdatedAt": "2026-01-15T12:00:00.000Z",
        "fullConversationHeadersOnly": [
            {"bubbleId": "b1", "type": 1},
            {"bubbleId": "b2", "type": 2},
            {"bubbleId": "b3", "type": 1},
            {"bubbleId": "b4", "type": 2},
        ],
    }
    conn.execute(
        "INSERT INTO cursorDiskKV VALUES (?, ?)",
        (f"composerData:{cid}", json.dumps(composer_data)),
    )

    bubbles = [
        {"type": 1, "text": "Fix the authentication bug in JWT validation", "bubbleId": "b1",
         "createdAt": "2026-01-15T10:00:00.000Z"},
        {"type": 2, "text": "I'll look into the JWT validation issue.", "bubbleId": "b2",
         "thinking": {"text": "The user wants me to fix JWT validation"},
         "createdAt": "2026-01-15T10:01:00.000Z"},
        {"type": 1, "text": "Also check the refresh token handling", "bubbleId": "b3",
         "createdAt": "2026-01-15T10:05:00.000Z"},
        {"type": 2, "text": "Found the issue with refresh tokens.", "bubbleId": "b4",
         "createdAt": "2026-01-15T10:06:00.000Z"},
    ]
    for b in bubbles:
        conn.execute(
            "INSERT INTO cursorDiskKV VALUES (?, ?)",
            (f"bubbleId:{cid}:{b['bubbleId']}", json.dumps(b)),
        )

    conn.commit()
    conn.close()
    return db_path


@pytest.fixture()
def transcript_dir(tmp_path: Path):
    """Create fake transcript files (.txt and .jsonl)."""
    project_dir = tmp_path / "Users-test-my-project"
    transcripts = project_dir / "agent-transcripts"
    transcripts.mkdir(parents=True)

    txt_content = textwrap.dedent("""\
        user:
        Fix the authentication bug

        assistant:
        I'll look into the auth middleware and fix the JWT validation issue.

        user:
        Also check the refresh token handling

        assistant:
        Found the problem with refresh token rotation.
    """)
    (transcripts / "conv-001.txt").write_text(txt_content)

    jsonl_dir = transcripts / "conv-002"
    jsonl_dir.mkdir()
    lines = [
        {"role": "user", "message": {"content": [{"type": "text", "text": "How does prisma handle migrations?"}]}},
        {"role": "assistant", "message": {"content": [{"type": "text", "text": "Prisma uses a declarative schema approach."}]}},
    ]
    with open(jsonl_dir / "conv-002.jsonl", "w") as f:
        for line in lines:
            f.write(json.dumps(line) + "\n")

    return tmp_path
