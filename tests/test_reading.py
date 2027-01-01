"""A program asks goldspec about text it holds (`spe8-sr4` to `sr6`), and the arrows a diagram
written by hand or by a model uses are read or named (`spe1-sr9`)."""

from __future__ import annotations

import pytest

import goldspec
from goldspec import diagram_faults, read_chapter, read_diagram, requirement_id
from test_cli import _write, one_tree

FLOW = """flowchart TD
    START([START]) --> TAKE[ord1 take the order]
    TAKE --> OK{is it valid?}
    OK -->|yes| DONE([END])
    P1>"how long is a basket kept?"]:::parameter
    P1 -.-> TAKE
"""


def _edges(text):
    return [(e.source, e.target) for e in read_diagram(text).edges]


@pytest.mark.proves("spe8", depth="unit")
def test_a_diagram_is_read_from_text():
    flow = read_diagram(FLOW)
    assert [n.handle for n in flow.nodes] == ["START", "TAKE", "OK", "DONE", "P1"]
    assert ("OK", "DONE") in _edges(FLOW)
    assert flow.terminals().starts == ["START"] and flow.terminals().ends == ["DONE"]
    assert flow.hanging() == ["P1"]


@pytest.mark.proves("spe8", depth="unit")
def test_a_fenced_diagram_reads_as_the_bare_one():
    fenced = f"Here is the flow:\n\n```mermaid\n{FLOW}```\n"
    assert _edges(fenced) == _edges(FLOW)


@pytest.mark.proves("spe1", depth="unit")
@pytest.mark.parametrize("text, edges", [
    ("flowchart TD\nA --> B\nB --> C", [("A", "B"), ("B", "C")]),
    ("flowchart LR; A-->B", [("A", "B")]),
    ("flowchart TD\n    A-->B; C-->D;", [("A", "B"), ("C", "D")]),
    ('flowchart TD\n    A["one; two & three"] -->|a; b| B', [("A", "B")]),
    ("flowchart TD\n    A[x &amp; y] --> B", [("A", "B")]),
])
def test_an_arrow_is_read_however_the_line_is_written(text, edges):
    assert _edges(text) == edges
    assert diagram_faults(text) == []


@pytest.mark.proves("spe1", depth="unit")
def test_nodes_joined_with_an_ampersand_are_named():
    faults = diagram_faults("flowchart TD\n    A & B --> C")
    assert [f.line for f in faults] == [2] and "&" in faults[0].message


@pytest.mark.proves("spe8", depth="unit")
def test_faults_are_numbered_by_the_lines_of_the_text_handed_in():
    bare = "flowchart TD\n    A[a (b)] --> B\n"
    assert [f.line for f in diagram_faults(bare)] == [2]
    assert [f.line for f in diagram_faults(f"intro\n```mermaid\n{bare}```\n")] == [4]


@pytest.mark.proves("spe8", depth="unit")
@pytest.mark.parametrize("line, ident", [
    ("  * ch1-1-ur1 - what it requires", "ch1-1-ur1"),
    ("* spe6-3-1-sr01 - x", "spe6-3-1-sr01"),
    ("  * ch1-1-u2 — undecided", "ch1-1-u2"),
    ("  - ch1-1-ur1 - another marker", None),
    ("  * ch1-1-ur1: a colon", None),
    ("ch1-1-ur1 - not an entry", None),
    ("  * a sentence naming ch1-1-ur1 - later", None),
    ("", None),
])
def test_a_line_is_a_requirement_or_is_not(line, ident):
    assert requirement_id(line) == ident


@pytest.mark.proves("spe8", depth="wiring")
def test_a_chapter_file_is_read_into_its_steps(tmp_path):
    spec = _write(tmp_path, one_tree())
    chapter = read_chapter(spec / "ord-take-an-order.md")
    assert [step.id for step in chapter.nodes] == ["ord1", "ord2"]
    assert isinstance(chapter, goldspec.Chapter)
    assert read_chapter(spec / "goldspec.toml") is None
