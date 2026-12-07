from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class StoredChunk:
    path: str
    chunk_index: int
    content: str
    embedding: np.ndarray


_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    path TEXT PRIMARY KEY,
    mtime REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL REFERENCES documents(path) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding BLOB NOT NULL,
    embedding_dim INTEGER NOT NULL CHECK (embedding_dim > 0),
    UNIQUE (path, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_chunks_path ON chunks(path);
"""


def connect(db_path: str | Path) -> sqlite3.Connection:
    """Open the database and ensure its schema exists."""
    path = str(db_path)
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(_SCHEMA)
    return connection


def get_document_mtime(connection: sqlite3.Connection, path: str) -> float | None:
    """Return the indexed modification time, or None if the document is unknown."""
    row = connection.execute(
        "SELECT mtime FROM documents WHERE path = ?", (path,)
    ).fetchone()
    return None if row is None else float(row["mtime"])


def replace_document(
    connection: sqlite3.Connection,
    path: str,
    mtime: float,
    chunks: Sequence[tuple[str, np.ndarray]],
) -> None:
    """Replace a document's chunks and stored modification time."""
    encoded: list[tuple[int, str, bytes, int]] = []
    for index, (content, embedding) in enumerate(chunks):
        vector = np.asarray(embedding, dtype=np.float32)
        if vector.ndim != 1 or vector.size == 0:
            raise ValueError("Each embedding must be a non-empty 1D vector")
        if not np.isfinite(vector).all():
            raise ValueError("Embeddings must contain only finite values")
        vector = np.ascontiguousarray(vector)
        encoded.append((index, content, vector.tobytes(), int(vector.size)))

    with connection:
        connection.execute(
            """
            INSERT INTO documents (path, mtime) VALUES (?, ?)
            ON CONFLICT(path) DO UPDATE SET mtime = excluded.mtime
            """,
            (path, mtime),
        )
        connection.execute("DELETE FROM chunks WHERE path = ?", (path,))
        connection.executemany(
            """
            INSERT INTO chunks (path, chunk_index, content, embedding, embedding_dim)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (path, index, content, embedding, dimension)
                for index, content, embedding, dimension in encoded
            ],
        )


def delete_document(connection: sqlite3.Connection, path: str) -> None:
    """Delete a document and its chunks."""
    with connection:
        connection.execute("DELETE FROM documents WHERE path = ?", (path,))


def get_chunks(connection: sqlite3.Connection) -> list[StoredChunk]:
    """Return all indexed chunks and their decoded float32 embeddings."""
    rows = connection.execute(
        """
        SELECT path, chunk_index, content, embedding, embedding_dim
        FROM chunks
        ORDER BY path, chunk_index
        """
    ).fetchall()

    chunks: list[StoredChunk] = []
    for row in rows:
        embedding = np.frombuffer(row["embedding"], dtype=np.float32)
        if embedding.size != row["embedding_dim"]:
            raise ValueError(f"Invalid stored embedding for {row['path']!r}")
        chunks.append(
            StoredChunk(
                path=row["path"],
                chunk_index=row["chunk_index"],
                content=row["content"],
                embedding=embedding.copy(),
            )
        )
    return chunks