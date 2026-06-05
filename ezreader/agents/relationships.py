"""Agent 4: Relationship Extraction Agent.

Builds the edges of the knowledge graph between resolved (canonical) entities.

Real mode: LLM reads the passage and asserts only supported relationships.
Mock mode: emits relationships from a small built-in canonical table for any
pair of well-known entities that co-occur in the chunk, so the graph is
non-trivial offline.
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.llm import prompts
from ezreader.models import Chunk, Relationship, ResolvedEntity


# Canonical, source-supported relationships used to seed the graph in mock mode.
KNOWN_RELATIONSHIPS: list[tuple[str, str, str]] = [
    ("Kunti", "Yudhishthira", "mother_of"),
    ("Kunti", "Bhima", "mother_of"),
    ("Kunti", "Arjuna", "mother_of"),
    ("Kunti", "Karna", "mother_of"),
    ("Arjuna", "Yudhishthira", "brother_of"),
    ("Arjuna", "Bhima", "brother_of"),
    ("Arjuna", "Nakula", "brother_of"),
    ("Arjuna", "Sahadeva", "brother_of"),
    ("Krishna", "Arjuna", "advisor_of"),
    ("Krishna", "Arjuna", "charioteer_of"),
    ("Drona", "Arjuna", "teacher_of"),
    ("Drona", "Duryodhana", "teacher_of"),
    ("Bhishma", "Duryodhana", "ally_of"),
    ("Duryodhana", "Karna", "ally_of"),
    ("Dhritarashtra", "Duryodhana", "father_of"),
    ("Gandhari", "Duryodhana", "mother_of"),
    ("Arjuna", "Abhimanyu", "father_of"),
    ("Arjuna", "Draupadi", "husband_of"),
    ("Sanjaya", "Dhritarashtra", "advisor_of"),
    ("Vidura", "Dhritarashtra", "advisor_of"),
]


class RelationshipAgent(BaseAgent):
    name = "relationships"

    def run(self, chunk: Chunk, resolved: list[ResolvedEntity]) -> list[Relationship]:
        if self.mock:
            return self._mock(chunk, resolved)

        entity_names = [e.canonical for e in resolved]
        if len(entity_names) < 2:
            return []
        user = prompts.RELATIONSHIP_USER_TEMPLATE.format(
            entities="\n".join(f"- {n}" for n in entity_names),
            sanskrit=chunk.sanskrit,
        )
        resp = self.llm.complete(
            prompts.RELATIONSHIP_SYSTEM, user,
            model=self.settings.model_extraction,
            temperature=self.settings.temperature_extraction,
            json_mode=True,
        )
        data = resp.json() or {}
        valid = set(entity_names)
        out: list[Relationship] = []
        for r in data.get("relationships", []):
            s, t = r.get("source"), r.get("target")
            if s in valid and t in valid and r.get("relationship"):
                out.append(Relationship(source=s, target=t,
                                        relationship=r["relationship"],
                                        evidence_chunk=chunk.chunk_id))
        return out

    def _mock(self, chunk: Chunk, resolved: list[ResolvedEntity]) -> list[Relationship]:
        present = {e.canonical for e in resolved}
        out: list[Relationship] = []
        for s, t, label in KNOWN_RELATIONSHIPS:
            if s in present and t in present:
                out.append(Relationship(source=s, target=t, relationship=label,
                                        evidence_chunk=chunk.chunk_id))
        return out
