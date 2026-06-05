"""Configuration loading and run-time settings.

Settings are layered: ``config.yaml`` provides defaults, environment variables
(optionally from a ``.env`` file) override the LLM provider/model choices, and
the CLI overrides scope/audience/style at call time.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # python-dotenv is optional
    pass


REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class AudienceProfile:
    """Who we are writing for. Threaded into the narrative prompts."""

    name: str = "general"
    reading_age: int = 16
    tone: str = "clear and engaging"
    reading_level: str = "grade 9"
    content_sensitivity: str = "keep moral weight; avoid gratuitous detail"

    def as_prompt_block(self) -> str:
        return (
            f"- Audience: {self.name}\n"
            f"- Target reading age: {self.reading_age}\n"
            f"- Reading level: {self.reading_level}\n"
            f"- Desired tone: {self.tone}\n"
            f"- Content sensitivity: {self.content_sensitivity}"
        )


@dataclass
class StyleProfile:
    """Literary 'inspiration' for the storybook voice.

    Inspirations shape cadence and structure only -- never plot or vocabulary.
    """

    name: str = "plain_modern"
    inspirations: list[str] = field(default_factory=list)
    devices: list[str] = field(default_factory=list)
    hard_constraints: list[str] = field(default_factory=list)

    def as_prompt_block(self) -> str:
        insp = "\n".join(f"  * {s}" for s in self.inspirations) or "  * (none)"
        dev = "\n".join(f"  * {d}" for d in self.devices) or "  * (none)"
        con = "\n".join(f"  * {c}" for c in self.hard_constraints) or "  * (none)"
        return (
            f"- Style name: {self.name}\n"
            f"- Borrow CADENCE and STRUCTURE (never plot or proper nouns) from:\n"
            f"{insp}\n"
            f"- Preferred narrative devices:\n{dev}\n"
            f"- Hard constraints:\n{con}"
        )


@dataclass
class RunScope:
    books: list[int] | None = None
    chapters: list[int] | None = None
    resume: bool = True


@dataclass
class Settings:
    raw: dict[str, Any]

    # source / paths
    normalized_json: Path = REPO_ROOT / "src/source/mahabharata/normalized/mahabharata_normalized.json"
    knowledge_dir: Path = REPO_ROOT / "build/knowledge"
    translations_dir: Path = REPO_ROOT / "build/translations"
    output_dir: Path = REPO_ROOT / "build/output"
    graph_file: Path = REPO_ROOT / "build/knowledge/graph.gpickle"
    seed_aliases: Path = REPO_ROOT / "ezreader/data/seed_aliases.json"

    # chunking
    min_words: int = 500
    max_words: int = 1500
    respect_chapter_boundaries: bool = True

    # llm
    provider: str = "mock"
    temperature_extraction: float = 0.0
    temperature_translation: float = 0.2
    temperature_narrative: float = 0.7
    max_retries: int = 3

    # Cost/speed controls.
    # oneshot_mode does the ENTIRE scene (entities + relationships + concepts +
    # translation + narrative) in ONE call, so the Sanskrit is sent only once.
    # fast_mode (the fallback) uses 2 calls; full path uses ~7.
    oneshot_mode: bool = True
    fast_mode: bool = True
    enable_validation: bool = False   # separate audit call; off by default to save tokens
    validate_every: int = 0           # if >0, only validate every Nth scene
    flush_every: int = 10             # persist registry + graph every N scenes

    # GPT-5 reasoning effort. Lower = far cheaper (hidden reasoning tokens are
    # billed). "minimal" for structured extraction, "low" for prose.
    reasoning_effort: str = "low"
    reasoning_effort_extraction: str = "minimal"
    # Hard cap on completion tokens per call (prevents runaway generations).
    max_output_tokens: int = 6000
    # Emit the literal translation too (doubles narrative output tokens). Off by
    # default since the compiled book uses only the narrative.
    include_literal: bool = False

    model_extraction: str = "gpt-5"
    model_translation: str = "gpt-5"
    model_narrative: str = "gpt-5"
    model_audit: str = "gpt-5"

    audience: AudienceProfile = field(default_factory=AudienceProfile)
    style: StyleProfile = field(default_factory=StyleProfile)
    scope: RunScope = field(default_factory=RunScope)

    def ensure_dirs(self) -> None:
        for d in (self.knowledge_dir, self.translations_dir, self.output_dir):
            Path(d).mkdir(parents=True, exist_ok=True)
        Path(self.graph_file).parent.mkdir(parents=True, exist_ok=True)


def _abs(p: str | os.PathLike) -> Path:
    path = Path(p)
    return path if path.is_absolute() else REPO_ROOT / path


def load_settings(config_path: str | os.PathLike | None = None) -> Settings:
    """Load settings from YAML + environment."""

    cfg_file = _abs(config_path) if config_path else REPO_ROOT / "config.yaml"
    raw: dict[str, Any] = {}
    if cfg_file.exists():
        raw = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}

    src = raw.get("source", {})
    paths = raw.get("paths", {})
    chunk = raw.get("chunking", {})
    llm = raw.get("llm", {})
    aud = raw.get("audience", {})
    sty = raw.get("style", {})
    run = raw.get("run", {})

    s = Settings(raw=raw)

    if src.get("normalized_json"):
        s.normalized_json = _abs(src["normalized_json"])
    if paths.get("knowledge_dir"):
        s.knowledge_dir = _abs(paths["knowledge_dir"])
    if paths.get("translations_dir"):
        s.translations_dir = _abs(paths["translations_dir"])
    if paths.get("output_dir"):
        s.output_dir = _abs(paths["output_dir"])
    if paths.get("graph_file"):
        s.graph_file = _abs(paths["graph_file"])
    if paths.get("seed_aliases"):
        s.seed_aliases = _abs(paths["seed_aliases"])

    s.min_words = int(chunk.get("min_words", s.min_words))
    s.max_words = int(chunk.get("max_words", s.max_words))
    s.respect_chapter_boundaries = bool(
        chunk.get("respect_chapter_boundaries", s.respect_chapter_boundaries)
    )

    s.provider = os.getenv("EZREADER_LLM_PROVIDER", llm.get("provider", s.provider))
    s.temperature_extraction = float(llm.get("temperature_extraction", s.temperature_extraction))
    s.temperature_translation = float(llm.get("temperature_translation", s.temperature_translation))
    s.temperature_narrative = float(llm.get("temperature_narrative", s.temperature_narrative))
    s.max_retries = int(llm.get("max_retries", s.max_retries))
    s.oneshot_mode = bool(llm.get("oneshot_mode", s.oneshot_mode))
    s.fast_mode = bool(llm.get("fast_mode", s.fast_mode))
    s.enable_validation = bool(llm.get("enable_validation", s.enable_validation))
    s.validate_every = int(llm.get("validate_every", s.validate_every))
    s.flush_every = int(llm.get("flush_every", s.flush_every))
    s.reasoning_effort = llm.get("reasoning_effort", s.reasoning_effort)
    s.reasoning_effort_extraction = llm.get(
        "reasoning_effort_extraction", s.reasoning_effort_extraction)
    s.max_output_tokens = int(llm.get("max_output_tokens", s.max_output_tokens))
    s.include_literal = bool(llm.get("include_literal", s.include_literal))

    s.model_extraction = os.getenv("EZREADER_MODEL_EXTRACTION", s.model_extraction)
    s.model_translation = os.getenv("EZREADER_MODEL_TRANSLATION", s.model_translation)
    s.model_narrative = os.getenv("EZREADER_MODEL_NARRATIVE", s.model_narrative)
    s.model_audit = os.getenv("EZREADER_MODEL_AUDIT", s.model_audit)

    s.audience = AudienceProfile(
        name=aud.get("name", s.audience.name),
        reading_age=int(aud.get("reading_age", s.audience.reading_age)),
        tone=aud.get("tone", s.audience.tone),
        reading_level=aud.get("reading_level", s.audience.reading_level),
        content_sensitivity=aud.get("content_sensitivity", s.audience.content_sensitivity),
    )

    s.style = StyleProfile(
        name=sty.get("name", s.style.name),
        inspirations=list(sty.get("inspirations", [])),
        devices=list(sty.get("devices", [])),
        hard_constraints=list(sty.get("hard_constraints", [])),
    )

    s.scope = RunScope(
        books=run.get("books"),
        chapters=run.get("chapters"),
        resume=bool(run.get("resume", True)),
    )

    return s
