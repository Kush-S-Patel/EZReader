"""Agent 8: Narrative Rewrite Agent (audience + style aware).

Turns the faithful literal translation into vivid modern prose, tuned to an
``AudienceProfile`` (age / reading level / sensitivity) and a ``StyleProfile``
(literary 'inspiration' for cadence and structure only). This is where the same
knowledge base becomes a children's storybook OR a young-adult novel OR a
faithful adult edition -- just by swapping profiles.
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.agents.context_builder import SceneContext
from ezreader.llm import prompts
from ezreader.models import Chunk, Translation


class NarrativeAgent(BaseAgent):
    name = "narrative"

    def run(self, chunk: Chunk, translation: Translation,
            ctx: SceneContext) -> Translation:
        if self.mock:
            return self._mock(chunk, translation, ctx)

        user = prompts.NARRATIVE_USER_TEMPLATE.format(
            audience_block=prompts.build_audience_block(self.settings.audience),
            style_block=prompts.build_style_block(self.settings.style),
            characters=ctx.characters_block(),
            relationships=ctx.relationships_block(),
            concepts=ctx.concepts_block(),
            recap=ctx.recap or "(this is the opening of the retelling)",
            literal_translation=translation.literal_translation,
        )
        resp = self.llm.complete(
            prompts.NARRATIVE_SYSTEM, user,
            model=self.settings.model_narrative,
            temperature=self.settings.temperature_narrative,
            json_mode=True,
        )
        data = resp.json() or {}
        translation.scene_title = data.get("scene_title", "")
        translation.narrative_translation = data.get("narrative_translation", "")
        return translation

    def _mock(self, chunk: Chunk, translation: Translation,
              ctx: SceneContext) -> Translation:
        aud = self.settings.audience
        sty = self.settings.style
        cast = ", ".join(ctx.characters) or "the assembled court"
        rels = "; ".join(ctx.relationships[:3])
        concept_note = ""
        if ctx.concepts:
            c0 = ctx.concepts[0]
            concept_note = (
                f" Woven through it is the idea of {c0['concept']}"
                + (f" -- {c0['definition']}" if c0.get("definition") else "")
                + "."
            )
        title = f"{chunk.book_name}: Scene {chunk.chapter}.{chunk.chunk_id.split('.')[-1]}"
        body = (
            f"[Modern retelling for the '{aud.name}' audience, in the "
            f"'{sty.name}' voice.]\n\n"
            f"In this scene we meet {cast}. "
            + (f"Remember: {rels}. " if rels else "")
            + f"{concept_note}\n\n"
            f"(Faithful source on record: {translation.literal_translation})\n\n"
            f"Set the provider to OpenAI to generate the full narrative prose "
            f"at reading level '{aud.reading_level}', tone '{aud.tone}'."
        )
        translation.scene_title = title
        translation.narrative_translation = body
        return translation
