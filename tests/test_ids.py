"""What an id looks like, asked of one owner.

The shape of an id — `spe6-3-1-sr2`, `ch1-1-inf3`, `ch1-D1`, `dev07-6` — was written into regular expressions in
`document`, `nodes`, `diagram`, `review` and `specgate`, and a sixth copy in `show`'s tables. A change to the shape
(a sigil that may now contain a digit, a requirement kind added) had to be made in each and was checked in none of
them on its own. They are one :class:`goldspec.ids.Grammar` now, a leaf that reads nothing from disk and imports nothing
from the package, and every site asks it.

**Technical, so in tests and not in the spec:** an author is told how to write an id (`spe2`). Where the shape is
kept is not something they are told.

The tests are in two layers. The first states each primitive on its own — what it takes, what it refuses — with no
chapter, corpus or file. The second is aggregates: the series check, the named-id search and the reading order built
from those primitives, and the guards that nothing outside `ids` writes an id's shape again.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from goldspec import ids
from goldspec.ids import Grammar

SRC = Path(ids.__file__).parent
STANDARD = Grammar.standard()


# ---- a requirement: `ch1-1-ur1 - what it requires` ------------------------------------------------


@pytest.mark.parametrize("text, owner, ident, kind, said", [
    ("ch1-1-ur1 - the basket is recorded", "ch1-1", "ch1-1-ur1", "ur", "the basket is recorded"),
    ("ch1-1-sr12 \u2013 en dash", "ch1-1", "ch1-1-sr12", "sr", "en dash"),
    ("ch1-1-nfr3 \u2014 em dash", "ch1-1", "ch1-1-nfr3", "nfr", "em dash"),
    ("spe6-3-1-u2 - an unknown", "spe6-3-1", "spe6-3-1-u2", "u", "an unknown"),
    ("a.b-c-ur09 -  padded and spaced ", "a.b-c", "a.b-c-ur09", "ur", "padded and spaced "),
])
def test_a_requirement_is_an_id_a_dash_and_what_it_requires(text, owner, ident, kind, said):
    got = STANDARD.requirement(text)
    assert (got.owner, got.id, got.kind, got.text) == (owner, ident, kind, said)


@pytest.mark.parametrize("text", [
    "ch1-1-ur1: a colon", "ch1-1-ur1", "ch1-1-xr1 - not a kind", "ch1-1-ur - no number", "CH1-1-UR1 - upper", " ch1-1-ur1 - space first",
    "ur1 - no owner", "-ur1 - no owner", "ch1-1-ur1 -",
])
def test_a_line_that_is_not_one_is_none(text):
    assert STANDARD.requirement(text) is None


@pytest.mark.parametrize("text, said", [
    ("ch1-1-ur1: a colon", "ch1-1-ur1"), ("ch1-1-UR2 no dash", "ch1-1-UR2"), ("ch1-1-sr3", "ch1-1-sr3"),
    ("CH1-1-NFR3 shouting", "CH1-1-NFR3"),
])
def test_a_line_that_looks_like_one_and_is_not_is_said_so(text, said):
    assert STANDARD.shaped(text) == said


@pytest.mark.parametrize("text", ["the basket", "ch1-1-xr1 thing", "ur1"])
def test_a_line_that_does_not_look_like_one_is_not_shaped(text):
    assert STANDARD.shaped(text) is None


# ---- an information row: `ch1-1-inf3` ---------------------------------------------------------


@pytest.mark.parametrize("cell, owner", [("ch1-1-inf1", "ch1-1"), ("spe6-3-1-inf12", "spe6-3-1")])
def test_an_information_row_is_an_owner_and_inf_and_a_number(cell, owner):
    assert STANDARD.information(cell) == (cell, owner)


@pytest.mark.parametrize("cell", ["ch1-1-inf", "ch1-1-ur1", "ch1-1-inf1 ", "inf1", "ch1-1-inf1x"])
def test_anything_else_in_that_cell_is_not_one(cell):
    assert STANDARD.information(cell) is None


# ---- a decision, a parameter or an unknown stated for the flow: `ch1-D1` -------------------------


@pytest.mark.parametrize("name", ["ch1-D1", "spe1-1-P3", "snd-U2", "hol-D10", "ch1-2-3-P1", "ch-D1"])
def test_a_decision_a_parameter_or_an_unknown_is_declared_by_its_name(name):
    assert STANDARD.declared(name)


@pytest.mark.parametrize("name", ["ch1-X1", "ch1-d1", "ch1-D", "ch1-1", "D1", "ch1-D1x", "ch1-1-ur1"])
def test_other_names_are_not(name):
    assert not STANDARD.declared(name)


@pytest.mark.parametrize("ident, kind", [("ch1-D1", "decision"), ("spe1-1-P3", "parameter"), ("snd-U2", "unknown")])
def test_what_kind_of_thing_it_declares_is_told_by_its_letter(ident, kind):
    assert STANDARD.declared_kind(ident) == kind


# ---- a step: the id a label opens with, and a node heading -------------------------------------


@pytest.mark.parametrize("label, step", [
    ("ch1-2 charge once", "ch1-2"), ("  ch1-2 charge once", "ch1-2"), ("dev07-6.1 x", "dev07-6.1"),
    ("spe5 a", "spe5"), ("a1", "a1"), ("ch1-2", "ch1-2"),
])
def test_a_step_is_known_by_the_id_its_label_opens_with(label, step):
    assert STANDARD.step(label) == step


@pytest.mark.parametrize("label", ["charge once", "", "1-2 charge", "-ch1 x", "12 charge", "12-3 charge", "9x1 y"])
def test_a_label_that_opens_with_none_names_no_step(label):
    assert STANDARD.step(label) == ""


@pytest.mark.parametrize("heading, ident, title", [
    ("ch1-2 \u00b7 charge once", "ch1-2", "charge once"),
    ("ch1-2 \u2014 charge once", "ch1-2", "charge once"),
    ("ch1-2 - charge once", "ch1-2", "charge once"),
    ("ch1-2 charge once", "ch1-2", "charge once"),
    ("ch1-2", "ch1-2", ""),
    ("spe6-3-1-sr2 \u00b7 x", "spe6-3-1-sr2", "x"),
    ("ch1 \u00b7 a", "ch1", "a"),
])
def test_a_node_heading_is_an_id_a_separator_and_a_title(heading, ident, title):
    assert STANDARD.node(heading) == (ident, title)


@pytest.mark.parametrize("heading", ["charge once", "1-2 charge", "", "\u00b7 charge"])
def test_a_heading_that_opens_with_no_id_is_no_node(heading):
    assert STANDARD.node(heading) is None


# ---- where an id is declared --------------------------------------------------------------------


@pytest.mark.parametrize("text, found", [
    ("ch1-2 \u00b7 charge once", "ch1-2"), ("ch1-2-ur1 - a bullet", "ch1-2-ur1"), ("ch1-2", "ch1-2"),
    ("ch1-2-inf3 row", "ch1-2-inf3"),
])
def test_a_heading_or_a_bullet_declares_the_id_it_opens_with_under_a_prefix(text, found):
    assert STANDARD.opening("ch1", text) == found


@pytest.mark.parametrize("text", ["see ch1-2 for it", "ch2-1 elsewhere", "ch1-2x thing", "ch1- x", ""])
def test_a_mention_or_another_prefix_declares_nothing(text):
    assert STANDARD.opening("ch1", text) is None


@pytest.mark.parametrize("cell, found", [("ch1-2-inf1", "ch1-2-inf1"), ("ch1-2", "ch1-2"), ("ch1-2-D3", "ch1-2-D3")])
def test_a_table_cell_declares_an_id_when_it_is_that_and_nothing_more(cell, found):
    assert STANDARD.row("ch1", cell) == found


@pytest.mark.parametrize("cell", ["ch1-2 and more", "ch2-1", "ch1-x", "", "ch1-2\u00b7"])
def test_a_cell_with_anything_else_in_it_declares_none(cell):
    assert STANDARD.row("ch1", cell) is None


# ---- the series an id belongs to ------------------------------------------------------------------


def test_each_segment_of_an_id_is_a_number_in_its_own_series():
    assert STANDARD.series(["ch1-2-ur3"]) == {("", "ch"): ["1"], ("ch1", "__node__"): ["2"], ("ch1-2", "ur"): ["3"]}


def test_a_series_restarts_under_each_parent():
    got = STANDARD.series(["dev07-1-ur1", "dev07-2-ur1", "dev07-2-ur10"])
    assert got[("dev07-1", "ur")] == ["1"] and got[("dev07-2", "ur")] == ["1", "10"]


def test_a_bare_number_between_hyphens_is_a_node_number_in_the_scope_before_it():
    got = STANDARD.series(["spe6-3-1"])
    assert got[("spe6", "__node__")] == ["3"] and got[("spe6-3", "__node__")] == ["1"]


def test_a_segment_that_is_neither_a_sigil_and_a_number_nor_a_number_is_not_in_a_series():
    assert STANDARD.series(["ch1-D"]) == {("", "ch"): ["1"]}


# ---- which flow a step drills into ---------------------------------------------------------------------


@pytest.mark.parametrize("drawn, ident", [("ch1-2", "ch1-2-1"), ("ch1-2", "ch1-2-a1"), ("ch1", "ch1-9"), ("ch1-2", "ch1-2-12")])
def test_a_flow_is_named_for_the_step_it_expands_with_a_hyphen_and_a_number(drawn, ident):
    assert STANDARD.drills_into(drawn, ident)


@pytest.mark.parametrize("drawn, ident", [("ch1-2", "ch1-2"), ("ch1-2", "ch1-20"), ("ch1-2", "ch1-3-1"), ("ch1-2", "ch1-2-ab1"),
                                          ("ch1-2", "ch1-2-1-1"), ("ch1-2", "xch1-2-1"), ("ch1.2", "ch1x2-1")])
def test_anything_else_is_not_a_drill_down_of_it(drawn, ident):
    assert not STANDARD.drills_into(drawn, ident)


# ---- an id named in prose --------------------------------------------------------------------------


@pytest.mark.parametrize("prose, named", [
    ("see spe5-ur09 for it", ["spe5-ur09"]),
    ("spe5 and spe6-3-1-sr2.", ["spe5", "spe6-3-1-sr2"]),
    ("(spe1-1)", ["spe1-1"]),
    ("spe5-ur09, spe5-ur10", ["spe5-ur09", "spe5-ur10"]),
    ("spe-1", ["spe-1"]),
])
def test_prose_names_the_ids_it_carries_under_a_namespace(prose, named):
    assert [m.group(0) for m in STANDARD.named("spe").finditer(prose)] == named


@pytest.mark.parametrize("prose", ["xspe5", "path/spe5", "a.spe5", "#spe5", "-spe5", "spe5x", "spe", "spe-", "spe5-"])
def test_a_namespace_inside_another_word_or_path_names_nothing(prose):
    assert [m.group(0) for m in STANDARD.named("spe").finditer(prose)] == []


def test_a_namespace_may_be_several_sigils():
    found = [m.group(0) for m in STANDARD.named("ch|dev").finditer("ch2-1 and dev07-6 and spe1")]
    assert found == ["ch2-1", "dev07-6"]


@pytest.mark.parametrize("ident, ours", [("ch2-15", True), ("ch2", True), ("chx", False), ("spe1", False), ("ch", False)])
def test_an_id_is_this_namespaces_when_it_opens_with_it_and_a_digit(ident, ours):
    assert bool(STANDARD.within("ch").match(ident)) is ours


# ---- the namespace a file's name carries, and the order steps run ----------------------------------


@pytest.mark.parametrize("name, prefix", [
    ("dev07-6-append-x.md", "dev07"), ("developer-day.md", ""), ("ado-bring-x.md", "ado"), ("dev07-run-plumb.md", "dev07"),
    ("chapter-1.md", "ch"), ("ch1-2-3-x.md", "ch1-2-3"), ("ch12-x.md", "ch12"), ("other.md", ""),
])
def test_a_file_is_named_for_the_sigil_and_the_numbers_that_open_it(name, prefix):
    """The namespace carries its own digits where a sigil does (`dev\\d+`), so `dev07` is the sigil and not a number to follow."""
    assert STANDARD.chapter_prefix("dev\\d+|ado|ch", name) == prefix


def test_a_number_inside_a_name_sorts_as_a_number_and_not_as_text():
    names = ["dev07-10-x", "dev07-9-x", "dev07-1-x"]
    assert sorted(names, key=STANDARD.in_step_order) == ["dev07-1-x", "dev07-9-x", "dev07-10-x"]


# ---- the kinds, held once --------------------------------------------------------------------------------


def test_the_requirement_kinds_are_held_once_with_their_section_and_their_name():
    assert STANDARD.sigils == ("ur", "sr", "nfr", "u")
    assert STANDARD.sections == ("User Requirements", "System Requirements", "Non-Functional Requirements", "Unknowns")
    assert [STANDARD.sigil_of(s) for s in STANDARD.sections] == list(STANDARD.sigils)
    assert STANDARD.label("nfr") == "non-functional requirement" and STANDARD.label("u") == "unknown"


def test_a_grammar_is_a_value_and_the_standard_one_is_the_same_each_time():
    assert Grammar.standard() == Grammar.standard()
    with pytest.raises(Exception):
        STANDARD.info = "x"


def test_a_grammar_with_another_kind_reads_it_everywhere_it_asks():
    other = Grammar(kinds=(("rq", "Requirements", "requirement"),))
    assert other.requirement("ch1-1-rq1 - a").kind == "rq" and other.requirement("ch1-1-ur1 - a") is None
    assert other.shaped("ch1-1-rq1 x") == "ch1-1-rq1" and other.sigils == ("rq",)


# ---- what reads through it: a document, a table, a paragraph and a diagram node honour the grammar they are handed ----------


_NODE = """## Nodes

### ch1-1 \u00b7 a step

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ch1-1-xin1 | In | `thing` | yes | authored |

#### User Requirements
  * ch1-1-rq1 - read by the other grammar
  * ch1-1-ur2 - read by the standard one

**Decision `ch1-Z1` \u2014 declared under another letter.**
"""
OTHER = Grammar(kinds=(("rq", "Requirements", "requirement"),), info="xin", declares=(("Z", "zed"),))


@pytest.fixture(scope="module")
def document():
    from goldspec.markdown import Markdown
    return Markdown().read(_NODE)


def test_a_document_reads_the_requirements_of_the_grammar_it_is_handed(document):
    assert [r.id for r in document.requirements()] == ["ch1-1-ur2"]
    assert [r.id for r in document.requirements(grammar=OTHER)] == ["ch1-1-rq1"]


def test_a_line_that_looks_like_a_requirement_of_the_grammar_it_is_handed_and_is_not_one_is_said_so(document):
    from goldspec.markdown import Markdown
    doc = Markdown().read("#### User Requirements\n  * ch1-1-ur2: a colon\n  * ch1-1-rq3: a colon\n")
    assert doc.unread_requirements() == ["ch1-1-ur2"] and doc.unread_requirements(grammar=OTHER) == ["ch1-1-rq3"]


def test_a_table_reads_the_information_rows_of_the_grammar_it_is_handed(document):
    (table,) = document.tables()
    assert [r.row_id for r in table.information().rows] == []
    assert [r.row_id for r in table.information(OTHER).rows] == ["ch1-1-xin1"]


def test_a_paragraph_declares_what_the_grammar_it_is_handed_says_a_flow_declares(document):
    (paragraph,) = document.paragraphs()
    assert paragraph.declared_id() is None and paragraph.declared_id(OTHER) == "ch1-Z1"


def test_where_ids_are_declared_is_found_under_the_grammar_it_is_handed(document):
    assert document.declared_ids("ch1") == document.declared_ids("ch1", OTHER)
    assert "ch1-1-rq1" in document.declared_ids("ch1")


def test_a_diagram_node_is_a_step_by_the_id_its_label_opens_with():
    from goldspec.diagram import Node
    assert Node("A", "ch1-2 charge once").step_id() == "ch1-2"
    assert Node("A", "ch1-2 charge once").step_id(Grammar()) == "ch1-2"
    assert Node("P", "ch1-2 a parameter", kind="parameter").step_id() == ""
    assert Node("S", "charge once").step_id() == ""


# ---- what asks it: the show command and the reading order -----------------------------------------------------------------


def test_show_hands_each_kind_of_requirement_under_its_own_section_and_name(tmp_path, capsys):
    """`ord1` states one of each of three kinds; each is under the section that holds it, and named for what it is."""
    from test_show import CHAPTER, _corpus, _show
    nfr = CHAPTER.replace("#### Non-Functional Requirements\n\n#### Unknowns\n  * ord1-u1",
                          "#### Non-Functional Requirements\n  * ord1-nfr1 - a basket loads in a blink\n\n#### Unknowns\n  * ord1-u1", 1)
    _, out, _ = _show(capsys, _corpus(tmp_path, nfr), "ord1")
    for heading, ident in (("User Requirements:", "ord1-ur1"), ("System Requirements:", "ord1-sr1"),
                           ("Non-Functional Requirements:", "ord1-nfr1"), ("Unknowns:", "ord1-u1")):
        held = out.split(heading)[1].split("\n\n")[0]
        assert ident in held, (heading, ident)
    for ident, kind in (("ord1-ur1", "user requirement"), ("ord1-sr1", "system requirement"),
                        ("ord1-nfr1", "non-functional requirement"), ("ord1-u1", "unknown")):
        (tmp_path / ident).mkdir()
        _, out, _ = _show(capsys, _corpus(tmp_path / ident, nfr), ident)
        assert f"{ident} \u00b7 {kind} of step ord1" in out


def test_show_says_what_a_flow_declares_by_the_letter_of_its_id(tmp_path, capsys):
    from test_show import _corpus, _show
    _, out, _ = _show(capsys, _corpus(tmp_path), "ord-D1")
    assert "ord-D1 \u00b7 decision" in out


def test_chapters_nothing_reaches_are_listed_in_the_order_their_numbers_run_and_not_as_text(tmp_path):
    """`ord-9` is read before `ord-10`; sorted as text it is not."""
    from goldspec.conventions import conventions_for
    from goldspec.specgate import reading_order
    from test_show import CHAPTER, TOML
    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "goldspec.toml").write_text(TOML, encoding="utf-8")
    (spec / "ord-take-an-order.md").write_text(CHAPTER, encoding="utf-8")
    for n in (10, 9, 2):
        (spec / f"ord-{n}-a.md").write_text(
            f"# ord{n} \u00b7 a flow nothing draws\n\n```mermaid\nflowchart TD\n    START([START]):::terminal\n"
            f"    A[ord{n}-1 a step]:::process\n    DONE([END]):::good\n    START --> A --> DONE\n```\n", encoding="utf-8")
    _, unreached, _ = reading_order(spec, conventions_for(spec))
    assert [Path(u).name for u in unreached] == ["ord-2-a.md", "ord-9-a.md", "ord-10-a.md"]


# ---- where the shape is and is not ---------------------------------------------------------------------------


#: what an id's shape is written with: a regular expression over `\d`, a sigil list, or a section's own name.
_WRITES_A_SHAPE = re.compile(r"\\d|\bur\|sr|\"ur\"|\binf\\d|\[PUD\]")


def _compiled_patterns(path: Path) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in {
                "compile", "match", "search", "fullmatch", "findall", "finditer", "sub", "split"}:
            for arg in node.args[:1]:
                text = ast.unparse(arg)
                if _WRITES_A_SHAPE.search(text):
                    found.append((node.lineno, text[:70]))
    return found


#: Patterns with a digit that are not an id's shape: a date stamp, and a measurement (a figure is the vocabulary's).
_NOT_AN_ID = re.compile(r"\{4\}|\[\\\\d,\.\]")

#: Files that write something that is not an id's shape.
_ELSEWHERE = {"markdown.py", "mermaid.py", "vocabulary.py", "mcpwire.py", "ids.py"}


@pytest.mark.parametrize("path", sorted(p for p in SRC.glob("*.py") if p.name not in _ELSEWHERE), ids=lambda p: p.name)
def test_nothing_outside_ids_writes_the_shape_of_an_id(path):
    assert [(n, t) for n, t in _compiled_patterns(path) if not _NOT_AN_ID.search(t)] == []


def test_ids_imports_nothing_from_the_package():
    tree = ast.parse((SRC / "ids.py").read_text(encoding="utf-8"))
    names = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)] + \
            [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert not [n for n in names if n.split(".")[0] == "goldspec"], names
