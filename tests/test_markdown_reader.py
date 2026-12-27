"""What the Markdown reader makes of each block, one block at a time.

`test_document_contract` holds Markdown to the same answer as any other format for one canonical
chapter. This holds the reader's own rules, each on the smallest text that has it: where a heading
stops being one, what ends a paragraph, how a list entry wraps, which row of a table is the header.
When one fails the fault is in `goldspec.markdown` and in no other module.
"""

import pytest

from goldspec.document import Fence, Heading, Item, Paragraph, Quote, Table
from goldspec.markdown import Markdown


def read(text):
    return Markdown().read(text)


def only(text):
    (block,) = read(text).blocks
    return block


def shape(document):
    return [(type(block).__name__, block.line) for block in document.blocks]


# ---- headings ------------------------------------------------------------------------------------


@pytest.mark.parametrize("level", [1, 2, 3, 4, 5, 6])
def test_a_heading_is_one_to_six_hashes_a_space_and_its_words(level):
    block = only("#" * level + " a heading")
    assert isinstance(block, Heading) and block.level == level and block.text.plain == "a heading"


@pytest.mark.parametrize("not_a_heading", ["####### seven", "#nospace", "text # not"])
def test_what_looks_like_a_heading_and_is_not_one_is_a_paragraph_or_nothing(not_a_heading):
    assert not any(isinstance(b, Heading) for b in read(not_a_heading).blocks)


def test_a_heading_with_no_words_is_an_empty_heading_and_not_a_paragraph():
    block = only("## ")
    assert isinstance(block, Heading) and block.level == 2 and block.text.plain == ""


def test_a_heading_keeps_the_names_it_sets_apart_and_the_line_it_is_on():
    document = read("text\n\n## the `order` step")
    heading = document.blocks[1]
    assert heading.text.plain == "the order step" and heading.text.code == ("order",) and heading.line == 3


def test_trailing_space_is_not_part_of_a_heading():
    assert only("## words   ").text.plain == "words"


# ---- rules and blank lines -----------------------------------------------------------------------


@pytest.mark.parametrize("rule", ["---", "***", "___", "-----", "  ---  "])
def test_a_horizontal_rule_is_read_and_says_nothing(rule):
    assert read(rule).blocks == ()


def test_blank_lines_say_nothing_however_many():
    assert read("\n\n   \n\t\n").blocks == ()
    assert read("").blocks == ()


def test_a_rule_ends_the_paragraph_above_it():
    document = read("one\n---\ntwo")
    assert [b.text.plain for b in document.blocks] == ["one", "two"]


def test_the_document_keeps_the_text_it_was_read_from_untouched():
    text = "# a\n\n\ntext   \n"
    assert read(text).text == text


# ---- fences --------------------------------------------------------------------------------------


def test_a_fence_hands_over_what_is_between_its_marks_and_the_word_after_the_opening_one():
    block = only("```mermaid\nA --> B\n  C\n\nD\n```")
    assert isinstance(block, Fence) and block.info == "mermaid"
    assert block.source == "A --> B\n  C\n\nD", "blank lines and indentation are the drawing's own"
    assert (block.line, block.last()) == (1, 6)


@pytest.mark.parametrize("opening, info", [("```", ""), ("```python", "python"), ("```python title=x", "python"),
                                           ("  ```mermaid", "mermaid")])
def test_a_fences_info_is_the_first_word_after_its_opening_mark(opening, info):
    assert only(opening + "\nx\n```").info == info


def test_a_fence_that_is_never_closed_runs_to_the_end_of_the_text():
    block = only("```mermaid\nA --> B\nC")
    assert block.source == "A --> B\nC" and block.last() == 3


def test_what_looks_like_markdown_inside_a_fence_is_not_read():
    document = read("```\n## not a heading\n* ch1-1-ur1 - not a requirement\n| a | b |\n```")
    assert [type(b).__name__ for b in document.blocks] == ["Fence"]


def test_text_after_a_fence_is_read_again_from_the_line_after_its_closing_mark():
    document = read("```\nx\n```\n## after")
    assert shape(document) == [("Fence", 1), ("Heading", 4)]


# ---- tables --------------------------------------------------------------------------------------


def test_a_table_is_a_header_a_rule_under_it_and_the_rows_after():
    block = only("| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |")
    assert isinstance(block, Table)
    assert [c.plain for c in block.header] == ["a", "b"]
    assert [[c.plain for c in r] for r in block.rows] == [["1", "2"], ["3", "4"]]
    assert block.row_lines == (3, 4) and block.line == 1 and block.last() == 4


@pytest.mark.parametrize("rule", ["|---|---|", "| --- | --- |", "|:---|---:|", "|:-:|:-:|"])
def test_whatever_alignment_a_rule_gives_it_is_the_row_under_the_header(rule):
    assert [c.plain for c in only(f"| a | b |\n{rule}\n| 1 | 2 |").header] == ["a", "b"]


def test_a_table_with_no_rule_under_its_first_row_has_no_header_and_all_its_rows_are_rows():
    block = only("| 1 | 2 |\n| 3 | 4 |")
    assert block.header == () and len(block.rows) == 2 and block.row_lines == (1, 2)


def test_a_cell_is_its_words_trimmed_and_its_names_set_apart():
    (row,) = only("| h | h |\n|---|---|\n|  `order`  |  the thing  |").rows
    assert [c.plain for c in row] == ["order", "the thing"] and row[0].code == ("order",)


def test_a_row_may_leave_off_its_closing_pipe():
    (row,) = only("| h | h |\n|---|---|\n| 1 | 2").rows
    assert [c.plain for c in row] == ["1", "2"]


def test_an_escaped_pipe_does_not_split_a_cell():
    (row,) = only("| h | h |\n|---|---|\n| a \\| b | c |").rows
    assert len(row) == 2


def test_a_table_ends_at_the_first_line_that_does_not_start_with_a_pipe():
    document = read("| a |\n|---|\n| 1 |\nafter")
    assert [type(b).__name__ for b in document.blocks] == ["Table", "Paragraph"]


def test_a_cell_keeps_its_links():
    (row,) = only("| h |\n|---|\n| [x](chapter-2.md#top) |").rows
    assert row[0].links == ("chapter-2.md#top",)


# ---- quotes --------------------------------------------------------------------------------------


def test_the_lines_of_a_quote_are_one_quote_and_its_words_are_joined():
    block = only("> as a customer\n> I want a thing\n> so that I have it")
    assert isinstance(block, Quote) and block.text.plain == "as a customer I want a thing so that I have it"
    assert (block.line, block.last()) == (1, 3)


def test_a_quote_stops_at_the_first_line_that_is_not_one():
    document = read("> one\n\n> two")
    assert [b.text.plain for b in document.blocks] == ["one", "two"]


def test_an_empty_quote_line_adds_no_words():
    assert only(">\n> words\n>").text.plain == "words"


def test_a_quote_may_emphasise_its_words_without_the_emphasis_showing_in_them():
    assert only("> **as a customer I want a thing**").text.plain == "as a customer I want a thing"


# ---- list entries --------------------------------------------------------------------------------


@pytest.mark.parametrize("opening, marker", [("* a", "*"), ("- a", "-"), ("+ a", "+"), ("1. a", "1."),
                                             ("12) a", "12)"), ("  * a", "*"), ("    - a", "-")])
def test_an_entry_is_a_marker_a_space_and_its_words_and_the_marker_is_kept(opening, marker):
    block = only(opening)
    assert isinstance(block, Item) and block.marker == marker and block.text.plain == "a"


@pytest.mark.parametrize("not_an_entry", ["*not", "-not", "1.not", "**bold** opening"])
def test_a_marker_with_no_space_after_it_does_not_open_an_entry(not_an_entry):
    assert not any(isinstance(b, Item) for b in read(not_an_entry).blocks)


def test_an_entry_that_wraps_is_one_entry_whether_or_not_its_tail_is_indented():
    for tail in ("  as chosen", "as chosen"):
        block = only(f"* ch1-1-ur1 - recorded\n{tail}")
        assert block.text.plain == "ch1-1-ur1 - recorded as chosen" and block.last() == 2


def test_a_blank_line_ends_an_entry_and_so_does_the_next_one():
    document = read("* one\n* two\n\n* three")
    assert [b.text.plain for b in document.blocks] == ["one", "two", "three"]
    assert [b.last() for b in document.blocks] == [1, 2, 4]


@pytest.mark.parametrize("breaker", ["## heading", "```", "| a |", "> quote", "---"])
def test_a_line_that_opens_a_block_of_its_own_is_not_the_tail_of_an_entry(breaker):
    document = read(f"* one\n{breaker}")
    assert document.blocks[0].text.plain == "one" and document.blocks[0].last() == 1


def test_a_requirement_is_the_same_entry_read_through_its_item():
    block = only("  * ch1-1-ur1 - the basket\n    is recorded")
    assert block.requirement().text == "the basket is recorded" and block.requirement().end == 2


# ---- paragraphs ----------------------------------------------------------------------------------


def test_the_lines_of_a_paragraph_are_one_paragraph_joined_by_spaces():
    block = only("first line\nsecond line\n  third line  ")
    assert isinstance(block, Paragraph) and block.text.plain == "first line second line third line"
    assert (block.line, block.last()) == (1, 3)


@pytest.mark.parametrize("breaker", ["# heading", "```", "* entry", "1. entry", "| a |", "> quote"])
def test_a_paragraph_ends_where_another_kind_of_block_begins(breaker):
    document = read(f"words\n{breaker}")
    assert document.blocks[0].text.plain == "words" and len(document.blocks) == 2


def test_a_paragraph_that_opens_with_an_emphasised_run_has_that_run_apart_from_the_rest():
    block = only("**Last updated** 2026-09-15 v1")
    assert block.lead.plain == "Last updated" and block.strong and block.after_lead() == "2026-09-15 v1"


def test_only_the_first_emphasised_run_of_a_paragraph_is_its_run_in():
    assert only("**one** and **two**").lead.plain == "one"


def test_emphasis_that_is_not_at_the_start_is_not_a_run_in():
    assert only("some **bold** words").lead is None and not only("some **bold** words").strong


def test_an_emphasised_run_cannot_contain_another_star():
    assert only("**a * b** rest").lead is None


def test_a_run_in_keeps_the_names_it_sets_apart_which_is_how_a_decision_is_found():
    block = only("**Decision `ch1-D1` \u2014 the window closes.** So nothing assumes same-day.")
    assert block.lead.code == ("ch1-D1",) and block.declared_id() == "ch1-D1"


# ---- inline: names, marks, links -----------------------------------------------------------------


def test_the_words_are_what_a_reader_sees_and_the_names_are_what_was_in_backticks():
    block = only("the `order` and the `charge`, **kept**")
    assert block.text.plain == "the order and the charge, kept"
    assert block.text.code == ("order", "charge")


def test_a_text_can_be_quoted_with_its_names_marked_and_written_exactly_as_it_was():
    block = only("the `order`, **kept**")
    assert block.text.quoted() == "the `order`, kept"
    assert block.text.as_written() == "the `order`, **kept**"


def test_a_link_is_the_target_in_the_parentheses_with_its_fragment():
    assert only("see [chapter two](chapter-2.md#top) now").text.links == ("chapter-2.md#top",)


def test_a_link_shown_in_a_code_span_is_shown_and_not_followed():
    assert only("write `[x](shown.md)` to link").text.links == ()


def test_several_links_are_all_found_in_the_order_written():
    assert only("[a](a.md) and [b](b.md)").text.links == ("a.md", "b.md")


# ---- one document, however its lines end ---------------------------------------------------------

RICH = "\n".join([
    "# Title", "", "**Last updated** 2026-09-15 v1", "", "> as a customer", "> I want a thing", "",
    "```mermaid", "A --> B", "```", "", "## Nodes", "", "### ch1-1 \u00b7 take", "",
    "| Information | IO |", "|---|---|", "| ch1-1-inf1 | In |", "", "* ch1-1-ur1 - recorded", "  as chosen",
    "", "**Decision `ch1-D1` \u2014 a rule.** Then why.", "", "---", "", "the end", ""])


def outline(document):
    return [(type(b).__name__, b.line, b.last(), getattr(getattr(b, "text", None), "plain", None))
            for b in document.blocks]


def test_a_document_written_with_windows_line_endings_reads_as_the_same_document():
    """A checkout on Windows ends every line with CR LF. The blocks, the lines they are on, and the
    words in them have to come out the same, or one chapter reads differently on two machines."""
    unix, windows = read(RICH), read(RICH.replace("\n", "\r\n"))
    assert outline(windows) == outline(unix)
    assert [f.source for f in windows.fences("mermaid")] == [f.source for f in unix.fences("mermaid")]
    assert windows.declared_ids("ch1") == unix.declared_ids("ch1")
    assert windows.labelled("Last updated") == unix.labelled("Last updated")


def test_text_written_with_windows_line_endings_is_kept_as_the_same_text_without_the_carriage_returns():
    document = read("# a\r\n\r\ntext\r\n")
    assert document.text == "# a\n\ntext\n" and document.lines(3, 3) == "text"


def test_the_rows_of_a_table_and_the_entries_of_a_list_read_the_same_under_windows_line_endings():
    windows = read(RICH.replace("\n", "\r\n"))
    (table,) = windows.tables()
    assert [c.plain for c in table.rows[0]] == ["ch1-1-inf1", "In"]
    assert [r.id for r in windows.requirements()] == ["ch1-1-ur1"]
    assert windows.requirements()[0].text == "recorded as chosen"
