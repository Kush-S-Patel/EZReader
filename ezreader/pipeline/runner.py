"""End-to-end pipeline runner.

Loads the corpus, chunks it, and runs every chunk through the agent graph,
maintaining a rolling recap so the narrative has continuity. Results are cached
per chunk so runs are resumable. Uses the LangGraph graph when available and an
identical sequential fallback otherwise.
"""

from __future__ import annotations

from typing import Callable, Optional

from ezreader.agents import (
    ChunkingAgent,
    ConceptAgent,
    ContextBuilderAgent,
    EntityExtractionAgent,
    EntityResolutionAgent,
    NarrativeAgent,
    RelationshipAgent,
    TranslationAgent,
    ValidationAgent,
)
from ezreader.agents.compose import ComposeAgent
from ezreader.agents.oneshot import OneShotAgent
from ezreader.agents.understanding import SceneUnderstandingAgent
from ezreader.config import Settings
from ezreader.corpus import Corpus
from ezreader.llm import build_client
from ezreader.models import Chunk, ChunkResult
from ezreader.pipeline.graph import build_chunk_graph
from ezreader.pipeline.state import ChunkState
from ezreader.storage import GraphStore, KnowledgeStore


class Pipeline:
    def __init__(self, settings: Settings):
        self.settings = settings
        settings.ensure_dirs()

        self.llm = build_client(settings)
        self.store = KnowledgeStore(settings.knowledge_dir, settings.translations_dir)
        self.store.load_seed(settings.seed_aliases)
        self.graph = GraphStore(settings.graph_file)

        a = dict(settings=settings, llm=self.llm, store=self.store, graph=self.graph)
        self.chunking = ChunkingAgent(**a)
        self.agents = {
            "extraction": EntityExtractionAgent(**a),
            "resolution": EntityResolutionAgent(**a),
            "relationships": RelationshipAgent(**a),
            "concepts": ConceptAgent(**a),
            "context": ContextBuilderAgent(**a),
            "translation": TranslationAgent(**a),
            "narrative": NarrativeAgent(**a),
            "validation": ValidationAgent(**a),
            "understanding": SceneUnderstandingAgent(**a),
            "compose": ComposeAgent(**a),
            "oneshot": OneShotAgent(**a),
            "graph": self.graph,
        }
        # Cheaper paths only matter against a real model; in mock mode there is no
        # token cost, so we keep the richer per-agent path for demonstration.
        real = not self.llm.is_mock
        self.use_oneshot = settings.oneshot_mode and real      # 1 call / scene
        self.use_fast = (not self.use_oneshot) and settings.fast_mode and real  # 2 calls
        # The LangGraph wiring mirrors the full per-agent path; the cheaper paths
        # run their combined calls directly.
        self._graph_invoke: Optional[Callable[[ChunkState], ChunkState]] = \
            None if (self.use_oneshot or self.use_fast) else build_chunk_graph(self.agents)

    # --------------------------------------------------------------- run
    def run(self, corpus: Corpus, progress: bool = True) -> list[ChunkResult]:
        chunks = self.chunking.run(corpus, self.settings.scope)
        if progress:
            if self.use_oneshot:
                engine = "oneshot (1 call/scene)"
            elif self.use_fast:
                engine = "fast (2 calls/scene)"
            elif self._graph_invoke:
                engine = "LangGraph"
            else:
                engine = "sequential"
            print(f"[chunking] {len(chunks)} chunks ({engine} engine, "
                  f"provider={self.settings.provider})")

        recap = ""
        results: list[ChunkResult] = []
        processed_since_flush = 0
        try:
            for i, chunk in enumerate(chunks, 1):
                if self.settings.scope.resume and self.store.has_chunk(chunk.chunk_id):
                    cached = self.store.load_chunk(chunk.chunk_id)
                    if cached:
                        # Re-ingest into the live registry + graph so continuity
                        # survives even if a previous run was cancelled before
                        # flushing its global state.
                        self._ingest(cached)
                        results.append(cached)
                        recap = self._update_recap(recap, cached)
                        if progress:
                            print(f"  [{i}/{len(chunks)}] {chunk.chunk_id} (cached)", flush=True)
                        continue

                result = self._run_chunk(chunk, recap, scene_index=i)
                self.store.save_chunk(result)
                results.append(result)
                recap = self._update_recap(recap, result)
                processed_since_flush += 1
                if progress:
                    title = result.translation.scene_title if result.translation else ""
                    print(f"  [{i}/{len(chunks)}] {chunk.chunk_id} -> {title}", flush=True)

                if processed_since_flush >= self.settings.flush_every:
                    self._flush()
                    processed_since_flush = 0
        except KeyboardInterrupt:
            # Cancel-safe: every finished scene is already cached on disk; just
            # persist the registry + graph for the work done so far and exit.
            print("\n[interrupted] flushing progress... "
                  "(rerun the same command to resume)")
            self._flush()
            raise
        finally:
            self._flush()

        if progress:
            print(f"[graph] {self.graph.stats()}")
            print(f"[entities] {len(self.store.entities)} canonical, "
                  f"{len(self.store.concepts)} concepts")
        return results

    def _flush(self) -> None:
        self.store.flush()
        self.graph.flush()

    def _ingest(self, result: ChunkResult) -> None:
        """Fold a (cached or fresh) result's entities/relationships into the
        live registry and knowledge graph."""
        for e in result.resolved:
            self.store.upsert_entity(
                e.canonical,
                type_=str(e.type.value if hasattr(e.type, "value") else e.type),
                aliases=e.aliases,
                description=e.description,
            )
            self.graph.add_entity(e)
        for c in result.concepts:
            self.store.upsert_concept(c)
        for r in result.relationships:
            self.graph.add_relationship(r)

    # ----------------------------------------------------------- per chunk
    def _run_chunk(self, chunk: Chunk, recap: str, scene_index: int = 0) -> ChunkResult:
        if self.use_oneshot:
            return self._run_chunk_oneshot(chunk, recap, scene_index)
        if self.use_fast:
            return self._run_chunk_fast(chunk, recap, scene_index)

        state: ChunkState = {"chunk": chunk, "recap": recap}
        if self._graph_invoke is not None:
            state = self._graph_invoke(state)
        else:
            state = self._run_sequential(state)

        return ChunkResult(
            chunk=chunk,
            extraction=state.get("extraction"),
            resolved=state.get("resolved", []),
            relationships=state.get("relationships", []),
            concepts=state.get("concepts", []),
            translation=state.get("translation"),
            validation=state.get("validation"),
        )

    def _run_chunk_oneshot(self, chunk: Chunk, recap: str, scene_index: int) -> ChunkResult:
        """One LLM call does everything for the scene."""
        resolved, relationships, concepts, translation, ctx = \
            self.agents["oneshot"].run(chunk, recap)
        for e in resolved:
            self.graph.add_entity(e)
        for r in relationships:
            self.graph.add_relationship(r)

        validation = None
        if self._should_validate(scene_index):
            # rebuild context with graph relationships for a fair audit
            ctx = self.agents["context"].run(chunk, resolved, concepts, recap)
            validation = self.agents["validation"].run(chunk, translation, ctx)

        return ChunkResult(
            chunk=chunk,
            resolved=resolved,
            relationships=relationships,
            concepts=concepts,
            translation=translation,
            validation=validation,
        )

    def _run_chunk_fast(self, chunk: Chunk, recap: str, scene_index: int) -> ChunkResult:
        """Two LLM calls: one to understand the scene, one to compose it."""
        resolved, relationships, concepts = self.agents["understanding"].run(chunk)
        for e in resolved:
            self.graph.add_entity(e)
        for r in relationships:
            self.graph.add_relationship(r)

        ctx = self.agents["context"].run(chunk, resolved, concepts, recap)
        translation = self.agents["compose"].run(chunk, resolved, ctx)

        validation = None
        if self._should_validate(scene_index):
            validation = self.agents["validation"].run(chunk, translation, ctx)

        return ChunkResult(
            chunk=chunk,
            resolved=resolved,
            relationships=relationships,
            concepts=concepts,
            translation=translation,
            validation=validation,
        )

    def _should_validate(self, scene_index: int) -> bool:
        if not self.settings.enable_validation:
            return False
        if self.settings.validate_every and scene_index:
            return scene_index % self.settings.validate_every == 0
        return True

    def _run_sequential(self, s: ChunkState) -> ChunkState:
        chunk = s["chunk"]
        s["extraction"] = self.agents["extraction"].run(chunk)
        s["resolved"] = self.agents["resolution"].run(chunk, s["extraction"])
        rels = self.agents["relationships"].run(chunk, s["resolved"])
        for e in s["resolved"]:
            self.graph.add_entity(e)
        for r in rels:
            self.graph.add_relationship(r)
        s["relationships"] = rels
        s["concepts"] = self.agents["concepts"].run(chunk, s["extraction"])
        s["context"] = self.agents["context"].run(
            chunk, s["resolved"], s["concepts"], s.get("recap", "")
        )
        s["translation"] = self.agents["translation"].run(
            chunk, s["resolved"], s["context"]
        )
        s["translation"] = self.agents["narrative"].run(
            chunk, s["translation"], s["context"]
        )
        s["validation"] = self.agents["validation"].run(
            chunk, s["translation"], s["context"]
        )
        return s

    @staticmethod
    def _update_recap(recap: str, result: ChunkResult, keep: int = 4) -> str:
        if not result.translation:
            return recap
        title = result.translation.scene_title or result.chunk.chunk_id
        first = (result.translation.narrative_translation or "").strip().split("\n")[0]
        first = first[:240]
        line = f"- {title}: {first}"
        lines = [l for l in recap.split("\n") if l.strip()]
        lines.append(line)
        return "\n".join(lines[-keep:])
