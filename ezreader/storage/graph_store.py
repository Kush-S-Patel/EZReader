"""Knowledge graph backing store.

Default backend is NetworkX (in-process, persisted as a pickle). A Neo4j backend
can be enabled by setting NEO4J_* env vars; the interface below is intentionally
small so swapping is easy. The graph is what gives the retelling continuity:
when Bhishma appears in book 1 and again in book 6, the Context Builder pulls his
established relationships from here so the narrative stays consistent.
"""

from __future__ import annotations

import pickle
from pathlib import Path

import networkx as nx

from ezreader.models import Relationship, ResolvedEntity


class GraphStore:
    def __init__(self, graph_file: Path):
        self.graph_file = Path(graph_file)
        if self.graph_file.exists():
            with open(self.graph_file, "rb") as f:
                self.g: nx.MultiDiGraph = pickle.load(f)
        else:
            self.g = nx.MultiDiGraph()

    # ----------------------------------------------------------- mutations
    def add_entity(self, ent: ResolvedEntity) -> None:
        self.g.add_node(
            ent.canonical,
            type=str(ent.type.value if hasattr(ent.type, "value") else ent.type),
            aliases=list(ent.aliases),
            description=ent.description,
        )

    def add_relationship(self, rel: Relationship) -> None:
        if rel.source not in self.g:
            self.g.add_node(rel.source, type="unknown", aliases=[], description="")
        if rel.target not in self.g:
            self.g.add_node(rel.target, type="unknown", aliases=[], description="")
        # avoid duplicate identical edges
        for _, _, data in self.g.edges(rel.source, data=True):
            if data.get("relationship") == rel.relationship and \
               self.g.has_edge(rel.source, rel.target):
                # still ensure the specific edge exists below
                break
        if not self._has_edge(rel.source, rel.target, rel.relationship):
            self.g.add_edge(
                rel.source, rel.target,
                relationship=rel.relationship,
                evidence=rel.evidence_chunk,
            )

    def _has_edge(self, s: str, t: str, label: str) -> bool:
        if not self.g.has_edge(s, t):
            return False
        return any(
            d.get("relationship") == label
            for d in self.g.get_edge_data(s, t).values()
        )

    # ------------------------------------------------------------- queries
    def neighbors_of(self, canonical: str) -> list[Relationship]:
        out: list[Relationship] = []
        if canonical not in self.g:
            return out
        for _, tgt, data in self.g.out_edges(canonical, data=True):
            out.append(Relationship(source=canonical, target=tgt,
                                     relationship=data.get("relationship", "related")))
        for src, _, data in self.g.in_edges(canonical, data=True):
            out.append(Relationship(source=src, target=canonical,
                                     relationship=data.get("relationship", "related")))
        return out

    def relationships_among(self, canonicals: list[str]) -> list[Relationship]:
        names = set(canonicals)
        out: list[Relationship] = []
        seen: set[tuple] = set()
        for s, t, data in self.g.edges(data=True):
            if s in names and t in names:
                key = (s, t, data.get("relationship"))
                if key in seen:
                    continue
                seen.add(key)
                out.append(Relationship(source=s, target=t,
                                        relationship=data.get("relationship", "related")))
        return out

    def stats(self) -> dict:
        return {"nodes": self.g.number_of_nodes(), "edges": self.g.number_of_edges()}

    # -------------------------------------------------------------- persist
    def flush(self) -> None:
        self.graph_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.graph_file, "wb") as f:
            pickle.dump(self.g, f)
