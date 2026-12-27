"""The contract between goldspec and the format a specification is written in.

goldspec reads a specification and asks it a short list of things: what a chapter is called, which
sections it has and what each one holds, where the diagram is, what the table of information says,
which requirements are listed, who the story is told by, and — for every one of those — which line
it was on, because every fault says where. It does not need Markdown. Markdown is how those things
are written today, and it is written into the gates:

* `nodes.py` carries nineteen patterns over the raw text, `review.py` thirteen, `specgate.py`,
  `show.py` and `flowcheck.py` the rest, each re-deciding what a heading, a table row, a bullet and
  a fence are. They have disagreed: one finds headings with the fences cut out first, another does
  not, and a chapter quoting a heading inside a code block was told its sections were wrong.
* Anything that wants a different source — an outline, a wiki page, a structured file — has to be
  taught to every gate separately.

So the same shape as the diagram contract (`test_diagram_contract`): a **contract**
(`goldspec.document`: the primitives, and what a format must do to supply them) and a **module on the
far side of it** (`goldspec.markdown`). The gates read a `Document` and nothing else, and ask it
rather than working it out: a `Document` finds its own fences and sections, a `Table` says what its
rows are, a list of items says which of them are requirements. (The rules for how it is built are in
`test_design`.)

Two things the diagram contract depends on are decided here. *Finding the fence a diagram is drawn in
is the document's business*, so a notation is handed the fence it owns and never searches text. And
*a line is a primitive*: every block carries the line it opened on, in the file's own numbering.

Plumb reads no Markdown from its source — its documents are read by its tests, and by goldspec — so
there is nothing on that side to move yet. The primitives are goldspec's; plumb's tests that read
`docs/` and the changelog are the first other readers, and would be written against this same
`Document`.

The parts: the primitives; what any format must do (run against Markdown and against a format written
in this file); what goldspec derives from them; and that the gates give the same answers whichever
format a corpus is in.
"""

from __future__ import annotations

import ast
import dataclasses
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "goldspec"


# ---- a format that is not Markdown -----------------------------------------------------------
#
# One tagged line per block, written here for the same reason the diagram contract has a toy
# notation: a contract only one implementation has met describes that implementation. Inline code is
# written `[[name]]`.
#
#     H2|Nodes                      a heading, level 2
#     PARA|text                     a paragraph
#     PARA!|lead|text               a paragraph that opens with an emphasised run (`lead`), as a decision or
#                                   a parameter does
#                                   `<<target>>` inside a text is a link to `target`
#     QUOTE|text                    a block quote
#     ITEM|text                     one list item
#     TABLE|a|b|c                   a table's header
#     ROW|a|b|c                     one row of it (rows follow their header)
#     FENCE|info  ...lines...  END  a fenced block; what is between is not read


class ToyText:
    name = "toytext"
    glob = "*.toy"
    _CODE = re.compile(r"\[\[(.+?)\]\]")
    _LINK = re.compile(r"<<(.+?)>>")

    def _text(self, raw: str):
        from goldspec.document import Text

        words = self._LINK.sub("", self._CODE.sub(lambda found: found.group(1), raw))
        return Text(words, tuple(self._CODE.findall(raw)), links=tuple(self._LINK.findall(raw)))

    def read(self, text: str):
        from goldspec.document import Document, Fence, Heading, Item, Paragraph, Quote, Table

        blocks, lines, number = [], text.split("\n"), 0
        while number < len(lines):
            line, at = lines[number], number + 1
            tag, _, rest = line.partition("|")
            if tag.startswith("H") and tag[1:].isdigit():
                blocks.append(Heading(int(tag[1:]), self._text(rest), at))
            elif tag in ("PARA", "PARA!"):
                lead, _, body = rest.partition("|") if tag == "PARA!" else ("", "", rest)
                blocks.append(Paragraph(self._text(f"{lead} {body}".strip() if lead else body), at,
                                        self._text(lead) if tag == "PARA!" else None))
            elif tag == "QUOTE":
                blocks.append(Quote(self._text(rest), at))
            elif tag == "ITEM":
                blocks.append(Item(self._text(rest), at))
            elif tag == "TABLE":
                header = tuple(self._text(cell) for cell in rest.split("|"))
                rows = []
                while number + 1 < len(lines) and lines[number + 1].startswith("ROW|"):
                    number += 1
                    rows.append(tuple(self._text(cell) for cell in lines[number][4:].split("|")))
                blocks.append(Table(header, tuple(rows), at))
            elif tag == "FENCE":
                body = []
                while number + 1 < len(lines) and lines[number + 1] != "END":
                    number += 1
                    body.append(lines[number])
                number += 1
                blocks.append(Fence(rest, "\n".join(body), at))
            number += 1
        return Document(tuple(blocks), text)


TOY_DOC = """\
H1|Chapter 1 — a customer places an order
PARA!|Last updated|2026-09-15 v1
QUOTE|As a customer I want to place an order, so that I know it was accepted.
FENCE|mermaid
flowchart TD
    A --> B
END
H2|Nodes
H3|ch1-1 · take the order
H4|Information
TABLE|Information|IO|Description
ROW|ch1-1-inf1|In|[[basket]] as chosen
H4|User Requirements
ITEM|ch1-1-ur1 - the basket is recorded as chosen
FENCE|python
H2|this heading is inside a fence and is not one
END
H2|Glossary
"""

MARKDOWN_DOC = """\
# Chapter 1 — a customer places an order

**Last updated** 2026-09-15 v1

> **As a customer I want to place an order, so that I know it was accepted.**

```mermaid
flowchart TD
    A --> B
```

## Nodes

### ch1-1 · take the order

#### Information

| Information | IO | Description |
|---|---|---|
| ch1-1-inf1 | In | `basket` as chosen |

#### User Requirements
  * ch1-1-ur1 - the basket is recorded as chosen

```python
## this heading is inside a fence and is not one
```

## Glossary
"""

#: logical block -> a substring that is on the first line of it, in each format, so the line a block
#: opens on can be found rather than counted.
MARKERS = {
    "markdown": {"title": "# Chapter 1", "stamp": "**Last updated**", "story": "> **As a customer",
                 "diagram": "```mermaid", "nodes": "## Nodes", "step": "### ch1-1", "info": "#### Information",
                 "table": "| Information |", "ur": "#### User Requirements", "item": "* ch1-1-ur1",
                 "python": "```python", "glossary": "## Glossary"},
    "toytext": {"title": "H1|", "stamp": "PARA!|", "story": "QUOTE|", "diagram": "FENCE|mermaid",
                "nodes": "H2|Nodes", "step": "H3|", "info": "H4|Information", "table": "TABLE|",
                "ur": "H4|User", "item": "ITEM|", "python": "FENCE|python", "glossary": "H2|Glossary"},
}


def _markdown():
    from goldspec.markdown import Markdown

    return Markdown()


FORMATS = {"markdown": (_markdown, MARKDOWN_DOC), "toytext": (ToyText, TOY_DOC)}


@pytest.fixture(params=sorted(FORMATS))
def doc(request):
    """``(format, name, its text of the canonical chapter, where each block opens)``."""
    make, text = FORMATS[request.param]

    def line_of(key):
        marker = MARKERS[request.param][key]
        return next(number for number, line in enumerate(text.splitlines(), start=1) if marker in line)

    return make(), request.param, text, line_of


def outline(document) -> list[tuple]:
    """A document as ``(kind, what-it-says, …)`` per block, so two formats can be held to one answer."""
    from goldspec.document import Fence, Heading, Item, Paragraph, Quote, Table

    shown = []
    for block in document.blocks:
        if isinstance(block, Heading):
            shown.append(("heading", block.level, block.text.plain))
        elif isinstance(block, Paragraph):
            shown.append(("strong" if block.strong else "paragraph", block.text.plain))
        elif isinstance(block, Quote):
            shown.append(("quote", block.text.plain))
        elif isinstance(block, Item):
            shown.append(("item", block.text.plain))
        elif isinstance(block, Table):
            shown.append(("table", tuple(cell.plain for cell in block.header),
                          tuple(tuple(cell.plain for cell in row) for row in block.rows)))
        elif isinstance(block, Fence):
            shown.append(("fence", block.info))
    return shown


EXPECTED = [
    ("heading", 1, "Chapter 1 — a customer places an order"),
    ("strong", "Last updated 2026-09-15 v1"),
    ("quote", "As a customer I want to place an order, so that I know it was accepted."),
    ("fence", "mermaid"),
    ("heading", 2, "Nodes"),
    ("heading", 3, "ch1-1 · take the order"),
    ("heading", 4, "Information"),
    ("table", ("Information", "IO", "Description"), (("ch1-1-inf1", "In", "basket as chosen"),)),
    ("heading", 4, "User Requirements"),
    ("item", "ch1-1-ur1 - the basket is recorded as chosen"),
    ("fence", "python"),
    ("heading", 2, "Glossary"),
]


# ---- 1. the primitives -----------------------------------------------------------------------


def test_the_primitives_are_plain_immutable_values():
    from goldspec.document import Document, Fence, Heading, Item, Paragraph, Quote, Table, Text

    text = Text("a basket", ("basket",))
    for value in (text, Heading(2, text, 1), Fence("mermaid", "x", 1), Table((text,), (), 1),
                  Item(text, 1), Quote(text, 1), Paragraph(text, 1), Document((), "")):
        assert dataclasses.is_dataclass(value)
        with pytest.raises(dataclasses.FrozenInstanceError):
            value.__setattr__(dataclasses.fields(value)[0].name, "changed")
    assert str(text) == "a basket", "text prints as what a reader sees"


def test_a_paragraph_emphasised_throughout_says_so():
    """A decision and a parameter are written as a paragraph that is wholly bold, and what makes them
    one is that nothing else is. A paragraph with one bold word in it is an ordinary paragraph."""
    from goldspec.document import Paragraph, Text

    assert Paragraph(Text("a"), 1).strong is False
    assert Paragraph(Text("a"), 1, Text("a")).strong is True


def test_what_a_reader_sees_is_kept_apart_from_the_names_written_in_code():
    """goldspec reads the names a description mentions (`basket`) and the sentence around them, and
    needs the two as two things: a format with no backticks has its own way to mark a name, and the
    gates must not know which."""
    from goldspec.document import Text

    assert Text("the basket", ("basket",)).code == ("basket",)
    assert Text("no names here").code == ()


def test_the_contract_does_not_mention_any_format():
    from goldspec import document

    text = Path(document.__file__).read_text(encoding="utf-8").lower()
    assert not re.search(r"markdown|```|\bpipe\b|atx|\^#", text), (
        "goldspec.document names a format; what a format is called belongs on its own side")


def test_only_the_module_that_implements_a_format_writes_its_syntax():
    """The end state, as a guard. A pattern anywhere but `markdown.py` that spells how a heading, a
    table row, a bullet or a fence is written is a gate that has decided what a line is — which is how
    a chapter quoting a heading inside a code block was told its sections were wrong. (Diagram syntax
    has its own guard, in `test_diagram_contract`.)"""
    syntax = re.compile(r"```|\^\s*(?:\\s\*)?#{2,4}\s|\^\\s\*\\\*\\s|\^\\\||\^\s*\\\|")
    offenders = []
    for module in sorted(SRC.glob("*.py")):
        if module.name == "markdown.py":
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
    assert not offenders, "format syntax written outside goldspec/markdown.py:\n  " + "\n  ".join(offenders)


# ---- 2. what any format must do --------------------------------------------------------------


def test_a_format_reads_the_canonical_chapter_as_exactly_these_blocks(doc):
    """A title, a stamp, a story, a diagram, nested headings, a table with its separator gone, a list
    item, a fence of another language, and the heading inside it that is not one. Held to one answer
    for every format, so nothing goldspec derives can depend on which one wrote the chapter."""
    fmt, _, text, _ = doc
    assert outline(fmt.read(text)) == EXPECTED


def test_every_block_carries_the_line_it_opened_on(doc):
    fmt, _, text, line_of = doc
    document = fmt.read(text)
    by_text = {tuple(entry): block for entry, block in zip(outline(document), document.blocks)}
    for key, entry in {"title": EXPECTED[0], "stamp": EXPECTED[1], "story": EXPECTED[2],
                       "diagram": EXPECTED[3], "nodes": EXPECTED[4], "step": EXPECTED[5],
                       "info": EXPECTED[6], "table": EXPECTED[7], "ur": EXPECTED[8],
                       "item": EXPECTED[9], "python": EXPECTED[10], "glossary": EXPECTED[11]}.items():
        assert by_text[entry].line == line_of(key), f"{key}: {by_text[entry]}"


def test_a_heading_inside_a_fence_is_not_a_heading(doc):
    """The defect that made a chapter quoting a heading in a code block fail its own section check:
    one reader cut the fences out first and another did not. The document decides once."""
    fmt, _, text, _ = doc
    headings = [block.text.plain for block in fmt.read(text).headings()]
    assert "this heading is inside a fence and is not one" not in headings
    assert headings == ["Chapter 1 — a customer places an order", "Nodes", "ch1-1 · take the order",
                        "Information", "User Requirements", "Glossary"]


def test_a_fence_hands_over_what_is_inside_it_unread(doc):
    fmt, _, text, line_of = doc
    (diagram,) = fmt.read(text).fences("mermaid")
    assert diagram.line == line_of("diagram")
    assert diagram.source.strip().splitlines() == ["flowchart TD", "    A --> B"]
    assert [fence.info for fence in fmt.read(text).fences("python")] == ["python"]
    assert fmt.read(text).fences("nonesuch") == []


def test_a_table_cell_keeps_the_names_written_in_code_apart_from_the_words(doc):
    from goldspec.document import Table

    fmt, _, text, _ = doc
    (table,) = [block for block in fmt.read(text).blocks if isinstance(block, Table)]
    description = table.rows[0][2]
    assert description.plain == "basket as chosen" and description.code == ("basket",)


def test_a_section_runs_to_the_next_heading_of_its_own_level_or_higher(doc):
    """`## Nodes` holds the `###` and `####` blocks under it and stops at `## Glossary`. Its end is the
    last line it owns, so a part of the spec can be handed back without reading the rest."""
    fmt, _, text, line_of = doc
    document = fmt.read(text)
    nodes = document.section("Nodes", level=2)
    assert nodes.heading.line == line_of("nodes")
    assert [kind for kind, *_ in outline(type(document)(nodes.blocks, text))][:2] == ["heading", "heading"]
    assert nodes.end == line_of("glossary") - 1
    glossary = document.section("Glossary", level=2)
    assert glossary.end == len(text.rstrip("\n").splitlines())
    assert document.section("Nonesuch", level=2) is None


def test_the_text_of_a_range_of_lines_is_handed_back_as_written(doc):
    fmt, _, text, line_of = doc
    document = fmt.read(text)
    taken = document.lines(line_of("nodes"), line_of("glossary") - 1)
    assert taken.split("\n")[0] == text.split("\n")[line_of("nodes") - 1]
    assert taken.split("\n")[-1] == text.split("\n")[line_of("glossary") - 2]


def test_reading_a_chapter_twice_gives_the_same_document(doc):
    fmt, _, text, _ = doc
    assert fmt.read(text) == fmt.read(text)


# ---- 3. what goldspec derives ----------------------------------------------------------------


def test_the_requirements_of_a_step_are_its_items_which_name_an_id_and_say_something():
    """`* ch1-1-ur1 - text` is goldspec's convention for a requirement; how a list is drawn is the
    format's. The derivation reads items and nothing else about the page."""
    from goldspec.document import Document, Item, Text

    items = [Item(Text("ch1-1-ur1 - the basket is recorded"), 3),
             Item(Text("a bullet that is not a requirement"), 4),
             Item(Text("ch1-1-sr2 \u2013 stated with an en dash"), 5)]
    found = Document(tuple(items), "").requirements(prefix="ch1-1")
    assert [(req.id, req.kind, req.text, req.line) for req in found] == [
        ("ch1-1-ur1", "ur", "the basket is recorded", 3),
        ("ch1-1-sr2", "sr", "stated with an en dash", 5)]


def test_a_steps_information_is_the_rows_of_its_table_by_the_columns_goldspec_names():
    from goldspec.document import Table, Text

    table = Table(tuple(Text(name) for name in ("Information", "IO", "Description", "Required", "Provenance")),
                  ((Text("ch1-1-inf1"), Text("In"), Text("basket", ("basket",)), Text("yes"), Text("authored")),
                   (Text("ch1-1-inf2"), Text("Out"), Text("order", ("order",)), Text("yes"), Text("derived"))), 9)
    read = table.information()
    assert [(row.row_id, row.io, row.names, row.provenance) for row in read.rows] == [
        ("ch1-1-inf1", "In", ("basket",), "authored"), ("ch1-1-inf2", "Out", ("order",), "derived")]
    assert read.unreadable == ()


def test_a_row_that_is_not_one_of_the_information_rows_is_handed_back_not_dropped():
    """The gates report a table row they could not read (`unreadable`); a derivation that discarded
    it would turn that check into one that cannot fail. `Input` and `Output`, the older shape's own
    spelling, are the ordinary way to write one."""
    from goldspec.document import Table, Text

    cells = tuple(Text(word) for word in ("ch1-1-inf1", "Input", "basket", "yes", "authored"))
    read = Table(tuple(Text(name) for name in ("Information", "IO", "Description", "Required", "Provenance")),
                 (cells,), 9).information()
    assert read.rows == () and [row.cells for row in read.unreadable] == [cells]


def test_a_table_that_is_not_one_of_information_has_no_rows_to_read_and_none_to_complain_of():
    """A two-column glossary has no business being read as information."""
    from goldspec.document import Table, Text

    glossary = Table((Text("Term"), Text("Meaning")), ((Text("Basket"), Text("What a customer chose")),), 3)
    read = glossary.information()
    assert read.rows == () and read.unreadable == ()


# ---- 4. the gates are wired through the contract ---------------------------------------------


def _to_toytext(text: str) -> str:
    """The same chapter in the other format, written from what Markdown's reader says it is. Nothing
    is carried across but primitives, which is the point: a gate that gives the same answer on this as
    on the original is not reading Markdown."""
    from goldspec.document import Fence, Heading, Item, Paragraph, Quote, Table

    def inline(value):
        shown = value.plain
        for name in value.code:
            shown = shown.replace(name, f"[[{name}]]", 1)
        return shown

    lines = []
    for block in _markdown().read(text).blocks:
        if isinstance(block, Heading):
            lines.append(f"H{block.level}|{inline(block.text)}")
        elif isinstance(block, Paragraph):
            lines.append(f"PARA!|{inline(block.lead)}|{inline(block.text)[len(inline(block.lead)):].strip()}"
                         if block.strong else f"PARA|{inline(block.text)}")
        elif isinstance(block, Quote):
            lines.append(f"QUOTE|{inline(block.text)}")
        elif isinstance(block, Item):
            lines.append(f"ITEM|{inline(block.text)}")
        elif isinstance(block, Table):
            lines.append("TABLE|" + "|".join(inline(cell) for cell in block.header))
            lines += ["ROW|" + "|".join(inline(cell) for cell in row) for row in block.rows]
        elif isinstance(block, Fence):
            lines += [f"FENCE|{block.info}", *block.source.strip("\n").split("\n"), "END"]
    return "\n".join(lines) + "\n"


def _gate(spec: Path, dialect=None):
    from goldspec.conventions import conventions_for
    from goldspec.specgate import check_spec_directory

    return check_spec_directory(spec, conventions_for(spec), cited_from=spec.parent, dialect=dialect)


#: The fixtures of `test_cli` that are about a single chapter's flow and nodes; the rest read other
#: files (a README, a conventions file) and grow into this list as their readers move.
CASES = ["clean", "flow_without_a_start", "flow_without_an_end", "rendering", "bare_delimiter",
         "classdef_without_colour", "node_sections_incomplete", "requirement_stated_twice"]


@pytest.mark.parametrize("case", CASES)
def test_the_gates_say_the_same_of_a_chapter_whichever_format_it_is_in(case, tmp_path):
    """The proof the seam is real, as an equivalence: the fixture, and the fixture with the same
    chapter re-expressed in another format, are judged identically. Only the file's name differs."""
    from test_cli import CASES as FIXTURES

    original, other = tmp_path / "md", tmp_path / "toy"
    for root, convert in ((original, False), (other, True)):
        spec = root / "spec"
        spec.mkdir(parents=True)
        for relative, text in FIXTURES[case].items():
            name = Path(relative).name
            if convert and name.startswith("chapter-") and name.endswith(".md"):
                (spec / name.replace(".md", ".toy")).write_text(_to_toytext(text), encoding="utf-8")
            elif name == "goldspec.toml":
                (spec / name).write_text(text + (_TOY_CONVENTIONS if convert else ""), encoding="utf-8")
            else:
                (spec / name).write_text(text, encoding="utf-8")
        if convert and not (spec / "goldspec.toml").exists():
            (spec / "goldspec.toml").write_text("[conventions]\n" + _TOY_CONVENTIONS, encoding="utf-8")
    from goldspec.dialect import Dialect
    from goldspec.mermaid import Mermaid

    def without_lines(problem: str) -> str:
        """A fault's line number is where it is in *that file*, which differs between two layouts of one
        chapter; what it says and which file it names is what the two have to agree on."""
        return re.sub(r"(\.md):\d+:", r"\1:", problem.replace(".toy", ".md"))

    said = [without_lines(problem)
            for problem in _gate(other / "spec", Dialect(ToyText(), Mermaid())).problems]
    assert said == [without_lines(problem) for problem in _gate(original / "spec").problems]


_TOY_CONVENTIONS = 'flow_glob = "chapter-*.toy"\n'


# ---- what a paragraph declares -----------------------------------------------------------------


@pytest.mark.parametrize("written, declared", [
    ("**Decision `ch1-D1` \u2014 the window closes at 02:00.** So nothing assumes same-day.", "ch1-D1"),
    ("**Parameter `ch1-3-P1` \u2014 how long to wait.** The model is available today.", "ch1-3-P1"),
    ("**Unknown `snd-U2` \u2014 who owns the retry.**", "snd-U2"),
    # A mention is not a declaration: the id is in the sentence, not in the run-in.
    ("**Last updated** 2026-09-15, and see `ch3-U1` for what is still open.", None),
    ("The window in `ch1-D1` closes at 02:00.", None),
    # Emphasis that is not at the start is not a run-in either.
    ("Mostly prose, then **Decision `ch1-D1` \u2014 something.**", None),
])
def test_a_paragraph_declares_what_its_run_in_names_and_nothing_it_merely_mentions(written, declared):
    """A decision or a parameter is written with a run-in. Matched anywhere in a paragraph this read
    every mention as one, so a closing sentence citing another chapter's unknown was reported as an
    id not namespaced to its chapter \u2014 the prose was right and the gate was wrong."""
    from goldspec.markdown import Markdown

    (paragraph,) = Markdown().read(written).paragraphs()
    assert paragraph.declared_id() == declared


# ---- what a document points at, what it is called, what it declares ------------------------------

LINKED = {
    "markdown": (
        "# A flow\n\nSee [the next chapter](chapter-2.md#top) and `[not a link](shown.md)`.\n\n"
        "```\n[inside](a-fence.md)\n```\n\n| a | b |\n|---|---|\n| [cell](cell.md) | x |\n"),
    "toytext": (
        "H1|A flow\nPARA|See the next chapter<<chapter-2.md#top>> and [[[not a link](shown.md)]].\n"
        "FENCE|\n[inside](a-fence.md)\nEND\nTABLE|a|b\nROW|cell<<cell.md>>|x\n"),
}


def test_a_document_hands_back_where_it_points_and_the_line_it_says_so_on(doc):
    """What a chapter links to is how the gates find the chapters it drills into and the ones that
    name it. A link shown inside a code span, or inside a fence, is displayed and not followed."""
    fmt, name, _, _ = doc
    written = LINKED[name]
    found = fmt.read(written).links()
    assert [target for target, _ in found] == ["chapter-2.md#top", "cell.md"]
    lines = written.split("\n")
    for target, line in found:
        assert target in lines[line - 1], f"{target} is not on line {line}"


def test_a_document_is_called_what_its_first_top_level_heading_says(doc):
    fmt, name, _, _ = doc
    assert fmt.read(LINKED[name]).title() == "A flow"
    assert fmt.read("").title() == ""


DECLARING = {
    "markdown": (
        "# Chapter\n\nSee ch1-9 for the other one, and `ch1-8`.\n\n## Nodes\n\n### ch1-1 \u00b7 take\n\n"
        "#### Information\n\n| Information | IO |\n|---|---|\n| ch1-1-inf1 | In |\n\n"
        "#### User Requirements\n  * ch1-1-ur1 - the basket is recorded\n  - ch1-1-ur2 - not a star\n"
        "  * zz9-1-ur1 - another corpus\n"),
    "toytext": (
        "H1|Chapter\nPARA|See ch1-9 for the other one, and [[ch1-8]].\nH2|Nodes\nH3|ch1-1 \u00b7 take\n"
        "H4|Information\nTABLE|Information|IO\nROW|ch1-1-inf1|In\nH4|User Requirements\n"
        "ITEM|ch1-1-ur1 - the basket is recorded\nITEM|zz9-1-ur1 - another corpus\n"),
}


def test_an_id_is_declared_by_a_node_heading_a_list_entry_or_a_table_row_and_never_by_a_mention(doc):
    """Where an id is *declared* is where its series is counted: a chapter that discusses its own
    numbering in prose would otherwise fail the check that numbers are padded to one width."""
    fmt, name, _, _ = doc
    declared = fmt.read(DECLARING[name]).declared_ids("ch1")
    assert sorted(declared) == ["ch1-1", "ch1-1-inf1", "ch1-1-ur1"]
