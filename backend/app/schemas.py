"""Pydantic schemas for PaperCheck Local API."""

from typing import Literal
from pydantic import BaseModel, Field

ChunkStatus = Literal[
    "low_signal",
    "inconclusive",
    "review_recommended",
    "skipped",
]


class ChunkResult(BaseModel):
    id: int
    text: str
    word_count: int
    ai_probability: float | None = Field(
        default=None,
        description="Smoothed AI probability in [0, 1], or null when chunk is skipped (<45 words).",
    )
    status: ChunkStatus
    section: str | None = Field(
        default=None,
        description="Detected section heading if available.",
    )


class AnalyzeResponse(BaseModel):
    filename: str
    device: str
    total_words: int
    analyzed_words: int
    flagged_word_percentage: float
    average_probability: float
    threshold: float = 0.90
    references_stripped: bool = False
    chunks: list[ChunkResult]
    markdown_report: str = ""


class AnalyzeTextRequest(BaseModel):
    text: str = Field(..., min_length=1)
    title: str = Field(default="Pasted Excerpt")
    threshold: float = Field(default=0.90, ge=0.50, le=0.99)
    strip_references: bool = True


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_id: str
    device: str
    error: str | None = None
