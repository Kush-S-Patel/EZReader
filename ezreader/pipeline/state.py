"""Shared per-chunk pipeline state passed between agent nodes."""

from __future__ import annotations

from typing import Optional, TypedDict

from ezreader.agents.context_builder import SceneContext
from ezreader.models import (
    Chunk,
    ChunkExtraction,
    Concept,
    Relationship,
    ResolvedEntity,
    Translation,
    ValidationReport,
)


class ChunkState(TypedDict, total=False):
    chunk: Chunk
    recap: str
    extraction: ChunkExtraction
    resolved: list[ResolvedEntity]
    relationships: list[Relationship]
    concepts: list[Concept]
    context: SceneContext
    translation: Translation
    validation: Optional[ValidationReport]
