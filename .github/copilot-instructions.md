# Project: Local Markdown Note & Semantic Search CLI

## Tech Stack
- Python 3.11+, managed via `pyproject.toml` (`[project.scripts]` -> `notes = "note_search.cli:app"`)
- CLI: `typer` (use `typing.Annotated` for arguments/options) + `rich` (`Console`, `Table`, `Progress`)
- Core: `sqlite3` (stdlib), `sentence-transformers` (`all-MiniLM-L6-v2`), `numpy`
- No heavy vector DBs (Chroma, FAISS) or web frameworks.

## Architecture & Decoupling Boundary
```text
src/note_search/
├── __init__.py   # Exports public API: index_folder, search_notes, SearchResult
├── db.py         # Core: SQLite schema, chunk upsert/delete, vector retrieval
├── indexer.py    # Core: Recursive .md walker, heading/paragraph chunker (~300 words), embeddings
├── search.py     # Core: Query embedding, cosine similarity scoring, ranked results
└── cli.py        # Entry point: Typer commands (`index`, `search`) and Rich output
```

## Strict Separation Rules (Core vs. CLI)
- **One-way dependency**: cli.py imports from note_search.{db,indexer,search}. Core modules MUST NEVER import cli.py, typer, or rich.

- **Pure data returns**: Core functions return @dataclass objects (e.g., SearchResult, IndexStats) or dicts—never call print(), rich, or typer.Exit() inside core modules.

- **CLI handles presentation**: cli.py owns argument parsing, --json output flag, error formatting (stderr), and exit codes.

## Coding & Token-Saving Rules
- Write concise, typed functions with short docstrings; skip unnecessary abstractions.

- Edit only the requested file; never rewrite or reformat untouched files.

- Skip unchanged .md files during indexing by comparing os.path.getmtime against stored SQLite timestamps.

- Handle missing DBs, empty folders, and invalid paths cleanly with user-friendly CLI messages.