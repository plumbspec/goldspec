"""The contract between goldspec and the notation a flow is drawn in.

goldspec needs a handful of things from a diagram: which steps it draws, what joins them, which of
them hang off the flow instead of being part of it, which are expanded elsewhere, what each is
called, and what the author said about the notation's own rules. It does not need Mermaid. Mermaid
is how those things are drawn today, and it is the wrong thing to have woven through the gates:

* **Two readers, which disagree.** `flowcheck` reads shapes, classes, dotted and thick arrows and
  `<-->`; `nodes.read_flow` splits a line on `-->` and keeps the halves that are bare words. The
  first answers *where does the flow start and end*, the second answers everything else — what
  leads into a step, what a sub-flow expands, what `goldspec show` prints before and after one.
  On `A --> B <--> C` they find seven edges and three. The arrow fix to `flowcheck` reached one of
  the two.
* **The notation's rules in the gates.** What counts as an arrow, a shape, a class, a fence, and
  what a bare bracket does to a render, are Mermaid's, and they are written wherever the gate that
  needed them was.

So there is a **contract** (`goldspec.diagram`: the primitives, and what a notation must do to
supply them) and **a module on the far side of it** (`goldspec.mermaid`). Everything else in goldspec
reads a `Diagram` and nothing else.

These tests are the contract, written before the move. They are in four parts:

1. what the primitives are;
2. what any notation must do — one suite, run against Mermaid and against a notation written in
   this file that is not Mermaid at all, so the contract is shown to be implementable without it;
3. what a `Diagram` answers about itself, with no notation in sight;
4. that the gates are wired through the contract: they read through one object, handed to them.

**How it is built** (the rules are held by `test_design`, and are the reason for the shapes below):

* *Behaviour lives with the data it is about.* A `Diagram` answers where a flow starts, what leads
  into a step and what a step reaches; the gates ask it, and never read its edges to work it out.
  The first cut of these tests wrote those as functions over a bag of fields, which is how two
  readers came to answer differently: each caller did its own sum.
* *Composition.* A `Dialect` is a document format and a notation, held, not inherited from. A
  notation is a structural `Protocol`, so a class meets it by having the methods, and the toy one
  below extends nothing.
* *Nothing global.* No registry to add to and remove from: the gates are handed the dialect they
  read through, and a test hands them another. There is no key in `goldspec.toml` to choose one — a
  second notation is a capability somebody has asked for, and nobody has.
"""

from __future__ import annotations

import ast
import dataclasses
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "goldspec"


# ---- a notation that is not Mermaid ----------------------------------------------------------
#
# Written here, in the tests, because a contract only one implementation has met is a description
# of that implementation. This one is a line-per-fact notation, written under the fence word `toy`.
# It is small on purpose: every line is one primitive. It does not find its own fences: the document
# does that (`test_document_contract`), and a notation is handed the fence it owns.
#
#     node HANDLE KIND ROLE "label"        KIND is step, subflow or parameter
#     edge A -> B                          one way
#     edge A <-> B                         both ways
#     role NAME                            a role the diagram defines
#     link HANDLE target                   a link from a node to something outside the diagram


class Toy:
    name = "toy"
    fence = "toy"
    _NODE = re.compile(r'^node (\w+) (step|subflow|parameter) (\S+) "(.*)"$')
    _EDGE = re.compile(r"^edge (\w+) (->|<->) (\w+)$")
    _ROLE = re.compile(r"^role (\w+)$")
    _LINK = re.compile(r"^link (\w+) (\S+)$")

    def read(self, block):
        from goldspec.diagram import Diagram, Edge, Link, Node, Role

        nodes, edges, roles, links = [], [], [], []
        for at, line in enumerate(block.source.split("\n"), start=block.line + 1):
            line = line.strip()
            if node := self._NODE.match(line):
                role = node.group(3)
                nodes.append(Node(node.group(1), node.group(4), node.group(2),
                                  "" if role == "-" else role))
            elif edge := self._EDGE.match(line):
                a, arrow, b = edge.groups()
                edges.append(Edge(a, b))
                if arrow == "<->":
                    edges.append(Edge(b, a))
            elif role := self._ROLE.match(line):
                roles.append(Role(role.group(1), at))
            elif link := self._LINK.match(line):
                links.append(Link(link.group(1), link.group(2), at))
        return Diagram(tuple(nodes), tuple(edges), tuple(roles), tuple(links), line=block.line)

    def faults(self, block):
        from goldspec.diagram import Fault

        known = (self._NODE, self._EDGE, self._ROLE, self._LINK)
        return [Fault(block.line + number, f"`{line.strip()}` is not a line this notation reads")
                for number, line in enumerate(block.source.splitlines(), start=1)
                if line.strip() and not any(pattern.match(line.strip()) for pattern in known)]


TOY_FLOW = """\
node START step terminal "START"
node TAKE step process "ch1-1 take the order"
node PAY subflow process "ch1-2 charge once"
node ASK step question "is it paid?"
node TUNE parameter parameter "P1 retries"
node DONE step good "END"
edge START -> TAKE
edge TAKE <-> PAY
edge PAY -> ASK
edge ASK -> DONE
edge ASK -> TAKE
edge TUNE -> PAY
role terminal
role process
role question
role parameter
role good
link TAKE tests/test_take.py
"""

MERMAID_FLOW = """\
flowchart TD
    START([START]):::terminal
    TAKE[ch1-1 take the order]:::process
    PAY[[ch1-2 charge once]]:::process
    ASK{is it paid?}:::question
    TUNE>"P1 retries"]:::parameter
    DONE([END]):::good
    START --> TAKE <--> PAY --> ASK
    ASK -->|yes| DONE
    ASK -->|no| TAKE
    TUNE --> PAY
    click TAKE "tests/test_take.py"

    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;
    classDef question fill:#fdf3d8,stroke:#b8860b,color:#0b0b0b;
    classDef parameter fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;
"""

#: One line each notation cannot read, and a marker to find it by, so the line a fault names can be
#: held against where the line really is.
MERMAID_BROKEN = "    BAD[ch1-9 pay (twice)]:::process"
TOY_BROKEN = "this is not a line"


def _mermaid():
    from goldspec.mermaid import Mermaid

    return Mermaid()


#: name -> (how to get the notation, a drawing of the canonical flow, a line it cannot read, and
#: the fence word it is written under).
NOTATIONS = {
    "mermaid": (_mermaid, MERMAID_FLOW, MERMAID_BROKEN, "mermaid"),
    "toy": (Toy, TOY_FLOW, TOY_BROKEN, "toy"),
}

#: What both drawings say, as primitives. Every notation is held to exactly this.
EXPECTED_NODES = {
    "START": ("START", "step", "terminal"),
    "TAKE": ("ch1-1 take the order", "step", "process"),
    "PAY": ("ch1-2 charge once", "subflow", "process"),
    "ASK": ("is it paid?", "step", "question"),
    "TUNE": ("P1 retries", "parameter", "parameter"),
    "DONE": ("END", "step", "good"),
}
EXPECTED_EDGES = {
    ("START", "TAKE"), ("TAKE", "PAY"), ("PAY", "TAKE"), ("PAY", "ASK"),
    ("ASK", "DONE"), ("ASK", "TAKE"), ("TUNE", "PAY"),
}
EXPECTED_ROLES = {"terminal", "process", "question", "parameter", "good"}
EXPECTED_LINKS = {("TAKE", "tests/test_take.py")}


def _fences(notation, text: str) -> list:
    """The blocks of `text` written under the notation's fence word — found by the document."""
    from goldspec.markdown import Markdown

    return Markdown().read(text).fences(notation.fence)


def _chapter(fence: str, body: str) -> str:
    """Prose above and below, so a block's line number is not simply 1."""
    return f"# A chapter\n\nProse.\n\n```{fence}\n{body.rstrip()}\n```\n\nMore prose.\n"


@pytest.fixture(params=sorted(NOTATIONS))
def drawn(request):
    """``(notation, a chapter drawing the canonical flow, a line it cannot read, the fence)``."""
    make, flow, broken, fence = NOTATIONS[request.param]
    return make(), _chapter(fence, flow), broken, fence


# ---- 1. the primitives -----------------------------------------------------------------------


def test_the_primitives_are_plain_immutable_values():
    """A notation hands goldspec values and goldspec cannot be handed a live object whose answers
    change under it: a diagram is read once and then only looked at."""
    from goldspec.diagram import Diagram, Edge, Fault, Link, Node
    from goldspec.document import Fence

    node = Node("TAKE", "ch1-1 take the order")
    assert (node.kind, node.role) == ("step", ""), "a node is a step with no role until said otherwise"
    assert Edge("A", "B") == Edge("A", "B") and hash(Edge("A", "B")) == hash(Edge("A", "B"))
    for value in (node, Edge("A", "B"), Link("A", "x"), Fault(3, "m"), Fence("x", "s", 1),
                  Diagram((), (), (), ())):
        assert dataclasses.is_dataclass(value)
        with pytest.raises(dataclasses.FrozenInstanceError):
            value.__setattr__(dataclasses.fields(value)[0].name, "changed")


def test_a_node_is_one_of_three_kinds_and_goldspec_asks_no_more_of_it():
    """Step, a step expanded elsewhere, and a value or question hanging off the flow. A notation with
    a dozen shapes maps them onto these three; goldspec has never needed the dozen."""
    from goldspec import diagram

    assert diagram.KINDS == ("step", "subflow", "parameter")
    with pytest.raises(ValueError, match="kind"):
        diagram.Node("A", "a", kind="hexagon")


def test_the_contract_does_not_mention_any_notation():
    """The seam stays a seam if the module that defines it is not written in one notation's terms."""
    from goldspec import diagram

    text = Path(diagram.__file__).read_text(encoding="utf-8").lower()
    assert not re.search(r"mermaid|classdef|flowchart|-->", text), (
        "goldspec.diagram names a notation; what a notation is called belongs on its own side")


def test_only_the_module_that_implements_a_notation_writes_its_syntax():
    """The end state this refactor is for, as a guard. Anywhere in goldspec but `mermaid.py`, a
    string that carries Mermaid's syntax is a gate that knows how a flow is drawn — which is how
    two readers came to disagree. Docstrings and comments may say what the notation is; code may
    not spell it."""
    syntax = re.compile(r"mermaid|classDef|flowchart|-->|:::|\bclick\b")
    offenders = []
    for module in sorted(SRC.glob("*.py")):
        if module.name == "mermaid.py":
            continue
        tree = ast.parse(module.read_text(encoding="utf-8"))
        docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                      if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                      and node.body and isinstance(node.body[0], ast.Expr)
                      and isinstance(node.body[0].value, ast.Constant)}
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in docstrings and syntax.search(node.value)):
                offenders.append(f"{module.name}:{node.lineno}: {node.value.strip()[:50]!r}")
    assert not offenders, "notation syntax written outside goldspec/mermaid.py:\n  " + "\n  ".join(offenders)


# ---- 2. what any notation must do ------------------------------------------------------------


def test_a_notation_names_the_fence_it_is_written_under(drawn):
    """The one thing a notation says about the document: the word after the opening fence. Finding
    the fence, and its line, is the document's business and the same for every notation."""
    notation, text, _, fence = drawn
    assert notation.fence == fence
    (found,) = _fences(notation, text)
    assert found.info == fence and found.line == 5


def test_a_notation_reads_the_canonical_flow_as_exactly_these_primitives(drawn):
    """Chains, a branch, a back-edge, an edge label, a two-way arrow, a step expanded elsewhere, a
    value hanging off the flow, the roles the legend defines and a link out. Every notation is
    held to the same answer, so what goldspec derives from it cannot depend on which one drew it."""
    notation, text, _, _ = drawn
    (block,) = _fences(notation, text)
    diagram = notation.read(block)

    assert {node.handle: (node.label, node.kind, node.role) for node in diagram.nodes} == EXPECTED_NODES
    assert len(diagram.nodes) == len(EXPECTED_NODES), "each node once, however many lines name it"
    assert {(edge.source, edge.target) for edge in diagram.edges} == EXPECTED_EDGES
    assert len(diagram.edges) == len(EXPECTED_EDGES), "an edge once, however it was drawn"
    assert set(diagram.role_names()) == EXPECTED_ROLES
    assert {(link.handle, link.target) for link in diagram.links} == EXPECTED_LINKS


def test_a_diagram_carries_the_line_its_block_opened_on(drawn):
    notation, text, _, _ = drawn
    (block,) = _fences(notation, text)
    assert notation.read(block).line == block.line == 5


def test_a_role_and_a_link_know_the_line_they_are_written_on(drawn):
    """A check that reports a role or a link — a diagram coloured by build status, a link out to the
    test that proves a step — has to say where it is, and only the notation can count the lines."""
    notation, text, _, _ = drawn
    (block,) = _fences(notation, text)
    diagram = notation.read(block)
    lines = text.split("\n")
    assert diagram.roles and diagram.links
    for role in diagram.roles:
        assert role.name in lines[role.line - 1], f"role {role.name} is not on line {role.line}"
    for link in diagram.links:
        assert link.target in lines[link.line - 1], f"link to {link.target} is not on line {link.line}"


def test_reading_the_same_block_twice_gives_the_same_diagram(drawn):
    notation, text, _, _ = drawn
    (block,) = _fences(notation, text)
    assert notation.read(block) == notation.read(block)


def test_a_node_drawn_and_never_joined_is_still_a_node(drawn):
    """The legend this method asks every chapter to ship is nodes with no edges. A reader that left
    them out would make the legend vanish; one that counted them would make it seven flows."""
    notation, text, _, fence = drawn
    legend = _chapter(fence, {
        "mermaid": "flowchart TD\n    KEY[a step]:::process\n    classDef process fill:#fff,color:#000;",
        "toy": 'node KEY step process "a step"\nrole process',
    }[fence])
    (block,) = _fences(notation, legend)
    diagram = notation.read(block)
    assert [node.handle for node in diagram.nodes] == ["KEY"] and diagram.edges == ()


def test_a_clean_block_has_no_faults(drawn):
    notation, text, _, _ = drawn
    (block,) = _fences(notation, text)
    assert notation.faults(block) == []


def test_a_line_the_notation_cannot_read_is_a_fault_on_that_line_and_never_silence(drawn):
    """Where a diagram will not read, say which line. The line is in the file's own numbering, so it
    can be opened at, and a block written below prose is no easier to get wrong than one at the top."""
    notation, text, broken, fence = drawn
    lines = text.splitlines()
    fence_at = next(number for number, line in enumerate(lines, start=1) if line.startswith("```"))
    lines.insert(fence_at + 1, broken)                          # one line, inside the fence
    at = fence_at + 1
    (block,) = _fences(notation, "\n".join(lines) + "\n")
    found = notation.faults(block)
    assert len(found) == 1, found
    assert found[0].line == at + 1, f"the broken line is line {at + 1} of the file: {found[0]}"
    assert found[0].message.strip(), "a fault says what is wrong"


# ---- 3. what a Diagram answers about itself -------------------------------------------------


def _diagram(nodes="", edges=""):
    """``"A:step:role"`` and ``"A>B"`` — a diagram written without a notation."""
    from goldspec.diagram import Diagram, Edge, Node

    made = []
    for spec in nodes.split():
        handle, _, rest = spec.partition(":")
        kind, _, role = rest.partition(":")
        made.append(Node(handle, handle.lower(), kind or "step", role))
    joined = [Edge(*pair.split(">")) for pair in edges.split()]
    return Diagram(tuple(made), tuple(joined), (), ())


def test_a_flow_begins_where_nothing_leads_in_and_ends_where_nothing_leads_out():
    assert _diagram(edges="A>B B>C").terminals() == (["A"], ["C"])
    assert _diagram(edges="A>B A>C B>D C>D").terminals() == (["A"], ["D"])


def test_the_terminals_say_which_is_which():
    found = _diagram(edges="A>B B>C").terminals()
    assert (found.starts, found.ends) == (["A"], ["C"])


def test_a_cycle_has_neither_a_start_nor_an_end():
    assert _diagram(edges="A>B B>A").terminals() == ([], [])


def test_a_node_with_no_edges_is_neither_a_start_nor_an_end():
    """Seven legend nodes would otherwise be seven starts and seven ends, and any chapter carrying a
    legend would satisfy the check whatever its flow did."""
    assert _diagram(nodes="KEY:step:process LONE", edges="A>B").terminals() == (["A"], ["B"])


def test_what_hangs_off_the_flow_is_never_where_it_ends():
    """An unknown or a parameter is terminal by construction, so counting one as an ending would let
    a flow satisfy the check by carrying an unanswered question. A flow that runs into one and nowhere
    else has no end; one that also runs on has the end it runs on to. By role, and by kind: the shape
    is what makes a parameter one whatever class it was given."""
    asking = _diagram(nodes="Q:step:unknown")
    assert asking.__class__(asking.nodes, _diagram(edges="A>B B>Q").edges, (), ()).terminals() == (["A"], [])
    assert _diagram(nodes="Q:step:unknown", edges="A>B B>Q B>C").terminals() == (["A"], ["C"])
    assert _diagram(nodes="P:parameter", edges="A>B B>P").terminals() == (["A"], [])
    assert _diagram(nodes="P:parameter", edges="A>B B>P B>C").terminals() == (["A"], ["C"])


def test_what_hangs_off_the_flow_is_never_where_it_begins():
    assert _diagram(nodes="Q:step:unknown", edges="Q>A A>B").terminals() == ([], ["B"])
    assert _diagram(nodes="P:parameter", edges="P>A A>B").terminals() == ([], ["B"])
    assert _diagram(nodes="Q:step:unknown", edges="Q>A C>A A>B").terminals() == (["C"], ["B"])


def test_a_two_way_arrow_gives_neither_end_a_start_or_an_end():
    assert _diagram(edges="A>B B>A B>C").terminals() == ([], ["C"])


def test_a_diagram_says_what_leads_where():
    flow = _diagram(edges="A>B A>C B>C")
    assert flow.leads_to() == {"A": {"B", "C"}, "B": {"C"}}
    assert flow.leads_into() == {"B": {"A"}, "C": {"A", "B"}}


def test_a_step_is_known_by_the_id_its_label_begins_with():
    """The convention is goldspec's, not any notation's: the drawing names a step by writing its id
    first. A parameter is not a step, and a label that opens with a word is not an id."""
    from goldspec.diagram import Diagram, Node

    d = Diagram((Node("T", "ch1-1 take"), Node("P", "ch1-2 pay", "subflow"),
                 Node("X", "START"), Node("V", "P1 retries", "parameter"),
                 Node("D", "ch1-D1 which window")), (), (), ())
    assert d.steps() == {"T": "ch1-1", "P": "ch1-2", "D": "ch1-D1"}
    assert d.subflow_ids() == ("ch1-2",)


def _flow():
    """ch1-1 -> (a decision with no id) -> ch1-2 and ch1-3; ch1-3 -> ch1-4; ch1-4 -> ch1-3."""
    from goldspec.diagram import Diagram, Edge, Node

    nodes = (Node("A", "ch1-1 a"), Node("Q", "which way?", role="question"), Node("B", "ch1-2 b"),
             Node("C", "ch1-3 c"), Node("D", "ch1-4 d"))
    edges = [Edge(*pair.split(">")) for pair in "A>Q Q>B Q>C C>D D>C".split()]
    return Diagram(nodes, tuple(edges), (), ())


def test_the_steps_directly_before_and_after_one_pass_through_a_decision():
    """What `goldspec show` prints around a step. A decision carries no id, so it is walked through
    to the steps on its far side rather than named. The order is not part of the answer."""
    flow = _flow()
    assert sorted(flow.steps_after("ch1-1")) == ["ch1-2", "ch1-3"]
    assert sorted(flow.steps_before("ch1-2")) == ["ch1-1"]
    assert sorted(flow.steps_before("ch1-3")) == ["ch1-1", "ch1-4"]
    assert flow.steps_after("ch1-9") == [] == flow.steps_before("ch1-9"), "a step the flow does not draw"
    assert flow.steps_after("ch1-1") == flow.steps_after("ch1-1"), "the same every time it is asked"


def test_everything_that_reaches_a_node_and_everything_it_reaches_is_found():
    """By handle, since a decision is on the way and has no step id. A node on a cycle is its own
    ancestor and its own descendant, and the walk ends."""
    flow = _flow()
    assert flow.ancestors("B") == {"Q", "A"}
    assert flow.ancestors("D") == {"A", "Q", "C", "D"}
    assert flow.descendants("A") == {"Q", "B", "C", "D"}
    assert flow.descendants("C") == {"C", "D"}
    assert flow.ancestors("A") == set() == flow.descendants("B")


# ---- 4. the gates are wired through the contract ---------------------------------------------


def _chapter_file(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "chapter.md"
    path.write_text(text, encoding="utf-8")
    return path


#: Every arrow form goldspec reads, drawn between steps that are named in the chapter's own way.
ARROWS = ["-->", "-.->", "==>", "-->|text|", "-- text -->", "<-->", "<==>", "<-.->"]


@pytest.mark.parametrize("arrow", ARROWS)
def test_what_leads_where_is_read_the_same_for_every_consumer(arrow):
    """The defect underneath the two-way arrow: the reader the gates use for *reachability* and the
    reader `show` uses for *before and after* skipped what the reader that finds starts and ends
    read. Held here to one answer: what the chapter's edges are is what the notation says they are,
    whatever draws them and with or without a shape beside the name."""
    from goldspec import nodes

    notation = _mermaid()
    for a, b in (("A", "B"), ("A[ch1-1 a]", "B[ch1-2 b]")):
        text = _chapter("mermaid", f"flowchart TD\n    {a} {arrow} {b}")
        (block,) = _fences(notation, text)
        said = notation.read(block).leads_to()
        edges, _, _ = nodes.read_flow(text)
        assert edges == said, f"`{a} {arrow} {b}`: the chapter reads {edges}, the notation says {said}"
        assert said.get("A") == {"B"}, said


def test_a_chain_with_a_two_way_arrow_in_it_loses_none_of_its_hops():
    """`START --> TAKE <--> PAY --> ASK` had three of its seven edges where it is read for what leads
    into a step: the first hop went with the one the splitter could not read."""
    from goldspec import nodes

    edges, var2id, subflows = nodes.read_flow(_chapter("mermaid", MERMAID_FLOW))
    assert edges == {"START": {"TAKE"}, "TAKE": {"PAY"}, "PAY": {"TAKE", "ASK"},
                     "ASK": {"DONE", "TAKE"}, "TUNE": {"PAY"}}
    assert var2id == {"TAKE": "ch1-1", "PAY": "ch1-2"}
    assert subflows == ("ch1-2",)


def test_the_legacy_entry_points_answer_as_they_did(tmp_path):
    """What callers outside this package use stays where it was, and says what it said."""
    from goldspec import flowcheck, nodes

    text = _chapter("mermaid", "flowchart TD\n    A[a] --> B[b]\n    B --> C[c]")
    assert nodes.mermaid_blocks(text) == ["\nflowchart TD\n    A[a] --> B[b]\n    B --> C[c]\n"]
    assert flowcheck.terminals(nodes.mermaid_blocks(text)[0]) == (["A"], ["C"])
    assert flowcheck.faults([_chapter_file(tmp_path, text)]) == []


# ---- the gates, read through a dialect they are handed ---------------------------------------


def _toy_corpus(tmp_path: Path, flow: str) -> Path:
    """The chapter every fixture in `test_cli` derives from, its drawing replaced by a toy one."""
    from test_cli import CLEAN

    text = re.sub(r"```mermaid.*?```", lambda _: "```toy\n" + flow.rstrip() + "\n```", CLEAN, flags=re.S)
    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "chapter-1-example.md").write_text(text, encoding="utf-8")
    return spec


TOY_ORDER = """\
node START step terminal "START"
node TAKE step process "ch1-1 take the order"
node CHARGE step process "ch1-2 charge once"
node DONE step good "END"
edge START -> TAKE
edge TAKE -> CHARGE
edge CHARGE -> DONE
"""


def _toy_dialect():
    """Markdown, drawn in a notation that is not Mermaid: the two halves held, not inherited."""
    from goldspec.dialect import Dialect
    from goldspec.markdown import Markdown

    return Dialect(Markdown(), Toy())


def _gate(spec: Path, dialect=None):
    from goldspec.conventions import conventions_for
    from goldspec.specgate import check_spec_directory

    return check_spec_directory(spec, conventions_for(spec), cited_from=spec.parent, dialect=dialect)


def test_a_dialect_is_a_document_format_and_a_notation_and_markdown_with_mermaid_is_the_default():
    from goldspec.dialect import Dialect
    from goldspec.markdown import Markdown
    from goldspec.mermaid import Mermaid

    assert Dialect.default() == Dialect(Markdown(), Mermaid())
    assert Dialect.default() != Dialect(Markdown(), Toy())
    assert not issubclass(Dialect, (Markdown, Mermaid)), "held, not inherited from"


def test_a_corpus_drawn_in_another_notation_passes_the_same_gates(tmp_path):
    """The proof that the seam is real: a chapter with no Mermaid in it, read by the gates that read
    every chapter — its steps are matched to its `###` blocks, its start and end are found, its
    roles are checked — and passes."""
    assert _gate(_toy_corpus(tmp_path, TOY_ORDER), _toy_dialect()).problems == []


def test_the_gates_say_the_same_thing_of_it_that_they_say_of_a_mermaid_flow(tmp_path):
    """A flow with no end is the same fault whichever way it was drawn."""
    cycle = TOY_ORDER.replace("edge CHARGE -> DONE", "edge CHARGE -> TAKE")
    problems = _gate(_toy_corpus(tmp_path, cycle), _toy_dialect()).problems
    assert any("the flow has no end" in problem for problem in problems), problems


def test_a_step_drawn_and_not_expanded_is_found_whatever_drew_it(tmp_path):
    extra = TOY_ORDER + 'node GHOST step process "ch1-9 never written up"\nedge CHARGE -> GHOST\n'
    problems = _gate(_toy_corpus(tmp_path, extra), _toy_dialect()).problems
    assert any("ch1-9" in problem for problem in problems), problems


def test_the_notations_own_faults_are_reported_with_the_file_and_the_line(tmp_path):
    problems = _gate(_toy_corpus(tmp_path, TOY_ORDER + "this is not a line\n"), _toy_dialect()).problems
    assert any(problem.startswith("chapter-1-example.md:") and "is not a line this notation reads" in problem
               for problem in problems), problems


def test_a_notation_with_nothing_finer_to_say_reports_the_general_kind_of_fault(tmp_path):
    """A `Fault` made without a code is `DIAGRAM_NOT_RENDERED`, and the gate carries it as that kind."""
    from goldspec.finding import Code

    report = _gate(_toy_corpus(tmp_path, TOY_ORDER + "this is not a line\n"), _toy_dialect())
    assert report.codes() == {Code.DIAGRAM_NOT_RENDERED: 1}


def test_a_gate_not_handed_a_dialect_reads_markdown_drawn_in_mermaid(tmp_path):
    """The one default, so every existing caller is untouched."""
    from test_cli import CLEAN

    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "chapter-1-example.md").write_text(CLEAN, encoding="utf-8")
    assert _gate(spec).problems == _gate(spec, __import__("goldspec.dialect", fromlist=["Dialect"]).Dialect.default()).problems == []
