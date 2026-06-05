"""Command-line interface for the EZReader Mahabharata pipeline.

Examples
--------
Run the default (book 1, chapter 1) in offline mock mode and compile::

    python -m ezreader.cli run --compile

Generate a children's picture-book of the whole first book with a real model::

    EZREADER_LLM_PROVIDER=openai python -m ezreader.cli run \
        --books 1 --audience child --style picture_book --compile

Compile a finished book from whatever is already cached::

    python -m ezreader.cli compile --audience young_adult --style mythic_storybook

Inspect the corpus or the knowledge graph::

    python -m ezreader.cli info
    python -m ezreader.cli graph
"""

from __future__ import annotations

import argparse
import sys

from ezreader.compile import BookCompiler
from ezreader.config import load_settings, Settings
from ezreader.corpus import Corpus
from ezreader.profiles import AUDIENCE_PRESETS, STYLE_PRESETS


def _apply_overrides(settings: Settings, args: argparse.Namespace) -> None:
    if getattr(args, "provider", None):
        settings.provider = args.provider
    if getattr(args, "books", None):
        settings.scope.books = args.books
        # Selecting books without naming chapters means "all chapters in them".
        if getattr(args, "chapters", None) is None:
            settings.scope.chapters = None
    if getattr(args, "chapters", None) is not None:
        settings.scope.chapters = args.chapters or None
    if getattr(args, "all", False):
        settings.scope.books = None
        settings.scope.chapters = None
    if getattr(args, "no_resume", False):
        settings.scope.resume = False
    if getattr(args, "no_fast", False):
        settings.fast_mode = False
    if getattr(args, "no_oneshot", False):
        settings.oneshot_mode = False
    if getattr(args, "validate", False):
        settings.enable_validation = True
    if getattr(args, "reasoning", None):
        settings.reasoning_effort = args.reasoning
        settings.reasoning_effort_extraction = args.reasoning
    if getattr(args, "model", None):
        settings.model_extraction = args.model
        settings.model_translation = args.model
        settings.model_narrative = args.model
        settings.model_audit = args.model

    if getattr(args, "audience", None):
        if args.audience in AUDIENCE_PRESETS:
            settings.audience = AUDIENCE_PRESETS[args.audience]
        else:
            print(f"Unknown audience preset '{args.audience}'. "
                  f"Options: {', '.join(AUDIENCE_PRESETS)}", file=sys.stderr)
    if getattr(args, "reading_age", None) is not None:
        settings.audience.reading_age = args.reading_age
    if getattr(args, "reading_level", None):
        settings.audience.reading_level = args.reading_level
    if getattr(args, "tone", None):
        settings.audience.tone = args.tone

    if getattr(args, "style", None):
        if args.style in STYLE_PRESETS:
            settings.style = STYLE_PRESETS[args.style]
        else:
            print(f"Unknown style preset '{args.style}'. "
                  f"Options: {', '.join(STYLE_PRESETS)}", file=sys.stderr)


def cmd_run(args: argparse.Namespace) -> int:
    from ezreader.pipeline import Pipeline  # lazy: avoids importing langgraph for info/graph

    settings = load_settings(args.config)
    _apply_overrides(settings, args)

    corpus = Corpus(settings.normalized_json)
    pipe = Pipeline(settings)
    results = pipe.run(corpus)

    if args.compile:
        compiler = BookCompiler(settings, pipe.store, pipe.graph)
        outputs = compiler.compile(results)
        print("\nCompiled:")
        for name, path in outputs.items():
            print(f"  {name}: {path}")
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    from ezreader.storage import GraphStore, KnowledgeStore

    settings = load_settings(args.config)
    _apply_overrides(settings, args)
    settings.ensure_dirs()

    store = KnowledgeStore(settings.knowledge_dir, settings.translations_dir)
    store.load_seed(settings.seed_aliases)
    graph = GraphStore(settings.graph_file)

    results = store.iter_chunk_results()
    if not results:
        print("No cached chunk results found. Run `ezreader run` first.", file=sys.stderr)
        return 1

    compiler = BookCompiler(settings, store, graph)
    outputs = compiler.compile(results)
    print("Compiled:")
    for name, path in outputs.items():
        print(f"  {name}: {path}")
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    settings = load_settings(args.config)
    corpus = Corpus(settings.normalized_json)
    print(f"Title : {corpus.title}")
    print(f"Source: {corpus.source}")
    print(f"Books : {len(corpus.books)}")
    for b in corpus.books:
        print(f"  Book {b['book']:>2}: {b['book_name']:<22} {b['verse_count']} entries")
    return 0


def cmd_graph(args: argparse.Namespace) -> int:
    from ezreader.storage import GraphStore

    settings = load_settings(args.config)
    graph = GraphStore(settings.graph_file)
    stats = graph.stats()
    print(f"Knowledge graph: {stats['nodes']} entities, {stats['edges']} relationships")
    edges = list(graph.g.edges(data=True))
    for s, t, data in edges[:40]:
        print(f"  {s} --{data.get('relationship', 'related')}--> {t}")
    if len(edges) > 40:
        print(f"  ... and {len(edges) - 40} more")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ezreader",
        description="Agentic pipeline that recreates the Mahabharata as a modern, "
                    "faithful, audience-aware retelling using a knowledge graph.",
    )
    p.add_argument("--config", default=None, help="Path to config.yaml")
    sub = p.add_subparsers(dest="command", required=True)

    def add_scope(sp):
        sp.add_argument("--books", type=int, nargs="*", help="Books to process (e.g. 1 2)")
        sp.add_argument("--chapters", type=int, nargs="*", help="Chapters to process")
        sp.add_argument("--all", action="store_true", help="Process the entire corpus")
        sp.add_argument("--provider", choices=["mock", "openai"], help="Override LLM provider")
        sp.add_argument("--no-resume", action="store_true", help="Ignore cached chunks")
        sp.add_argument("--no-oneshot", action="store_true",
                        help="Disable oneshot mode (1 call/scene); fall back to fast (2 calls)")
        sp.add_argument("--no-fast", action="store_true",
                        help="Disable fast mode (use the full ~7-call-per-scene path)")
        sp.add_argument("--validate", action="store_true",
                        help="Run the separate consistency-audit call per scene")
        sp.add_argument("--reasoning", choices=["minimal", "low", "medium", "high"],
                        help="GPT-5 reasoning effort (lower = cheaper). Biggest cost lever.")
        sp.add_argument("--model", help="Override the model for all roles (e.g. gpt-5-mini)")

    def add_profile(sp):
        sp.add_argument("--audience", choices=list(AUDIENCE_PRESETS),
                        help="Audience preset")
        sp.add_argument("--style", choices=list(STYLE_PRESETS), help="Style preset")
        sp.add_argument("--reading-age", type=int, dest="reading_age")
        sp.add_argument("--reading-level", dest="reading_level")
        sp.add_argument("--tone")

    run = sub.add_parser("run", help="Run the agent pipeline")
    add_scope(run)
    add_profile(run)
    run.add_argument("--compile", action="store_true", help="Compile the book after running")
    run.set_defaults(func=cmd_run)

    comp = sub.add_parser("compile", help="Compile the book from cached results")
    add_profile(comp)
    comp.set_defaults(func=cmd_compile)

    info = sub.add_parser("info", help="Show corpus statistics")
    info.set_defaults(func=cmd_info)

    gr = sub.add_parser("graph", help="Show knowledge-graph statistics")
    gr.set_defaults(func=cmd_graph)

    return p


def _force_utf8_stdio() -> None:
    """Windows consoles default to cp1252, which cannot encode transliterated
    names (e.g. 'ā', Devanagari) and would crash on print. Switch stdout/stderr
    to UTF-8 and never let an unencodable character abort a run."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
