import json
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ============================================================
# Configuration
# ============================================================

BASE_URL = "https://www.gitasupersite.iitk.ac.in/srimad"

OUTPUT_DIR = Path("src\\source\\gita")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TXT_FILE = OUTPUT_DIR / "bhagavad_gita_sanskrit_raw.txt"
JSON_FILE = OUTPUT_DIR / "bhagavad_gita_sanskrit_raw.json"

REQUEST_DELAY = 0.25

# ============================================================
# Bhagavad Gita Metadata
# ============================================================

VERSE_COUNTS = {
    1: 47,
    2: 72,
    3: 43,
    4: 42,
    5: 29,
    6: 47,
    7: 30,
    8: 28,
    9: 34,
    10: 42,
    11: 55,
    12: 20,
    13: 35,
    14: 27,
    15: 20,
    16: 24,
    17: 28,
    18: 78,
}

CHAPTERS = {
    1: ("अर्जुनविषादयोग", "Arjuna Vishada Yoga", "The Yoga of Arjuna's Despair"),
    2: ("सांख्ययोग", "Sankhya Yoga", "The Yoga of Knowledge"),
    3: ("कर्मयोग", "Karma Yoga", "The Yoga of Action"),
    4: ("ज्ञानकर्मसंन्यासयोग", "Jnana Karma Sannyasa Yoga", "The Yoga of Knowledge and Renunciation"),
    5: ("कर्मसंन्यासयोग", "Karma Sannyasa Yoga", "The Yoga of Renunciation"),
    6: ("आत्मसंयमयोग", "Atma Samyama Yoga", "The Yoga of Meditation"),
    7: ("ज्ञानविज्ञानयोग", "Jnana Vijnana Yoga", "The Yoga of Wisdom and Realization"),
    8: ("अक्षरब्रह्मयोग", "Akshara Brahma Yoga", "The Yoga of the Imperishable Brahman"),
    9: ("राजविद्याराजगुह्ययोग", "Raja Vidya Raja Guhya Yoga", "The Yoga of Royal Knowledge"),
    10: ("विभूतियोग", "Vibhuti Yoga", "The Yoga of Divine Glories"),
    11: ("विश्वरूपदर्शनयोग", "Vishvarupa Darshana Yoga", "The Yoga of the Universal Form"),
    12: ("भक्तियोग", "Bhakti Yoga", "The Yoga of Devotion"),
    13: ("क्षेत्रक्षेत्रज्ञविभागयोग", "Kshetra Kshetrajna Vibhaga Yoga", "Field and Knower"),
    14: ("गुणत्रयविभागयोग", "Gunatraya Vibhaga Yoga", "Three Modes of Nature"),
    15: ("पुरुषोत्तमयोग", "Purushottama Yoga", "The Supreme Divine Person"),
    16: ("दैवासुरसम्पद्विभागयोग", "Daivasura Sampad Vibhaga Yoga", "Divine and Demonic Qualities"),
    17: ("श्रद्धात्रयविभागयोग", "Shraddhatraya Vibhaga Yoga", "Three Types of Faith"),
    18: ("मोक्षसंन्यासयोग", "Moksha Sannyasa Yoga", "Liberation and Renunciation"),
}

# ============================================================
# HTTP Session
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
# Scraper
# ============================================================

def get_verse(chapter: int, verse: int) -> str:
    """
    Retrieve a single Sanskrit verse from Gita Supersite.
    """

    params = {
        "language": "dv",
        "field_chapter_value": chapter,
        "field_nsutra_value": verse,
    }

    response = session.get(
        BASE_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    fonts = soup.find_all("font", attrs={"size": "3px"})

    for font in fonts:
        text = font.get_text("\n", strip=True)

        # All actual verses contain the verse marker
        if "।।" in text:
            return text

    raise RuntimeError(
        f"Verse not found for Chapter {chapter}, Verse {verse}"
    )


# ============================================================
# Main
# ============================================================

def main():

    gita_json = {
        "title": "Bhagavad Gita",
        "language": "Sanskrit",
        "source": "Gita Supersite",
        "total_chapters": 18,
        "total_verses": sum(VERSE_COUNTS.values()),
        "chapters": []
    }

    with open(TXT_FILE, "w", encoding="utf-8") as txt_file:

        for chapter in range(1, 19):

            sanskrit_title, transliteration, english_title = CHAPTERS[chapter]

            print(
                f"\n========== "
                f"Chapter {chapter}: {english_title}"
                f" =========="
            )

            chapter_obj = {
                "chapter": chapter,
                "sanskrit_title": sanskrit_title,
                "transliteration": transliteration,
                "english_title": english_title,
                "verse_count": VERSE_COUNTS[chapter],
                "verses": []
            }

            # ----------------------------------------
            # TXT Chapter Header
            # ----------------------------------------

            txt_file.write("\n")
            txt_file.write("=" * 80 + "\n")
            txt_file.write(f"CHAPTER {chapter}\n")
            txt_file.write(f"{sanskrit_title}\n")
            txt_file.write(f"{transliteration}\n")
            txt_file.write(f"{english_title}\n")
            txt_file.write("=" * 80 + "\n\n")

            # ----------------------------------------
            # Verses
            # ----------------------------------------

            for verse in range(1, VERSE_COUNTS[chapter] + 1):

                print(f"Chapter {chapter} Verse {verse}")

                try:
                    text = get_verse(chapter, verse)

                except Exception as e:
                    print(
                        f"ERROR: Failed to scrape "
                        f"{chapter}.{verse}: {e}"
                    )

                    text = ""

                # ----------------------------
                # JSON
                # ----------------------------

                chapter_obj["verses"].append({
                    "chapter": chapter,
                    "verse": verse,
                    "reference": f"{chapter}.{verse}",
                    "chapter_title_sanskrit": sanskrit_title,
                    "chapter_title_english": english_title,
                    "sanskrit": text,
                    "translation": None,
                    "commentary": None,
                    "concepts": []
                })

                # ----------------------------
                # TXT
                # ----------------------------

                txt_file.write(
                    f"VERSE {chapter}.{verse}\n\n"
                )

                txt_file.write(text)

                txt_file.write("\n\n")
                txt_file.write("-" * 60)
                txt_file.write("\n\n")

                time.sleep(REQUEST_DELAY)

            gita_json["chapters"].append(chapter_obj)

    # ========================================================
    # Save JSON
    # ========================================================

    with open(JSON_FILE, "w", encoding="utf-8") as json_file:
        json.dump(
            gita_json,
            json_file,
            ensure_ascii=False,
            indent=2
        )

    print("\n================================================")
    print(f"TXT saved:  {TXT_FILE}")
    print(f"JSON saved: {JSON_FILE}")
    print("Total verses:", gita_json["total_verses"])
    print("Done.")
    print("================================================")


if __name__ == "__main__":
    main()