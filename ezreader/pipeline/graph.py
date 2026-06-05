"""LangGraph wiring of the per-chunk agent pipeline.

This builds the directed graph described in the architecture::

    extract -> resolve -> relationships -> concepts -> context
            -> translate -> narrate -> validate

If LangGraph is not installed, ``build_chunk_graph`` returns ``None`` and the
runner falls back to an equivalent sequential execution. The graph and the
fallback run the SAME agent methods, so behavior is identical either way.
"""

from __future__ import annotations

from typing import Callable, Optional

from ezreader.pipeline.state import ChunkState


def build_chunk_graph(agents: dict) -> Optional[Callable[[ChunkState], ChunkState]]:
    try:
        from langgraph.graph import END, START, StateGraph
    except Exception:
        return None

    g = StateGraph(ChunkState)

    def n_extract(s: ChunkState) -> ChunkState:
        s["extraction"] = agents["extraction"].run(s["chunk"])
        return s

    def n_resolve(s: ChunkState) -> ChunkState:
        s["resolved"] = agents["resolution"].run(s["chunk"], s["extraction"])
        return s

    def n_relationships(s: ChunkState) -> ChunkState:
        rels = agents["relationships"].run(s["chunk"], s["resolved"])
        for e in s["resolved"]:
            agents["graph"].add_entity(e)
        for r in rels:
            agents["graph"].add_relationship(r)
        s["relationships"] = rels
        return s

    def n_concepts(s: ChunkState) -> ChunkState:
        s["concepts"] = agents["concepts"].run(s["chunk"], s["extraction"])
        return s

    def n_context(s: ChunkState) -> ChunkState:
        s["context"] = agents["context"].run(
            s["chunk"], s["resolved"], s["concepts"], s.get("recap", "")
        )
        return s

    def n_translate(s: ChunkState) -> ChunkState:
        s["translation"] = agents["translation"].run(
            s["chunk"], s["resolved"], s["context"]
        )
        return s

    def n_narrate(s: ChunkState) -> ChunkState:
        s["translation"] = agents["narrative"].run(
            s["chunk"], s["translation"], s["context"]
        )
        return s

    def n_validate(s: ChunkState) -> ChunkState:
        s["validation"] = agents["validation"].run(
            s["chunk"], s["translation"], s["context"]
        )
        return s

    g.add_node("extract", n_extract)
    g.add_node("resolve", n_resolve)
    g.add_node("relationships", n_relationships)
    g.add_node("concepts", n_concepts)
    g.add_node("context", n_context)
    g.add_node("translate", n_translate)
    g.add_node("narrate", n_narrate)
    g.add_node("validate", n_validate)

    g.add_edge(START, "extract")
    g.add_edge("extract", "resolve")
    g.add_edge("resolve", "relationships")
    g.add_edge("relationships", "concepts")
    g.add_edge("concepts", "context")
    g.add_edge("context", "translate")
    g.add_edge("translate", "narrate")
    g.add_edge("narrate", "validate")
    g.add_edge("validate", END)

    compiled = g.compile()

    def invoke(state: ChunkState) -> ChunkState:
        return compiled.invoke(state)

    return invoke
