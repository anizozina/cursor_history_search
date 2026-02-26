"""Tests for transcript source."""

import re
from unittest.mock import patch

from cursor_history_search.sources import transcript


class TestSearchTranscripts:
    def test_search_txt_file(self, transcript_dir):
        with patch.object(transcript, "PROJECTS_DIR", transcript_dir):
            pattern = re.compile("authentication", re.IGNORECASE)
            hits = transcript.search(pattern, context_lines=1, project_filter=None)
            assert len(hits) >= 1
            assert any("authentication" in h.matched_text.lower() for h in hits)
            assert hits[0].source == "transcript-txt"

    def test_search_jsonl_file(self, transcript_dir):
        with patch.object(transcript, "PROJECTS_DIR", transcript_dir):
            pattern = re.compile("prisma", re.IGNORECASE)
            hits = transcript.search(pattern, context_lines=1, project_filter=None)
            assert len(hits) >= 1
            assert hits[0].source == "transcript-jsonl"

    def test_project_filter_excludes(self, transcript_dir):
        with patch.object(transcript, "PROJECTS_DIR", transcript_dir):
            pattern = re.compile("authentication", re.IGNORECASE)
            hits = transcript.search(pattern, context_lines=1, project_filter="nonexistent-project")
            assert len(hits) == 0

    def test_context_lines(self, transcript_dir):
        with patch.object(transcript, "PROJECTS_DIR", transcript_dir):
            pattern = re.compile("refresh token", re.IGNORECASE)
            hits = transcript.search(pattern, context_lines=2, project_filter=None)
            if hits:
                assert len(hits[0].context_before) > 0 or len(hits[0].context_after) > 0

    def test_no_match(self, transcript_dir):
        with patch.object(transcript, "PROJECTS_DIR", transcript_dir):
            pattern = re.compile("zzz_nonexistent_zzz", re.IGNORECASE)
            hits = transcript.search(pattern, context_lines=1, project_filter=None)
            assert len(hits) == 0
