"""Tests for workspace source."""

import re
from unittest.mock import patch

from cursor_history_search.sources import workspace


class TestSearchWorkspace:
    def test_search_prompts(self, workspace_db):
        ws_parent = workspace_db.parent
        with patch.object(workspace, "WORKSPACE_STORAGE", ws_parent):
            with patch("cursor_history_search.registry.get_checkpoint_ids", return_value=set()):
                pattern = re.compile("authentication", re.IGNORECASE)
                hits = workspace.search(pattern, context_lines=1, project_filter=None)
                prompt_hits = [h for h in hits if h.source == "workspace-prompt"]
                assert len(prompt_hits) >= 1

    def test_search_generations(self, workspace_db):
        ws_parent = workspace_db.parent
        with patch.object(workspace, "WORKSPACE_STORAGE", ws_parent):
            with patch("cursor_history_search.registry.get_checkpoint_ids", return_value=set()):
                pattern = re.compile("JWT", re.IGNORECASE)
                hits = workspace.search(pattern, context_lines=1, project_filter=None)
                gen_hits = [h for h in hits if h.source == "workspace-generation"]
                assert len(gen_hits) >= 1
                assert gen_hits[0].timestamp is not None

    def test_search_metadata(self, workspace_db):
        ws_parent = workspace_db.parent
        with patch.object(workspace, "WORKSPACE_STORAGE", ws_parent):
            with patch("cursor_history_search.registry.get_checkpoint_ids", return_value=set()):
                pattern = re.compile("prisma", re.IGNORECASE)
                hits = workspace.search(pattern, context_lines=1, project_filter=None)
                meta_hits = [h for h in hits if h.source == "workspace-metadata"]
                assert len(meta_hits) >= 1
                assert meta_hits[0].conversation_id == "abc-222"

    def test_project_filter(self, workspace_db):
        ws_parent = workspace_db.parent
        with patch.object(workspace, "WORKSPACE_STORAGE", ws_parent):
            with patch("cursor_history_search.registry.get_checkpoint_ids", return_value=set()):
                pattern = re.compile("authentication", re.IGNORECASE)
                hits = workspace.search(pattern, context_lines=1, project_filter="my-project")
                assert len(hits) >= 1

                hits_filtered = workspace.search(pattern, context_lines=1, project_filter="other-project")
                assert len(hits_filtered) == 0
