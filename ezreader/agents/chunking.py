"""Agent 1: Chunking Agent.

Groups verses into scene-sized chunks (target 500-1500 Sanskrit words) without
crossing chapter boundaries, so multi-verse concepts stay intact. This is the
"process Book -> Chapter -> Scene, never verse-by-verse" rule from the design.

This agent is purely deterministic (no LLM needed) -- chunking is a packing
problem, and keeping it rule-based makes the pipeline cheaper and reproducible.
"""

from __future__ import annotations

from ezreader.agents.base import BaseAgent
from ezreader.config import RunScope
from ezreader.corpus import Corpus
from ezreader.models import Chunk, Verse


def _word_count(verses: list[Verse]) -> int:
    return sum(len(v.sanskrit.split()) for v in verses)


class ChunkingAgent(BaseAgent):
    name = "chunking"

    def run(self, corpus: Corpus, scope: RunScope) -> list[Chunk]:
        verses = list(corpus.verses(scope))
        chunks: list[Chunk] = []

        # group by (book, chapter) preserving order
        current_key: tuple | None = None
        buffer: list[Verse] = []

        def flush_chapter(buf: list[Verse]) -> None:
            if not buf:
                return
            chunks.extend(self._pack_chapter(buf))

        for v in verses:
            key = (v.book, v.chapter)
            if key != current_key:
                if self.settings.respect_chapter_boundaries:
                    flush_chapter(buffer)
                    buffer = []
                current_key = key
            buffer.append(v)
        flush_chapter(buffer)
        return chunks

    def _pack_chapter(self, verses: list[Verse]) -> list[Chunk]:
        """Greedily pack one chapter's verses into max_words windows."""
        out: list[Chunk] = []
        window: list[Verse] = []
        part = 1
        for v in verses:
            tentative = window + [v]
            if _word_count(tentative) > self.settings.max_words and window:
                out.append(self._make_chunk(window, part))
                part += 1
                window = [v]
            else:
                window = tentative
        if window:
            out.append(self._make_chunk(window, part))
        return out

    @staticmethod
    def _make_chunk(window: list[Verse], part: int) -> Chunk:
        first = window[0]
        last = window[-1]
        speakers = []
        for v in window:
            if v.speaker and v.speaker not in speakers:
                speakers.append(v.speaker)
        chunk_id = f"{first.book}.{first.chapter}.{part}"
        return Chunk(
            chunk_id=chunk_id,
            book=first.book,
            book_name=first.book_name,
            chapter=first.chapter,
            verse_start=first.verse,
            verse_end=last.verse,
            word_count=_word_count(window),
            speakers=speakers,
            verses=window,
        )
