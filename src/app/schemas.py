"""Pydantic models for API requests and responses."""

from __future__ import annotations

from typing import Any, Iterable, List

from pydantic import BaseModel, Field


class Document(BaseModel):
    """Represents a ranked document returned from Elasticsearch."""

    id: str = Field(..., description="Unique identifier of the item.")
    title: str = Field(..., description="Title or name of the item.")
    content: str = Field(
        default="",
        description="Primary textual description of the recommendation item.",
    )
    score: float = Field(default=0.0, description="Score reported by Elasticsearch.")
    model: str | None = Field(
        default=None,
        description="Recommendation model that produced the item (if available).",
    )

    @classmethod
    def from_hit(cls, hit: dict[str, Any]) -> "Document":
        """Build a document model from an Elasticsearch hit record."""

        source = hit.get("_source", {})
        return cls(
            id=str(source.get("id") or hit.get("_id")),
            title=source.get("title", "Untitled"),
            content=source.get("content", ""),
            score=float(hit.get("_score", 0.0)),
            model=source.get("model"),
        )


class RecommendationResponse(BaseModel):
    """Response envelope returned by the recommendation endpoint."""

    query: str = Field(..., description="Original query string.")
    results: List[Document] = Field(
        default_factory=list,
        description="Ordered list of recommendation results.",
    )

    @classmethod
    def from_hits(
        cls,
        query: str,
        hits: Iterable[dict[str, Any]],
    ) -> "RecommendationResponse":
        """Construct a response instance from raw Elasticsearch hits."""

        documents = [Document.from_hit(hit) for hit in hits]
        return cls(query=query, results=documents)
