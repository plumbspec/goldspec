"""The document primitives, one at a time.

`test_document_contract` holds every format to one answer for a chapter. These hold the *values* a
format hands back to what each says for itself, built by hand: no format, no file, no gate. When one
of these fails the fault is in `goldspec.document` and nowhere else.

Most of them use one small document, written out below with its line numbers, so a section's end or
a span can be checked against the text it came from rather than against a number picked to pass.
"""

import pytest

from goldspec.document import (Blocks, Document, Fence, Heading, Item, Paragraph, Quote, Table, Text,
                               UnreadRow)


def t(plain, *code, **more):
    return Text(plain, tuple(code), **more)


#: line  1  # Title
#:       3  **Last updated** 2026-09-15 v1
#:       5  > a customer wants a thing
#:       7  ```mermaid  /  8  A --> B  /  9  ```
#:      11  ## Nodes
#:      13  ### ch1-1 · take
#:      15  #### User Requirements
#:      16  * ch1-1-ur1 - recorded      /  17  as chosen        (one entry, wrapped)
#:      19  ### ch1-2 · pay
#:      21  ## Glossary
#:      22  term
TEXT = "\n".join([
    "# Title", "", "**Last updated** 2026-09-15 v1", "", "> a customer wants a thing", "",
    "```mermaid", "A --> B", "```", "", "## Nodes", "", "### ch1-1 · take", "",
    "#### User Requirements", "* ch1-1-ur1 - recorded", "as chosen", "", "### ch1-2 · pay", "",
    "## Glossary", "term", ""])


@pytest.fixture
def doc():
    return Document((
        Heading(1, t("Title"), 1),
        Paragraph(t("Last updated 2026-09-15 v1"), 3, t("Last updated")),
        Quote(t("a customer wants a thing"), 5),
        Fence("mermaid", "A --> B", 7, 9),
        Heading(2, t("Nodes"), 11),
        Heading(3, t("ch1-1 · take"), 13),
        Heading(4, t("User Requirements"), 15),
        Item(t("ch1-1-ur1 - recorded as chosen"), 16, "*", 17),
        Heading(3, t("ch1-2 · pay"), 19),
        Heading(2, t("Glossary"), 21),
        Paragraph(t("term"), 22),
    ), TEXT)


# ---- Text ----------------------------------------------------------------------------------------


def test_a_text_names_what_was_set_apart_in_it_and_otherwise_its_own_words():
    assert t("the `order` and the `charge`", "order", "charge").names() == ("order", "charge")
    assert t("the team's own backlog").names() == ("the team's own backlog",)


@pytest.mark.parametrize("empty", ["", "   ", "\u2014"])
def test_a_text_that_says_nothing_names_nothing(empty):
    assert t(empty).names() == ()


def test_a_text_prints_as_its_words():
    assert str(t("what a reader sees")) == "what a reader sees"


def test_a_text_is_quoted_with_its_names_marked_and_written_exactly_as_the_author_set_it_down():
    both = Text("the order is **kept**", ("order",), marked="the `order` is kept",
                written="the `order` is **kept**")
    assert both.quoted() == "the `order` is kept"
    assert both.as_written() == "the `order` is **kept**"


def test_a_text_with_nothing_to_add_quotes_as_its_words_in_every_form():
    bare = t("plain words")
    assert bare.quoted() == bare.as_written() == "plain words"


def test_a_text_that_marks_its_names_and_nothing_else_is_written_as_it_is_quoted():
    assert Text("x", ("x",), marked="`x`").as_written() == "`x`"


# ---- Paragraph -----------------------------------------------------------------------------------


def test_a_paragraph_is_strong_when_it_opens_with_an_emphasised_run_and_not_otherwise():
    assert Paragraph(t("Last updated 2026"), 1, t("Last updated")).strong is True
    assert Paragraph(t("Mostly prose"), 1).strong is False


def test_what_follows_the_run_in_is_what_the_run_in_introduces():
    assert Paragraph(t("Last updated 2026-09-15 v1"), 1, t("Last updated")).after_lead() == "2026-09-15 v1"
    assert Paragraph(t("no run-in here"), 1).after_lead() == "no run-in here"


@pytest.mark.parametrize("lead, declared", [
    (t("Decision ch1-D1 \u2014 the window", "ch1-D1"), "ch1-D1"),
    (t("Parameter ch1-3-P1 \u2014 how long", "ch1-3-P1"), "ch1-3-P1"),
    (t("Unknown snd-U2 \u2014 who owns it", "snd-U2"), "snd-U2"),
    (t("Last updated"), None),
    (t("See ch1-9", "ch1-9"), None),
    (t("Decision ch1-d1", "ch1-d1"), None),
    (t("Decision ch1-D", "ch1-D"), None),
])
def test_a_paragraph_declares_the_id_in_its_run_in_when_it_has_the_shape_of_one(lead, declared):
    assert Paragraph(t("x"), 1, lead).declared_id() == declared


def test_a_paragraph_with_no_run_in_declares_nothing_however_much_it_mentions():
    assert Paragraph(t("the window in `ch1-D1` closes", "ch1-D1"), 1).declared_id() is None


def test_the_first_name_in_the_run_in_that_is_an_id_is_the_one_declared():
    lead = t("Decision `the window` `ch1-D1` `ch1-D2`", "the window", "ch1-D1", "ch1-D2")
    assert Paragraph(t("x"), 1, lead).declared_id() == "ch1-D1"


# ---- where a block ends --------------------------------------------------------------------------


def test_a_block_that_was_not_wrapped_ends_on_the_line_it_opened_on():
    for block in (Heading(2, t("x"), 4), Paragraph(t("x"), 4), Quote(t("x"), 4), Item(t("x"), 4)):
        assert block.last() == 4


def test_a_block_that_was_wrapped_ends_where_it_says():
    for block in (Paragraph(t("x"), 4, end=6), Quote(t("x"), 4, end=6), Item(t("x"), 4, "*", 6)):
        assert block.last() == 6


def test_a_fence_ends_on_its_closing_line_and_where_it_was_not_told_it_counts_its_own():
    assert Fence("mermaid", "A\nB", 7, 10).last() == 10
    assert Fence("mermaid", "A\nB", 7).last() == 7 + 1 + 2


def test_a_table_ends_on_its_last_row_where_the_format_says_which_and_counts_otherwise():
    assert Table((), (("a",), ("b",)), 5, (6, 9)).last() == 9
    assert Table((), (("a",), ("b",)), 5).last() == 7


# ---- a list entry as a requirement ---------------------------------------------------------------


@pytest.mark.parametrize("written, owner, kind", [
    ("ch1-1-ur1 - the basket is recorded", "ch1-1", "ur"),
    ("ch1-1-sr12 \u2013 a system requirement", "ch1-1", "sr"),
    ("spe1-nfr3 \u2014 a non-functional one", "spe1", "nfr"),
    ("dev07-6-u2 - an unknown", "dev07-6", "u"),
])
def test_an_entry_that_opens_with_an_id_and_a_dash_is_a_requirement_whichever_dash_it_is(written, owner, kind):
    found = Item(t(written), 12, "*", 13).requirement()
    assert (found.owner, found.kind, found.line, found.end) == (owner, kind, 12, 13)
    assert found.id == written.split()[0] and found.text == written.split(maxsplit=2)[2]


@pytest.mark.parametrize("written", [
    "ch1-1-ur1: the basket is recorded",
    "ch1-1-ur1 the basket is recorded",
    "the basket is recorded",
    "ch1-1-ur - no number",
    "",
])
def test_an_entry_not_written_as_a_requirement_is_not_one(written):
    assert Item(t(written), 3, "*").requirement() is None


@pytest.mark.parametrize("marker", ["-", "+", "1.", "2)"])
def test_only_an_entry_marked_with_a_star_is_a_requirement(marker):
    assert Item(t("ch1-1-ur1 - the basket is recorded"), 3, marker).requirement() is None


@pytest.mark.parametrize("written, marker", [
    ("ch1-1-ur1: written with a colon", "*"),
    ("ch1-1-ur1 - written under another marker", "-"),
    ("ch1-1-ur1 - and another", "1."),
])
def test_an_entry_that_opens_like_a_requirement_and_is_not_one_names_the_id_nothing_will_hold(written, marker):
    """A requirement nothing parsed is one no check holds, so the gate has to be able to say which."""
    item = Item(t(written), 3, marker)
    assert item.requirement() is None and item.unread_requirement() == "ch1-1-ur1"


def test_an_entry_that_is_a_requirement_has_nothing_unread_about_it():
    assert Item(t("ch1-1-ur1 - fine"), 3, "*").unread_requirement() is None


def test_an_entry_that_opens_with_something_else_has_nothing_unread_about_it():
    assert Item(t("an ordinary bullet"), 3, "*").unread_requirement() is None


def test_an_entry_is_read_as_written_so_a_backticked_id_is_not_a_requirement():
    """It was never one: the id has to be the first word, as the page that teaches the shape writes it."""
    marked = Text("ch1-1-ur1 - x", (), marked="`ch1-1-ur1` - x", written="`ch1-1-ur1` - x")
    assert Item(marked, 3, "*").requirement() is None


# ---- a table as information ----------------------------------------------------------------------


def row(*cells):
    return tuple(t(cell) for cell in cells)


def test_a_row_of_five_cells_with_an_id_and_a_direction_is_one_of_a_steps_information():
    info = Table((), (row("ch1-1-inf1", "In", "`order`", "yes", "authored"),), 4).information()
    (only,) = info.rows
    assert (only.owner, only.row_id, only.io, only.required, only.provenance) == (
        "ch1-1", "ch1-1-inf1", "In", "yes", "authored")
    assert only.is_in and info.unreadable == ()


@pytest.mark.parametrize("word, io", [("In", "In"), ("in", "In"), (" IN ", "In"), ("Out", "Out"),
                                      ("OUT", "Out"), ("Process", "Out"), ("process", "Out")])
def test_the_direction_is_normalised_and_process_is_the_older_spelling_of_out(word, io):
    (only,) = Table((), (row("a1-inf1", word, "x", "yes", "p"),), 1).information().rows
    assert only.io == io and only.is_in is (io == "In")


def test_what_a_row_names_is_what_its_description_sets_apart_and_otherwise_the_description():
    named = Text("the order", ("order",))
    plain = Text("the team's list of what is in flight")
    rows = Table((), ((t("a1-inf1"), t("In"), named, t("yes"), t("p")),
                      (t("a1-inf2"), t("In"), plain, t("yes"), t("p"))), 1).information().rows
    assert [r.names for r in rows] == [("order",), ("the team's list of what is in flight",)]


@pytest.mark.parametrize("cells", [
    ("ch1-1-inf1", "Input", "x", "yes", "p"),
    ("ch1-1-inf1", "Output", "x", "yes", "p"),
    ("no id", "In", "x", "yes", "p"),
    ("ch1-1-inf", "In", "x", "yes", "p"),
    ("ch1-1-inf1", "In", "x", "yes"),
])
def test_a_row_that_was_meant_to_be_information_and_is_not_is_handed_back_and_never_dropped(cells):
    info = Table((), (row(*cells),), 4).information()
    assert info.rows == () and [u.cells for u in info.unreadable] == [row(*cells)]


def test_a_row_of_fewer_than_four_cells_is_not_information_and_not_complained_of():
    info = Table((), (row("a", "b", "c"),), 4).information()
    assert info.rows == () and info.unreadable == ()


def test_an_unread_row_knows_its_own_line_from_the_table_and_otherwise_counts_from_it():
    bad = row("x", "y", "z", "w", "v")
    assert Table((), (bad, bad), 10, (12, 15)).information().unreadable[1] == UnreadRow(bad, 15)
    assert Table((), (bad, bad), 10).information().unreadable[1] == UnreadRow(bad, 12)


def test_good_rows_and_bad_rows_in_one_table_are_each_found_and_neither_hides_the_other():
    good, bad = row("a1-inf1", "In", "x", "yes", "p"), row("a1-inf2", "Sideways", "x", "yes", "p")
    info = Table((), (good, bad, good), 1).information()
    assert len(info.rows) == 2 and len(info.unreadable) == 1


# ---- what a run of blocks can be asked -----------------------------------------------------------


def test_blocks_are_asked_for_by_kind(doc):
    assert [h.text.plain for h in doc.headings(2)] == ["Nodes", "Glossary"]
    assert [h.level for h in doc.headings()] == [1, 2, 3, 4, 3, 2]
    assert doc.quote().text.plain == "a customer wants a thing"
    assert [p.line for p in doc.paragraphs()] == [3, 22]
    assert [f.info for f in doc.fences("mermaid")] == ["mermaid"] and doc.fences("python") == []


def test_asking_for_the_quote_of_a_run_with_none_is_not_an_error():
    assert Blocks((Paragraph(t("x"), 1),)).quote() is None


def test_a_title_is_the_first_top_level_heading_and_a_document_without_one_has_none(doc):
    assert doc.title() == "Title"
    assert Document((Heading(2, t("Only a section"), 1),), "").title() == ""
    assert Document((), "").title() == ""


def test_a_run_in_is_looked_up_by_its_label(doc):
    assert doc.labelled("Last updated") == "2026-09-15 v1"
    assert doc.labelled("Last changed") is None


def test_a_label_must_be_the_whole_run_in_and_not_a_start_of_it():
    only = Blocks((Paragraph(t("Last updated by hand 2026"), 1, t("Last updated by hand")),))
    assert only.labelled("Last updated") is None


def test_the_paragraph_that_declares_an_id_is_found_by_it():
    declaring = Paragraph(t("Decision"), 4, t("Decision ch1-D1", "ch1-D1"))
    mentioning = Paragraph(t("the window in ch1-D1", "ch1-D1"), 6)
    blocks = Blocks((mentioning, declaring))
    assert blocks.declaring("ch1-D1") is declaring and blocks.declaring("ch1-D9") is None


def test_requirements_are_the_entries_written_as_one_and_can_be_narrowed_to_a_step(doc):
    assert [r.id for r in doc.requirements()] == ["ch1-1-ur1"]
    assert [r.id for r in doc.requirements(prefix="ch1-1")] == ["ch1-1-ur1"]
    assert doc.requirements(prefix="ch1-2") == []


def test_the_entries_nothing_can_read_as_a_requirement_are_named_apart_from_the_ones_read():
    blocks = Blocks((Item(t("ch1-1-ur1 - fine"), 1, "*"), Item(t("ch1-1-ur2: colon"), 2, "*"),
                     Item(t("ch1-1-ur3 - wrong marker"), 3, "-"), Item(t("just a bullet"), 4, "*")))
    assert [r.id for r in blocks.requirements()] == ["ch1-1-ur1"]
    assert blocks.unread_requirements() == ["ch1-1-ur2", "ch1-1-ur3"]


# ---- what points where, and what is declared -----------------------------------------------------


def test_a_link_is_handed_back_with_the_line_it_is_written_on():
    blocks = Blocks((
        Paragraph(t("x", links=("chapter-2.md#top",)), 3),
        Heading(2, t("y", links=("other.md",)), 7),
        Item(t("z", links=("a.md", "b.md")), 9),
        Quote(t("w", links=("q.md",)), 12)))
    assert blocks.links() == [("chapter-2.md#top", 3), ("other.md", 7), ("a.md", 9), ("b.md", 9),
                              ("q.md", 12)]


def test_a_link_in_a_table_cell_is_on_the_row_it_is_in_not_the_tables_first_line():
    table = Table((), ((t("a", links=("x.md",)), t("b")), (t("c"), t("d", links=("y.md",)))), 10, (11, 12))
    assert Blocks((table,)).links() == [("x.md", 11), ("y.md", 12)]


def test_a_fence_has_no_links_in_it(doc):
    assert doc.links() == []


def test_an_id_is_declared_by_a_node_heading_a_star_entry_or_a_table_rows_first_cell(doc):
    assert doc.declared_ids("ch1") == ["ch1-1", "ch1-1-ur1", "ch1-2"]


def test_an_id_with_another_prefix_is_not_declared_for_this_one(doc):
    assert doc.declared_ids("zz9") == []


def test_a_heading_of_another_level_or_an_entry_under_another_marker_declares_nothing():
    blocks = Blocks((Heading(2, t("ch1-1 two"), 1), Heading(4, t("ch1-2 four"), 2),
                     Item(t("ch1-3 - dash"), 3, "-"), Item(t("ch1-4 - number"), 4, "1.")))
    assert blocks.declared_ids("ch1") == []


def test_a_table_row_declares_the_id_in_its_first_cell_and_only_when_that_cell_is_just_the_id():
    table = Table((), ((t("ch1-1-inf1"), t("In")), (t("ch1-1-inf2 and more"), t("In")),
                       (t("see ch1-1-inf3"), t("In"))), 1)
    assert Blocks((table,)).declared_ids("ch1") == ["ch1-1-inf1"]


def test_an_id_named_in_prose_is_a_reference_and_not_a_declaration():
    prose = Blocks((Paragraph(t("see ch1-9 and ch1-8-ur2 for the rest"), 1),))
    assert prose.declared_ids("ch1") == []


def test_an_id_that_opens_a_heading_has_to_end_the_word_it_is_in():
    assert Blocks((Heading(3, t("ch1-1x take"), 1),)).declared_ids("ch1") == []
    assert Blocks((Heading(3, t("ch1-1"), 1),)).declared_ids("ch1") == ["ch1-1"]


# ---- sections ------------------------------------------------------------------------------------


def test_a_section_is_a_heading_and_what_follows_it_down_to_the_next_of_its_own_level_or_higher(doc):
    nodes = doc.section("Nodes", 2)
    assert nodes.heading.line == 11
    assert [h.text.plain for h in nodes.headings()] == ["Nodes", "ch1-1 \u00b7 take", "User Requirements",
                                                         "ch1-2 \u00b7 pay"]
    assert nodes.end == 20, "the line before the next `##`"


def test_the_last_section_runs_to_the_end_of_the_text(doc):
    assert doc.section("Glossary", 2).end == 22


def test_a_section_is_found_by_its_level_as_well_as_its_words(doc):
    assert doc.section("Nodes", 3) is None and doc.section("Missing", 2) is None


def test_a_section_says_the_first_and_last_line_it_says_something_on(doc):
    assert doc.section("Nodes", 2).span() == (11, 19)
    assert doc.section("Glossary", 2).span() == (21, 22)


def test_the_sections_of_a_level_are_every_heading_of_it_in_the_order_they_come(doc):
    assert [s.heading.text.plain for s in doc.sections(3)] == ["ch1-1 \u00b7 take", "ch1-2 \u00b7 pay"]
    assert doc.sections(5) == []


def test_a_section_holds_sections_inside_it_that_end_where_it_does(doc):
    first, second = doc.section("Nodes", 2).within(3)
    assert first.heading.text.plain == "ch1-1 \u00b7 take" and first.span() == (13, 17) and first.end == 18
    assert second.heading.text.plain == "ch1-2 \u00b7 pay" and second.span() == (19, 19)
    assert second.end == 20, "the end of the section it is in, there being nothing after it there"


def test_a_section_answers_what_a_document_does_about_its_own_blocks(doc):
    first = doc.section("Nodes", 2).within(3)[0]
    assert [r.id for r in first.requirements()] == ["ch1-1-ur1"]
    assert [h.level for h in first.headings(4)] == [4]
    assert first.paragraphs() == [] and first.tables() == [] and first.fences("mermaid") == []
    assert first.declared_ids("ch1") == ["ch1-1", "ch1-1-ur1"]
    assert first.unread_requirements() == [] and first.links() == []


def test_everything_above_a_section_is_what_is_stated_for_the_whole_document(doc):
    above = doc.before(doc.section("Nodes", 2))
    assert [p.line for p in above.paragraphs()] == [3]
    assert above.labelled("Last updated") == "2026-09-15 v1"
    assert above.quote().text.plain == "a customer wants a thing"
    assert above.declared_ids("ch1") == [] and above.title() == "Title"


# ---- the text a document came from ---------------------------------------------------------------


def test_the_lines_of_a_range_are_the_text_as_written_and_inclusive_at_both_ends(doc):
    assert doc.lines(3, 3) == "**Last updated** 2026-09-15 v1"
    assert doc.lines(16, 17) == "* ch1-1-ur1 - recorded\nas chosen"


def test_the_prose_is_every_line_outside_a_fence_with_its_number(doc):
    numbered = dict(doc.prose())
    assert 7 not in numbered and 8 not in numbered and 9 not in numbered
    assert numbered[3] == "**Last updated** 2026-09-15 v1" and numbered[22] == "term"
    assert numbered[10] == "" and min(numbered) == 1


def test_a_document_with_no_fences_has_prose_in_every_line():
    plain = Document((Paragraph(t("a"), 1),), "a\nb\nc")
    assert plain.prose() == [(1, "a"), (2, "b"), (3, "c")]


def test_a_document_is_a_value_and_cannot_be_changed_after_it_is_read(doc):
    with pytest.raises(AttributeError):
        doc.text = "x"
    with pytest.raises(AttributeError):
        doc.blocks[0].line = 9
