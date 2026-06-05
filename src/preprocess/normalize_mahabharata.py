import json
from pathlib import Path

# ============================================================
# PATHS
# ============================================================

INPUT_FILE = (
    Path("src/source/mahabharata")
    / "mahabharata_raw.json"
)

OUTPUT_FILE = (
    Path("src/source/mahabharata/normalized")
    / "mahabharata_normalized.json"
)

# ============================================================
# SPEAKER DETECTION
# ============================================================

SPEAKER_MARKERS = [
    "उवाच",
    "अब्रवीत्",
    "प्राह",
    "जगाद",
    "प्रोवाच",
]

def is_speaker_line(text):

    if not text:
        return False

    return any(
        marker in text
        for marker in SPEAKER_MARKERS
    )

# ============================================================
# NORMALIZATION
# ============================================================

def normalize():

    print("Loading raw corpus...")

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        raw = json.load(f)

    normalized = {
        "title": raw["title"],
        "source": raw["source"],
        "language": raw["language"],
        "total_books": raw["total_books"],
        "books": []
    }

    total_verses = 0

    for book in raw["books"]:

        print(
            f"Processing Book "
            f"{book['book']:02d}"
        )

        current_speaker = None

        normalized_book = {
            "book": book["book"],
            "book_name": book["book_name"],
            "verse_count": 0,
            "verses": []
        }

        for entry in book["verses"]:

            speaker = entry.get(
                "speaker"
            )

            if (
                speaker
                and is_speaker_line(
                    speaker
                )
            ):
                current_speaker = speaker

            full_text = "\n".join(
                line["content"]
                for line in entry["text"]
            )

            normalized_entry = {
                "id": entry["id"],

                "book": entry["book"],
                "chapter": entry["chapter"],
                "verse": entry["verse"],

                "reference":
                    f"{entry['book']}."
                    f"{entry['chapter']}."
                    f"{entry['verse']}",

                "book_name":
                    book["book_name"],

                "speaker":
                    current_speaker,

                "sanskrit":
                    full_text,

                # Future AI fields

                "transliteration": None,

                "literal_translation": None,

                "scholarly_translation": None,

                "narrative_translation": None,

                "summary": None,

                "concepts": [],

                "characters": [],

                "locations": [],

                "cross_references": [],

                "metadata": {
                    "source":
                        "Bombay Critical Edition",
                    "normalized": True
                }
            }

            normalized_book[
                "verses"
            ].append(
                normalized_entry
            )

        normalized_book[
            "verse_count"
        ] = len(
            normalized_book["verses"]
        )

        total_verses += (
            normalized_book[
                "verse_count"
            ]
        )

        normalized[
            "books"
        ].append(
            normalized_book
        )

    normalized[
        "total_verses"
    ] = total_verses

    print(
        f"Writing {total_verses:,} "
        f"normalized entries..."
    )

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            normalized,
            f,
            ensure_ascii=False,
            indent=2
        )

    print(
        f"Saved: {OUTPUT_FILE}"
    )

# ============================================================
# ENTRYPOINT
# ============================================================

if __name__ == "__main__":
    normalize()