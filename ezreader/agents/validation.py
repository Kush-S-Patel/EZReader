"""Context Validation Agent (consistency auditor).

Compares the modern narrative against the faithful literal translation and the
canonical entity list, flagging drift: invented events, renamed characters,
contradicted relationships, or lost concepts. Runs after narration; failures can
trigger a regenerate in the pipeline.

Mock mode does a cheap structural check (non-empty output + canonical-name
spot check) so the field is always populated.
"""

from __future__ import annotations

import re

from ezreader.agents.base import BaseAgent
from ezreader.llm import prompts
from ezreader.models import Chunk, Translation, ValidationReport
from ezreader.agents.context_builder import SceneContext


class ValidationAgent(BaseAgent):
    name = "validation"

    def run(self, chunk: Chunk, translation: Translation,
            ctx: SceneContext) -> ValidationReport:
        if self.mock:
            return self._mock(chunk, translation, ctx)

        canonical_names = sorted(self.store.canonical_names())
        user = prompts.VALIDATION_USER_TEMPLATE.format(
            canonical_names=", ".join(canonical_names[:500]),
            concepts=ctx.concepts_block(),
            literal_translation=translation.literal_translation,
            narrative_translation=translation.narrative_translation,
        )
        resp = self.llm.complete(
            prompts.VALIDATION_SYSTEM, user,
            model=self.settings.model_audit,
            temperature=0.0,
            json_mode=True,
        )
        data = resp.json() or {}
        return ValidationReport(
            chunk_id=chunk.chunk_id,
            passed=bool(data.get("passed", True)),
            issues=data.get("issues", []),
            unknown_names=data.get("unknown_names", []),
        )

    def _mock(self, chunk: Chunk, translation: Translation,
              ctx: SceneContext) -> ValidationReport:
        issues: list[str] = []
        if not translation.narrative_translation.strip():
            issues.append("Empty narrative output.")
        # Ensure every canonical character in the scene is mentioned somewhere.
        for c in ctx.characters:
            if c and c not in translation.narrative_translation:
                issues.append(f"Scene character '{c}' not referenced in narrative.")
        return ValidationReport(
            chunk_id=chunk.chunk_id,
            passed=len(issues) == 0,
            issues=issues,
        )
