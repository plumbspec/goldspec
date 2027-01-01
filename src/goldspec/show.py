"""``goldspec show`` — one part of the spec, handed by id (`spe6-3-1`).

For a reader with too little context to read a chapter: a step, a requirement or an unknown, a
chapter's step titles, or with no id the chapters in reading order. Every part is compact plain
text (`spe6-3-1-sr02`), says which file and lines it was read from and the chapter's stamp
(`spe6-3-1-sr06`), and ends with what can be asked next (`spe6-3-1-sr04`).

Read from the same :class:`~goldspec.nodes.Chapter` the gates read, so a part is derived and never a
second copy of the spec. The one thing it reads from the lines instead is a requirement's whole
text: the chapter parser keeps a requirement's first line, which is all the gates need, and a part
hands it whole (`spe6-3-1-sr05`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from goldspec import nodes
from goldspec.conventions import Conventions
from goldspec.corpus import Corpus
from goldspec.ids import Grammar
from goldspec.specgate import named_id_pattern, reading_order, render_reading_order

#: What a part is held to, in bytes (`spe6-3-1-sr03`). Bytes because that is all this can count; what
#: a model's context takes of it is unmeasured (`spe6-3-1-u2`).
LIMIT = 4000

#: A requirement longer than this is cut to it when a step is otherwise too large.
CUT = 100

GRAMMAR = Grammar.standard()
SECTIONS = tuple((sigil, GRAMMAR.sections[i]) for i, sigil in enumerate(GRAMMAR.sigils))
KIND = {sigil: GRAMMAR.label(sigil) for sigil in GRAMMAR.sigils}

#: What introduces the date a chapter was last updated.
STAMP = "Last updated"


class NothingNamed(Exception):
    """The id is not a step, a requirement, an unknown or a chapter of this spec."""


def _stamp(chapter: nodes.Chapter) -> str:
    return chapter.document.labelled(STAMP) or "no stamp"


def _step_lines(chapter: nodes.Chapter, node_id: str) -> tuple[int, int]:
    """First and last line, counted from 1, of the step's own block."""
    node = chapter.node(node_id)
    if node is None:
        raise StopIteration(node_id)
    return node.span


def _requirement(chapter: nodes.Chapter, node_id: str, req_id: str) -> tuple[str, int, int]:
    """A requirement's whole text, its wrapped lines joined, and the lines it was read from."""
    node = chapter.node(node_id)
    req = next((r for r in node.requirements if r.id == req_id), None) if node else None
    if req is None:
        raise NothingNamed(req_id)
    return req.text, req.line, req.last or req.line


class _Lookup:
    """Where in a spec's chapters an id is: asked of a :class:`~goldspec.corpus.Corpus`, which has
    read each chapter once."""

    def __init__(self, spec: Path, conv: Conventions):
        self.corpus = Corpus(spec, conv)
        self.spec, self.conv = spec, conv
        self.chapters = [c for c in self.corpus.chapters().values() if c is not None]

    def step(self, ident: str):
        for chapter in self.chapters:
            for node in chapter.nodes:
                if node.id == ident:
                    return chapter, node
        return None

    def requirement(self, ident: str):
        for chapter in self.chapters:
            for node in chapter.nodes:
                for req in node.requirements:
                    if req.id == ident:
                        return chapter, node, req
        return None

    def row(self, ident: str):
        """An information row, by its id, with the step that holds it."""
        for chapter in self.chapters:
            for node in chapter.nodes:
                for row in node.rows:
                    if row.row_id == ident:
                        return chapter, node, row
        return None

    def terms(self, asked: str) -> list:
        """Every glossary row in the corpus whose term is ``asked``, whatever its case, as
        ``(chapter, term, meaning, line)`` — a word stated in two chapters is stated twice."""
        found = []
        for chapter in self.chapters:
            glossary = chapter.document.section("Glossary", 2)
            for table in (glossary.tables() if glossary else ()):
                for index, cells in enumerate(table.rows):
                    if len(cells) >= 2 and cells[0].plain.strip().casefold() == asked.strip().casefold():
                        found.append((chapter, cells[0].plain.strip(), cells[1].quoted(), table.line_of(index)))
        return found

    def kinded(self, ident: str):
        """A decision or a parameter, stated under a step or for a chapter's whole flow."""
        for chapter in self.chapters:
            if ident in chapter.kinded or any(ident in n.kinded for n in chapter.nodes):
                return chapter
        return None

    def chapter(self, ident: str):
        for chapter in self.chapters:
            if ident in (chapter.path.name, chapter.path.stem):
                return chapter
        return None


def _neighbours(chapter: nodes.Chapter, node: nodes.Node) -> tuple[list, list]:
    """The steps the flow runs directly before and after this one, a decision passed through."""
    steps = {n.id for n in chapter.nodes}
    return (chapter.flow.steps_before(node.id, among=steps),
            chapter.flow.steps_after(node.id, among=steps))


def _owner(chapter: nodes.Chapter, line: int) -> str:
    """The step a line (counted from 1) sits in, or the chapter's own name above its steps."""
    return chapter.owner_of(line) or chapter.path.stem


def _named_in(corpus: _Lookup, ident: str, own: tuple = ()) -> str:
    """Where else the corpus names ``ident`` (`spe6-3-1-sr08`): by step and line, never in a
    drawing, which is where a step is declared, and never on the lines that declare it."""
    an_id = named_id_pattern(corpus.conv)
    found: dict = {}
    for chapter in corpus.chapters:
        for number, line in chapter.document.prose():
            if (chapter.path, number) in own:
                continue
            if any(m.group(0) == ident for m in an_id.finditer(line)):
                found.setdefault(_owner(chapter, number), []).append(number)
    if not found:
        return "Named in: nowhere else in the spec"
    return "Named in: " + ", ".join(f"{who} ({', '.join(map(str, at))})" for who, at in found.items())


def _header(chapter: nodes.Chapter, first: int, last: int) -> str:
    return f"{chapter.path} lines {first}-{last} · last updated {_stamp(chapter)}"


def _step(corpus: _Lookup, chapter: nodes.Chapter, node: nodes.Node) -> str:
    first, last = _step_lines(chapter, node.id)
    before, after = _neighbours(chapter, node)
    wholes = {req.id: _requirement(chapter, node.id, req.id)[0] for req in node.requirements}
    named = _named_in(corpus, node.id, ((chapter.path, first),))

    def render(level: int) -> str:
        """0 whole; 1 the neighbours' stories left out; 2 the neighbours; 3 requirements cut."""
        out = [f"{node.id} · {node.title}", _header(chapter, first, last), ""]
        if node.story:
            out += [node.story, ""]
        for title, takes in (("Takes", True), ("Gives", False)):
            rows = [r for r in node.rows if r.is_in == takes]
            if rows:
                out += [f"{title}:"] + [
                    f"  {r.row_id}  {r.description} — required {r.required}, {r.provenance}"
                    for r in rows] + [""]
        cut = []
        for kind, heading in SECTIONS:
            held = [r for r in node.requirements if r.kind == kind]
            if held:
                out.append(f"{heading}:")
                for req in held:
                    text = wholes[req.id]
                    if level >= 3 and len(text) > CUT:
                        text = text[:CUT].rstrip() + " …"
                        cut.append(req.id)
                    out.append(f"  {req.id} - {text}")
                out.append("")
        if level < 2 and (before or after):
            out.append("Neighbours:")
            for label, ids in (("before", before), ("after", after)):
                for ident in ids:
                    other = corpus.step(ident)[1]
                    story = f" — {other.story}" if level == 0 and other.story else ""
                    out.append(f"  {label}: {ident} · {other.title}{story}")
            out.append("")
        if level:
            left = []
            near = (before + after)[:1]
            if (before or after) and level == 1:
                left.append((" the neighbours' stories", near))
            if (before or after) and level >= 2:
                left.append((" the neighbours", near))
            if cut:
                left.append((f" the end of each requirement of more than {CUT} characters", cut[:1]))
            if left:
                said = "; ".join(f"{what} (goldspec show {ex[0]} fetches one)" if ex else what
                                 for what, ex in left)
                out += [f"Left out to stay within {LIMIT} bytes:{said}.", ""]
        out += [named, ""]
        asks = [f"goldspec show {i}" for i in (*before, *after)]
        asks.append(f"goldspec show {chapter.path.name} (this chapter's steps)")
        out.append("Ask next: " + " · ".join(asks))
        return "\n".join(out) + "\n"

    for level in range(4):
        text = render(level)
        if len(text.encode()) <= LIMIT:
            break
    return text


def _requirement_part(corpus: _Lookup, chapter: nodes.Chapter, node: nodes.Node,
                      req: nodes.Requirement) -> str:
    text, first, last = _requirement(chapter, node.id, req.id)
    own = tuple((chapter.path, n) for n in range(first, last + 1))
    return "\n".join([
        f"{req.id} · {KIND[req.kind]} of step {node.id} · {node.title}",
        _header(chapter, first, last), "", f"{req.id} - {text}", "",
        _named_in(corpus, req.id, own), "",
        f"Ask next: goldspec show {node.id} (the step it belongs to)"]) + "\n"


def _row_part(corpus: _Lookup, chapter: nodes.Chapter, node: nodes.Node, row: nodes.Row) -> str:
    """An information row as the step states it (`spe6-3-1-sr10`)."""
    first, last = _step_lines(chapter, node.id)
    lines = chapter.text.splitlines()
    line = next(n for n in range(first, last + 1) if lines[n - 1].startswith(f"| {row.row_id} |"))
    return "\n".join([
        f"{row.row_id} · information row of step {node.id} · {node.title}", _header(chapter, line, line), "",
        f"{row.io}: {row.description} — required {row.required}, {row.provenance}", "",
        _named_in(corpus, row.row_id, ((chapter.path, line),)), "",
        f"Ask next: goldspec show {node.id} (the step that holds it)"]) + "\n"


def _term_part(chapter: nodes.Chapter, term: str, meaning: str, line: int) -> str:
    """A glossary term with its meaning as the glossary states it (`spe6-3-1-sr11`)."""
    return "\n".join([
        f"{term} · glossary term of {chapter.path.name}", _header(chapter, line, line), "", meaning, "",
        f"Ask next: goldspec show {chapter.path.name} (this chapter's steps)"]) + "\n"


def _kinded_part(corpus: _Lookup, chapter: nodes.Chapter, ident: str) -> str:
    """The paragraph that states a decision or a parameter (`spe6-3-1-sr07`)."""
    paragraph = chapter.document.declaring(ident)
    start, end = paragraph.line, paragraph.last()
    text = paragraph.text.quoted()
    owner = _owner(chapter, start)
    where = (f"the whole flow of {chapter.path.name}" if owner == chapter.path.stem
             else f"step {owner} · {chapter.node(owner).title}")
    own = tuple((chapter.path, n) for n in range(start, end + 1))
    kind = GRAMMAR.declared_kind(ident)
    return "\n".join([
        f"{ident} · {kind} of {where}", _header(chapter, start, end), "", text, "",
        _named_in(corpus, ident, own), "",
        f"Ask next: goldspec show {owner if owner != chapter.path.stem else chapter.path.stem}"
        f" ({'the step it is stated under' if owner != chapter.path.stem else 'this chapter'})"]) + "\n"


def _chapter_part(chapter: nodes.Chapter) -> str:
    steps = [(n.id, n.title) for n in chapter.nodes]
    head = [chapter.document.title() or chapter.path.name,
            _header(chapter, 1, len(chapter.text.splitlines())), ""]
    asks = f"Ask next: goldspec show {steps[0][0]}" if steps else "Ask next: goldspec show"
    text = "\n".join([*head, *[f"  {i} · {t}" for i, t in steps], "", asks]) + "\n"
    if steps and len(text.encode()) > LIMIT:
        text = "\n".join([*head, "  " + " ".join(i for i, _ in steps), "",
                          f"Left out to stay within {LIMIT} bytes: the titles "
                          f"(goldspec show {steps[0][0]} fetches one step).", "", asks]) + "\n"
    return text


#: What sets one part from the next when several are asked for (`spe6-3-1-sr09`).
RULE = "\n---\n\n"


def nothing_named(ident: str) -> str:
    return (f"no step, requirement, unknown, information row, decision, parameter, glossary term or chapter named {ident}; "
            "goldspec show, with no ID, lists the chapters")


def _part(corpus: _Lookup, ident: str | None) -> str:
    spec, conv = corpus.spec, corpus.conv
    if not ident:
        rows = reading_order(spec, conv, corpus.corpus)[0]
        first = Path(rows[0][1]).stem if rows else ""
        return render_reading_order(spec, conv, corpus.corpus) + (
            f"\nAsk next: goldspec show {first} (one chapter's steps)\n" if first else "")
    if (step := corpus.step(ident)):
        return _step(corpus, *step)
    if (req := corpus.requirement(ident)):
        return _requirement_part(corpus, req[0], req[1], req[2])
    if (row := corpus.row(ident)):
        return _row_part(corpus, *row)
    if (chapter := corpus.kinded(ident)):
        return _kinded_part(corpus, chapter, ident)
    if (chapter := corpus.chapter(ident)):
        return _chapter_part(chapter)
    if (terms := corpus.terms(ident)):
        return RULE.join(_term_part(*term) for term in terms)
    raise NothingNamed(ident)


def show(spec: Path, conv: Conventions, ident: str | None) -> str:
    """The part named, or the chapters in reading order for none. Raises :class:`NothingNamed`."""
    return _part(_Lookup(spec, conv), ident)


@dataclass(frozen=True)
class Source:
    """One id's lines: ``start`` to ``end`` of ``file``, counted from 1 and both included."""

    id: str
    file: str
    start: int
    end: int
    source: str


def _spans(corpus: _Lookup, ident: str) -> list:
    """``(chapter, first, last)`` for what ``ident`` names, in the order :func:`_part` answers."""
    if (step := corpus.step(ident)):
        return [(step[0], *step[1].span)]
    if (req := corpus.requirement(ident)):
        return [(req[0], req[2].line, req[2].last or req[2].line)]
    if (row := corpus.row(ident)):
        first, last = row[1].span
        lines = row[0].text.split("\n")
        line = next(n for n in range(first, last + 1) if lines[n - 1].startswith(f"| {ident} |"))
        return [(row[0], line, line)]
    if (chapter := corpus.kinded(ident)):
        paragraph = chapter.document.declaring(ident)
        return [(chapter, paragraph.line, paragraph.last())]
    if (chapter := corpus.chapter(ident)):
        return [(chapter, 1, len(chapter.text.rstrip("\n").split("\n")))]
    return [(chapter, line, line) for chapter, _, _, line in corpus.terms(ident)]


def sources(spec: Path, conv: Conventions, idents: list[str]) -> tuple[list, list]:
    """Each id's :class:`Source`, in the order asked, and the ids that named nothing."""
    corpus = _Lookup(spec, conv)
    found, missing = [], []
    for ident in idents:
        spans = _spans(corpus, ident)
        if not spans:
            missing.append(ident)
        for chapter, first, last in spans:
            text = "\n".join(chapter.text.split("\n")[first - 1:last])
            found.append(Source(ident, str(chapter.path), first, last, text))
    return found, missing


def show_all(spec: Path, conv: Conventions, idents: list[str]) -> tuple[str, list[str]]:
    """Each id's part in the order asked, set apart by a rule, and the ids that named nothing.

    The spec is read once however many ids are asked (`spe6-3-1-nfr2`). An id that names nothing is
    said in its place and does not stop the others (`spe6-3-1-sr09`).
    """
    corpus = _Lookup(spec, conv)
    parts, missing = [], []
    for ident in idents:
        try:
            parts.append(_part(corpus, ident))
        except NothingNamed:
            missing.append(ident)
            parts.append(f"{ident} · {nothing_named(ident)}\n")
    return RULE.join(parts), missing
