# EZReader — A Modern, Faithful Mahabharata via Agentic AI + Knowledge Graphs

EZReader recreates the entire **Mahabharata** as a modern, easy-to-read retelling
for English speakers while **preserving characters, entities, relationships, and
original meanings**. It does this with a pipeline of cooperating AI agents backed
by a **knowledge graph**, so the single hardest problem — recognizing that
**Arjuna = Partha = Dhananjaya = Kaunteya is one person** — is solved structurally
rather than left to chance.

The same knowledge base can be rendered for different readers: a children's
picture-book, a young-adult novelization, a literary adult edition, or a faithful
scholarly version — just by switching an **audience** and **style** profile.

---

## Why a knowledge-extraction pipeline (not a tokenizer)

The goal isn't NLP research; it's a faithful modern retelling. The biggest risk
is **entity drift** — the same character appearing under many epithets being
treated as different people across 6,000+ verses and 18 books. So the
architecture front-loads **entity resolution** and **graph-based continuity**.

```
Normalized JSON
   └─> Chunking Agent          (scene-sized windows, never verse-by-verse)
       └─> Entity Extraction   (characters, gods, places, weapons, concepts)
           └─> Entity Resolution  ★ collapses epithets to ONE canonical entity
               └─> Relationship Agent  (builds knowledge-graph edges)
                   └─> Concept Agent    (defines dharma, karma, ...)
                       └─> Context Builder  (pulls graph continuity + recap)
                           └─> Translation Agent   (faithful literal English)
                               └─> Narrative Agent  (audience + style retelling)
                                   └─> Validation Agent  (consistency audit)
                                       └─> Compiler → modern book
```

---

## Project layout

```
ezreader/
  config.py            Settings, AudienceProfile, StyleProfile, RunScope
  profiles.py          Ready-made audience + style presets
  corpus.py            Loads the normalized Mahabharata, applies run scope
  models.py            Pydantic contracts shared between agents
  data/
    seed_aliases.json  Canonical entity dictionary (bootstraps resolution)
  llm/
    client.py          Swappable LLM client (openai | mock/offline)
    prompts.py         All agent prompts (audience + style aware)  ← key file
  storage/
    store.py           Entity/concept registry + per-chunk result cache
    graph_store.py     NetworkX knowledge graph (Neo4j-swappable)
  agents/
    chunking.py            Agent 1
    entity_extraction.py   Agent 2
    entity_resolution.py   Agent 3  ★ the critical one
    relationships.py       Agent 4
    concepts.py            Agent 5
    context_builder.py     Agent 6
    translation.py         Agent 7
    narrative.py           Agent 8
    validation.py          consistency auditor
  pipeline/
    graph.py           LangGraph wiring of the agent nodes
    runner.py          Orchestrator (resumable, rolling recap)
  compile/
    compiler.py        Assembles the final Book / Glossary / Relationship map
  cli.py               Command-line entrypoint

src/                   (existing) scraper, normalizer, and source corpus
build/                 (generated) knowledge graph, caches, compiled book
```

## Quick start

```bash
pip install -r requirements.txt

# 1) Inspect the corpus
python -m ezreader.cli info

# 2) Run the pipeline OFFLINE (no API key needed) on the default small scope,
#    then compile a book. Great for validating the architecture end-to-end.
python -m ezreader.cli run --compile

# 3) See the knowledge graph that was built
python -m ezreader.cli graph
```

Outputs land in `build/output/`:
- `mahabharata_modern.md` — the retelling (Book → Chapter → Scene)
- `glossary.md` — characters (with every epithet) and concepts
- `relationships.md` — the knowledge-graph edge list

### Offline "mock" mode vs. real models

The pipeline runs fully **offline** by default (`provider: mock`). In this mode
agents use deterministic local logic: extraction/resolution rely on the seed
alias dictionary and the learned registry, while translation/narration emit
clearly-labeled placeholders. This proves the **wiring, entity resolution, graph
continuity, caching, and compilation** without spending a cent.

To produce real prose, point it at an OpenAI-compatible model:

```bash
cp .env.example .env          # set OPENAI_API_KEY and EZREADER_LLM_PROVIDER=openai
python -m ezreader.cli run --books 1 --provider openai --compile   # whole of Book 1
```

## Audience & style: one source, many books

Audience controls reading age/level and content sensitivity. Style controls the
literary *voice* — it borrows **cadence and structure only**, never plot or
proper nouns (a hard constraint baked into the prompts).

```bash
# A gentle children's picture-book
python -m ezreader.cli run --audience child  --style picture_book   --compile

# A dramatic young-adult novelization
python -m ezreader.cli run --audience young_adult --style mythic_storybook --compile

# A literary adult edition
python -m ezreader.cli run --audience adult  --style literary_epic   --compile

# A faithful, restrained scholarly rendering
python -m ezreader.cli run --audience scholar --style faithful_plain --compile
```

Presets live in `ezreader/profiles.py`; fine-tune per run with
`--reading-age`, `--reading-level`, `--tone`, or edit `config.yaml`.

The **"inspiration" sources** for the storybook voice (e.g. Riordan, Gaiman,
Narayan) are listed in each style profile and injected into the narrative prompt
as *cadence references only* — the prompt explicitly forbids importing their
words, settings, or names.

## Cost & speed (fast mode)

By default the pipeline runs in **oneshot mode** — the *entire* scene (entities,
resolution, relationships, concepts, translation, and narrative) in a **single**
call, so the token-heavy Devanagari is sent only once:

| | Calls per scene | Sanskrit sent |
|---|---|---|
| Full path (`--no-fast --no-oneshot`) | ~7 | ~4× |
| Fast mode (`--no-oneshot`) | 2 | 1× (twice the call) |
| **Oneshot (default)** | **1** | **1×** |

All modes preserve canonical entities, relationships, and concepts.

**The biggest cost lever is reasoning effort.** GPT-5 spends hidden reasoning
tokens (billed as output); capping them is where most of the savings come from:

- `--reasoning minimal` (or `low`) — set in `config.yaml` as `reasoning_effort`
  / `reasoning_effort_extraction`. Defaults: `low` for prose, `minimal` for
  extraction.
- `--model gpt-5-mini` — or set `EZREADER_MODEL_EXTRACTION=gpt-5-mini` and keep
  `gpt-5` only for the narrative. `gpt-5-nano` is cheaper still.
- `max_output_tokens` — hard cap per call (default 6000) to stop runaway output.
- `include_literal: false` — don't also emit a literal translation (~2× output).
- `--validate` / `enable_validation` — off by default; the audit is an extra call.

A cheap full-corpus configuration:

```bash
python -m ezreader.cli run --all --model gpt-5-mini --reasoning minimal \
    --audience child --style picture_book --compile
```

Changing any of these (mode, model, reasoning) does **not** change scene IDs, so
a run already in progress resumes from where it stopped — finished scenes are
kept.

## Cancelling and resuming safely

Press **Ctrl+C any time** — it's safe:
- Every finished scene is written to `build/translations/chunks/<id>.json` the
  moment it completes.
- The entity registry and knowledge graph are flushed every `flush_every` scenes
  (default 10) and again on interrupt.
- On the next run, finished scenes are skipped and their entities/relationships
  are re-ingested, so the graph and continuity are rebuilt exactly.

Just rerun the same command to continue where you left off. Chunking is
deterministic, so it is never affected by stopping.

## Scaling to the full text

- **Chunking** keeps scenes whole (target 500–1500 Sanskrit words) so multi-verse
  concepts survive — never verse-by-verse.
- **Resume** is on by default: every chunk's full result is cached under
  `build/translations/chunks/`, so long runs can stop and continue.
- **Knowledge graph** persists across runs (`build/knowledge/graph.gpickle`), so
  an entity established in Book 1 is still recognized in Book 12.
- Run incrementally: `--books 1`, then `--books 2`, etc., or `--all` for everything.

## Technology

- **Orchestration:** LangGraph (with an identical sequential fallback)
- **Knowledge graph:** NetworkX (swappable for Neo4j via `NEO4J_*` env vars)
- **Models:** any OpenAI-compatible endpoint (GPT-5 for extraction / translation /
  audit per the reference architecture)
- **Data contracts:** Pydantic v2

## Provenance

Source corpus: Mahabharata, **Bombay Critical Edition** (Devanagari), scraped and
normalized by the scripts under `src/` into
`src/source/mahabharata/normalized/mahabharata_normalized.json`.
EZReader treats that file as read-only input.
```
