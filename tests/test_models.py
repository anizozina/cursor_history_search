"""Tests for SearchHit and ConversationGroup models."""

from datetime import datetime
from unittest.mock import patch

from cursor_history_search.models import ConversationGroup, SearchHit


class TestSearchHitRestorable:
    def test_transcript_source_is_always_restorable(self):
        hit = SearchHit(
            source="transcript-jsonl", project="p", conversation_id="c",
            conversation_name="n", role="user", matched_text="t",
        )
        assert hit.restorable is True

    def test_bubble_source_is_always_restorable(self):
        hit = SearchHit(
            source="bubble", project="p", conversation_id="c",
            conversation_name="n", role="user", matched_text="t",
        )
        assert hit.restorable is True

    def test_workspace_metadata_not_restorable_by_default(self):
        with patch("cursor_history_search.models.get_bubble_composer_ids", return_value=set()):
            with patch("cursor_history_search.models.get_checkpoint_ids", return_value=set()):
                hit = SearchHit(
                    source="workspace-metadata", project="p", conversation_id="unknown-id",
                    conversation_name="n", role="metadata", matched_text="t",
                )
                assert hit.restorable is False

    def test_workspace_metadata_restorable_if_in_bubble_ids(self):
        with patch("cursor_history_search.models.get_bubble_composer_ids", return_value={"cid-1"}):
            hit = SearchHit(
                source="workspace-metadata", project="p", conversation_id="cid-1",
                conversation_name="n", role="metadata", matched_text="t",
            )
            assert hit.restorable is True


class TestConversationGroup:
    def test_restore_source_prefers_bubble(self):
        with patch("cursor_history_search.models.get_bubble_composer_ids", return_value={"cid-1"}):
            with patch("cursor_history_search.models.get_checkpoint_ids", return_value={"cid-1"}):
                group = ConversationGroup(
                    conversation_id="cid-1", conversation_name="n", project="p",
                    source="workspace-metadata", file_path="/f", timestamp=None,
                )
                assert group.restore_source == "bubble"

    def test_restore_source_falls_back_to_checkpoint(self):
        with patch("cursor_history_search.models.get_bubble_composer_ids", return_value=set()):
            with patch("cursor_history_search.models.get_checkpoint_ids", return_value={"cid-2"}):
                group = ConversationGroup(
                    conversation_id="cid-2", conversation_name="n", project="p",
                    source="workspace-metadata", file_path="/f", timestamp=None,
                )
                assert group.restore_source == "checkpoint"

    def test_restore_composer_id_uses_checkpoint_override(self):
        group = ConversationGroup(
            conversation_id="original", conversation_name="n", project="p",
            source="workspace-generation", file_path="/f", timestamp=None,
            checkpoint_composer_id="override-id",
        )
        assert group.restore_composer_id == "override-id"

    def test_hit_count(self):
        group = ConversationGroup(
            conversation_id="c", conversation_name="n", project="p",
            source="bubble", file_path="/f", timestamp=datetime.now(),
        )
        group.hits.append(SearchHit(
            source="bubble", project="p", conversation_id="c",
            conversation_name="n", role="user", matched_text="t",
        ))
        group.hits.append(SearchHit(
            source="bubble", project="p", conversation_id="c",
            conversation_name="n", role="assistant", matched_text="t2",
        ))
        assert group.hit_count == 2
