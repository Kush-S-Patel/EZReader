"""Durable storage for knowledge artifacts and per-chunk results.

Layout under ``build/``::

    knowledge/
        entities.json        # canonical entity registry (the alias map)
        concepts.json        # concept glossary
        relationships.json   # flattened edge list
        graph.gpickle        # NetworkX graph (see graph_store.py)
    translations/
        chunks/<chunk_id>.json   # full ChunkResult cache (enables --resume)
    output/
        ...                  # compiled book (see compile/compiler.py)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from ezreader.models import Concept, ChunkResult, EntityType, ResolvedEntity


# Map common model-invented type labels onto our schema; anything unknown
# (e.g. "Naga", "Rishi", "Tribe") degrades gracefully to OTHER instead of
# crashing the run.
_TYPE_ALIASES = {
    "god": EntityType.DIVINE_BEING,
    "goddess": EntityType.DIVINE_BEING,
    "deity": EntityType.DIVINE_BEING,
    "demon": EntityType.DIVINE_BEING,
    "naga": EntityType.DIVINE_BEING,
    "serpent": EntityType.DIVINE_BEING,
    "sage": EntityType.CHARACTER,
    "rishi": EntityType.CHARACTER,
    "king": EntityType.CHARACTER,
    "person": EntityType.CHARACTER,
    "hero": EntityType.CHARACTER,
    "human": EntityType.CHARACTER,
    "place": EntityType.LOCATION,
    "river": EntityType.LOCATION,
    "forest": EntityType.LOCATION,
    "mountain": EntityType.LOCATION,
    "realm": EntityType.KINGDOM,
    "dynasty": EntityType.KINGDOM,
    "people": EntityType.KINGDOM,
    "tribe": EntityType.KINGDOM,
    "clan": EntityType.KINGDOM,
    "astra": EntityType.WEAPON,
    "idea": EntityType.CONCEPT,
}


def _coerce_type(type_: object) -> EntityType:
    if isinstance(type_, EntityType):
        return type_
    key = str(type_ or "").strip().lower()
    try:
        return EntityType(key)
    except ValueError:
        return _TYPE_ALIASES.get(key, EntityType.OTHER)


class KnowledgeStore:
    def __init__(self, knowledge_dir: Path, translations_dir: Path):
        self.knowledge_dir = Path(knowledge_dir)
        self.translations_dir = Path(translations_dir)
        self.chunks_dir = self.translations_dir / "chunks"
        self.knowledge_dir.mkdir(parents=True, exist_ok=True)
        self.chunks_dir.mkdir(parents=True, exist_ok=True)

        self.entities_file = self.knowledge_dir / "entities.json"
        self.concepts_file = self.knowledge_dir / "concepts.json"
        self.relationships_file = self.knowledge_dir / "relationships.json"

        # canonical -> ResolvedEntity
        self.entities: dict[str, ResolvedEntity] = {}
        # alias surface form -> canonical
        self.alias_index: dict[str, str] = {}
        # canonical concept label -> Concept
        self.concepts: dict[str, Concept] = {}

        self._load()

    # ------------------------------------------------------------------ load
    def _load(self) -> None:
        if self.entities_file.exists():
            data = json.loads(self.entities_file.read_text(encoding="utf-8"))
            for canonical, payload in data.items():
                ent = ResolvedEntity(**payload)
                self.entities[canonical] = ent
                self._index_entity(ent)
        if self.concepts_file.exists():
            data = json.loads(self.concepts_file.read_text(encoding="utf-8"))
            for label, payload in data.items():
                self.concepts[label] = Concept(**payload)

    def _index_entity(self, ent: ResolvedEntity) -> None:
        self.alias_index[ent.canonical] = ent.canonical
        for a in ent.aliases:
            self.alias_index[a] = ent.canonical

    # ------------------------------------------------------------ seed load
    def load_seed(self, seed_path: Path) -> None:
        """Bootstrap the entity/concept registries from the seed dictionary."""
        if not Path(seed_path).exists():
            return
        seed = json.loads(Path(seed_path).read_text(encoding="utf-8"))
        for group in ("characters", "locations"):
            for canonical, payload in seed.get(group, {}).items():
                ent = self.entities.get(canonical) or ResolvedEntity(
                    canonical=canonical,
                    type=payload.get("type", "character"),
                    description=payload.get("description", ""),
                )
                for a in payload.get("aliases", []):
                    ent.add_alias(a)
                self.entities[canonical] = ent
                self._index_entity(ent)
        for label, payload in seed.get("concepts", {}).items():
            if label not in self.concepts:
                self.concepts[label] = Concept(
                    concept=label,
                    sanskrit=(payload.get("aliases") or [""])[0],
                    definition=payload.get("definition", ""),
                )
            # index concept aliases too so resolution can find them
            ent = ResolvedEntity(
                canonical=label, type="concept",
                aliases=payload.get("aliases", []),
                description=payload.get("definition", ""),
            )
            self.entities.setdefault(label, ent)
            self._index_entity(ent)

    # ---------------------------------------------------------- entity ops
    def resolve_surface(self, surface: str) -> Optional[str]:
        return self.alias_index.get(surface)

    def upsert_entity(self, canonical: str, type_: str, aliases: list[str],
                      description: str = "", first_seen_chunk: str | None = None) -> ResolvedEntity:
        ent = self.entities.get(canonical)
        if ent is None:
            ent = ResolvedEntity(
                canonical=canonical, type=_coerce_type(type_), description=description,
                first_seen_chunk=first_seen_chunk,
            )
            self.entities[canonical] = ent
        for a in aliases:
            ent.add_alias(a)
        if description and not ent.description:
            ent.description = description
        self._index_entity(ent)
        return ent

    def upsert_concept(self, concept: Concept) -> None:
        existing = self.concepts.get(concept.concept)
        if existing is None:
            self.concepts[concept.concept] = concept
        else:
            if concept.definition and not existing.definition:
                existing.definition = concept.definition
            for r in concept.related:
                if r not in existing.related:
                    existing.related.append(r)

    def canonical_names(self) -> list[str]:
        return sorted(self.entities.keys())

    def alias_map(self) -> dict[str, str]:
        return dict(self.alias_index)

    # ----------------------------------------------------------- chunk cache
    def chunk_path(self, chunk_id: str) -> Path:
        return self.chunks_dir / f"{chunk_id}.json"

    def has_chunk(self, chunk_id: str) -> bool:
        return self.chunk_path(chunk_id).exists()

    def load_chunk(self, chunk_id: str) -> Optional[ChunkResult]:
        p = self.chunk_path(chunk_id)
        if not p.exists():
            return None
        return ChunkResult.model_validate_json(p.read_text(encoding="utf-8"))

    def save_chunk(self, result: ChunkResult) -> None:
        p = self.chunk_path(result.chunk.chunk_id)
        p.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    def iter_chunk_results(self) -> list[ChunkResult]:
        results: list[ChunkResult] = []
        for p in sorted(self.chunks_dir.glob("*.json")):
            results.append(ChunkResult.model_validate_json(p.read_text(encoding="utf-8")))
        return results

    # --------------------------------------------------------------- persist
    def flush(self) -> None:
        self.entities_file.write_text(
            json.dumps(
                {c: e.model_dump() for c, e in sorted(self.entities.items())},
                ensure_ascii=False, indent=2,
            ),
            encoding="utf-8",
        )
        self.concepts_file.write_text(
            json.dumps(
                {c: v.model_dump() for c, v in sorted(self.concepts.items())},
                ensure_ascii=False, indent=2,
            ),
            encoding="utf-8",
        )
