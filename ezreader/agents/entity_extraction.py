"""Agent 2: Entity Extraction Agent.

Extracts characters, divine beings, locations, kingdoms, weapons, and concepts
from a chunk -- as raw surface forms, without resolving epithets yet.

Real mode: GPT-class model with the EXTRACTION prompt.
Mock mode: scans the Devanagari text for any known alias in the seed/learned
registry. This keeps offline runs meaningful (famous names are still found).
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.llm import prompts
from ezreader.models import Chunk, ChunkExtraction, EntityType


class EntityExtractionAgent(BaseAgent):
    name = "entity_extraction"

    def run(self, chunk: Chunk) -> ChunkExtraction:
        if self.mock:
            return self._mock_extract(chunk)

        user = prompts.EXTRACTION_USER_TEMPLATE.format(
            reference=f"{chunk.book}.{chunk.chapter}",
            speakers=", ".join(chunk.speakers) or "(none marked)",
            sanskrit=chunk.sanskrit,
        )
        resp = self.llm.complete(
            prompts.EXTRACTION_SYSTEM, user,
            model=self.settings.model_extraction,
            temperature=self.settings.temperature_extraction,
            json_mode=True,
        )
        data = resp.json() or {}
        return ChunkExtraction(
            chunk_id=chunk.chunk_id,
            characters=data.get("characters", []),
            divine_beings=data.get("divine_beings", []),
            locations=data.get("locations", []),
            kingdoms=data.get("kingdoms", []),
            weapons=data.get("weapons", []),
            concepts=data.get("concepts", []),
        )

    def _mock_extract(self, chunk: Chunk) -> ChunkExtraction:
        text = chunk.sanskrit
        buckets: dict[EntityType, list[str]] = {
            EntityType.CHARACTER: [],
            EntityType.DIVINE_BEING: [],
            EntityType.LOCATION: [],
            EntityType.KINGDOM: [],
            EntityType.WEAPON: [],
            EntityType.CONCEPT: [],
        }
        seen: set[str] = set()
        # Scan known alias surface forms (longest first to prefer specific forms)
        for surface in sorted(self.store.alias_index, key=len, reverse=True):
            if not surface or surface in seen:
                continue
            # only match Devanagari surface forms against the source text
            if any("\u0900" <= ch <= "\u097f" for ch in surface) and surface in text:
                canonical = self.store.alias_index[surface]
                ent = self.store.entities.get(canonical)
                etype = ent.type if ent else EntityType.OTHER
                etype = etype if isinstance(etype, EntityType) else EntityType(str(etype))
                if etype in buckets:
                    buckets[etype].append(surface)
                    seen.add(surface)
        return ChunkExtraction(
            chunk_id=chunk.chunk_id,
            characters=buckets[EntityType.CHARACTER],
            divine_beings=buckets[EntityType.DIVINE_BEING],
            locations=buckets[EntityType.LOCATION],
            kingdoms=buckets[EntityType.KINGDOM],
            weapons=buckets[EntityType.WEAPON],
            concepts=buckets[EntityType.CONCEPT],
        )
