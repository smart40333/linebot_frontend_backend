"""Enums shared across layers."""

from __future__ import annotations

from enum import StrEnum


class TaskType(StrEnum):
    ORDER = "order"
    CREDIT_INQUIRY = "credit_inquiry"
    SETTLEMENT = "settlement"
    FAQ = "faq"
    UNKNOWN = "unknown"


class TaskStatus(StrEnum):
    ACTIVE = "active"
    WAITING_USER = "waiting_user"
    DONE = "done"
    HANDOFF = "handoff"
    CANCELLED = "cancelled"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    SYSTEM = "system"


class RelayCategory(StrEnum):
    SETTLEMENT = "settlement"
    OTHER_HANDOFF = "other_handoff"


class RelayStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
