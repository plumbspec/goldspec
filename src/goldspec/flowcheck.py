"""What a flow draws and what stops it rendering, asked by path or by block of text.

These two entry points predate the dialect: they take a file or a block and answer for Markdown drawn
in Mermaid. They are answered by the same reader the gates use — a `Dialect`'s notation — so there is
one reading of a flow, and the arrows it reads, the nodes it finds and the faults it names are
`goldspec.mermaid`'s and nowhere else's. A caller with a dialect of its own asks that dialect.
"""

from __future__ import annotations

from pathlib import Path

from goldspec.dialect import Dialect
from goldspec.document import Fence


def faults(paths) -> list[str]:
    """Every rendering fault in these files, as lines a reader can act on."""
    dialect = Dialect.default()
    where = []
    for path in sorted(Path(p) for p in paths):
        for fault in dialect.render_faults(dialect.read(path.read_text())):
            where.append((path.name, fault))
    return [render(name, fault) for name, fault in where]


def render(name: str, fault) -> str:
    """A fault as the line a reader acts on: the file it is in, the line, and what is wrong."""
    return ":".join((name, str(fault.line), " " + fault.message))


def terminals(source: str) -> tuple[list[str], list[str]]:
    """The nodes a flow begins at and ends at, derived from the edges rather than declared."""
    notation = Dialect.default().notation
    return tuple(notation.read(Fence(notation.fence, source, 1)).terminals())
