"""Loads the normalized Mahabharata corpus and applies run-scope filtering.

The normalized JSON is large (~22 MB). We load it once and expose it as typed
``Verse`` objects, optionally restricted to a subset of books/chapters so runs
stay cheap during development.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from ezreader.config import RunScope
from ezreader.models import Verse


class Corpus:
    def __init__(self, normalized_json: Path):
        self.path = Path(normalized_json)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.title = data.get("title", "Mahabharata")
        self.source = data.get("source", "")
        self.books = data.get("books", [])

    def book_names(self) -> dict[int, str]:
        return {b["book"]: b["book_name"] for b in self.books}

    def verses(self, scope: RunScope | None = None) -> Iterable[Verse]:
        want_books = set(scope.books) if scope and scope.books else None
        want_chapters = set(scope.chapters) if scope and scope.chapters else None

        for book in self.books:
            if want_books is not None and book["book"] not in want_books:
                continue
            for v in book["verses"]:
                if want_chapters is not None and v["chapter"] not in want_chapters:
                    continue
                yield Verse(
                    id=v["id"],
                    book=v["book"],
                    chapter=v["chapter"],
                    verse=v["verse"],
                    reference=v["reference"],
                    book_name=v.get("book_name", book["book_name"]),
                    speaker=v.get("speaker"),
                    sanskrit=v.get("sanskrit", ""),
                )
