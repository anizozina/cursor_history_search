"""Tests for conversation restoration."""

import json
import sqlite3
from unittest.mock import patch

from cursor_history_search import config
from cursor_history_search.restore import restore_conversation


class TestRestoreFromBubbles:
    def test_restore_outputs_all_messages(self, global_db, capsys):
        with patch.object(config, "GLOBAL_STORAGE", global_db):
            with patch("cursor_history_search.restore.show_with_pager"):
                restore_conversation(
                    str(global_db), "test-composer-001", source="bubble", pager=False,
                )
        captured = capsys.readouterr()
        assert "authentication" in captured.out.lower() or "JWT" in captured.out
        assert "refresh token" in captured.out.lower()

    def test_restore_missing_composer(self, global_db, capsys):
        with patch.object(config, "GLOBAL_STORAGE", global_db):
            restore_conversation(
                str(global_db), "nonexistent-id", source="bubble", pager=False,
            )
        captured = capsys.readouterr()
        assert "No composerData found" in captured.out


class TestRestoreFromTranscript:
    def test_restore_txt(self, transcript_dir, capsys):
        txt_path = transcript_dir / "Users-test-my-project" / "agent-transcripts" / "conv-001.txt"
        restore_conversation(str(txt_path), "conv-001", pager=False)
        captured = capsys.readouterr()
        assert "authentication" in captured.out.lower()
        assert "refresh token" in captured.out.lower()

    def test_restore_jsonl(self, transcript_dir, capsys):
        jsonl_dir = transcript_dir / "Users-test-my-project" / "agent-transcripts" / "conv-002"
        restore_conversation(str(jsonl_dir), "conv-002", pager=False)
        captured = capsys.readouterr()
        assert "prisma" in captured.out.lower()


class TestRestoreVscdbFallback:
    def test_falls_back_to_bubble_for_vscdb(self, global_db, capsys):
        with patch.object(config, "GLOBAL_STORAGE", global_db):
            with patch(
                "cursor_history_search.restore.get_bubble_composer_ids",
                return_value={"test-composer-001"},
            ):
                restore_conversation(
                    str(global_db), "test-composer-001", pager=False,
                )
        captured = capsys.readouterr()
        assert "authentication" in captured.out.lower() or "JWT" in captured.out

    def test_vscdb_no_data(self, global_db, capsys):
        with patch.object(config, "GLOBAL_STORAGE", global_db):
            with patch("cursor_history_search.restore.get_bubble_composer_ids", return_value=set()):
                with patch("cursor_history_search.restore.get_checkpoint_ids", return_value=set()):
                    restore_conversation(
                        str(global_db), "unknown-id", pager=False,
                    )
        captured = capsys.readouterr()
        assert "Cannot restore" in captured.out
