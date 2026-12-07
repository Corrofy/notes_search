from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from rich.console import Console
from rich.table import Table

from .db import connect
from .indexer import index_folder
from .search import search_notes


_DEFAULT_DB_PATH = Path.home() / ".note_search" / "notes.sqlite3"
app = typer.Typer(no_args_is_help=True)
console = Console()


def _error(message: str, as_json: bool) -> NoReturn:
    output = {"error": message} if as_json else f"Error: {message}"
    typer.echo(json.dumps(output) if as_json else output, err=True)
    raise typer.Exit(code=1)


@app.command()
def index(
    folder: Annotated[Path, typer.Argument(help="Folder containing Markdown notes.")],
    db_path: Annotated[
        Path,
        typer.Option("--db", "--db-path", help="SQLite database path."),
    ] = _DEFAULT_DB_PATH,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Write machine-readable JSON."),
    ] = False,
) -> None:
    """Index Markdown notes in a folder."""
    try:
        with closing(connect(db_path.expanduser())) as connection:
            stats = index_folder(folder, connection)
    except (OSError, sqlite3.Error, ValueError) as exc:
        _error(str(exc), as_json)

    if as_json:
        typer.echo(json.dumps(asdict(stats)))
    elif stats.files_indexed == 0 and stats.files_skipped == 0:
        console.print(f"No Markdown files found in {folder}.", markup=False)
    else:
        console.print(
            "Indexed "
            f"{stats.files_indexed} file(s), skipped {stats.files_skipped} unchanged, "
            f"stored {stats.chunks_indexed} chunk(s)."
        )


@app.command()
def search(
    query: Annotated[str, typer.Argument(help="Text to search for.")],
    top_k: Annotated[
        int,
        typer.Option("--top-k", min=0, help="Maximum number of matching chunks."),
    ] = 10,
    db_path: Annotated[
        Path,
        typer.Option("--db", "--db-path", help="SQLite database path."),
    ] = _DEFAULT_DB_PATH,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Write machine-readable JSON."),
    ] = False,
) -> None:
    """Search indexed notes by semantic similarity."""
    database = db_path.expanduser()
    if not database.is_file():
        _error(
            f"Database not found: {database}. Run 'notes index <folder>' first.",
            as_json,
        )

    try:
        with closing(connect(database)) as connection:
            results = search_notes(query, connection, limit=top_k)
    except (OSError, sqlite3.Error, ValueError) as exc:
        _error(str(exc), as_json)

    if as_json:
        typer.echo(json.dumps([asdict(result) for result in results]))
        return

    if not results:
        console.print("No matching notes found.")
        return

    table = Table("Path", "Chunk", "Score", "Content")
    for result in results:
        table.add_row(
            result.path,
            str(result.chunk_index),
            f"{result.score:.4f}",
            result.content,
        )
    console.print(table)


if __name__ == "__main__":
    app()
