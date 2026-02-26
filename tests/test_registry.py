"""Tests for registry (lazy ID set management)."""

import json
import sqlite3
from unittest.mock import patch

from cursor_history_search import registry


class TestRegistry:
    def setup_method(self):
        registry.reset()

    def test_get_bubble_composer_ids(self, global_db):
        with patch.object(registry, "GLOBAL_STORAGE", global_db):
            ids = registry.get_bubble_composer_ids()
            assert "test-composer-001" in ids

    def test_get_bubble_ids_cached(self, global_db):
        with patch.object(registry, "GLOBAL_STORAGE", global_db):
            ids1 = registry.get_bubble_composer_ids()
            ids2 = registry.get_bubble_composer_ids()
            assert ids1 is ids2

    def test_reset_clears_cache(self, global_db):
        with patch.object(registry, "GLOBAL_STORAGE", global_db):
            registry.get_bubble_composer_ids()
            registry.reset()
            assert registry._bubble_composer_ids is None

    def test_checkpoint_ids_empty_when_no_checkpoints(self, global_db):
        with patch.object(registry, "GLOBAL_STORAGE", global_db):
            ids = registry.get_checkpoint_ids()
            assert len(ids) == 0

    def test_missing_db_returns_empty(self, tmp_path):
        fake_path = tmp_path / "nonexistent.vscdb"
        with patch.object(registry, "GLOBAL_STORAGE", fake_path):
            assert registry.get_bubble_composer_ids() == set()
            registry.reset()
            assert registry.get_checkpoint_ids() == set()
