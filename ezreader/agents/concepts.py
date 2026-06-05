"""Agent 5: Concept Extraction Agent.

Defines abstract concepts (dharma, karma, moksha, ...) found in a chunk so the
narrative agent can preserve their meaning for a modern reader.

Real mode: LLM defines each concept.
Mock mode: pulls definitions from the seed concept glossary already loaded into
the store.
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.llm import prompts
from ezreader.models import Chunk, ChunkExtraction, Concept


class ConceptAgent(BaseAgent):
    name = "concepts"

    def run(self, chunk: Chunk, extraction: ChunkExtraction) -> list[Concept]:
        surfaces = list(dict.fromkeys(extraction.concepts))
        if not surfaces:
            return []

        if self.mock:
            return self._mock(surfaces)

        user = prompts.CONCEPT_USER_TEMPLATE.format(
            concepts="\n".join(f"- {c}" for c in surfaces),
            sanskrit=chunk.sanskrit,
        )
        resp = self.llm.complete(
            prompts.CONCEPT_SYSTEM, user,
            model=self.settings.model_extraction,
            temperature=self.settings.temperature_extraction,
            json_mode=True,
        )
        data = resp.json() or {}
        out: list[Concept] = []
        for c in data.get("concepts", []):
            if not c.get("concept"):
                continue
            concept = Concept(
                concept=c["concept"],
                sanskrit=c.get("sanskrit", ""),
                definition=c.get("definition", ""),
                related=c.get("related", []),
            )
            self.store.upsert_concept(concept)
            out.append(concept)
        return out

    def _mock(self, surfaces: list[str]) -> list[Concept]:
        out: list[Concept] = []
        for surface in surfaces:
            canonical = self.store.resolve_surface(surface) or surface
            concept = self.store.concepts.get(canonical)
            if concept is None:
                concept = Concept(concept=canonical, sanskrit=surface,
                                  definition="")
                self.store.upsert_concept(concept)
            out.append(concept)
        return out
