import csv
import sqlite3
from pathlib import Path
import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
DB_PATH = ROOT_DIR / "data" / "reading_engine.db"
OLD_ZIP = ROOT_DIR / "data" / "ecdict-stardict-28.zip"
CSV_PATH = ROOT_DIR / "data" / "ecdict.csv"
URL = "https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.csv"


def _make_zh_short(raw_trans: str) -> str:
    first_line = raw_trans.replace("\\n", "\n").splitlines()[0].strip()
    parts = [p.strip() for p in first_line.split("；") if p.strip()]
    if not parts:
        parts = [p.strip() for p in first_line.split(",") if p.strip()]
    return "；".join(parts[:2])[:32]


def main() -> None:
    if OLD_ZIP.exists():
        OLD_ZIP.unlink(missing_ok=True)

    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not CSV_PATH.exists():
        print(f"Downloading {URL} ...")
        with httpx.Client(timeout=180, follow_redirects=True) as client:
            with client.stream("GET", URL) as resp:
                resp.raise_for_status()
                with open(CSV_PATH, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 256):
                        f.write(chunk)
        print(f"Downloaded {CSV_PATH.stat().st_size / 1024 / 1024:.1f} MB.")

    entries: list[tuple[str, str, str, str, str, str]] = []
    with open(CSV_PATH, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            word = (row.get("word") or "").strip().lower()
            trans = (row.get("translation") or "").strip()
            if not word or not trans or not word.isascii() or len(word) > 35:
                continue

            tag = (row.get("tag") or "").strip()
            oxford = (row.get("oxford") or "").strip()
            collins = (row.get("collins") or "").strip()
            bnc = int(row.get("bnc") or 0) if (row.get("bnc") or "").isdigit() else 0
            frq = int(row.get("frq") or 0) if (row.get("frq") or "").isdigit() else 0

            is_core = (
                bool(tag)
                or oxford == "1"
                or (collins.isdigit() and int(collins) > 0)
                or (0 < bnc <= 60000)
                or (0 < frq <= 60000)
            )
            if not is_core:
                continue

            phonetic = (row.get("phonetic") or "").strip()
            if phonetic and not phonetic.startswith("/"):
                phonetic = f"/{phonetic}/"
            pos = (row.get("pos") or "").strip()
            zh_short = _make_zh_short(trans)
            zh_detail = trans.replace("\\n", "\n")
            cefr = ""
            if "zk" in tag or "gk" in tag:
                cefr = "B1"
            elif "cet4" in tag:
                cefr = "B2"
            elif "cet6" in tag or "ielts" in tag or "toefl" in tag:
                cefr = "C1"
            elif "gre" in tag:
                cefr = "C2"
            entries.append((word, phonetic, pos, zh_short, zh_detail, cefr))

    print(f"Inserting {len(entries)} entries into SQLite...")
    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO dictionary_entries (lemma, phonetic, pos, zh_short, zh_detail, cefr, source)
            VALUES (?, ?, ?, ?, ?, ?, 'ecdict')
            """,
            entries,
        )
        total = conn.execute("SELECT COUNT(*) FROM dictionary_entries").fetchone()[0]
    CSV_PATH.unlink(missing_ok=True)
    print(f"Done! Total dictionary_entries in DB: {total}")


if __name__ == "__main__":
    main()
