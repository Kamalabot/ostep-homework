"""Pydantic request/response models for the OSTEP Unified Studio API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class RunRequest(BaseModel):
    sim_id: str
    args: list[str] = Field(default_factory=list)
    mode: Literal["script", "function", "step"] = "script"


class RefreshTraceRequest(BaseModel):
    sim_id: str
    args: list[str] = Field(default_factory=list)
    generate_html: bool = False


class StoryboardRequest(BaseModel):
    title: str
    peripheral: str
    steps: list[dict[str, Any]] = Field(default_factory=list)
    active_step: int = 0


class DotRenderRequest(BaseModel):
    dot: str

