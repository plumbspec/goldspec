"""``goldspec show`` — one part of the spec, handed by id (`spe6-3-1`).

For a reader with too little context to read a chapter: a step, a requirement or an unknown, a
chapter's step titles, or with no id the chapters in reading order. Every part is compact plain
text (`spe6-3-1-sr2`), says which file and lines it was read from and the chapter's stamp
(`spe6-3-1-sr6`), and ends with what can be asked next (`spe6-3-1-sr4`).

Read from the same :class:`~goldspec.nodes.Chapter` the gates read, so a part is derived and never a
second copy of the spec. The one thing it reads from the lines instead is a requirement's whole
text: the chapter parser keeps a requirement's first line, which is all the gates need, and a part
hands it whole (`spe6-3-1-sr5`).
"""

from __future__ import annotations

import re
from pathlib import Path

from goldspec import nodes
from goldspec.conventions import Conventions
from goldspec.specgate import _flow_files, named_id_pattern, chapter_title, reading_order, render_reading_order

#: What a part is held to, in bytes (`spe6-3-1-sr3`). Bytes because that is all this can count; what
#: a model's context takes of it is unmeasured (`spe6-3-1-u2`).
LIMIT = 4000

#: A requirement longer than this is cut to it when a step is otherwise too large.
CUT = 100

SECTIONS = (("ur", "User Requirements"), ("sr", "System Requirements"),
            ("nfr", "Non-Functional Requirements"), ("u", "Unknowns"))
KIND = {"ur": "user requirement", "sr": "system requirement", "nfr": "non-functional requirement",
        "u": "unknown"}

_STAMP = re.compile(r"^\*\*Last updated\*\*\s*(.+?)\s*$", re.M)
_KINDED = re.compile(r"^\*\*[^*]*`([A-Za-z]+\d*(?:-\d+)*-([PUD])\d+)`")
KINDED = {"P": "parameter", "D": "decision", "U": "unknown"}
_BULLET = re.compile(r"^\s*(?:[*+-]|\d+[.)])\s")


class NothingNamed(Exception):
    """The id is not a step, a requirement, an unknown or a chapter of this spec."""


def _stamp(chapter: nodes.Chapter) -> str:
    found = _STAMP.search(chapter.text)
    return found.group(1) if found else "no stamp"


def _ends(line: str) -> bool:
    """Whether a line closes whatever it follows: a heading, a rule, or a blank."""
    return not line.strip() or line.startswith("#") or line.strip() == "---"


def _step_lines(chapter: nodes.Chapter, node_id: str) -> tuple[int, int]:
    """First and last line, counted from 1, of the step's own block."""
    lines = chapter.text.splitlines()
    start = next(i for i, line in enumerate(lines)
                 if (m := nodes._NODE.match(line)) and m.group(1) == node_id)
    end = start
    for i in range(start + 1, len(lines)):
        if lines[i].startswith(("## ", "### ")) or lines[i].strip() == "---":
            break
        if lines[i].strip():
            end = i
    return start + 1, end + 1


def _requirement(chapter: nodes.Chapter, node_id: str, req_id: str) -> tuple[str, int, int]:
    """A requirement's whole text, its wrapped lines joined, and the lines it was read from."""
    lines = chapter.text.splitlines()
    first, last = _step_lines(chapter, node_id)
    opener = re.compile(rf"^\s*\*\s+{re.escape(req_id)}\s*[-\u2013\u2014]\s*(.+)$")
    for i in range(first - 1, last):
        found = opener.match(lines[i])
        if found:
            parts, end = [found.group(1).strip()], i
            while (end + 1 < last and not _ends(lines[end + 1])
                   and not _BULLET.match(lines[end + 1])):
                end += 1
                parts.append(lines[end].strip())
            return " ".join(parts), i + 1, end + 1
    raise NothingNamed(req_id)


class _Corpus:
    """The chapters of one spec, read once."""

    def __init__(self, spec: Path, conv: Conventions):
        self.spec, self.conv = spec, conv
        self.chapters = [c for path in _flow_files(spec, conv) if (c := nodes.read(path))]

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
    var = chapter.id2var.get(node.id)
    if var is None:
        return [], []
    steps = {n.id for n in chapter.nodes}
    backwards: dict = {}
    for a, targets in chapter.edges.items():
        for b in targets:
            backwards.setdefault(b, set()).add(a)

    def walk(edges: dict) -> list:
        found, seen, todo = [], {var}, [var]
        while todo:
            for nxt in sorted(edges.get(todo.pop(0), ())):
                if nxt in seen:
                    continue
                seen.add(nxt)
                ident = chapter.var2id.get(nxt)
                if ident in steps:
                    found.append(ident)
                else:
                    todo.append(nxt)
        return found

    return walk(backwards), walk(chapter.edges)


def _owner(chapter: nodes.Chapter, line: int) -> str:
    """The step a line (counted from 1) sits in, or the chapter's own name above its steps."""
    for node in chapter.nodes:
        first, last = _step_lines(chapter, node.id)
        if first <= line <= last:
            return node.id
    return chapter.path.stem


def _named_in(corpus: _Corpus, ident: str, own: tuple = ()) -> str:
    """Where else the corpus names ``ident`` (`spe6-3-1-sr8`): by step and line, never in a
    drawing, which is where a step is declared, and never on the lines that declare it."""
    an_id = named_id_pattern(corpus.conv)
    found: dict = {}
    for chapter in corpus.chapters:
        fenced = False
        for number, line in enumerate(chapter.text.splitlines(), 1):
            if line.lstrip().startswith("```"):
                fenced = not fenced
                continue
            if fenced or (chapter.path, number) in own:
                continue
            if any(m.group(0) == ident for m in an_id.finditer(line)):
                found.setdefault(_owner(chapter, number), []).append(number)
    if not found:
        return "Named in: nowhere else in the spec"
    return "Named in: " + ", ".join(f"{who} ({', '.join(map(str, at))})" for who, at in found.items())


def _header(chapter: nodes.Chapter, first: int, last: int) -> str:
    return f"{chapter.path} lines {first}-{last} · last updated {_stamp(chapter)}"


def _step(corpus: _Corpus, chapter: nodes.Chapter, node: nodes.Node) -> str:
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


def _requirement_part(corpus: _Corpus, chapter: nodes.Chapter, node: nodes.Node,
                      req: nodes.Requirement) -> str:
    text, first, last = _requirement(chapter, node.id, req.id)
    own = tuple((chapter.path, n) for n in range(first, last + 1))
    return "\n".join([
        f"{req.id} · {KIND[req.kind]} of step {node.id} · {node.title}",
        _header(chapter, first, last), "", f"{req.id} - {text}", "",
        _named_in(corpus, req.id, own), "",
        f"Ask next: goldspec show {node.id} (the step it belongs to)"]) + "\n"


def _kinded_part(corpus: _Corpus, chapter: nodes.Chapter, ident: str) -> str:
    """The paragraph that states a decision or a parameter (`spe6-3-1-sr7`)."""
    lines = chapter.text.splitlines()
    start = next(i for i, line in enumerate(lines)
                 if (m := _KINDED.match(line)) and m.group(1) == ident)
    end = start
    while end + 1 < len(lines) and lines[end + 1].strip():
        end += 1
    text = " ".join(line.strip() for line in lines[start:end + 1]).replace("**", "")
    owner = _owner(chapter, start + 1)
    where = (f"the whole flow of {chapter.path.name}" if owner == chapter.path.stem
             else f"step {owner} · {next(n.title for n in chapter.nodes if n.id == owner)}")
    own = tuple((chapter.path, n) for n in range(start + 1, end + 2))
    kind = KINDED[_KINDED.match(lines[start]).group(2)]
    return "\n".join([
        f"{ident} · {kind} of {where}", _header(chapter, start + 1, end + 1), "", text, "",
        _named_in(corpus, ident, own), "",
        f"Ask next: goldspec show {owner if owner != chapter.path.stem else chapter.path.stem}"
        f" ({'the step it is stated under' if owner != chapter.path.stem else 'this chapter'})"]) + "\n"


def _chapter_part(chapter: nodes.Chapter) -> str:
    steps = [(n.id, n.title) for n in chapter.nodes]
    head = [chapter_title(chapter.path) or chapter.path.name,
            _header(chapter, 1, len(chapter.text.splitlines())), ""]
    asks = f"Ask next: goldspec show {steps[0][0]}" if steps else "Ask next: goldspec show"
    text = "\n".join([*head, *[f"  {i} · {t}" for i, t in steps], "", asks]) + "\n"
    if steps and len(text.encode()) > LIMIT:
        text = "\n".join([*head, "  " + " ".join(i for i, _ in steps), "",
                          f"Left out to stay within {LIMIT} bytes: the titles "
                          f"(goldspec show {steps[0][0]} fetches one step).", "", asks]) + "\n"
    return text


#: What sets one part from the next when several are asked for (`spe6-3-1-sr9`).
RULE = "\n---\n\n"


def nothing_named(ident: str) -> str:
    return (f"no step, requirement, unknown, decision, parameter or chapter named {ident}; "
            "goldspec show, with no ID, lists the chapters")


def _part(corpus: _Corpus, ident: str | None) -> str:
    spec, conv = corpus.spec, corpus.conv
    if not ident:
        rows = reading_order(spec, conv)[0]
        first = Path(rows[0][1]).stem if rows else ""
        return render_reading_order(spec, conv) + (
            f"\nAsk next: goldspec show {first} (one chapter's steps)\n" if first else "")
    if (step := corpus.step(ident)):
        return _step(corpus, *step)
    if (req := corpus.requirement(ident)):
        return _requirement_part(corpus, req[0], req[1], req[2])
    if (chapter := corpus.kinded(ident)):
        return _kinded_part(corpus, chapter, ident)
    if (chapter := corpus.chapter(ident)):
        return _chapter_part(chapter)
    raise NothingNamed(ident)


def show(spec: Path, conv: Conventions, ident: str | None) -> str:
    """The part named, or the chapters in reading order for none. Raises :class:`NothingNamed`."""
    return _part(_Corpus(spec, conv), ident)


def show_all(spec: Path, conv: Conventions, idents: list[str]) -> tuple[str, list[str]]:
    """Each id's part in the order asked, set apart by a rule, and the ids that named nothing.

    The spec is read once however many ids are asked (`spe6-3-1-nfr2`). An id that names nothing is
    said in its place and does not stop the others (`spe6-3-1-sr9`).
    """
    corpus = _Corpus(spec, conv)
    parts, missing = [], []
    for ident in idents:
        try:
            parts.append(_part(corpus, ident))
        except NothingNamed:
            missing.append(ident)
            parts.append(f"{ident} · {nothing_named(ident)}\n")
    return RULE.join(parts), missing
