"""Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from cbas_linebot.domain.enums import TaskStatus, TaskType


class Customer(BaseModel):
    line_id: str
    cusid: str = ""
    cusname: str = ""
    email: str = ""
    code: str = ""
    bound: bool = False


class Task(BaseModel):
    task_id: int
    line_id: str
    cusid: str | None = None
    task_type: TaskType
    status: TaskStatus
    summary: str = ""
    state: dict[str, Any] = Field(default_factory=dict)
    last_user_text: str = ""
    last_bot_text: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None


class MessageLogRow(BaseModel):
    role: str
    content: str = ""
    tool_name: str | None = None
    tool_args: dict[str, Any] | None = None
    tool_result: dict[str, Any] | None = None
    created_at: datetime | None = None


class CBItem(BaseModel):
    code: str
    name: str = ""
