"""What an id looks like, kept in one place.

A specification names things by id: `spe6-3-1-sr2` is the second system requirement of step 1 of step 3 of chapter
`spe6`; `ch1-1-inf3` is a row of information; `ch1-D1` is a decision stated for a flow. Reading one, finding where one
is declared, deciding which series it numbers in and which flow it drills into are all questions about the *shape* of
an id, and the answer was written out in regular expressions in five modules and a table in a sixth, so a change to the
shape had to be made in each and was proved in none of them on its own.

They are one :class:`Grammar` here. It holds what varies — the kinds of requirement, the marker of an information row,
the letters of what a flow declares — and every question about a shape is a method on it, each tested on its own
(`tests/test_ids.py`). A leaf: this module imports nothing from the package, so a grammar is made, held and compared
without a corpus or a chapter.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import NamedTuple, Optional

_DASHES = "\\-\u2013\u2014"


class Requirement(NamedTuple):
    """A requirement as its line says it: `ch1-1-ur1 - what it requires`."""

    owner: str
    id: str
    kind: str
    text: str


@dataclass(frozen=True)
class Grammar:
    """The shape of an id, and the words that go with its parts."""

    #: A constraint is a requirement with its own id, beside the step it constrains (`spe4-ur1`, `spe4-sr1`).
    #: ``(sigil, the section that holds its entries, what one is called)`` in the order a node states them. A row of
    #: information is not here: it is read with the table it is in, under :attr:`info`.
    kinds: tuple = (("ur", "User Requirements", "user requirement"),
                    ("sr", "System Requirements", "system requirement"),
                    ("nfr", "Non-Functional Requirements", "non-functional requirement"),
                    ("u", "Unknowns", "unknown"))
    #: The marker of an information row's id: `ch1-1-inf3`.
    info: str = "inf"
    #: What a flow declares for itself, by the letter its id carries: `ch1-D1`.
    declares: tuple = (("P", "parameter"), ("D", "decision"), ("U", "unknown"))

    @classmethod
    def standard(cls) -> "Grammar":
        return cls()

    # ---- the kinds, held once ------------------------------------------------------------------

    @property
    def sigils(self) -> tuple:
        return tuple(k[0] for k in self.kinds)

    @property
    def sections(self) -> tuple:
        return tuple(k[1] for k in self.kinds)

    def sigil_of(self, section: str) -> str:
        return next(k[0] for k in self.kinds if k[1] == section)

    def label(self, sigil: str) -> str:
        return next(k[2] for k in self.kinds if k[0] == sigil)

    def _kinds(self) -> str:
        return "|".join(re.escape(s) for s in self.sigils)

    # ---- reading one -----------------------------------------------------------------------------

    def requirement(self, text: str) -> Optional[Requirement]:
        found = re.match(rf"^(?P<id>(?P<owner>[\w.-]+?)-(?P<kind>{self._kinds()})\d+)\s*[{_DASHES}]\s*(?P<text>.+)$", text)
        return Requirement(found["owner"], found["id"], found["kind"], found["text"]) if found else None

    def shaped(self, text: str) -> Optional[str]:
        """The id a line opens with where it looks like a requirement, however it went on."""
        found = re.match(rf"^([\w.-]+?-(?:{self._kinds()})\d+)", text, re.I)
        return found.group(1) if found else None

    def information(self, cell: str) -> Optional[tuple]:
        """``(id, owner)`` where a cell is an information row's id, and nothing else."""
        found = re.match(rf"^(?P<id>(?P<owner>[\w.-]+?)-{re.escape(self.info)}\d+)$", cell)
        return (found["id"], found["owner"]) if found else None

    def declared(self, name: str) -> bool:
        """Whether a name is what a flow declares for itself: `ch1-D1`, `spe1-1-P3`, `snd-U2`."""
        letters = "".join(re.escape(d[0]) for d in self.declares)
        return bool(re.match(rf"^[A-Za-z]+\d*(?:-\d+)*-[{letters}]\d+$", name))

    def declared_kind(self, ident: str) -> str:
        return dict(self.declares)[ident.rsplit("-", 1)[1][0]]

    def step(self, label: str) -> str:
        """The id a step's label opens with, or `""`."""
        found = re.match(r"^\s*([A-Za-z]+\d[\w.-]*)", label)
        return found.group(1) if found else ""

    def node(self, heading: str) -> Optional[tuple]:
        """``(id, title)`` of a node's heading: the id first, then `·`, `—`, `-` or a space."""
        found = re.match(r"^([A-Za-z]+\d[\w.\-]*\d|[A-Za-z]+\d)\s*[\u00b7\u2014-]?\s*(.*)$", heading)
        return (found.group(1), found.group(2)) if found else None

    # ---- where one is declared -----------------------------------------------------------------

    def opening(self, prefix: str, text: str) -> Optional[str]:
        """The id a heading or a bullet opens with, under a prefix. One mentioned later in the line is not declared."""
        found = re.match(rf"^({re.escape(prefix)}[\w-]*\d)(?:\s|$)", text.strip())
        return found.group(1) if found else None

    def row(self, prefix: str, cell: str) -> Optional[str]:
        """The id a table cell is, under a prefix, where it is that and nothing more."""
        found = re.match(rf"^({re.escape(prefix)}[\w-]*\d)$", cell.strip())
        return found.group(1) if found else None

    # ---- how they number ---------------------------------------------------------------------------

    def series(self, idents) -> dict:
        """``{(scope, sigil): [numbers as written]}``: each segment of each id numbers in the series of its scope.

        A series restarts under each parent, so the key is everything before the segment and the segment's sigil; a
        bare number is a node's, under the sigil `__node__`.
        """
        found: dict = {}
        for ident in idents:
            segments = ident.split("-")
            for i, segment in enumerate(segments):
                scope = "-".join(segments[:i])
                numbered = re.fullmatch(r"([A-Za-z]+)(\d+)", segment)
                if numbered:
                    found.setdefault((scope, numbered.group(1)), []).append(numbered.group(2))
                elif segment.isdigit():
                    found.setdefault((scope, "__node__"), []).append(segment)
        return found

    def drills_into(self, drawn: str, ident: str) -> bool:
        """Whether a flow of this id expands the step drawn: named for it, nested under it with a hyphen."""
        return bool(re.fullmatch(rf"{re.escape(drawn)}-[a-z]?\d+", ident))

    # ---- named in prose ----------------------------------------------------------------------------

    def named(self, namespace: str) -> "re.Pattern":
        """What prose names as an id of a namespace; not one inside another word, a path, a fragment or an extension."""
        return re.compile(rf"(?<![\w/.#-])(?:{namespace})(?:\d+(?:-[A-Za-z]*\d+)*|(?:-[A-Za-z]*\d+)+)(?![\w-])")

    def within(self, namespace: str) -> "re.Pattern":
        """What opens an id of this namespace: the namespace and a digit."""
        return re.compile(rf"{namespace}\d")

    def chapter_prefix(self, namespace: str, filename: str) -> str:
        """The sigil and numbers a flow file's name opens with, or `""`."""
        found = re.match(rf"(?:{namespace})(?:\d+(?:-\d+)*)?", filename)
        return found.group(0) if found else ""

    def numbered_chapter(self, namespace: str, stem: str, filename: str) -> str:
        """The prefix a file named for its chapter number carries: `chapter-1.2.2-…` holds `ch1-2-2`.

        Every number the name carries, at whatever depth, each taken as written (`chapter-1.09-…` holds `ch1-09`); `""`
        where the name does not open with the stem and a number.
        """
        found = re.match(rf"{re.escape(stem)}-(\d+)((?:\.\d+)*)", filename)
        if not found:
            return ""
        major, rest = found.groups()
        return f"{namespace}{major}" + "".join(f"-{n}" for n in rest.split(".")[1:])

    def in_step_order(self, name: str) -> list:
        """A name as its numbers read: `dev07-10-…` after `dev07-9-…`, as the steps run."""
        return [(0, int(part), "") if part.isdigit() else (1, 0, part) for part in re.findall(r"\d+|\D+", name)]
