"""The format a specification is written in today, read into the primitives goldspec asks for.

Everything about how Markdown writes a heading, a table row, a bullet, a quote or a fence is here and
nowhere else (`tests/test_design.py` holds that). It was in five modules, each deciding for itself
what a line was, and they disagreed — one found headings with the fences cut out first and another
did not.

A reader is a small object that walks the lines once. It holds its position and nothing else, and
`Markdown` builds one per document, so reading twice gives the same answer and nothing is shared.
"""

from __future__ import annotations

import re
from typing import Optional

from goldspec.document import Document, Fence, Heading, Item, Paragraph, Quote, Table, Text

_FENCE = re.compile(r"^\s*```(.*)$")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_ITEM = re.compile(r"^(\s*)([*+-]|\d+[.)])\s+(.*)$")
_RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_SEPARATOR = re.compile(r"^:?-+:?$")
_CODE = re.compile(r"`([^`]+)`")
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_STRONG = re.compile(r"\*\*(.+?)\*\*")
#: The emphasised run a paragraph opens with. It cannot contain another `*`, which is what pins an id to
#: the first run of the line: the shape a decision is written in, and one a sentence about somebody
#: else's decision never has.
_LEAD = re.compile(r"^\*\*([^*]+)\*\*")


def _inline(raw: str) -> Text:
    """The words a reader sees, and the names set apart in backticks, kept apart."""
    names = tuple(_CODE.findall(raw))
    words = _STRONG.sub(r"\1", _CODE.sub(r"\1", raw)).strip()
    # A link written inside a code span is shown, not followed.
    links = tuple(_LINK.findall(_CODE.sub("", raw)))
    return Text(words, names, _STRONG.sub(r"\1", raw).strip(), links, raw.strip())


class _Reader:
    """One pass over one document's lines."""

    def __init__(self, text: str):
        self._lines = text.split("\n")
        self._at = 0

    def blocks(self) -> list:
        found = []
        while self._at < len(self._lines):
            block = self._block()
            if block is not None:
                found.append(block)
        return found

    def _line(self) -> str:
        return self._lines[self._at]

    def _number(self) -> int:
        return self._at + 1

    def _block(self):
        line = self._line()
        if not line.strip() or _RULE.match(line):
            self._at += 1
            return None
        if _FENCE.match(line):
            return self._fence()
        if _HEADING.match(line):
            return self._heading()
        if line.startswith("|"):
            return self._table()
        if line.startswith(">"):
            return self._quote()
        if _ITEM.match(line):
            return self._item()
        return self._paragraph()

    def _starts_a_block(self, line: str) -> bool:
        return (not line.strip() or bool(_FENCE.match(line) or _HEADING.match(line) or _ITEM.match(line)
                                           or _RULE.match(line)) or line.startswith(("|", ">")))

    def _fence(self) -> Fence:
        opened = self._number()
        info = (_FENCE.match(self._line()).group(1).split() or [""])[0]
        self._at += 1
        body = []
        while self._at < len(self._lines) and not self._lines[self._at].strip().startswith("```"):
            body.append(self._lines[self._at])
            self._at += 1
        closed = min(self._number(), len(self._lines))
        self._at += 1                                   # past the closing fence, or the end
        return Fence(info, "\n".join(body), opened, closed)

    def _heading(self) -> Heading:
        found = _HEADING.match(self._line())
        block = Heading(len(found.group(1)), _inline(found.group(2)), self._number())
        self._at += 1
        return block

    def _table(self) -> Table:
        opened = self._number()
        rows, numbers = [], []
        while self._at < len(self._lines) and self._line().startswith("|"):
            rows.append(self._cells(self._line()))
            numbers.append(self._number())
            self._at += 1
        ruled = len(rows) > 1 and all(_SEPARATOR.match(cell.plain) for cell in rows[1])
        header, body, at = (rows[0], rows[2:], numbers[2:]) if ruled else ((), rows, numbers)
        return Table(tuple(header), tuple(tuple(row) for row in body), opened, tuple(at))

    @staticmethod
    def _cells(line: str) -> tuple:
        inner = line.strip()[1:]
        inner = inner[:-1] if inner.endswith("|") else inner
        return tuple(_inline(cell) for cell in re.split(r"(?<!\\)\|", inner))

    def _quote(self) -> Quote:
        opened, said, last = self._number(), [], self._number()
        while self._at < len(self._lines) and self._line().startswith(">"):
            said.append(self._line()[1:].strip())
            last = self._number()
            self._at += 1
        return Quote(_inline(" ".join(part for part in said if part)), opened, last if last != opened else 0)

    def _item(self) -> Item:
        opened = self._number()
        found = _ITEM.match(self._line())
        said, last = [found.group(3).strip()], opened
        self._at += 1
        # A line that follows an entry and starts nothing of its own belongs to it, indented or not: the
        # wrapped half of a requirement is the same requirement.
        while (self._at < len(self._lines) and not self._starts_a_block(self._line())):
            said.append(self._line().strip())
            last = self._number()
            self._at += 1
        return Item(_inline(" ".join(said)), opened, found.group(2), last if last != opened else 0)

    def _paragraph(self) -> Paragraph:
        opened, said, last = self._number(), [], self._number()
        while (self._at < len(self._lines) and not self._starts_a_block(self._line())):
            said.append(self._line().strip())
            last = self._number()
            self._at += 1
        raw = " ".join(said)
        lead = _LEAD.match(raw)
        return Paragraph(_inline(raw), opened, _inline(lead.group(1)) if lead else None,
                         last if last != opened else 0)


class Markdown:
    """The `Format` for Markdown."""

    name = "markdown"

    def read(self, text: str) -> Document:
        # Lines are counted by `\n`, so text that ends them with CR LF is read as the same text with the
        # CR gone: the same chapter on two machines is the same document, and a fence's source never
        # carries a stray `\r` into whatever reads the drawing.
        text = text.replace("\r\n", "\n")
        return Document(tuple(_Reader(text).blocks()), text)

    def __eq__(self, other) -> bool:
        return isinstance(other, Markdown)

    def __hash__(self) -> int:
        return hash("Markdown")
