"""The arrows a flow is read through (`spe1-sr8`, `spe1-sr9`).

The reader works out what leads into a step and what a step reaches from the arrows a diagram draws,
and it reads a small dialect of them, not Mermaid as a whole. The defect these were written for was
what it did at the edge of that dialect: a two-way arrow was skipped, with nothing said, and so was
any arrow it had no pattern for. A flow read with an arrow missing answers about a graph the chapter
does not draw — a step with no way in, an ending that is not one — and nothing points at the line.
"""

from pathlib import Path

import pytest

from goldspec.document import Fence
from goldspec.flowcheck import faults, terminals
from goldspec.mermaid import Mermaid

def _edges(source: str) -> list:
    """Every ``(from, to)`` the notation reads out of a block drawn in it."""
    diagram = Mermaid().read(Fence("mermaid", source, 1))
    return [(edge.source, edge.target) for edge in diagram.edges]


NODES = "    A[a]\n    B[b]\n    C[c]\n"


def _fenced(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "chapter.md"
    path.write_text("# a chapter\n\n```mermaid\nflowchart TD\n" + body + "\n```\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("arrow", ["<-->", "<==>", "<-.->", "<-->|both|", "<-- both -->"])
def test_a_two_way_arrow_is_an_edge_each_way(arrow):
    """`spe1-sr8` — however the two-way arrow is written, and whether or not the nodes carry shapes."""
    assert sorted(_edges(f"    A {arrow} B")) == [("A", "B"), ("B", "A")]
    assert sorted(_edges(f"    A[a] {arrow} B[b]")) == [("A", "B"), ("B", "A")]


def test_a_two_way_arrow_at_the_head_of_a_line_and_inside_a_chain_are_the_same_arrow():
    """It was dropped whole at the head of a line, and *half* read inside a chain — one direction
    kept and the other lost, which is worse, because the diagram then looks consistent."""
    assert sorted(_edges("    CONVERSE <--> ASK")) == [("ASK", "CONVERSE"), ("CONVERSE", "ASK")]
    assert sorted(_edges("    A --> B <--> C")) == [("A", "B"), ("B", "C"), ("C", "B")]
    assert sorted(_edges("    A <--> B --> C")) == [("A", "B"), ("B", "A"), ("B", "C")]


def test_what_leads_into_a_step_is_the_same_for_a_two_way_arrow_as_for_the_two_it_stands_for():
    """The reader's answers — where the flow starts and ends — do not depend on how it was drawn."""
    assert terminals(NODES + "    A --> B\n    B <--> C") == terminals(
        NODES + "    A --> B\n    B --> C\n    C --> B") == (["A"], [])


@pytest.mark.parametrize("arrow", ["-->", "-.->", "==>", "-->|yes|", "-- yes -->", "<-->", "<-.->"])
def test_an_arrow_the_reader_reads_is_not_a_fault(tmp_path, arrow):
    assert faults([_fenced(tmp_path, f"    A[a] {arrow} B[b]")]) == []


@pytest.mark.parametrize("arrow", ["---", "-.-", "===", "~~~", "o--o", "x--x", "--o", "--x"])
def test_an_arrow_the_reader_does_not_read_is_named_with_its_line(tmp_path, arrow):
    """`spe1-sr9` — not skipped: a line saying which arrow and where, so it can be redrawn."""
    found = faults([_fenced(tmp_path, f"    A[a] --> B[b]\n    B {arrow} C[c]")])
    assert len(found) == 1, found
    assert f"chapter.md:6" in found[0] and f"`{arrow}`" in found[0], found[0]


def test_text_that_only_looks_like_an_arrow_is_not_one(tmp_path):
    """A quoted label, an edge label, a comment, a style line and the front matter fence all carry
    dashes and none of them draws anything; a check that called them faults would be deleted."""
    body = "\n".join([
        '    A["a --- b"] --> B["x ~~~ y"]',
        "    B -->|a --- b| C[c]",
        "    %% a --- b ~~~ c",
        "    classDef good fill:#eee,stroke:#333,color:#000;",
        "    linkStyle 0 stroke:#333,stroke-width:2px;",
    ])
    assert faults([_fenced(tmp_path, body)]) == []
    path = tmp_path / "front.md"
    path.write_text("```mermaid\n---\ntitle: a flow\n---\nflowchart TD\n    A[a] --> B[b]\n```\n", encoding="utf-8")
    assert faults([path]) == []
