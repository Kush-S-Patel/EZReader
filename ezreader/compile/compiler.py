"""Assembles cached chunk results into a finished, modern Mahabharata.

Outputs (under ``build/output/``):

* ``mahabharata_modern.md`` -- the full retelling, organized Book -> Chapter ->
  Scene, with a title page reflecting the audience/style used.
* ``glossary.md`` -- characters (with their epithets) and concepts, so a reader
  can always check "who/what is this?".
* ``relationships.md`` -- the knowledge-graph edge list as a human-readable
  appendix.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from ezreader.config import Settings
from ezreader.models import ChunkResult
from ezreader.storage import GraphStore, KnowledgeStore


class BookCompiler:
    def __init__(self, settings: Settings, store: KnowledgeStore, graph: GraphStore):
        self.settings = settings
        self.store = store
        self.graph = graph

    def compile(self, results: list[ChunkResult]) -> dict[str, Path]:
        out_dir = Path(self.settings.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        book_md = out_dir / "mahabharata_modern.md"
        glossary_md = out_dir / "glossary.md"
        rel_md = out_dir / "relationships.md"

        book_md.write_text(self._render_book(results), encoding="utf-8")
        glossary_md.write_text(self._render_glossary(), encoding="utf-8")
        rel_md.write_text(self._render_relationships(), encoding="utf-8")
        return {"book": book_md, "glossary": glossary_md, "relationships": rel_md}

    # ----------------------------------------------------------- rendering
    def _render_book(self, results: list[ChunkResult]) -> str:
        aud = self.settings.audience
        sty = self.settings.style
        lines: list[str] = []
        lines.append("# The Mahabharata")
        lines.append("### A Modern Retelling")
        lines.append("")
        lines.append(f"*Prepared for the **{aud.name}** audience "
                     f"(reading age {aud.reading_age}, {aud.reading_level}) "
                     f"in the **{sty.name}** voice.*")
        lines.append("")
        lines.append("*Faithfully derived from the Bombay Critical Edition via the "
                     "EZReader knowledge-graph pipeline. Names, relationships, and "
                     "concepts are preserved from the source.*")
        lines.append("")
        lines.append("---")
        lines.append("")

        # group results by book then chapter, in reading order
        by_book: dict[tuple[int, str], list[ChunkResult]] = defaultdict(list)
        for r in results:
            by_book[(r.chunk.book, r.chunk.book_name)].append(r)

        for (book_num, book_name), chunks in sorted(by_book.items()):
            lines.append(f"## Book {book_num}: {book_name}")
            lines.append("")
            by_chapter: dict[int, list[ChunkResult]] = defaultdict(list)
            for r in chunks:
                by_chapter[r.chunk.chapter].append(r)
            for chapter, scenes in sorted(by_chapter.items()):
                lines.append(f"### Chapter {chapter}")
                lines.append("")
                for r in scenes:
                    if not r.translation:
                        continue
                    title = r.translation.scene_title or f"Scene {r.chunk.chunk_id}"
                    lines.append(f"#### {title}")
                    lines.append("")
                    lines.append(r.translation.narrative_translation.strip())
                    lines.append("")
                    if r.validation and not r.validation.passed:
                        notes = "; ".join(r.validation.issues)
                        lines.append(f"> _Editor's note (consistency check): {notes}_")
                        lines.append("")
            lines.append("---")
            lines.append("")
        return "\n".join(lines)

    def _render_glossary(self) -> str:
        lines = ["# Glossary", "", "## Characters & Beings", ""]
        for canonical in sorted(self.store.entities):
            ent = self.store.entities[canonical]
            etype = str(ent.type.value if hasattr(ent.type, "value") else ent.type)
            if etype not in ("character", "divine_being", "location", "kingdom", "weapon"):
                continue
            aliases = ", ".join(sorted(set(ent.aliases))) if ent.aliases else ""
            line = f"- **{canonical}** ({etype})"
            if ent.description:
                line += f" — {ent.description}"
            if aliases:
                line += f"  \n  _Also called:_ {aliases}"
            lines.append(line)
        lines += ["", "## Concepts", ""]
        for label in sorted(self.store.concepts):
            c = self.store.concepts[label]
            line = f"- **{c.concept}**"
            if c.sanskrit:
                line += f" ({c.sanskrit})"
            if c.definition:
                line += f" — {c.definition}"
            if c.related:
                line += f"  \n  _Related:_ {', '.join(c.related)}"
            lines.append(line)
        return "\n".join(lines)

    def _render_relationships(self) -> str:
        lines = ["# Relationship Map (Knowledge Graph)", "",
                 f"_{self.graph.stats()['nodes']} entities, "
                 f"{self.graph.stats()['edges']} relationships._", ""]
        edges = [
            (s, t, data.get("relationship", "related"))
            for s, t, data in self.graph.g.edges(data=True)
        ]
        for s, t, label in sorted(edges):
            lines.append(f"- {s} **{label.replace('_', ' ')}** {t}")
        return "\n".join(lines)
