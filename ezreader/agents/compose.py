"""Fast-mode Compose Agent.

Collapses the Translation Agent + Narrative Agent into a SINGLE LLM call that
returns both the faithful literal translation and the audience/style narrative.
The model is instructed to translate first, then retell without contradicting
its own translation -- so fidelity is preserved while halving the calls.

Used only with a real model. In mock mode the runner uses the original
two-agent path instead.
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.agents.context_builder import SceneContext
from ezreader.llm import prompts
from ezreader.models import Chunk, ResolvedEntity, Translation


class ComposeAgent(BaseAgent):
    name = "compose"

    def run(self, chunk: Chunk, resolved: list[ResolvedEntity],
            ctx: SceneContext) -> Translation:
        alias_map = {}
        for e in resolved:
            for a in e.aliases:
                alias_map[a] = e.canonical
        concept_glosses = {c["concept"]: c.get("definition", "") for c in ctx.concepts}

        user = prompts.COMPOSE_USER_TEMPLATE.format(
            audience_block=prompts.build_audience_block(self.settings.audience),
            style_block=prompts.build_style_block(self.settings.style),
            alias_map=_fmt_map(alias_map),
            concept_glosses=_fmt_map(concept_glosses),
            relationships=ctx.relationships_block(),
            recap=ctx.recap or "(this is the opening of the retelling)",
            reference=f"{chunk.book}.{chunk.chapter}",
            speakers=", ".join(chunk.speakers) or "(none marked)",
            sanskrit=chunk.sanskrit,
        )
        resp = self.llm.complete(
            prompts.COMPOSE_SYSTEM, user,
            model=self.settings.model_narrative,
            temperature=self.settings.temperature_narrative,
            reasoning_effort=self.settings.reasoning_effort,
            max_tokens=self.settings.max_output_tokens,
            json_mode=True,
        )
        data = resp.json() or {}
        return Translation(
            chunk_id=chunk.chunk_id,
            literal_translation=data.get("literal_translation", ""),
            scene_title=data.get("scene_title", ""),
            narrative_translation=data.get("narrative_translation", ""),
        )


def _fmt_map(m: dict) -> str:
    if not m:
        return "(none)"
    return "\n".join(f"  {k} -> {v}" for k, v in m.items())
