"""Ready-made audience and style presets.

Selectable from the CLI (``--audience child --style picture_book``). These are
the knobs that let one knowledge base produce very different books. Users can
also fully customize via ``config.yaml`` or individual CLI flags.
"""

from __future__ import annotations

from ezreader.config import AudienceProfile, StyleProfile


AUDIENCE_PRESETS: dict[str, AudienceProfile] = {
    "child": AudienceProfile(
        name="child",
        reading_age=8,
        tone="warm, wondrous, gentle",
        reading_level="grade 3",
        content_sensitivity=(
            "no graphic violence or gore; convey conflict and loss gently; "
            "keep moral lessons clear and hopeful"
        ),
    ),
    "young_adult": AudienceProfile(
        name="young_adult",
        reading_age=14,
        tone="vivid, dramatic, but respectful",
        reading_level="grade 8",
        content_sensitivity="soften graphic violence; keep moral weight and stakes",
    ),
    "adult": AudienceProfile(
        name="adult",
        reading_age=18,
        tone="literary, immersive, dignified",
        reading_level="grade 11",
        content_sensitivity="depict conflict honestly without gratuitous detail",
    ),
    "scholar": AudienceProfile(
        name="scholar",
        reading_age=25,
        tone="precise, restrained, faithful",
        reading_level="college",
        content_sensitivity=(
            "preserve all detail and nuance; prioritize fidelity over comfort"
        ),
    ),
}


STYLE_PRESETS: dict[str, StyleProfile] = {
    "picture_book": StyleProfile(
        name="picture_book",
        inspirations=[
            "Classic illustrated children's mythology (simple, rhythmic narration)",
            "Bedtime-story cadence with repeated, reassuring refrains",
        ],
        devices=[
            "short sentences and short paragraphs",
            "concrete imagery a child can picture",
            "gentle recurring refrains to aid memory",
        ],
        hard_constraints=[
            "Never invent events, characters, or outcomes absent from the source.",
            "Preserve canonical names and relationships exactly as resolved.",
            "Do not import vocabulary or proper nouns from the inspiration sources.",
        ],
    ),
    "mythic_storybook": StyleProfile(
        name="mythic_storybook",
        inspirations=[
            "Rick Riordan's Percy Jackson (accessible mythic voice for younger readers)",
            "Neil Gaiman's Norse Mythology (clear, dramatic retelling of an epic cycle)",
            "R. K. Narayan's The Mahabharata (faithful, dignified Indian retelling)",
        ],
        devices=[
            "short scene-setting paragraphs",
            "concrete sensory detail",
            "dialogue that reveals character",
        ],
        hard_constraints=[
            "Never invent events, characters, or outcomes absent from the source.",
            "Preserve canonical names and relationships exactly as resolved.",
            "Do not import vocabulary or proper nouns from the inspiration sources.",
        ],
    ),
    "literary_epic": StyleProfile(
        name="literary_epic",
        inspirations=[
            "Robert Fagles' translations of Homer (elevated but readable epic register)",
            "Madeline Miller's mythic prose (intimate character interiority)",
        ],
        devices=[
            "measured, flowing sentences",
            "interiority and motivation grounded in the text",
            "evocative but disciplined imagery",
        ],
        hard_constraints=[
            "Never invent events, characters, or outcomes absent from the source.",
            "Preserve canonical names and relationships exactly as resolved.",
            "Do not import vocabulary or proper nouns from the inspiration sources.",
        ],
    ),
    "faithful_plain": StyleProfile(
        name="faithful_plain",
        inspirations=[
            "Clear modern expository prose (no ornamentation)",
        ],
        devices=[
            "plain, direct sentences",
            "minimal embellishment",
        ],
        hard_constraints=[
            "Never invent events, characters, or outcomes absent from the source.",
            "Preserve canonical names and relationships exactly as resolved.",
            "Stay as close to the literal translation as readability allows.",
        ],
    ),
}
