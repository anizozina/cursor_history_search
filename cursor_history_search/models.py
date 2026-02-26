"""Data models for search results."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from cursor_history_search.registry import get_bubble_composer_ids, get_checkpoint_ids


@dataclass
class SearchHit:
    source: str
    project: str
    conversation_id: str
    conversation_name: str
    role: str
    matched_text: str
    context_before: list[str] = field(default_factory=list)
    context_after: list[str] = field(default_factory=list)
    timestamp: Optional[datetime] = None
    file_path: str = ""
    checkpoint_composer_id: Optional[str] = None

    @property
    def restorable(self) -> bool:
        if self.source.startswith("transcript-") or self.source in ("checkpoint", "bubble"):
            return True
        if self.checkpoint_composer_id:
            return True
        cid = self.checkpoint_composer_id or self.conversation_id
        return cid in get_bubble_composer_ids() or cid in get_checkpoint_ids()


@dataclass
class ConversationGroup:
    conversation_id: str
    conversation_name: str
    project: str
    source: str
    file_path: str
    timestamp: Optional[datetime]
    hits: list[SearchHit] = field(default_factory=list)
    checkpoint_composer_id: Optional[str] = None

    @property
    def restorable(self) -> bool:
        if self.source.startswith("transcript-") or self.source in ("checkpoint", "bubble"):
            return True
        if self.checkpoint_composer_id:
            return True
        cid = self.checkpoint_composer_id or self.conversation_id
        return cid in get_bubble_composer_ids() or cid in get_checkpoint_ids()

    @property
    def restore_source(self) -> str:
        if self.source.startswith("transcript-"):
            return self.source
        if self.source == "bubble":
            return "bubble"
        if self.source == "checkpoint":
            return "checkpoint"
        cid = self.checkpoint_composer_id or self.conversation_id
        if cid in get_bubble_composer_ids():
            return "bubble"
        if cid in get_checkpoint_ids():
            return "checkpoint"
        return self.source

    @property
    def restore_composer_id(self) -> str:
        return self.checkpoint_composer_id or self.conversation_id

    @property
    def hit_count(self) -> int:
        return len(self.hits)
