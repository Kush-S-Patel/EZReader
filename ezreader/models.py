"""Pydantic data models shared across agents.

These are the contracts that flow between agents. Every agent reads and writes
typed objects so the pipeline stays auditable and the knowledge graph stays
consistent.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class EntityType(str, Enum):
    CHARACTER = "character"
    LOCATION = "location"
    KINGDOM = "kingdom"
    WEAPON = "weapon"
    DIVINE_BEING = "divine_being"
    CONCEPT = "concept"
    OTHER = "other"


class Verse(BaseModel):
    """A single normalized verse entry from the corpus."""

    id: str
    book: int
    chapter: int
    verse: int
    reference: str
    book_name: str
    speaker: Optional[str] = None
    sanskrit: str = ""


class Chunk(BaseModel):
    """A scene-sized window of verses handed to the agents as one unit."""

    chunk_id: str
    book: int
    book_name: str
    chapter: int
    verse_start: int
    verse_end: int
    word_count: int
    speakers: list[str] = Field(default_factory=list)
    verses: list[Verse] = Field(default_factory=list)

    @property
    def sanskrit(self) -> str:
        return "\n".join(v.sanskrit for v in self.verses if v.sanskrit)


class EntityMention(BaseModel):
    """A surface form extracted from a chunk before resolution."""

    surface: str
    type: EntityType = EntityType.OTHER


class ChunkExtraction(BaseModel):
    """Raw output of the Entity Extraction Agent for one chunk."""

    chunk_id: str
    characters: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    kingdoms: list[str] = Field(default_factory=list)
    weapons: list[str] = Field(default_factory=list)
    divine_beings: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)

    def all_mentions(self) -> list[EntityMention]:
        out: list[EntityMention] = []
        for s in self.characters:
            out.append(EntityMention(surface=s, type=EntityType.CHARACTER))
        for s in self.locations:
            out.append(EntityMention(surface=s, type=EntityType.LOCATION))
        for s in self.kingdoms:
            out.append(EntityMention(surface=s, type=EntityType.KINGDOM))
        for s in self.weapons:
            out.append(EntityMention(surface=s, type=EntityType.WEAPON))
        for s in self.divine_beings:
            out.append(EntityMention(surface=s, type=EntityType.DIVINE_BEING))
        for s in self.concepts:
            out.append(EntityMention(surface=s, type=EntityType.CONCEPT))
        return out


class ResolvedEntity(BaseModel):
    """A canonical entity: the thing aliases collapse into.

    This is the heart of the project -- ensuring Arjuna, Partha, Dhananjaya and
    Kaunteya are all understood as ONE person.
    """

    canonical: str
    type: EntityType
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    first_seen_chunk: Optional[str] = None

    def add_alias(self, surface: str) -> None:
        if surface and surface not in self.aliases and surface != self.canonical:
            self.aliases.append(surface)


class Relationship(BaseModel):
    source: str  # canonical name
    target: str  # canonical name
    relationship: str  # e.g. "advisor", "brother", "enemy", "teacher"
    evidence_chunk: Optional[str] = None


class Concept(BaseModel):
    concept: str            # canonical English label, e.g. "Dharma"
    sanskrit: str = ""      # e.g. "धर्म"
    definition: str = ""
    related: list[str] = Field(default_factory=list)


class Translation(BaseModel):
    chunk_id: str
    literal_translation: str = ""
    narrative_translation: str = ""
    scene_title: str = ""


class ValidationReport(BaseModel):
    chunk_id: str
    passed: bool = True
    issues: list[str] = Field(default_factory=list)
    unknown_names: list[str] = Field(default_factory=list)


class ChunkResult(BaseModel):
    """Everything produced for a single chunk -- the unit cached to disk."""

    chunk: Chunk
    extraction: Optional[ChunkExtraction] = None
    resolved: list[ResolvedEntity] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    concepts: list[Concept] = Field(default_factory=list)
    translation: Optional[Translation] = None
    validation: Optional[ValidationReport] = None
