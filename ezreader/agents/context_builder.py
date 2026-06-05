"""Agent 6: Context Builder Agent.

Before a chunk is translated/narrated, this agent assembles the running context
from the knowledge graph so the retelling stays consistent across the whole
epic: it answers "who is in this scene, how are they related, what concepts are
in play, and what has happened so far?".

This is what makes Bhishma in book 1 and Bhishma in book 6 the same person.
Deterministic: it reads the graph and the rolling recap; no LLM call required.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ezreader.agents.base import BaseAgent
from ezreader.models import Chunk, Concept, ResolvedEntity


@dataclass
class SceneContext:
    characters: list[str] = field(default_factory=list)
    character_descriptions: dict[str, str] = field(default_factory=dict)
    relationships: list[str] = field(default_factory=list)
    concepts: list[dict] = field(default_factory=list)
    recap: str = ""

    def characters_block(self) -> str:
        lines = []
        for c in self.characters:
            desc = self.character_descriptions.get(c, "")
            lines.append(f"- {c}" + (f": {desc}" if desc else ""))
        return "\n".join(lines) or "- (none identified)"

    def relationships_block(self) -> str:
        return "\n".join(f"- {r}" for r in self.relationships) or "- (none recorded yet)"

    def concepts_block(self) -> str:
        lines = []
        for c in self.concepts:
            gloss = c.get("definition", "")
            lines.append(f"- {c['concept']}" + (f": {gloss}" if gloss else ""))
        return "\n".join(lines) or "- (none)"


class ContextBuilderAgent(BaseAgent):
    name = "context_builder"

    def run(self, chunk: Chunk, resolved: list[ResolvedEntity],
            concepts: list[Concept], recap: str = "") -> SceneContext:
        char_types = {"character", "divine_being"}
        characters = [
            e.canonical for e in resolved
            if str(e.type.value if hasattr(e.type, "value") else e.type) in char_types
        ]

        descriptions = {}
        for c in characters:
            ent = self.store.entities.get(c)
            if ent and ent.description:
                descriptions[c] = ent.description

        rels = self.graph.relationships_among(characters)
        rel_strings = [f"{r.source} {r.relationship.replace('_', ' ')} {r.target}"
                       for r in rels]

        concept_dicts = [
            {"concept": c.concept, "definition": c.definition} for c in concepts
        ]

        return SceneContext(
            characters=characters,
            character_descriptions=descriptions,
            relationships=rel_strings,
            concepts=concept_dicts,
            recap=recap.strip(),
        )
