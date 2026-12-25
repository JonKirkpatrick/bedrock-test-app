"""API request models for resume selection and matching."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BuildRequest(BaseModel):
    """Selection and output options used to build or save a resume."""

    summary_id: str | None = None
    section_ids: list[str] = Field(default_factory=list)
    entry_ids: list[str] = Field(default_factory=list)
    bullet_ids: list[str] = Field(default_factory=list)
    output_name: str | None = None
    company: str | None = None
    paper_tint: bool = True


class SaveRequest(BuildRequest):
    """Resume build options with an optional saved-artifact filename."""

    filename: str | None = None


class MatchRequest(BaseModel):
    """Job-posting text and result limits for the resume matcher."""

    posting_text: str
    max_entries_per_section: int = Field(default=4, ge=0)
    max_bullets_per_entry: int = Field(default=2, ge=0)


class GapRequest(BaseModel):
    """Job-posting text and extra terms for a resume coverage report."""

    posting_text: str
    extra_terms: list[str] = Field(default_factory=list)
