"""Tests for bubble source."""

import re
from unittest.mock import patch

from cursor_history_search.sources import bubble


class TestSearchBubble:
    def test_search_finds_user_text(self, global_db):
        with patch.object(bubble, "GLOBAL_STORAGE", global_db):
            with patch(
                "cursor_history_search.sources.bubble.build_bubble_name_map",
                return_value={
                    "test-composer-001": {
                        "name": "Debug auth flow",
                        "project": "my-project",
                        "createdAt": 1737000000000,
                        "lastUpdatedAt": 1737007200000,
                    }
                },
            ):
                pattern = re.compile("authentication", re.IGNORECASE)
                hits = bubble.search(pattern, context_lines=1, project_filter=None)
                assert len(hits) >= 1
                assert hits[0].source == "bubble"
                assert hits[0].role == "user"

    def test_search_finds_assistant_text(self, global_db):
        with patch.object(bubble, "GLOBAL_STORAGE", global_db):
            with patch(
                "cursor_history_search.sources.bubble.build_bubble_name_map",
                return_value={
                    "test-composer-001": {
                        "name": "Debug auth flow",
                        "project": "my-project",
                        "createdAt": 1737000000000,
                        "lastUpdatedAt": 1737007200000,
                    }
                },
            ):
                pattern = re.compile("refresh token", re.IGNORECASE)
                hits = bubble.search(pattern, context_lines=1, project_filter=None)
                assert len(hits) >= 1

    def test_project_filter(self, global_db):
        with patch.object(bubble, "GLOBAL_STORAGE", global_db):
            with patch(
                "cursor_history_search.sources.bubble.build_bubble_name_map",
                return_value={
                    "test-composer-001": {
                        "name": "Debug auth flow",
                        "project": "my-project",
                        "createdAt": 1737000000000,
                        "lastUpdatedAt": 1737007200000,
                    }
                },
            ):
                pattern = re.compile("authentication", re.IGNORECASE)
                hits = bubble.search(pattern, context_lines=1, project_filter="other-project")
                assert len(hits) == 0

    def test_no_match(self, global_db):
        with patch.object(bubble, "GLOBAL_STORAGE", global_db):
            with patch(
                "cursor_history_search.sources.bubble.build_bubble_name_map",
                return_value={
                    "test-composer-001": {
                        "name": "Debug auth flow",
                        "project": "my-project",
                        "createdAt": 1737000000000,
                        "lastUpdatedAt": 1737007200000,
                    }
                },
            ):
                pattern = re.compile("zzz_nonexistent_zzz", re.IGNORECASE)
                hits = bubble.search(pattern, context_lines=1, project_filter=None)
                assert len(hits) == 0
