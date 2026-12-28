"""The node format — information and data live with the node that moves them.

**Why this exists.** A chapter used to carry one `## Input → process → output` section and one
`## Data definitions` table for the whole flow. That is the wrong altitude, and the symptom is
measurable: with nowhere per-node to put what a step consumes, what it holds and what constrains it,
all of it backs up into the claim. A trace row can reach **486 words** against a chapter average of
161, with twelve separate things wearing one id — a
claim, a decision, three pieces of history, a reading, a cross-reference, two constraints, and two
steps that had never been drawn because there was no flow for them to be steps in.

So a node owns its story, and beneath it the information it moves: one five-column table whose
every row carries an id, an `In` or an `Out`, and the provenance saying where it came from. There is
no chapter-level list of information and no `Held` column — a row is stated once, by the step that
moves it.

**What that buys, beyond tidiness.** Each row is a citable subject, so *does this step have the
information it needs* stops being a thing a reviewer checks and becomes a thing a run derives. And
each piece of information's producers and consumers are then already stated, which makes the
data-flow diagram derivable rather than drawn — nobody maintains it, and something produced by no
node or consumed by none is a dangling half-edge the checks can name.

**Reporting before gating.** Every corpus that exists predates this format. A gate demanding it would
fail all of them on the release that introduced it, so a chapter without a `## Nodes` section is read
the old way and counted, and never reaches the checks these chapters are held to. The
default flips when the corpora are converted. `spe3` is why this paragraph exists: a check that is
stated and not enforced has to say which it is.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from goldspec.diagram import Diagram
from goldspec.dialect import Dialect
from goldspec.document import Document, Section
from goldspec.finding import Code, Finding


#: The sections a node-format chapter carries, in the order they must appear. Two, and no more:
#: `## Nodes` replaces the older `## Story → test trace`, `## Input → process → output` and
#: `## Data definitions` together, because all three said something about a step from outside it.
#: Order is checked for the same reason `spe3` checks it: a glossary is looked up rather than read
#: through, and the only reliable way to be findable is to be in the same place every time.
#: `WORKING_NOTES` below is the one trailing heading exempt from the set.
SECTIONS = ("Nodes", "Glossary")

#: The `####` headings inside a node block, in the order they must appear. Information first
#: because a reader asks *what does this step take* before *what constrains it*; the three kinds of
#: requirement apart because each is argued with by a different reader; unknowns last because a
#: question is read after the claim it hangs off.
NODE_SECTIONS = ("Information", "User Requirements", "System Requirements",
                 "Non-Functional Requirements", "Unknowns")

#: The id suffix each requirement kind carries. A row is `inf`, and it is parsed with the table.
KINDS = {"User Requirements": "ur", "System Requirements": "sr",
         "Non-Functional Requirements": "nfr", "Unknowns": "u"}

#: A trailing section a chapter may carry and a gate ignores. It says of itself that it is not part
#: of the chapter, which is what makes ignoring it honest rather than lenient.
WORKING_NOTES = "Working notes"

#: A node opens a `###` block and carries its id first: `ch1-2 · check availability`. The id may have
#: been set apart in the heading or not; the separator may be `·`, `—` or `-`.
_NODE_HEADING = re.compile(r"^([A-Za-z]+\d[\w.\-]*\d|[A-Za-z]+\d)\s*[\u00b7\u2014-]?\s*(.*)$")


def names_in(description: str) -> tuple:
    """What one Information row names.

    Backticked element names where the row has them; otherwise the description itself. A row may
    legitimately name a thing the corpus does not define — *the team's own backlog* — and that row
    still moves something, still has a provenance, and still has to chain.
    """
    found = re.findall(r"`([^`]+)`", description)
    if found:
        return tuple(found)
    text = description.strip()
    return (text,) if text and text != "—" else ()


@dataclass(frozen=True)
class Requirement:
    """One requirement or unknown, read once with the node that carries it."""

    node_id: str
    id: str
    #: ``ur`` · ``sr`` · ``nfr`` · ``u``
    kind: str
    text: str
    #: The lines it is written on, so a part of the spec can say where it came from.
    line: int = 0
    last: int = 0


@dataclass(frozen=True)
class Row:
    """One row of a node's Information table, read once and shared.

    **This type exists so nothing reads the table twice.** The parser and the checks each used to
    scan the markdown for themselves, against a regex each module kept its own copy of, and they
    disagreed: one fell back to the description where a row named no element and the other did not,
    so a row saying *the team's list of what is in flight* was a consumed thing nothing could ever
    supply. A shared rule was not enough, because two readings of one row can still diverge in what
    they do with it. A shared *object* cannot.
    """

    node_id: str
    row_id: str
    #: ``In`` or ``Out``, normalised.
    io: str
    description: str
    #: What the row names, by the one rule above.
    names: tuple
    required: str
    provenance: str
    #: Whether the row sets the elements it names apart from its words, as against describing something
    #: in prose. A row naming an element is the ordinary case; one that only describes is where a step
    #: may have been restated as a row.
    named: bool = False

    @property
    def is_in(self) -> bool:
        return self.io == "In"


@dataclass(frozen=True)
class Node:
    """One step. A user story, and the information it moves.

    What it moves is its ``rows`` and nothing else — ``consumes`` and ``produces`` are derived from
    them, so there is no second place for a caller to disagree with.
    """

    id: str
    title: str
    #: The node's Information table, parsed once.
    rows: tuple = ()
    #: The constraints and open questions stated under this node.
    requirements: tuple = ()
    #: The `####` headings this node carries, in the order it carries them.
    sections: tuple = ()
    #: Ids of the decisions and parameters stated under this node.
    kinded: tuple = ()
    #: Bullets that open with a requirement-shaped id and that nothing could read.
    malformed: tuple = ()
    #: Rows of a five-column table that the row parser could not read.
    unreadable: tuple = ()
    #: The blockquote under the heading — *as a role I want something so that a goal*. What the old
    #: trace row's claim became, and the reason a backlog is still readable off a converted chapter:
    #: the title says what the step is called and only this says what somebody wants.
    story: str = ""
    #: The first and last line of the step's own block.
    span: tuple = (0, 0)

    @property
    def consumes(self) -> tuple:
        return tuple(n for row in self.rows if row.is_in for n in row.names)

    @property
    def produces(self) -> tuple:
        return tuple(n for row in self.rows if not row.is_in for n in row.names)

    @property
    def touches(self) -> set:
        return set(self.consumes) | set(self.produces)


@dataclass(frozen=True)
class Chapter:
    """One chapter, read once. ``None`` from :func:`read` where a chapter is not in this format.

    **This is the hand-off, and it is the only one.** The tool this method is delivered beside
    learned the same lesson from the other end: an adapter watches a run once and emits a manifest,
    the core derives every status from that manifest, and nothing downstream is allowed to go back
    and observe for itself — because two observers of one run are two answers waiting to differ.

    A chapter is the same shape of problem. The markdown is read here, once, into nodes, rows and
    the flow's edges; every check is a pure function of what this carries. A check that re-scanned
    the source would be a second observer, and the first thing two of them did was disagree about
    what a row names.

    ``text`` is here for the checks that genuinely read prose — a stamp, an attribution, a claim
    about build status. They read it *from here* rather than opening the file again, so there is
    still one read.
    """

    path: Path
    nodes: tuple = ()
    #: The chapter's own source, so a prose check needs no second read.
    text: str = ""
    #: The flow, read once by whichever notation the chapter is drawn in. What leads where, which ids
    #: are drawn and which are drilled into are asked of this and never rebuilt from edges.
    flow: Diagram = Diagram((), (), (), ())
    #: Decisions and parameters stated for the whole flow, above `## Nodes`. A constraint that
    #: genuinely is not one step's — a regulatory clock binding the whole process — has nowhere
    #: else to go, and hanging it on whichever node happens to start is bending the model to fit
    #: the tool. It is read here so that it is still a subject: it was parsed only inside node
    #: blocks, so one written where the format says to write it was declared nowhere, cited
    #: nowhere, and namespaced to nothing — `zz9-D9` between the diagram and `## Nodes` passed.
    kinded: tuple = ()
    #: What the chapter was read from, so a check that needs a heading or a line asks it.
    document: Document = Document((), "")

    @property
    def name(self) -> str:
        return self.path.name

    def node(self, ident: str) -> "Node | None":
        return next((n for n in self.nodes if n.id == ident), None)

    def owner_of(self, line: int) -> str:
        """The step a line (counted from 1) sits in, or `""` above the steps."""
        return next((n.id for n in self.nodes if n.span[0] <= line <= n.span[1]), "")


def mermaid_blocks(text: str) -> list[str]:
    """Every block a chapter draws its flow in, in the order it draws them, as the lines between the
    fence's marks. Read through the dialect; kept for callers that hold only text."""
    dialect = Dialect.default()
    return ["\n".join(("", block.source, "")) for block in dialect.read(text).fences(dialect.notation.fence)]


def read_flow(text: str) -> tuple[dict, dict, tuple]:
    """``(edges, var -> node id, ids drawn as sub-flows)`` — the flow as it was handed out before a
    chapter carried a `Diagram`. Derived from one, so the two cannot disagree."""
    dialect = Dialect.default()
    flow = dialect.flow(dialect.read(text))
    return flow.leads_to(), flow.steps(), flow.subflow_ids()


def _node(document: Document, block: Section, node_id: str, title: str) -> Node:
    """One step, read from the section that holds it."""
    information = [table.information() for table in block.tables()]
    rows = tuple(
        Row(row.owner, row.row_id, row.io, row.description.as_written(), row.names, row.required,
            row.provenance, named=bool(row.description.code))
        for info in information for row in info.rows)
    told = block.quote()
    requirements = tuple(Requirement(req.owner, req.id, req.kind, req.text, req.line, req.end)
                         for req in block.requirements())
    read_ids = {req.id for req in requirements}
    return Node(node_id, title, rows,
                requirements=requirements,
                sections=tuple(str(heading.text) for heading in block.headings(4)),
                kinded=tuple(sorted({p.declared_id() for p in block.paragraphs() if p.declared_id()})),
                malformed=tuple(sorted(set(block.unread_requirements()) - read_ids)),
                unreadable=tuple(document.lines(unread.line, unread.line).strip()
                                 for info in information for unread in info.unreadable),
                story=str(told.text).strip() if told else "", span=block.span())


def read(path: Path, dialect: Dialect | None = None) -> Chapter | None:
    """Parse a chapter written in the node format, or ``None`` if it is not in it.

    Detection is the presence of a `## Nodes` section and nothing cleverer. A chapter half-converted
    is not a state to guess at: it either states its nodes or it does not.

    Read through ``dialect``, so a chapter in any format and drawn in any notation arrives as the same
    chapter. Left out, it is Markdown with Mermaid.
    """
    dialect = dialect or Dialect.default()
    text = Path(path).read_text(encoding="utf-8")
    return chapter_of(Path(path), text, dialect.read(text), dialect)


def chapter_of(path: Path, text: str, document: Document, dialect: Dialect) -> Chapter | None:
    """The chapter a document already read is, or ``None`` where it is not in the node format.

    Split from :func:`read` so whoever has read the file once can make the chapter from what it read
    and not open the file again (`goldspec.corpus`).
    """
    section = document.section("Nodes", 2)
    if section is None:
        return None
    nodes = []
    for block in section.within(3):
        found = _NODE_HEADING.match(str(block.heading.text))
        if found:
            nodes.append(_node(document, block, found.group(1), found.group(2).strip()))
    # Everything above `## Nodes` — the title, the stamp, the story, the diagram, and any constraint
    # stated for the flow as a whole.
    flow_level = tuple(sorted({p.declared_id() for p in document.before(section).paragraphs()
                               if p.declared_id()}))
    return Chapter(path, tuple(nodes), text, dialect.flow(document), flow_level, document)


def faults(chapter: Chapter, prefix: str, in_flow: set) -> list:
    """What is wrong with one node-format chapter.

    ``in_flow`` is the set of ids the chapter's process flow draws, so a node the flow does not
    carry and a node drawn but never expanded are both nameable.

    What a step moves is **not** checked against a list here. It is stated in the row that moves it,
    with a provenance, and what answers *does this arrive from anywhere* is the chain, the
    provenance and the cross-flow checks in `review`.
    """
    found = []
    name = chapter.path.name

    # Off the chapter this was handed, and with fenced blocks removed first. It re-read the file
    # — a second observer, against a page promising exactly one — and scanned raw, so a chapter
    # quoting a `##` heading inside a code block was told its section set was wrong. The two
    # defects are the same one: a check that goes back to the source forms its own opinion of what
    # a line is.
    headings = [str(heading.text) for heading in chapter.document.headings(2)]
    # A section that says of itself it is not part of the chapter is not held to the set — and it
    # has to be TRAILING. The exemption was granted wherever the heading sat, so the two passages
    # saying it "goes last" were enforced by nothing, and a chapter could open with its working
    # notes and still pass. The heading keeps its own wording after the name (`## Working notes —
    # not part of the chapter`), which is the corpus convention and the whole reason ignoring it
    # is honest rather than lenient.
    carried = tuple(headings)
    while carried and carried[-1].startswith(WORKING_NOTES):
        carried = carried[:-1]
    owed = SECTIONS
    if carried != owed:
        found.append(Finding(Code.CHAPTER_SECTIONS, f"{name}: sections are {list(carried)}, not {list(owed)} — a reader looking "
                     "for the glossary should never have to hunt for it"))

    if not chapter.nodes:
        found.append(Finding(Code.CHAPTER_NO_NODES, f"{name}: a Nodes section that declares no nodes — a chapter states its steps, "
                     "or nothing can be checked about them"))

    kinded_seen = set()
    for kinded in chapter.kinded:
        if not kinded.startswith(prefix):
            found.append(Finding(Code.ID_FLOW_LEVEL_NOT_NAMESPACED, f"{name}#{kinded} is stated for the whole flow and is not namespaced to "
                         f"its chapter — expected {prefix}-<kind><n>"))
        kinded_seen.add(kinded)

    seen, requirements_seen = set(), set()
    for node in chapter.nodes:
        if not node.id.startswith(prefix):
            found.append(Finding(Code.ID_NODE_NOT_NAMESPACED, f"{name}#{node.id} is not namespaced to its chapter — expected "
                         f"{prefix}-<n>, or the file name carries the wrong number for the step it "
                         f"expands; a citation from another chapter must never be ambiguous"))
        if node.id in seen:
            found.append(Finding(Code.NODE_EXPANDED_TWICE, f"{name}#{node.id} is expanded more than once — a node says one thing, and "
                         "an id carrying two is answered for by whichever is read first"))
        seen.add(node.id)

        if not node.rows:
            found.append(Finding(Code.NODE_NO_INFORMATION, f"{name}#{node.id} states no information at all — a step that consumes "
                         "nothing and produces nothing is scenery, not a step"))


        for kinded in node.kinded:
            if not kinded.startswith(prefix):
                found.append(Finding(Code.ID_KINDED_NOT_NAMESPACED, f"{name}#{kinded} is not namespaced to its chapter"))
            # Flow-level and node-level decisions share one number series per chapter, which is
            # only true if something holds them to it.
            if kinded in kinded_seen:
                found.append(Finding(Code.ID_KINDED_STATED_TWICE, f"{name}#{kinded} is stated more than once — a subject says one "
                             f"thing, and an id carrying two is answered for by whichever is "
                             f"read first"))
            kinded_seen.add(kinded)

        # The four headings, present and in order. A constraint is argued with by a different
        # reader depending on its kind, so a node that runs them together, drops one or reorders
        # them costs every later reader the same search.
        if node.sections and tuple(node.sections) != NODE_SECTIONS:
            found.append(Finding(Code.NODE_SECTIONS, f"{name}#{node.id} states {list(node.sections)}, not "
                         f"{list(NODE_SECTIONS)} — a reader looking for what constrains a step "
                         f"should never have to hunt for it"))

        for line in node.unreadable:
            found.append(Finding(Code.ROW_UNREADABLE, f"{name}#{node.id} has a table row nothing can read — a row is "
                         f"`| <id>-infN | In or Out | <description> | <required> | <provenance> |`, "
                         f"and one written otherwise is dropped before every check sees it: {line}"))

        for row in node.rows:
            # The same rule a requirement is already held to. A row named `ch1-1-inf9` under node
            # `ch1-3` resolves to whichever a reader finds first, and only one of the two id
            # families was checked — with nothing saying which.
            if row.node_id != node.id:
                found.append(Finding(Code.ROW_UNDER_THE_WRONG_NODE, f"{name}#{row.row_id} is stated under {node.id} and named for "
                             f"{row.node_id} — a row is filed on the step that moves it"))

        for rid in node.malformed:
            found.append(Finding(Code.REQUIREMENT_UNREADABLE, f"{name}#{rid} is written in a shape nothing reads — a requirement bullet "
                         f"is `* {rid} - <what it requires>`, with a hyphen between the id and the "
                         f"text. Written otherwise it parses as nothing, and no check holds it"))

        for req in node.requirements:
            # A requirement belongs to the step it constrains, and says so in its id.
            if req.node_id != node.id:
                found.append(Finding(Code.REQUIREMENT_UNDER_THE_WRONG_NODE, f"{name}#{req.id} is stated under {node.id} and named for "
                             f"{req.node_id} — a constraint is filed on the step it constrains"))
            if req.id in requirements_seen:
                found.append(Finding(Code.REQUIREMENT_STATED_TWICE, f"{name}#{req.id} is stated more than once — an id carrying two "
                             f"claims is answered for by whichever is read first"))
            requirements_seen.add(req.id)

    # A node drawn and never expanded is the half that goes unnoticed: the diagram looks complete.
    for drawn in sorted({i for i in in_flow if i.startswith(prefix)} - seen):
        found.append(Finding(Code.FLOW_DRAWN_WITHOUT_A_NODE, f"{name}#{drawn} is drawn in the flow and has no node block — the diagram is "
                     "the authority and the expansion is what a reader follows it into"))
    # Against every id the diagram draws, namespaced or not: a step drawn under the wrong number is
    # misnumbered, which the namespace fault already says, and is not missing from the flow.
    for expanded in sorted(seen - in_flow):
        found.append(Finding(Code.FLOW_NODE_NOT_DRAWN, f"{name}#{expanded} has a node block and is not in the flow — a step nothing "
                     "reaches cannot be performed"))


    return found
