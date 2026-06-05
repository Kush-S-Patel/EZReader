import json
import re
import time
from pathlib import Path

import requests

# ============================================================
# CONFIG
# ============================================================

BASE_URL = "https://bombay.indology.info/mahabharata/text/UD"

OUTPUT_DIR = Path("src/source/mahabharata")
BOOKS_DIR = OUTPUT_DIR / "books"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
BOOKS_DIR.mkdir(parents=True, exist_ok=True)

JSON_FILE = OUTPUT_DIR / "mahabharata_raw.json"
TXT_FILE = OUTPUT_DIR / "mahabharata_raw.txt"

REQUEST_DELAY = 0.25

# ============================================================
# BOOK METADATA
# ============================================================

BOOKS = {
    0: "General Information",
    1: "Adiparvan",
    2: "Sabhaparvan",
    3: "Aranyakaparvan",
    4: "Virataparvan",
    5: "Udyogaparvan",
    6: "Bhishmaparvan",
    7: "Dronaparvan",
    8: "Karnaparvan",
    9: "Shalyaparvan",
    10: "Sauptikaparvan",
    11: "Striparvan",
    12: "Shantiparvan",
    13: "Anushasanaparvan",
    14: "Ashvamedhikaparvan",
    15: "Ashramavasikaparvan",
    16: "Mausalaparvan",
    17: "Mahaprasthanikaparvan",
    18: "Svargarohanaparvan",
}

# ============================================================
# HTTP SESSION
# ============================================================

session = requests.Session()

session.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    )
})

# ============================================================
# DOWNLOAD
# ============================================================

def download_book(book_num: int) -> str:

    url = f"{BASE_URL}/MBh{book_num:02d}.txt"

    print(f"\nDownloading Book {book_num:02d}")
    print(url)

    response = session.get(
        url,
        timeout=120
    )

    response.raise_for_status()

    text = response.text

    raw_path = BOOKS_DIR / f"MBh{book_num:02d}.txt"

    raw_path.write_text(
        text,
        encoding="utf-8"
    )

    print(
        f"Saved raw file: {raw_path}"
    )

    return text

# ============================================================
# PARSER
# ============================================================

def parse_book(book_num: int, raw_text: str):

    verses = []
    metadata = []

    current = None

    for line in raw_text.splitlines():

        line = line.strip()

        if not line:
            continue

        # Preserve metadata
        if line.startswith("%"):
            metadata.append(line)
            continue

        match = re.match(
            r"^(\d{8})([A-Za-z]?)\s+(.*)$",
            line
        )

        if not match:
            continue

        verse_id = match.group(1)
        suffix = match.group(2)
        content = match.group(3)

        # ----------------------------------------------------
        # Speaker lines
        # Example:
        # 01001008  सूत उवाच
        # ----------------------------------------------------

        if suffix == "":

            if current:
                verses.append(current)

            current = {
                "id": verse_id,
                "book": int(verse_id[0:2]),
                "chapter": int(verse_id[2:5]),
                "verse": int(verse_id[5:8]),
                "speaker": content,
                "text": []
            }

        # ----------------------------------------------------
        # Actual verse lines
        # Example:
        # 01001008a ...
        # 01001008c ...
        # ----------------------------------------------------

        else:

            if current is None:

                current = {
                    "id": verse_id,
                    "book": int(verse_id[0:2]),
                    "chapter": int(verse_id[2:5]),
                    "verse": int(verse_id[5:8]),
                    "speaker": None,
                    "text": []
                }

            current["text"].append({
                "pada": suffix,
                "content": content
            })

    if current:
        verses.append(current)

    return {
        "book": book_num,
        "book_name": BOOKS[book_num],
        "metadata": metadata,
        "verse_count": len(verses),
        "verses": verses
    }

# ============================================================
# TXT EXPORT
# ============================================================

def write_book_to_txt(txt_file, book):

    txt_file.write("\n")
    txt_file.write("=" * 100)
    txt_file.write("\n")

    txt_file.write(
        f"BOOK {book['book']:02d}\n"
    )

    txt_file.write(
        f"{book['book_name']}\n"
    )

    txt_file.write(
        f"Verse Count: {book['verse_count']}\n"
    )

    txt_file.write("=" * 100)
    txt_file.write("\n\n")

    for verse in book["verses"]:

        txt_file.write(
            f"{verse['id']}\n"
        )

        if verse["speaker"]:
            txt_file.write(
                f"{verse['speaker']}\n"
            )

        for line in verse["text"]:
            txt_file.write(
                line["content"] + "\n"
            )

        txt_file.write("\n")

# ============================================================
# MAIN
# ============================================================

def main():

    corpus = {
        "title": "Mahabharata",
        "source": "Bombay Critical Edition",
        "language": "Sanskrit",
        "total_books": 19,
        "books": []
    }

    total_verses = 0

    with open(
        TXT_FILE,
        "w",
        encoding="utf-8"
    ) as txt_file:

        for book_num in range(0, 19):

            try:

                raw_text = download_book(
                    book_num
                )

                parsed_book = parse_book(
                    book_num,
                    raw_text
                )

                corpus["books"].append(
                    parsed_book
                )

                total_verses += (
                    parsed_book["verse_count"]
                )

                write_book_to_txt(
                    txt_file,
                    parsed_book
                )

                print(
                    f"Parsed "
                    f"{parsed_book['verse_count']} entries"
                )

                time.sleep(
                    REQUEST_DELAY
                )

            except Exception as e:

                print(
                    f"ERROR Book {book_num:02d}: {e}"
                )

    corpus["total_entries"] = total_verses

    with open(
        JSON_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            corpus,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 100)
    print("COMPLETE")
    print("=" * 100)

    print(
        f"Books Processed: "
        f"{len(corpus['books'])}"
    )

    print(
        f"Total Entries: "
        f"{total_verses:,}"
    )

    print(
        f"TXT Output: "
        f"{TXT_FILE}"
    )

    print(
        f"JSON Output: "
        f"{JSON_FILE}"
    )

    print("=" * 100)

# ============================================================
# ENTRYPOINT
# ============================================================

if __name__ == "__main__":
    main()