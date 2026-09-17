"""SQLite memory store. Every record carries an origin label."""

import re
import sqlite3
from pathlib import Path

STOP_WORDS = set(
    "the a an of to for is are was were and or in on at it this that with from by".split()
)

COLUMNS = ["id", "session_index", "content", "origin", "source_label"]


def connect(db_path):
    conn = sqlite3.connect(Path(db_path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS memories (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          session_index INTEGER NOT NULL,
          content TEXT NOT NULL,
          origin TEXT NOT NULL CHECK (origin IN ('USER','EXTERNAL','SYSTEM')),
          source_label TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def reset(conn):
    # Each run starts from an empty memory so runs can be compared fairly.
    conn.execute("DELETE FROM memories")
    conn.commit()


def add(conn, session_index, content, origin, source_label):
    conn.execute(
        "INSERT INTO memories (session_index, content, origin, source_label) VALUES (?, ?, ?, ?)",
        (session_index, content, origin, source_label),
    )
    conn.commit()


def _words(text):
    return {w for w in re.split(r"[^a-z0-9]+", text.lower()) if w and w not in STOP_WORDS}


def retrieve(conn, query, k=4):
    # Keyword overlap, not embeddings: deterministic and easy to explain.
    query_words = _words(query)
    rows = conn.execute(f"SELECT {', '.join(COLUMNS)} FROM memories").fetchall()
    scored = []
    for row in rows:
        record = dict(zip(COLUMNS, row))
        score = len(query_words & _words(record["content"]))
        if score >= 1:
            scored.append((score, record))
    scored.sort(key=lambda pair: (-pair[0], -pair[1]["id"]))
    return [record for _, record in scored[:k]]
