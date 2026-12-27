"""The aggregates, one at a time: a chapter, its steps and rows, and the dialect that reads it.

`test_nodes` reads whole chapters from Markdown files and holds the gates to them. These hold the
*aggregation*: given a `Document` and a `Diagram` built by hand, handed in through a format and a
notation that do nothing but hand them back, what `nodes.read` makes of them, and what a `Chapter`, a
`Node` and a `Dialect` say for themselves. No Markdown, no Mermaid, no gate.

That a `Dialect` is made of two collaborators nobody owns is the claim, so the fakes here are plain
classes with the two methods and no base: all a format or a notation has to be.
"""

import dataclasses
from pathlib import Path

import pytest

from goldspec import nodes
from goldspec.diagram import Diagram, Edge, Fault, Node as DrawnNode
from goldspec.dialect import Dialect
from goldspec.document import Document, Fence, Heading, Item, Paragraph, Quote, Table, Text
from goldspec.markdown import Markdown
from goldspec.mermaid import Mermaid


def t(plain, *code, **more):
    return Text(plain, tuple(code), **more)


# ---- fakes: a format and a notation that hand back what they were given --------------------------


class Handed:
    """A format that reads every text as the one document it was made with."""

    def __init__(self, document):
        self.document = document
        self.read_texts = []

    def read(self, text):
        self.read_texts.append(text)
        return self.document


class Drawn:
    """A notation that reads each fence as the diagram it was made with, by the fence's source."""

    fence = "draw"

    def __init__(self, **diagrams):
        self.diagrams, self.broken = diagrams, {}

    def read(self, block):
        return self.diagrams[block.source]

    def faults(self, block):
        return self.broken.get(block.source, [])


# ---- Row and Node --------------------------------------------------------------------------------


def row(row_id, io, *names, required="yes", provenance="authored", named=True):
    return nodes.Row("ch1-1", row_id, io, " ".join(names), tuple(names), required, provenance, named)


def test_a_row_is_taken_or_given_by_its_direction():
    assert row("a", "In", "x").is_in and not row("a", "Out", "x").is_in


def test_what_a_step_consumes_is_what_its_in_rows_name_and_what_it_produces_its_out_rows():
    step = nodes.Node("ch1-1", "take", (row("i1", "In", "order", "basket"), row("i2", "Out", "receipt"),
                                         row("i3", "In", "card")))
    assert step.consumes == ("order", "basket", "card")
    assert step.produces == ("receipt",)
    assert step.touches == {"order", "basket", "card", "receipt"}


def test_a_step_with_no_rows_moves_nothing():
    step = nodes.Node("ch1-1", "take")
    assert step.consumes == () and step.produces == () and step.touches == set()


def test_a_row_and_a_step_are_values_and_cannot_be_changed():
    with pytest.raises(dataclasses.FrozenInstanceError):
        row("a", "In", "x").io = "Out"
    with pytest.raises(dataclasses.FrozenInstanceError):
        nodes.Node("ch1-1", "take").title = "x"


# ---- Chapter -------------------------------------------------------------------------------------


def chapter(*spans):
    steps = tuple(nodes.Node(ident, ident, span=span) for ident, span in spans)
    return nodes.Chapter(Path("spec/chapter-1-ordering.md"), steps)


def test_a_chapter_is_named_for_its_file():
    assert chapter().name == "chapter-1-ordering.md"


def test_a_step_is_found_by_its_id_and_a_step_it_does_not_have_is_none():
    found = chapter(("ch1-1", (10, 20)), ("ch1-2", (21, 30)))
    assert found.node("ch1-2").id == "ch1-2" and found.node("ch1-9") is None


def test_the_step_a_line_sits_in_is_the_one_whose_block_it_falls_inside_ends_included():
    found = chapter(("ch1-1", (10, 20)), ("ch1-2", (21, 30)))
    assert [found.owner_of(n) for n in (10, 15, 20, 21, 30)] == ["ch1-1", "ch1-1", "ch1-1", "ch1-2", "ch1-2"]


def test_a_line_above_the_steps_or_below_them_or_in_a_gap_between_them_belongs_to_none():
    found = chapter(("ch1-1", (10, 20)), ("ch1-2", (25, 30)))
    assert [found.owner_of(n) for n in (1, 9, 22, 31, 400)] == ["", "", "", "", ""]


def test_a_chapter_is_born_with_an_empty_flow_and_an_empty_document():
    bare = chapter()
    assert bare.flow == Diagram((), (), (), ()) and bare.document == Document((), "")
    assert bare.kinded == () and bare.text == ""


# ---- Dialect -------------------------------------------------------------------------------------


def test_a_dialect_is_the_pair_it_was_made_of_and_the_default_is_markdown_drawn_in_mermaid():
    default = Dialect.default()
    assert default.document == Markdown() and default.notation == Mermaid()
    assert default == Dialect(Markdown(), Mermaid())


def test_a_dialect_is_a_value_and_cannot_be_changed():
    with pytest.raises(dataclasses.FrozenInstanceError):
        Dialect.default().notation = Mermaid()


def test_a_dialect_reads_a_text_by_asking_its_format():
    seen = Document((Heading(1, t("T"), 1),), "T")
    handed = Handed(seen)
    assert Dialect(handed, Drawn()).read("some text") is seen and handed.read_texts == ["some text"]


def test_a_dialect_draws_the_flow_of_a_document_from_every_fence_its_notation_owns():
    document = Document((Fence("draw", "one", 3, 5), Fence("python", "ignored", 7, 9),
                         Fence("draw", "two", 11, 13)), "")
    notation = Drawn(one=Diagram((DrawnNode("A", "a"),), (Edge("A", "B"),), (), (), 3),
                     two=Diagram((DrawnNode("B", "b"),), (Edge("B", "C"),), (), (), 11),
                     ignored=None)
    flow = Dialect(Handed(document), notation).flow(document)
    assert [n.handle for n in flow.nodes] == ["A", "B"]
    assert [(e.source, e.target) for e in flow.edges] == [("A", "B"), ("B", "C")]
    assert flow.line == 3


def test_a_document_with_nothing_drawn_in_it_has_an_empty_flow():
    flow = Dialect(Handed(Document((), "")), Drawn()).flow(Document((), ""))
    assert flow == Diagram((), (), (), ())


def test_the_faults_of_a_documents_diagrams_are_each_notations_own_in_the_order_it_drew_them():
    document = Document((Fence("draw", "one", 3, 5), Fence("draw", "two", 11, 13)), "")
    notation = Drawn()
    notation.broken = {"one": [Fault(4, "first")], "two": [Fault(12, "second"), Fault(13, "third")]}
    found = Dialect(Handed(document), notation).render_faults(document)
    assert [(f.line, f.message) for f in found] == [(4, "first"), (12, "second"), (13, "third")]


def test_a_document_with_nothing_drawn_in_it_has_nothing_to_render_wrong():
    assert Dialect(Handed(Document((), "")), Drawn()).render_faults(Document((), "")) == []


# ---- nodes.read, from a document built by hand ---------------------------------------------------

#: line  1  # Title                     3  **Decision `ch1-D0` — a rule for the whole flow.**
#:       5  ```draw / 6 ONE / 7 ```     9  ## Nodes
#:      11  ### ch1-1 · take            13 > as a customer I want a thing
#:      15  #### Information            16  | ch1-1-inf1 | In | `order` | yes | authored |
#:      17  | bad row | with | cells | and | more |
#:      19  #### User Requirements      20  * ch1-1-ur1 - recorded
#:      21  * ch1-1-ur2: colon, so unread by the gates
#:      23  **Parameter `ch1-1-P1` — how long.**
#:      25  ### not an id here          27  ## Glossary
TEXT = "\n".join([
    "# Title", "", "**Decision `ch1-D0` — a rule for the whole flow.**", "", "```draw", "ONE", "```", "",
    "## Nodes", "", "### ch1-1 · take", "", "> as a customer I want a thing", "", "#### Information",
    "| ch1-1-inf1 | In | `order` | yes | authored |", "| bad row | with | cells | and | more |", "",
    "#### User Requirements", "* ch1-1-ur1 - recorded", "* ch1-1-ur2: colon, so unread by the gates", "",
    "**Parameter `ch1-1-P1` — how long.**", "", "### not an id here", "", "## Glossary", "g", ""])

UNREAD_CELLS = tuple(t(c) for c in ("bad row", "with", "cells", "and", "more"))


def built_document():
    information = Table((), (tuple(t(c, *code) for c, code in
                                   (("ch1-1-inf1", ()), ("In", ()), ("order", ("order",)), ("yes", ()),
                                    ("authored", ()))), UNREAD_CELLS), 15, (16, 17))
    return Document((
        Heading(1, t("Title"), 1),
        Paragraph(t("Decision ch1-D0 — a rule for the whole flow."), 3,
                  t("Decision ch1-D0", "ch1-D0")),
        Fence("draw", "ONE", 5, 7),
        Heading(2, t("Nodes"), 9),
        Heading(3, t("ch1-1 · take"), 11),
        Quote(t("as a customer I want a thing"), 13),
        Heading(4, t("Information"), 15), information,
        Heading(4, t("User Requirements"), 19),
        Item(t("ch1-1-ur1 - recorded"), 20, "*"),
        Item(t("ch1-1-ur2: colon, so unread by the gates"), 21, "*"),
        Paragraph(t("Parameter ch1-1-P1 — how long."), 23, t("Parameter ch1-1-P1", "ch1-1-P1")),
        Heading(3, t("not an id here"), 25),
        Heading(2, t("Glossary"), 27),
        Paragraph(t("g"), 28),
    ), TEXT)


@pytest.fixture
def read(tmp_path):
    path = tmp_path / "chapter-1.md"
    path.write_text(TEXT, encoding="utf-8")
    flow = Diagram((DrawnNode("A", "ch1-1 take"),), (), (), (), 5)
    return nodes.read(path, Dialect(Handed(built_document()), Drawn(ONE=flow)))


def test_a_chapter_is_read_from_the_blocks_it_was_handed_and_nothing_else(read):
    assert [n.id for n in read.nodes] == ["ch1-1"], "a `###` that opens with no id is not a step"
    assert read.nodes[0].title == "take"


def test_a_step_carries_the_story_under_its_heading(read):
    assert read.nodes[0].story == "as a customer I want a thing"


def test_a_steps_rows_are_the_rows_of_its_table_that_could_be_read(read):
    (only,) = read.nodes[0].rows
    assert (only.row_id, only.io, only.names, only.required, only.provenance, only.named) == (
        "ch1-1-inf1", "In", ("order",), "yes", "authored", True)
    assert read.nodes[0].consumes == ("order",)


def test_a_row_that_could_not_be_read_is_kept_as_the_line_it_was_written_on(read):
    assert read.nodes[0].unreadable == ("| bad row | with | cells | and | more |",)


def test_a_steps_requirements_are_its_entries_written_as_one_and_the_rest_are_named_malformed(read):
    step = read.nodes[0]
    assert [(r.id, r.kind, r.text, r.line) for r in step.requirements] == [
        ("ch1-1-ur1", "ur", "recorded", 20)]
    assert step.malformed == ("ch1-1-ur2",)


def test_a_steps_sections_are_its_fourth_level_headings_in_the_order_it_has_them(read):
    assert read.nodes[0].sections == ("Information", "User Requirements")


def test_a_decision_or_parameter_is_declared_by_the_step_it_is_under_or_by_the_whole_flow(read):
    assert read.nodes[0].kinded == ("ch1-1-P1",)
    assert read.kinded == ("ch1-D0",), "stated above `## Nodes`, so it belongs to no step"


def test_a_step_knows_the_lines_its_block_runs_over(read):
    assert read.nodes[0].span == (11, 23), "from its heading to its last block, the parameter under it"
    assert read.owner_of(20) == "ch1-1" and read.owner_of(3) == "" and read.owner_of(25) == ""


def test_a_chapter_keeps_the_text_and_the_document_it_was_read_from(read):
    assert read.text == TEXT and read.document.title() == "Title"


def test_a_chapter_has_the_flow_its_notation_drew_from_the_fences_of_its_document(read):
    assert read.flow.line == 5 and [n.handle for n in read.flow.nodes] == ["A"]


def test_a_document_without_a_nodes_section_is_not_a_chapter_in_this_format(tmp_path):
    path = tmp_path / "old.md"
    path.write_text("# old\n", encoding="utf-8")
    older = Document((Heading(1, t("old"), 1), Heading(2, t("Input"), 3)), "# old\n")
    assert nodes.read(path, Dialect(Handed(older), Drawn())) is None


def test_a_chapter_is_read_through_the_dialect_it_is_given_and_through_the_default_otherwise(tmp_path):
    path = tmp_path / "chapter-1.md"
    path.write_text("# T\n\n## Nodes\n\n### ch1-1 · take\n\n```mermaid\nA[ch1-1 take] --> B[ch1-2 pay]\n```\n",
                    encoding="utf-8")
    default = nodes.read(path)
    assert [n.id for n in default.nodes] == ["ch1-1"] and default.flow.step_ids() == {"ch1-1", "ch1-2"}
    handed = Handed(Document((Heading(2, t("Nodes"), 3), Heading(3, t("ch1-7 · other"), 5)), ""))
    assert [n.id for n in nodes.read(path, Dialect(handed, Drawn())).nodes] == ["ch1-7"]


def test_the_step_numbers_a_chapter_is_read_for_survive_a_requirements_wrapped_text(tmp_path):
    path = tmp_path / "chapter-1.md"
    path.write_text("x", encoding="utf-8")
    wrapped = Document((Heading(2, t("Nodes"), 3), Heading(3, t("ch1-1 · take"), 5),
                        Item(t("ch1-1-ur1 - the first half and the second"), 7, "*", 8)), "x")
    (step,) = nodes.read(path, Dialect(Handed(wrapped), Drawn())).nodes
    assert (step.requirements[0].text, step.requirements[0].line, step.requirements[0].last) == (
        "the first half and the second", 7, 8)
