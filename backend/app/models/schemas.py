"""Pydantic request/response models matching the CardioReport-Kannada JSON contract."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

EventReviewStatus = Literal[
    "pending",
    "confirmed_for_review",
    "marked_noise",
    "needs_further_review",
]

ReportStatus = Literal[
    "pending_review",
    "edited_by_reviewer",
    "approved",
    "requires_reprocessing",
]


class SelectRecordingRequest(BaseModel):
    recording_id: str = Field(..., min_length=1, max_length=64)


class EventReviewRequest(BaseModel):
    review_status: EventReviewStatus
    reviewer_comment: str = Field(default="", max_length=2000)


class GenerateReportRequest(BaseModel):
    use_llm: bool = False
    force_regenerate: bool = True


class SaveReportRequest(BaseModel):
    english_text: str = Field(..., min_length=1)
    kannada_text: str = Field(..., min_length=1)
    reviewer_comment: str = Field(default="", max_length=2000)


class ReportActionRequest(BaseModel):
    reviewer_comment: str = Field(default="", max_length=2000)


class ValidateReportRequest(BaseModel):
    english_text: str | None = None
    kannada_text: str | None = None


class ApiMessage(BaseModel):
    message: str
    data: dict[str, Any] | None = None
