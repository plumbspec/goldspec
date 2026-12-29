"""What goldspec asks of a specification document, and nothing about how one is written.

goldspec reads a chapter and asks it a short list of things: what it is called, which sections it
has and what each holds, where its diagram is, what its table of information says, which
requirements it lists, who tells its story — and for every one, which line it was on, because every
fault says where. A **format** turns a file's text into a :class:`Document` holding those; the gates
read the `Document` and ask it, and never see the file.

The contract is two things. The values (:class:`Heading`, :class:`Fence`, :class:`Table`,
:class:`Item`, :class:`Quote`, :class:`Paragraph`, :class:`Text`), each immutable and each knowing
what it is. And :class:`Format`, the one method a format has: read text, give back a `Document`.
How a heading, a table row or a fence is written is the format's, and is written nowhere else
(`tests/test_design.py` holds that).

Behaviour lives with the data it is about. A `Document` finds its own fences and sections, a `Table`
says what its rows are, an `Item` says whether it is a requirement — so there is one answer to each
question, and five callers cannot come to five.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Protocol

from goldspec.ids import Grammar

__all__ = ["Text", "Heading", "Paragraph", "Quote", "Item", "Fence", "Table", "UnreadRow", "Blocks", "Section", "Document",
           "Requirement", "InformationRow", "Information", "Format"]


@dataclass(frozen=True)
class Text:
    """What a reader sees of a run of words, and the names the author set apart inside it.

    A format marks a name its own way (a code span, a tag); the gates need the sentence and the names
    as two things, and must not know which mark was used.
    """

    plain: str
    code: tuple = ()
    #: The words with the author's marks for the names kept, so a part of a document can be quoted back as
    #: it was written. Empty where the format has nothing to add to `plain`.
    marked: str = ""
    #: Where the words point, as the author wrote it: the targets of any links inside them.
    links: tuple = ()
    #: The words exactly as the author set them down, every mark kept.
    written: str = ""

    def __str__(self) -> str:
        return self.plain

    def quoted(self) -> str:
        """The words with the names still set apart and nothing else marked."""
        return self.marked or self.plain

    def as_written(self) -> str:
        """The words exactly as the author set them down."""
        return self.written or self.quoted()

    def names(self) -> tuple:
        """What this says it names: the names set apart where there are any, otherwise the words.

        A row may legitimately name a thing the corpus does not define — *the team's own backlog* —
        and that row still moves something, still has a provenance, and still has to chain.
        """
        if self.code:
            return self.code
        words = self.plain.strip()
        return (words,) if words and words != "\u2014" else ()


@dataclass(frozen=True)
class Heading:
    level: int
    text: Text
    line: int

    def last(self) -> int:
        return self.line


#: What an id looks like is `goldspec.ids`' to say, and these read through it; a caller with another grammar hands it in.
STANDARD = Grammar.standard()


@dataclass(frozen=True)
class Paragraph:
    text: Text
    line: int
    #: The emphasised run the paragraph opens with, if it opens with one: the run-in a decision or a
    #: parameter is written as (`**Decision \`ch1-D1\` — the window closes.** Then why.`). A paragraph
    #: with one emphasised word in the middle of it has none.
    lead: Optional[Text] = None
    #: The last line it runs to, where it is wrapped onto more than one; 0 where it is not.
    end: int = 0

    def last(self) -> int:
        return self.end or self.line

    def after_lead(self) -> str:
        """What follows the run-in: `2026-09-15 v1` of `**Last updated** 2026-09-15 v1`."""
        return self.text.plain[len(self.lead.plain):].strip() if self.lead else self.text.plain

    @property
    def strong(self) -> bool:
        return self.lead is not None

    def declared_id(self, grammar: Grammar = STANDARD) -> Optional[str]:
        """The id of the decision or parameter this paragraph declares, or None.

        The run-in is what makes it a declaration. Matched anywhere in a paragraph this read every
        *mention* as one, so a closing sentence citing another chapter's unknown was reported as an id
        not namespaced to its chapter: the prose was right and the gate was wrong.
        """
        if self.lead is None:
            return None
        return next((name for name in self.lead.code if grammar.declared(name)), None)


@dataclass(frozen=True)
class Quote:
    text: Text
    line: int
    end: int = 0

    def last(self) -> int:
        return self.end or self.line


@dataclass(frozen=True)
class Fence:
    """A block set apart and handed over unread, under the name its author gave it."""

    info: str
    source: str
    line: int
    #: The line its closing mark is on.
    end: int = 0

    def last(self) -> int:
        return self.end or self.line + 1 + len(self.source.split("\n"))


@dataclass(frozen=True)
class Requirement:
    """One requirement or unknown: `ch1-1-ur1 - what it requires`."""

    owner: str
    id: str
    #: ``ur`` · ``sr`` · ``nfr`` · ``u``
    kind: str
    text: str
    line: int
    #: The last line it runs to; the same as `line` where it was not wrapped.
    end: int = 0


@dataclass(frozen=True)
class Item:
    """One entry of a list."""

    text: Text
    line: int
    #: How the format marks an entry. A requirement is written with `*`; an entry written with any
    #: other marker that opens like one is a requirement nothing reads, which is reported.
    marker: str = "*"
    #: The last line the entry runs to, where it was wrapped onto more than one; 0 where it did not.
    end: int = 0

    def last(self) -> int:
        return self.end or self.line

    def requirement(self, grammar: Grammar = STANDARD) -> Optional[Requirement]:
        """This entry as a requirement, or None where it is not written as one."""
        found = grammar.requirement(self.text.as_written()) if self.marker == "*" else None
        if not found:
            return None
        return Requirement(found.owner, found.id, found.kind, found.text.strip(), self.line, self.last())

    def unread_requirement(self, grammar: Grammar = STANDARD) -> Optional[str]:
        """The id this entry opens with, where it looks like a requirement and `requirement()` is None.

        Written with a colon, or with another marker, it matches nothing, and a requirement nothing
        parsed is a requirement no check holds (`spe5-sr04`).
        """
        shaped = grammar.shaped(self.text.as_written())
        return shaped if shaped and self.requirement(grammar) is None else None


def _direction(word: str) -> Optional[str]:
    """`In`, or `Out` for the two spellings of it, or None where the cell says neither."""
    word = word.strip().lower()
    return "In" if word == "in" else "Out" if word in ("out", "process") else None


@dataclass(frozen=True)
class InformationRow:
    """One row of a step's table of information, read once and shared.

    This type exists so nothing reads the table twice: two readings of one row can diverge in what
    they do with it, and a shared *object* cannot.
    """

    owner: str
    row_id: str
    #: ``In`` or ``Out``, normalised.
    io: str
    description: Text
    names: tuple
    required: str
    provenance: str

    @property
    def is_in(self) -> bool:
        return self.io == "In"


@dataclass(frozen=True)
class UnreadRow:
    """A row that looks like it was meant to be information and is not, and the line it is on."""

    cells: tuple
    line: int


@dataclass(frozen=True)
class Information:
    """A table read as information: the rows it could read, and the rows it could not.

    The rows it could not are handed back so that a row written otherwise is reported and not dropped
    before every check sees it.
    """

    rows: tuple = ()
    unreadable: tuple = ()


@dataclass(frozen=True)
class Table:
    header: tuple
    rows: tuple
    line: int
    #: The line each row is on, where the format knows it; otherwise they are taken to follow the table's.
    row_lines: tuple = ()

    def last(self) -> int:
        return self.row_lines[-1] if self.row_lines else self.line + len(self.rows)

    def line_of(self, index: int) -> int:
        """The line the row at ``index`` is on."""
        return self.row_lines[index] if index < len(self.row_lines) else self.line + 1 + index

    def information(self, grammar: Grammar = STANDARD) -> Information:
        """The rows of this table as `| id-infN | In or Out | description | required | provenance |`."""
        read, unread = [], []
        for index, cells in enumerate(self.rows):
            if len(cells) < 4:
                continue
            found = grammar.information(cells[0].plain.strip()) if len(cells) >= 5 else None
            direction = _direction(cells[1].plain) if len(cells) >= 5 else None
            if not found or direction is None:
                unread.append(UnreadRow(cells, self.line_of(index)))
                continue
            read.append(InformationRow(found[1], found[0], direction, cells[2],
                                       cells[2].names(), cells[3].plain.strip(), cells[4].plain.strip()))
        return Information(tuple(read), tuple(unread))


@dataclass(frozen=True)
class Blocks:
    """The questions that can be asked of any run of blocks: held once, used by a document and by a
    section of one, which is composition and not a base class."""

    blocks: tuple

    def of(self, kind) -> list:
        return [block for block in self.blocks if isinstance(block, kind)]

    def fences(self, info: str) -> list:
        return [block for block in self.of(Fence) if block.info == info]

    def headings(self, level: Optional[int] = None) -> list:
        return [block for block in self.of(Heading) if level is None or block.level == level]

    def tables(self) -> list:
        return self.of(Table)

    def items(self) -> list:
        return self.of(Item)

    def paragraphs(self) -> list:
        return self.of(Paragraph)

    def links(self) -> list:
        """``(target, line)`` for every link in the words of these blocks, in the order they come."""
        found = []
        for block in self.blocks:
            if isinstance(block, Table):
                for index, row in enumerate(block.rows):
                    found += [(target, block.line_of(index)) for cell in row for target in cell.links]
            elif hasattr(block, "text"):
                found += [(target, block.line) for target in block.text.links]
        return found

    def declared_ids(self, prefix: str, grammar: Grammar = STANDARD) -> list:
        """Every id, starting with this prefix, that these blocks *declare*: a heading that opens with
        one, a list entry that does, a table row whose first cell is one. An id named in prose is a
        reference, and a chapter that discusses its own numbering would otherwise fail its own check."""
        found = []
        for block in self.blocks:
            if isinstance(block, Heading) and block.level == 3:
                text = block.text.plain
            elif isinstance(block, Item) and block.marker == "*":
                text = block.text.plain
            elif isinstance(block, Table):
                found += [ident for row in block.rows if row
                          and (ident := grammar.row(prefix, row[0].plain))]
                continue
            else:
                continue
            if (ident := grammar.opening(prefix, text)):
                found.append(ident)
        return found

    def title(self) -> str:
        """The words of the first heading at the top level, as its author named it."""
        found = self.headings(1)
        return found[0].text.plain if found else ""

    def quote(self) -> Optional[Quote]:
        found = self.of(Quote)
        return found[0] if found else None

    def declaring(self, ident: str) -> Optional[Paragraph]:
        """The paragraph whose run-in declares this decision or parameter, or None."""
        return next((p for p in self.paragraphs() if p.declared_id() == ident), None)

    def labelled(self, label: str) -> Optional[str]:
        """What follows a run-in of this label, as `Last updated` introduces a stamp, or None."""
        found = next((p for p in self.paragraphs() if p.lead is not None and p.lead.plain == label), None)
        return found.after_lead() if found else None

    def requirements(self, prefix: Optional[str] = None, grammar: Grammar = STANDARD) -> list:
        read = (item.requirement(grammar) for item in self.items())
        return [req for req in read if req and (prefix is None or req.owner == prefix)]

    def unread_requirements(self, grammar: Grammar = STANDARD) -> list:
        return [ident for ident in (item.unread_requirement(grammar) for item in self.items()) if ident]


@dataclass(frozen=True)
class Section:
    """A heading and everything under it, down to the next heading of its own level or higher.

    ``end`` is the last line it owns, so a part of a specification can be handed back without reading
    the rest.
    """

    heading: Heading
    blocks: tuple
    end: int

    def fences(self, info: str) -> list:
        return Blocks(self.blocks).fences(info)

    def headings(self, level: Optional[int] = None) -> list:
        return Blocks(self.blocks).headings(level)

    def tables(self) -> list:
        return Blocks(self.blocks).tables()

    def items(self) -> list:
        return Blocks(self.blocks).items()

    def paragraphs(self) -> list:
        return Blocks(self.blocks).paragraphs()

    def links(self) -> list:
        return Blocks(self.blocks).links()

    def declared_ids(self, prefix: str, grammar: Grammar = STANDARD) -> list:
        return Blocks(self.blocks).declared_ids(prefix, grammar)

    def title(self) -> str:
        return Blocks(self.blocks).title()

    def quote(self) -> Optional[Quote]:
        return Blocks(self.blocks).quote()

    def labelled(self, label: str) -> Optional[str]:
        return Blocks(self.blocks).labelled(label)

    def span(self) -> tuple:
        """The first and last line this section says something on: its heading to its last block."""
        return self.heading.line, max(block.last() for block in self.blocks)

    def requirements(self, prefix: Optional[str] = None, grammar: Grammar = STANDARD) -> list:
        return Blocks(self.blocks).requirements(prefix, grammar)

    def unread_requirements(self, grammar: Grammar = STANDARD) -> list:
        return Blocks(self.blocks).unread_requirements(grammar)

    def within(self, level: int) -> list:
        """The sections of this level inside this one, in the order they come."""
        return Document(self.blocks, "", self.end).sections(level)


@dataclass(frozen=True)
class Document:
    """A specification, read once: its blocks in order, and the text they were read from.

    ``text`` is here for the checks that genuinely read prose — a stamp, an attribution, a claim
    about build status. They read it from here, so there is still one read.
    """

    blocks: tuple
    text: str
    #: The last line of the document; given by whoever built it from part of another.
    last: Optional[int] = None

    def _end(self) -> int:
        return self.last if self.last is not None else len(self.text.rstrip("\n").split("\n"))

    def fences(self, info: str) -> list:
        return Blocks(self.blocks).fences(info)

    def headings(self, level: Optional[int] = None) -> list:
        return Blocks(self.blocks).headings(level)

    def tables(self) -> list:
        return Blocks(self.blocks).tables()

    def items(self) -> list:
        return Blocks(self.blocks).items()

    def paragraphs(self) -> list:
        return Blocks(self.blocks).paragraphs()

    def links(self) -> list:
        return Blocks(self.blocks).links()

    def declared_ids(self, prefix: str, grammar: Grammar = STANDARD) -> list:
        return Blocks(self.blocks).declared_ids(prefix, grammar)

    def title(self) -> str:
        return Blocks(self.blocks).title()

    def quote(self) -> Optional[Quote]:
        return Blocks(self.blocks).quote()

    def labelled(self, label: str) -> Optional[str]:
        return Blocks(self.blocks).labelled(label)

    def span(self) -> tuple:
        """The first and last line this section says something on: its heading to its last block."""
        return self.heading.line, max(block.last() for block in self.blocks)

    def requirements(self, prefix: Optional[str] = None, grammar: Grammar = STANDARD) -> list:
        return Blocks(self.blocks).requirements(prefix, grammar)

    def unread_requirements(self, grammar: Grammar = STANDARD) -> list:
        return Blocks(self.blocks).unread_requirements(grammar)

    def labelled(self, label: str) -> Optional[str]:
        return Blocks(self.blocks).labelled(label)

    def declaring(self, ident: str) -> Optional[Paragraph]:
        return Blocks(self.blocks).declaring(ident)

    def prose(self) -> list:
        """``(line number, text)`` for every line outside a fence — what a drawing or a listing holds is
        not something the document says."""
        inside = {number for fence in self.fences_all() for number in range(fence.line, fence.last() + 1)}
        return [(number, text) for number, text in enumerate(self.text.split("\n"), start=1)
                if number not in inside]

    def fences_all(self) -> list:
        return Blocks(self.blocks).of(Fence)

    def before(self, section: Section) -> Blocks:
        """Everything above a section: the title, the stamp, the story, and what is stated for the
        whole of the document and so has no section to sit in."""
        at = self.blocks.index(section.heading)
        return Blocks(self.blocks[:at])

    def sections(self, level: int) -> list:
        """Every section whose heading is at this level, in the order they come."""
        found = []
        for at, block in enumerate(self.blocks):
            if isinstance(block, Heading) and block.level == level:
                found.append(self._section_from(at))
        return found

    def section(self, title: str, level: int) -> Optional[Section]:
        """The section with this heading at this level, or None."""
        for at, block in enumerate(self.blocks):
            if isinstance(block, Heading) and block.level == level and block.text.plain == title:
                return self._section_from(at)
        return None

    def _section_from(self, at: int) -> Section:
        heading = self.blocks[at]
        stop = next((later for later in self.blocks[at + 1:]
                     if isinstance(later, Heading) and later.level <= heading.level), None)
        closing = at + 1 + self.blocks[at + 1:].index(stop) if stop is not None else len(self.blocks)
        return Section(heading, self.blocks[at:closing], stop.line - 1 if stop else self._end())

    def lines(self, first: int, last: int) -> str:
        """The text of lines `first` to `last` inclusive, as it was written."""
        return "\n".join(self.text.split("\n")[first - 1:last])


class Format(Protocol):
    """What a format is: something that reads text into a `Document`.

    A class meets it by having the method; it extends nothing, so a format somebody else wrote does
    without importing this one.
    """

    def read(self, text: str) -> Document:
        ...
