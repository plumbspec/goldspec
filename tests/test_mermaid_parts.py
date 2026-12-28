"""What the Mermaid notation makes of each part of a drawing, one part at a time.

`test_diagram_contract` holds Mermaid to the same answer as any other notation for one canonical flow.
This holds the notation's own rules, each on the smallest drawing that has it: which shape is which kind
of node, what an arrow is and is not, what a label may not contain, which line a fault is on. When one
fails the fault is in `goldspec.mermaid` and in no other module.
"""

import pytest

from goldspec.document import Fence
from goldspec.finding import Code
from goldspec.mermaid import Mermaid

NOTATION = Mermaid()


def read(source, line=1):
    return NOTATION.read(Fence("mermaid", source, line))


def faults(source, line=1):
    return NOTATION.faults(Fence("mermaid", source, line))


def edges(source):
    return sorted((e.source, e.target) for e in read(source).edges)


def nodes(source):
    return {n.handle: (n.label, n.kind, n.role) for n in read(source).nodes}


# ---- nodes: shapes -------------------------------------------------------------------------------


@pytest.mark.parametrize("drawn, kind", [
    ("A[a label]", "step"), ("A(a label)", "step"), ("A([a label])", "step"), ("A[(a label)]", "step"),
    ("A((a label))", "step"), ("A{a label}", "step"), ("A{{a label}}", "step"),
    ("A[[a label]]", "subflow"), ("A>a label]", "parameter"),
])
def test_a_shape_is_a_kind_of_node_and_the_label_is_what_is_inside_it(drawn, kind):
    assert nodes(f"    {drawn}") == {"A": ("a label", kind, "")}


def test_a_node_names_the_role_that_follows_its_shape():
    assert nodes("    A[a]:::process") == {"A": ("a", "step", "process")}
    assert nodes("    P>a]:::parameter") == {"P": ("a", "parameter", "parameter")}


def test_a_node_in_a_chain_is_read_where_it_is_given_its_shape():
    assert nodes("    A[first] --> B[[second]]:::done --> C") == {
        "A": ("first", "step", ""), "B": ("second", "subflow", "done"), "C": ("", "step", "")}


@pytest.mark.parametrize("written, label", [
    ("A[<b>ch1-1</b> \u00b7 take]", "ch1-1 \u00b7 take"),
    ("A[take<br/>the order]", "take the order"),
    ("A[take<br>the order]", "take the order"),
    ('A["a quoted label"]', "a quoted label"),
    ("A[  too    many   spaces  ]", "too many spaces"),
    ("A[<i>a</i> <b>b</b>]", "a b"),
])
def test_a_label_is_what_a_reader_sees_with_the_notations_markup_gone(written, label):
    assert nodes(f"    {written}")["A"][0] == label


def test_a_node_given_a_shape_after_it_was_first_named_gains_the_shape_and_keeps_its_place():
    found = nodes("    A --> B\n    B[[the sub-flow]]")
    assert found["B"] == ("the sub-flow", "subflow", "")


def test_a_node_keeps_the_label_it_was_first_given_and_the_role_it_lacked_it_gains():
    found = nodes("    A[first]\n    A[second]:::process\n    A --> B")
    assert found["A"] == ("first", "step", "process")


def test_the_words_of_an_edge_label_are_not_nodes():
    for arrow in ("A -->|some words| B", "A -- some words --> B", "A ==|some words|==> B"):
        assert set(nodes(f"    {arrow}")) == {"A", "B"}, arrow


def test_the_words_inside_a_shape_are_not_nodes():
    assert set(nodes("    A[take --> pay] --> B")) == {"A", "B"}


# ---- arrows: what joins ----------------------------------------------------------------------


@pytest.mark.parametrize("arrow", ["-->", "---->", "-.->", "-..->", "==>", "===>", "-->|text|",
                                   "-- text -->", "== text ==>", "-. text .->"])
def test_every_arrow_with_a_head_is_one_edge_from_the_left_to_the_right(arrow):
    assert edges(f"    A {arrow} B") == [("A", "B")]


@pytest.mark.parametrize("arrow", ["<-->", "<==>", "<-.->", "<-->|text|", "<-- text -->"])
def test_every_arrow_with_a_head_at_each_end_is_an_edge_each_way(arrow):
    assert edges(f"    A {arrow} B") == [("A", "B"), ("B", "A")]


def test_a_chain_is_an_edge_for_each_hop_and_a_two_way_arrow_in_it_is_two():
    assert edges("    A --> B --> C") == [("A", "B"), ("B", "C")]
    assert edges("    A --> B <--> C") == [("A", "B"), ("B", "C"), ("C", "B")]
    assert edges("    A <--> B --> C") == [("A", "B"), ("B", "A"), ("B", "C")]


def test_a_node_may_carry_its_shape_on_either_side_of_the_arrow():
    assert edges("    A[a] --> B[b]") == [("A", "B")]
    assert nodes("    A[a] --> B[[b]]")["B"][1] == "subflow"


def test_every_line_of_a_block_is_read_and_an_edge_drawn_twice_is_drawn_twice():
    assert len(read("    A --> B\n    A --> B").edges) == 2, "an edge once is the Diagram's to say"


def test_a_line_with_no_arrow_has_no_edge():
    assert edges("    A[a]\n    B[b]") == []


def test_indentation_does_not_matter_to_what_is_drawn():
    for margin in ("  ", "    ", "\t", "        "):
        assert edges(f"{margin}A --> B") == [("A", "B")]


def test_a_line_that_is_not_a_drawing_draws_nothing():
    quiet = ("%% A --> B", "flowchart TD", "graph LR", "subgraph one", "end", "direction LR",
             "classDef process fill:#fff,color:#000;", "style A fill:#f00", "linkStyle 0 stroke:red",
             "click A \"x.py\"", "accTitle: a title", "---")
    assert read("\n".join("    " + line for line in quiet)).edges == ()
    assert read("\n".join("    " + line for line in quiet)).nodes == ()


# ---- roles and links -----------------------------------------------------------------------------


def test_a_classdef_defines_the_roles_it_names_each_on_the_line_it_is_on():
    found = read("    A --> B\n    classDef process fill:#fff,color:#000;\n    classDef a,b color:#000;", line=10)
    assert [(r.name, r.line) for r in found.roles] == [("process", 12), ("a", 13), ("b", 13)]
    assert found.role_names() == ("process", "a", "b")


def test_a_click_is_a_link_from_the_node_to_the_target_on_the_line_it_is_on():
    found = read('    click A "tests/x.py"\n    click B href "tests/y.py"', line=4)
    assert [(l.handle, l.target, l.line) for l in found.links] == [("A", "tests/x.py", 5), ("B", "tests/y.py", 6)]


def test_a_diagram_is_where_its_fence_opens():
    assert read("    A --> B", line=17).line == 17


# ---- faults: a label a renderer cannot parse -----------------------------------------------------


@pytest.mark.parametrize("drawn, char", [
    ("A[ch1-9 pay (twice)]", "("), ('A[say "hi"]', '"'), ("A[a [b] c]", "["), ("A[a {b} c]", "{"),
    ("A{a (b) c}", "("), ("P>a (b)]", "("),
])
def test_an_unquoted_label_with_a_delimiter_in_it_is_a_fault_naming_the_delimiter(drawn, char):
    (found,) = faults(f"    {drawn}")
    assert f"a bare `{char}`" in found.message


@pytest.mark.parametrize("drawn", [
    'A["pay (twice)"]', 'A["a [b] c"]', "A[plain label]", "A[[a gate]]", "A{{a hexagon}}", "A([a stadium])",
    "A[(a store)]", "A((a circle))", 'P>"a (b)"]', "A[<b>ch1-1</b> take]", "A[take<br/>pay]",
])
def test_a_label_that_is_quoted_or_has_nothing_in_it_the_renderer_would_misread_is_not_a_fault(drawn):
    assert faults(f"    {drawn}") == []


def test_a_fault_is_on_the_line_of_the_file_it_is_on():
    found = faults("    A[ok]\n    B[bad (one)]\n    C[ok]\n    D[bad (two)]", line=20)
    assert [f.line for f in found] == [22, 24]


# ---- faults: a class that sets no colour, or is used and never defined ---------------------------


def test_a_classdef_with_no_colour_is_a_fault_because_the_text_vanishes_on_some_themes():
    (found,) = faults("    classDef process fill:#fff,stroke:#000;")
    assert "classDef process sets no `color:`" in found.message and found.line == 2


def test_a_classdef_with_a_colour_is_not_a_fault():
    assert faults("    classDef process fill:#fff,color:#000;") == []


def test_a_class_used_and_never_defined_is_a_fault_on_the_line_it_was_first_used():
    found = faults("    A[a]:::ghost\n    B[b]:::ghost", line=5)
    assert len(found) == 1 and "`:::ghost` is used but no classDef defines it" in found[0].message
    assert found[0].line == 6


def test_a_class_defined_after_it_is_used_is_defined():
    assert faults("    A[a]:::process\n    classDef process fill:#fff,color:#000;") == []


def test_a_classdef_naming_several_classes_defines_each_of_them():
    assert faults("    A[a]:::one\n    B[b]:::two\n    classDef one,two fill:#fff,color:#000;") == []


# ---- faults: an arrow the reader has no reading for ----------------------------------------------


@pytest.mark.parametrize("arrow", ["---", "-.-", "===", "~~~", "o--o", "x--x", "--o", "--x", "----"])
def test_an_arrow_the_reader_has_no_reading_for_is_a_fault_naming_it_and_its_line(arrow):
    (found,) = faults(f"    A[a]\n    A {arrow} B", line=3)
    assert f"the arrow `{arrow}`" in found.message and found.line == 5


@pytest.mark.parametrize("drawn", [
    "A --> B", "A -.-> B", "A ==> B", "A <--> B", "A -->|a---b| B",
    'A["a --- b"] --> B', "A[a --- b] --> B", "%% A --- B", "---", "A -->|text| B --> C",
])
def test_a_line_whose_dashes_are_not_an_arrow_with_no_head_is_not_a_fault(drawn):
    assert [f for f in faults(f"    {drawn}") if "the arrow" in f.message] == []


def test_a_clean_drawing_has_no_faults():
    assert faults("    flowchart TD\n    A([START]):::terminal --> B[ch1-1 take]:::process --> C([END]):::good\n"
                  "    classDef terminal fill:#eee,color:#000;\n    classDef process fill:#eef,color:#000;\n"
                  "    classDef good fill:#efe,color:#000;") == []


def test_every_fault_in_a_block_is_reported_and_in_the_order_of_the_lines():
    found = faults("    A[bad (x)]\n    B --- C\n    classDef p fill:#fff;\n    D[d]:::ghost")
    assert [f.line for f in found] == [2, 3, 4, 5]


# ---- the notation as a value ---------------------------------------------------------------------


def test_reading_a_block_twice_gives_the_same_diagram_and_the_same_faults():
    block = Fence("mermaid", "    A[x (y)] --> B\n    B --- C", 3)
    assert NOTATION.read(block) == NOTATION.read(block) and NOTATION.faults(block) == NOTATION.faults(block)


def test_a_notation_is_the_one_notation_wherever_it_was_made():
    assert Mermaid() == Mermaid() and hash(Mermaid()) == hash(Mermaid()) and Mermaid.fence == "mermaid"


# ---- the kind of each fault ----------------------------------------------------------------------


@pytest.mark.parametrize("source, code", [
    ("    A[say (it)]", Code.DIAGRAM_BARE_DELIMITER),
    ("    A --- B", Code.DIAGRAM_UNREAD_ARROW),
    ("    classDef process fill:#fff", Code.DIAGRAM_CLASSDEF_WITHOUT_COLOUR),
    ("    A[x]:::ghost", Code.DIAGRAM_CLASS_UNDEFINED),
])
def test_each_fault_the_notation_finds_carries_the_kind_it_is(source, code):
    """A test of the gate asks what kind of fault it was, never which words said it."""
    assert [f.code for f in faults(source)] == [code]
