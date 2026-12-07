# Local Markdown Note & Semantic Search CLI

`note-search` is a command-line tool for indexing local Markdown notes and
finding relevant passages with semantic search. It stores note chunks and their
embeddings in SQLite and uses `fastembed` with the
`sentence-transformers/all-MiniLM-L6-v2` model to compare queries with those
chunks.

## Requirements

- Python 3.11 or newer

## Install

From the project directory:

```bash
python -m pip install .
```

For development, install the project in editable mode:

```bash
python -m pip install -e .
```

The install provides the `notes` command.

## Quick start

Index a folder containing Markdown files:

```bash
notes index ~/Documents/notes
```

Then search the indexed notes:

```bash
notes search "ideas for a weekend project"
```

By default, the SQLite database is stored at `~/.note_search/notes.sqlite3`.
The `fastembed` model is loaded when embeddings are needed; the first run may
take longer while the model is made available.

## Commands

```text
notes index FOLDER [--db PATH] [--json]
notes search QUERY [--top-k N] [--db PATH] [--json]
```

- `index` recursively indexes `.md` files in `FOLDER`. Unchanged files are
  skipped based on their modification time.
- `search` ranks indexed chunks by cosine similarity. It returns up to 10
  results by default.
- `--db` (also `--db-path`) selects the SQLite database. Use the same database
  path when indexing and searching.
- `--json` writes machine-readable output instead of the human-readable
  summary/table.
- `notes --help`, `notes index --help`, and `notes search --help` show command
  help.

See [usage_guide.md](usage_guide.md) for examples, output details, and
troubleshooting.
