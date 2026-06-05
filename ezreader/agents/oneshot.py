"""OneShot Agent: the entire scene in a SINGLE LLM call.

This is the cheapest path. Instead of sending the (token-heavy) Devanagari
passage twice — once for understanding and once for composition — it sends it
ONCE and asks the model to resolve entities, extract relationships/concepts, and
produce the narrative together. Combined with a low ``reasoning_effort`` and a
``gpt-5-mini`` extraction model, this is dramatically cheaper than the multi-call
paths while preserving canonical names, relationships, and concepts.

Returns the same objects the 2-call fast path returns, so the runner, graph, and
compiler are unchanged.
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.agents.context_builder import SceneContext
from ezreader.llm import prompts
from ezreader.models import Chunk, Concept, Relationship, ResolvedEntity, Translation


class OneShotAgent(BaseAgent):
    name = "oneshot"

    def run(self, chunk: Chunk, recap: str):
        known_names = ", ".join(sorted(self.store.entities.keys())[:300]) or "(none yet)"
        literal_field = (
            ',\n  "literal_translation": "<faithful literal English>"'
            if self.settings.include_literal else ""
        )
        user = prompts.ONESHOT_USER_TEMPLATE.format(
            audience_block=prompts.build_audience_block(self.settings.audience),
            style_block=prompts.build_style_block(self.settings.style),
            known_names=known_names,
            recap=recap or "(this is the opening of the retelling)",
            reference=f"{chunk.book}.{chunk.chapter}",
            speakers=", ".join(chunk.speakers) or "(none marked)",
            sanskrit=chunk.sanskrit,
            literal_field=literal_field,
        )
        resp = self.llm.complete(
            prompts.ONESHOT_SYSTEM, user,
            model=self.settings.model_narrative,
            temperature=self.settings.temperature_narrative,
            reasoning_effort=self.settings.reasoning_effort,
            max_tokens=self.settings.max_output_tokens,
            json_mode=True,
        )
        data = resp.json() or {}

        resolved: dict[str, ResolvedEntity] = {}
        for e in data.get("entities", []):
            canonical = e.get("canonical") or e.get("surface")
            if not canonical:
                continue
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
                concept=c["concept"], sanskrit=c.get("sanskrit", ""),
                definition=c.get("definition", ""), related=c.get("related", []),
            )
            self.store.upsert_concept(concept)
            concepts.append(concept)

        translation = Translation(
            chunk_id=chunk.chunk_id,
            literal_translation=data.get("literal_translation", ""),
            scene_title=data.get("scene_title", ""),
            narrative_translation=data.get("narrative_translation", ""),
        )

        ctx = SceneContext(
            characters=[e.canonical for e in resolved.values()],
            concepts=[{"concept": c.concept, "definition": c.definition} for c in concepts],
            recap=recap,
        )
        return list(resolved.values()), relationships, concepts, translation, ctx
