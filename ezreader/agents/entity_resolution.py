"""Agent 3: Entity Resolution Agent (the critical one).

Collapses surface forms to canonical entities so that
``अर्जुन = पार्थ = धनंजय = कौन्तेय`` is understood as ONE person, "Arjuna".

Strategy:
1. Check the known alias index first (seed + everything learned so far). This is
   deterministic and free, and guarantees the famous cases.
2. Anything still unknown is sent to the resolver model, which proposes a
   canonical name and type. New canonicals/aliases are written back to the
   registry so the system gets smarter as it reads.

In mock mode only step 1 runs; unknown forms are registered as their own
canonical entity (best-effort) so the graph stays populated.
"""

from __future__ import annotations

import json

from ezreader.agents.base import BaseAgent
from ezreader.llm import prompts
from ezreader.models import Chunk, ChunkExtraction, EntityType, ResolvedEntity


class EntityResolutionAgent(BaseAgent):
    name = "entity_resolution"

    def run(self, chunk: Chunk, extraction: ChunkExtraction) -> list[ResolvedEntity]:
        mentions = extraction.all_mentions()
        resolved_canonicals: dict[str, ResolvedEntity] = {}
        unknown: list[tuple[str, EntityType]] = []

        for m in mentions:
            canonical = self.store.resolve_surface(m.surface)
            if canonical:
                ent = self.store.upsert_entity(
                    canonical,
                    type_=str(self.store.entities[canonical].type
                              if canonical in self.store.entities else m.type.value),
                    aliases=[m.surface],
                    first_seen_chunk=chunk.chunk_id,
                )
                resolved_canonicals[canonical] = ent
            else:
                unknown.append((m.surface, m.type))

        if unknown and not self.mock:
            for ent in self._resolve_unknown(chunk, unknown):
                resolved_canonicals[ent.canonical] = ent
        elif unknown and self.mock:
            for surface, mtype in unknown:
                # Best-effort: treat the surface form as its own canonical entity.
                canonical = surface
                ent = self.store.upsert_entity(
                    canonical, type_=mtype.value, aliases=[surface],
                    first_seen_chunk=chunk.chunk_id,
                )
                resolved_canonicals[canonical] = ent

        return list(resolved_canonicals.values())

    def _resolve_unknown(self, chunk: Chunk,
                         unknown: list[tuple[str, EntityType]]) -> list[ResolvedEntity]:
        known = {
            c: e.aliases[:8] for c, e in list(self.store.entities.items())[:400]
        }
        mention_lines = "\n".join(f"- {s}  (guessed type: {t.value})" for s, t in unknown)
        user = prompts.RESOLUTION_USER_TEMPLATE.format(
            known_entities=json.dumps(known, ensure_ascii=False, indent=2),
            mentions=mention_lines,
        )
        resp = self.llm.complete(
            prompts.RESOLUTION_SYSTEM, user,
            model=self.settings.model_extraction,
            temperature=self.settings.temperature_extraction,
            json_mode=True,
        )
        data = resp.json() or {}
        out: list[ResolvedEntity] = []
        for r in data.get("resolutions", []):
            canonical = r.get("canonical") or r.get("surface")
            if not canonical:
                continue
            ent = self.store.upsert_entity(
                canonical,
                type_=r.get("type", "other"),
                aliases=[r.get("surface")] if r.get("surface") else [],
                first_seen_chunk=chunk.chunk_id,
            )
            out.append(ent)
        return out
