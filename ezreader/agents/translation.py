"""Agent 7: Translation Agent (faithful / literal).

Produces a literal English translation that preserves names, relationships, and
concepts. It does NOT modernize or dramatize -- that is the narrative agent's
job. Keeping translation and narration separate is what lets the validator catch
drift later.

Mock mode emits a clearly-labeled placeholder translation that still threads the
resolved canonical names through, so the rest of the pipeline has real entity
signal to work with offline.
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.llm import prompts
from ezreader.models import Chunk, ResolvedEntity, Translation
from ezreader.agents.context_builder import SceneContext


class TranslationAgent(BaseAgent):
    name = "translation"

    def run(self, chunk: Chunk, resolved: list[ResolvedEntity],
            ctx: SceneContext) -> Translation:
        if self.mock:
            return self._mock(chunk, resolved)

        alias_map = {}
        for e in resolved:
            for a in e.aliases:
                alias_map[a] = e.canonical
        concept_glosses = {c["concept"]: c.get("definition", "") for c in ctx.concepts}

        user = prompts.TRANSLATION_USER_TEMPLATE.format(
            alias_map=_fmt_map(alias_map),
            concept_glosses=_fmt_map(concept_glosses),
            reference=f"{chunk.book}.{chunk.chapter}",
            speakers=", ".join(chunk.speakers) or "(none marked)",
            sanskrit=chunk.sanskrit,
        )
        resp = self.llm.complete(
            prompts.TRANSLATION_SYSTEM, user,
            model=self.settings.model_translation,
            temperature=self.settings.temperature_translation,
            json_mode=True,
        )
        data = resp.json() or {}
        return Translation(
            chunk_id=chunk.chunk_id,
            literal_translation=data.get("literal_translation", ""),
        )

    def _mock(self, chunk: Chunk, resolved: list[ResolvedEntity]) -> Translation:
        names = ", ".join(e.canonical for e in resolved) or "no named figures"
        lit = (
            f"[Literal translation placeholder for {chunk.book_name} "
            f"{chunk.book}.{chunk.chapter} (verses {chunk.verse_start}-{chunk.verse_end})]. "
            f"This passage features {names}. "
            f"It contains {len(chunk.verses)} verse-entries totaling "
            f"{chunk.word_count} Sanskrit words. "
            f"(Run with EZREADER_LLM_PROVIDER=openai for a real translation.)"
        )
        return Translation(chunk_id=chunk.chunk_id, literal_translation=lit)


def _fmt_map(m: dict) -> str:
    if not m:
        return "(none)"
    return "\n".join(f"  {k} -> {v}" for k, v in m.items())
