"""Fast-mode Scene Understanding Agent.

Collapses Entity Extraction + Resolution + Relationship + Concept agents into a
SINGLE LLM call. The Sanskrit passage is sent once (instead of ~4 times), which
is where most of the token savings come from. The output is identical in shape
to running the four agents in sequence, so the knowledge graph and downstream
prompts are unaffected.

Used only with a real model. In mock mode (no token cost) the runner uses the
original four-agent path instead.
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.llm import prompts
from ezreader.models import Chunk, Concept, Relationship, ResolvedEntity


class SceneUnderstandingAgent(BaseAgent):
    name = "understanding"

    def run(self, chunk: Chunk) -> tuple[list[ResolvedEntity], list[Relationship], list[Concept]]:
        # Compact known-entity hint: names only (not every alias) to keep the
        # prompt small. The local alias index still does most resolution for free.
        known_names = ", ".join(sorted(self.store.entities.keys())[:300]) or "(none yet)"

        user = prompts.UNDERSTANDING_USER_TEMPLATE.format(
            known_names=known_names,
            reference=f"{chunk.book}.{chunk.chapter}",
            speakers=", ".join(chunk.speakers) or "(none marked)",
            sanskrit=chunk.sanskrit,
        )
        resp = self.llm.complete(
            prompts.UNDERSTANDING_SYSTEM, user,
            model=self.settings.model_extraction,
            temperature=self.settings.temperature_extraction,
            reasoning_effort=self.settings.reasoning_effort_extraction,
            max_tokens=self.settings.max_output_tokens,
            json_mode=True,
        )
        data = resp.json() or {}

        resolved: dict[str, ResolvedEntity] = {}
        for e in data.get("entities", []):
            canonical = e.get("canonical") or e.get("surface")
            if not canonical:
                continue
            # Trust the local index first; it guarantees the famous epithets.
            local = self.store.resolve_surface(e.get("surface", "")) if e.get("surface") else None
            canonical = local or canonical
            ent = self.store.upsert_entity(
                canonical,
                type_=e.get("type", "other"),
                aliases=[e["surface"]] if e.get("surface") else [],
                first_seen_chunk=chunk.chunk_id,
            )
            resolved[canonical] = ent

        valid = set(resolved.keys())
        relationships: list[Relationship] = []
        for r in data.get("relationships", []):
            s, t = r.get("source"), r.get("target")
            if s in valid and t in valid and r.get("relationship"):
                relationships.append(Relationship(
                    source=s, target=t, relationship=r["relationship"],
                    evidence_chunk=chunk.chunk_id,
                ))

        concepts: list[Concept] = []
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
            concepts.append(concept)

        return list(resolved.values()), relationships, concepts
