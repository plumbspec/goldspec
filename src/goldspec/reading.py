"""What a program asks about text it holds (`spe8-sr4`, `sr5`): a diagram, a line, a chapter file.

Each is the gates' own reader asked from outside (`spe8-sr6`), so nothing here reads anything a
second way.
"""

from __future__ import annotations

from pathlib import Path

from goldspec import nodes
from goldspec.conventions import Conventions
from goldspec.diagram import Diagram
from goldspec.dialect import Dialect
from goldspec.document import Fence

_DIALECT = Dialect.default()


def _blocks(text: str) -> list:
    """The diagrams in ``text``: its fenced blocks, or where it has none, all of it."""
    notation = _DIALECT.notation
    fenced = _DIALECT.read(text).fences(notation.fence)
    # A fence's `line` is its opening mark, so a bare diagram opens on line 0 and its first is 1.
    return fenced or [Fence(notation.fence, text.replace("\r\n", "\n"), 0)]


def read_diagram(text: str) -> Diagram:
    """The flow a Mermaid flowchart draws, from the diagram itself or from Markdown holding it.

    ``nodes`` and ``edges`` are what is drawn, ``terminals()`` where it starts and ends, and
    ``hanging()`` what is attached to the flow and not part of it. Several blocks are one flow. Text
    that draws no flowchart gives a diagram with no nodes.
    """
    drawn = [_DIALECT.notation.read(block) for block in _blocks(text)]
    flow = drawn[0]
    for other in drawn[1:]:
        flow = flow.merged_with(other)
    return flow


def diagram_faults(text: str) -> list:
    """What goldspec finds that stops a diagram rendering or being read, each a ``Fault`` with the
    ``line`` of ``text`` it is on, its ``message`` and its ``code``.

    These are the faults the gates report and not a Mermaid parser's: an empty list does not promise
    that every renderer draws it.
    """
    return [fault for block in _blocks(text) for fault in _DIALECT.notation.faults(block)]


def requirement_id(line: str) -> str | None:
    """The id of the requirement or unknown a chapter's line states, or ``None`` where goldspec does
    not read the line as one. The line is the whole list entry: ``"  * ch1-1-ur1 - what"``."""
    found = _DIALECT.read(line).requirements()
    return found[0].id if found else None


def read_chapter(path, conventions: Conventions | None = None) -> "nodes.Chapter | None":
    """The chapter at ``path`` with its steps as ``nodes``, or ``None`` where the file is not a
    chapter. ``conventions``, from ``conventions_for``, carries a project's own dialect."""
    return nodes.read(Path(path), conventions.dialect if conventions else None)
