import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .config import DB_PATH


def init_db() -> None:
    """Initialize SQLite schema and seed default user profile."""
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS user_profile (
                user_id TEXT PRIMARY KEY,
                cefr_level TEXT NOT NULL DEFAULT 'B1',
                vocab_size INTEGER NOT NULL DEFAULT 5000,
                annotation_density REAL NOT NULL DEFAULT 0.08,
                reading_mode TEXT NOT NULL DEFAULT 'adaptive',
                active_llm_profile TEXT NOT NULL DEFAULT 'local_qwen',
                auto_syntax INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                source_type TEXT NOT NULL, -- txt | epub | pdf | url | arxiv | gutenberg
                source_ref TEXT DEFAULT '',
                domain TEXT DEFAULT 'general',
                total_words INTEGER NOT NULL DEFAULT 0,
                last_paragraph_index INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS paragraphs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                paragraph_index INTEGER NOT NULL,
                chapter_title TEXT DEFAULT '',
                text TEXT NOT NULL,
                word_count INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_paragraphs_doc
                ON paragraphs(document_id, paragraph_index);

            CREATE TABLE IF NOT EXISTS user_vocabulary (
                lemma TEXT PRIMARY KEY,
                mastery INTEGER NOT NULL DEFAULT 0, -- 0:Unknown, 1:Recognized, 2:Learning, 3:Familiar, 4:Mastered
                lookup_count INTEGER NOT NULL DEFAULT 0,
                custom_meaning TEXT DEFAULT '',
                note TEXT DEFAULT '',
                example_sentence TEXT DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS dictionary_entries (
                lemma TEXT PRIMARY KEY,
                phonetic TEXT DEFAULT '',
                pos TEXT DEFAULT '',
                zh_short TEXT NOT NULL,
                zh_detail TEXT DEFAULT '',
                cefr TEXT DEFAULT '',
                source TEXT DEFAULT 'builtin'
            );

            CREATE TABLE IF NOT EXISTS ai_cache (
                cache_key TEXT PRIMARY KEY,
                task TEXT NOT NULL,
                model TEXT NOT NULL,
                response_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS reading_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER,
                words_read INTEGER NOT NULL DEFAULT 0,
                words_looked_up INTEGER NOT NULL DEFAULT 0,
                words_mastered INTEGER NOT NULL DEFAULT 0,
                log_date TEXT NOT NULL DEFAULT (date('now'))
            );

            CREATE TABLE IF NOT EXISTS prediction_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL, -- false_positive | false_negative | escalate_sentence | pulse_too_many | pulse_just_right | pulse_too_hard
                lemma TEXT DEFAULT '',
                document_id INTEGER,
                paragraph_id INTEGER,
                zipf REAL DEFAULT 0.0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS content_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL, -- economics | finance | policy | tech | books | papers
                source_type TEXT NOT NULL, -- rss | arxiv | gutendex
                url_or_query TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO user_profile (user_id, cefr_level, vocab_size, annotation_density, reading_mode, active_llm_profile)
            VALUES ('default', 'B1', 5000, 0.08, 'adaptive', 'local_qwen')
            """
        )
        # Safe migration for existing DBs missing auto_syntax or vocab_offset
        cols = [r[1] for r in conn.execute("PRAGMA table_info(user_profile)").fetchall()]
        if "auto_syntax" not in cols:
            conn.execute("ALTER TABLE user_profile ADD COLUMN auto_syntax INTEGER NOT NULL DEFAULT 0")
        if "vocab_offset" not in cols:
            conn.execute("ALTER TABLE user_profile ADD COLUMN vocab_offset INTEGER NOT NULL DEFAULT 0")
        conn.commit()


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
