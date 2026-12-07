# Usage Guide

This guide covers installing and using `note-search` to index local Markdown
notes and search their contents by meaning.

## Install

Use Python 3.11 or newer. From the project directory, install the package:

```bash
python -m pip install .
```

To work from a development checkout and have changes picked up without
reinstalling:

```bash
python -m pip install -e .
```

Both install the `notes` command. The first indexing or search operation that
needs embeddings loads the `fastembed` model
`sentence-transformers/all-MiniLM-L6-v2`, which may make the first such
operation take longer.

## Choose a database

If you omit `--db`, the tool uses:

```text
~/.note_search/notes.sqlite3
```

The parent directory is created as needed. To use another database, pass the
same `--db` path to both `index` and `search`:

```bash
notes index ~/Documents/notes --db ~/Documents/notes-index.sqlite3
notes search "project planning" --db ~/Documents/notes-index.sqlite3
```

`--db-path` is an alias for `--db`.

## Index notes

Index every `.md` file beneath a folder, including its subfolders:

```bash
notes index ~/Documents/notes
```

The indexer splits Markdown into heading-aware chunks of approximately 300
words. Heading text is included with its paragraphs to preserve context. A
subsequent run skips files whose modification times have not changed:

```text
Indexed 4 file(s), skipped 12 unchanged, stored 19 chunk(s).
```

If there are no Markdown files to process, the command reports that no files
were found. Changed files are re-indexed. Files removed from the source folder
are not automatically removed from the database.

## Search

Search using a phrase or question:

```bash
notes search "how do I rotate application logs"
```

By default, the 10 most semantically similar chunks are shown in a table with
their source path, chunk number, similarity score, and content. To change the
maximum number of results:

```bash
notes search "application logs" --top-k 5
```

Use `--top-k 0` to return no results. A search against a database with no
indexed chunks reports that no matching notes were found. If the database file
does not exist, index a folder first.

## JSON output

Add `--json` to either command for machine-readable output:

```bash
notes index ~/Documents/notes --json
notes search "project planning" --json
```

Index output is an object containing `files_indexed`, `files_skipped`, and
`chunks_indexed`. Search output is an array of result objects with `path`,
`chunk_index`, `content`, and `score` fields. Errors are written to standard
error; in JSON mode, they are encoded as an object with an `error` field. A
command that encounters an error exits with status 1.

## Help

Use Typer's built-in help to see available arguments and options:

```bash
notes --help
notes index --help
notes search --help
```

## Troubleshooting

- **`notes: command not found`:** confirm the package installed successfully
  and that your Python environment's scripts directory is on `PATH`.
- **Database not found during search:** run `notes index FOLDER` first, or
  check that `--db` points to the same database used for indexing.
- **Invalid folder:** verify the index argument exists and is a directory.
- **No matching notes:** ensure the folder contains `.md` files, index it, and
  run the search against that same database.
- **Unexpectedly skipped files:** indexing uses file modification times to
  detect unchanged files. Make sure the file's modification time changes when
  its contents are updated.
