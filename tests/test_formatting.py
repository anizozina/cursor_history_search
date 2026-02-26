"""Tests for formatting utilities."""

import re
from datetime import datetime
from unittest.mock import patch

from cursor_history_search.formatting import (
    extract_match_context,
    group_hits,
    truncate,
)
from cursor_history_search.models import SearchHit


class TestTruncate:
    def test_short_text_unchanged(self):
        assert truncate("hello") == "hello"

    def test_long_text_truncated(self):
        result = truncate("a" * 300, 100)
        assert len(result) == 103  # 100 + "..."
        assert result.endswith("...")

    def test_newlines_replaced(self):
        assert truncate("line1\nline2\nline3") == "line1 line2 line3"


class TestExtractMatchContext:
    def test_match_at_start(self):
        pattern = re.compile("hello")
        result = extract_match_context("hello world", pattern, max_chars=100)
        assert "hello" in result

    def test_match_in_middle_of_long_text(self):
        text = "x" * 500 + "KEYWORD" + "y" * 500
        pattern = re.compile("KEYWORD")
        result = extract_match_context(text, pattern, max_chars=100)
        assert "KEYWORD" in result
        assert result.startswith("...")
        assert result.endswith("...")

    def test_no_match_returns_truncated(self):
        pattern = re.compile("notfound")
        result = extract_match_context("some text", pattern, max_chars=100)
        assert result == "some text"


class TestGroupHits:
    @patch("cursor_history_search.registry.get_bubble_composer_ids", return_value=set())
    @patch("cursor_history_search.registry.get_checkpoint_ids", return_value=set())
    def test_groups_by_source_and_conversation(self, _mock1, _mock2):
        hits = [
            SearchHit(source="bubble", project="p", conversation_id="c1",
                      conversation_name="n1", role="user", matched_text="t1",
                      timestamp=datetime(2026, 1, 1)),
            SearchHit(source="bubble", project="p", conversation_id="c1",
                      conversation_name="n1", role="assistant", matched_text="t2",
                      timestamp=datetime(2026, 1, 1)),
            SearchHit(source="bubble", project="p", conversation_id="c2",
                      conversation_name="n2", role="user", matched_text="t3",
                      timestamp=datetime(2026, 1, 2)),
        ]
        groups = group_hits(hits)
        assert len(groups) == 2
        assert groups[0].conversation_id == "c2"  # newer first
        assert groups[1].hit_count == 2

    @patch("cursor_history_search.registry.get_bubble_composer_ids", return_value=set())
    @patch("cursor_history_search.registry.get_checkpoint_ids", return_value=set())
    def test_propagates_checkpoint_composer_id(self, _mock1, _mock2):
        hits = [
            SearchHit(source="workspace-generation", project="p", conversation_id="ws-hash",
                      conversation_name="n", role="user", matched_text="t",
                      checkpoint_composer_id="real-id"),
        ]
        groups = group_hits(hits)
        assert groups[0].checkpoint_composer_id == "real-id"
