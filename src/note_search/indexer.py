from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from .db import get_document_mtime, replace_document


_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")


class Encoder(Protocol):
    def encode(self, sentences: list[str], **kwargs: object) -> object: ...


@dataclass(frozen=True)
class IndexStats:
    files_indexed: int = 0
    files_skipped: int = 0
    chunks_indexed: int = 0


def chunk_markdown(text: str, max_words: int = 300) -> list[str]:
    """Split Markdown into heading-aware chunks of approximately max_words."""
    if max_words < 1:
        raise ValueError("max_words must be at least 1")

    headings: list[tuple[int, str]] = []
    paragraphs: list[tuple[str, str]] = []
    paragraph: list[str] = []

    def flush_paragraph() -> None:
        if paragraph:
            body = "\n".join(paragraph).strip()
            if body:
                context = "\n".join(title for _, title in headings)
                paragraphs.append((context, body))
            paragraph.clear()

    for line in text.splitlines():
        match = _HEADING.match(line)
        if match:
            flush_paragraph()
            level = len(match.group(1))
            headings[:] = [(depth, title) for depth, title in headings if depth < level]
            headings.append((level, line.strip()))
        elif line.strip():
            paragraph.append(line.strip())
        else:
            flush_paragraph()
    flush_paragraph()

    chunks: list[str] = []
    current_context = ""
    current_body: list[str] = []
    current_words = 0

    def flush_chunk() -> None:
        nonlocal current_context, current_words
        if current_body:
            prefix = f"{current_context}\n\n" if current_context else ""
            chunks.append(prefix + "\n\n".join(current_body))
            current_body.clear()
        current_context = ""
        current_words = 0

    for context, body in paragraphs:
        context_words = len(context.split())
        body_words = body.split()
        if context != current_context and current_body:
            flush_chunk()

        capacity = max(1, max_words - context_words)
        if len(body_words) > capacity:
            flush_chunk()
            for start in range(0, len(body_words), capacity):
                piece = " ".join(body_words[start : start + capacity])
                current_context = context
                current_body.append(piece)
                current_words = context_words + len(piece.split())
                flush_chunk()
            continue

        if current_body and current_words + len(body_words) > max_words:
            flush_chunk()
        if not current_body:
            current_context = context
            current_words = context_words
        current_body.append(body)
        current_words += len(body_words)

    flush_chunk()
    return chunks


def _load_encoder() -> Encoder:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer("all-MiniLM-L6-v2")


def index_folder(
    folder: str | Path,
    connection: sqlite3.Connection,
    model: Encoder | None = None,
    *,
    max_words: int = 300,
) -> IndexStats:
    """Index Markdown files below folder, skipping files with unchanged mtimes."""
    root = Path(folder)
    if not root.exists():
        raise FileNotFoundError(f"Folder does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Not a folder: {root}")

    indexed = skipped = chunk_count = 0
    encoder = model
    for file_path in sorted(root.rglob("*.md")):
        stored_path = str(file_path.resolve())
        mtime = os.path.getmtime(file_path)
        if get_document_mtime(connection, stored_path) == mtime:
            skipped += 1
            continue

        chunks = chunk_markdown(file_path.read_text(encoding="utf-8"), max_words)
        embeddings: list[np.ndarray] = []
        if chunks:
            if encoder is None:
                encoder = _load_encoder()
            encoded = np.asarray(
                encoder.encode(chunks, convert_to_numpy=True, show_progress_bar=False),
                dtype=np.float32,
            )
            if encoded.ndim != 2 or encoded.shape[0] != len(chunks):
                raise ValueError("Encoder must return one embedding per chunk")
            embeddings = [encoded[index] for index in range(len(chunks))]

        replace_document(
            connection,
            stored_path,
            mtime,
            list(zip(chunks, embeddings)),
        )
        indexed += 1
        chunk_count += len(chunks)

    return IndexStats(indexed, skipped, chunk_count)
