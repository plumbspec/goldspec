"""The diagram primitives, one at a time.

`test_diagram_contract` holds every notation to one answer for a drawing. These hold the *values* a
notation hands back to what each of them says for itself, with a diagram built by hand: no notation,
no file, no gate. When one of these fails the fault is in `goldspec.diagram` and nowhere else.

The flow most of them use::

    START --> A --> Q --> B --> END
                    Q --> C --> END

`A`, `B` and `C` are steps (their labels open with an id), `Q` is a decision that has none, and
`START` and `END` are the terminals.
"""

import pytest

from goldspec.diagram import Diagram, Edge, Link, Node, Role


def node(handle, label="", kind="step", role=""):
    return Node(handle, label, kind, role)


def diagram(nodes=(), edges="", roles=(), links=(), line=1):
    """``edges`` as ``"A>B B>C"``."""
    joined = tuple(Edge(*pair.split(">")) for pair in edges.split())
    return Diagram(tuple(nodes), joined, tuple(roles), tuple(links), line)


@pytest.fixture
def flow():
    return diagram(
        [node("START"), node("A", "ch1-1 take"), node("Q", "in stock?"), node("B", "ch1-2 pay"),
         node("C", "ch1-3 ask"), node("END")],
        "START>A A>Q Q>B Q>C B>END C>END")


# ---- Node ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("label, expected", [
    ("ch1-2 check availability", "ch1-2"),
    ("  ch1-2 padded", "ch1-2"),
    ("dev07-6-2-1 deeper", "dev07-6-2-1"),
    ("ch1.2 dotted", "ch1.2"),
    ("check availability", ""),
    ("in stock?", ""),
    ("", ""),
])
def test_a_step_is_known_by_the_id_its_label_opens_with(label, expected):
    assert node("N", label).step_id() == expected


def test_a_parameter_is_never_a_step_whatever_its_label_says():
    assert node("P", "ch1-P1 how long", kind="parameter").step_id() == ""


@pytest.mark.parametrize("kind, role, hangs", [
    ("step", "", False),
    ("step", "process", False),
    ("step", "unknown", True),
    ("step", "parameter", True),
    ("parameter", "", True),
    ("subflow", "", False),
])
def test_what_hangs_off_the_flow_is_a_parameter_or_a_node_the_author_called_one(kind, role, hangs):
    assert node("N", "", kind, role).hangs_off_the_flow() is hangs


@pytest.mark.parametrize("kind", ["", "stadium", "Step", "decision"])
def test_a_node_of_a_kind_goldspec_does_not_know_is_refused_when_it_is_made(kind):
    """A notation with a dozen shapes maps them onto three. One it forgot to map is a bug in the
    notation, and it is found where it is made, not where a gate trips over it."""
    with pytest.raises(ValueError, match="kind"):
        Node("N", "", kind)


# ---- which steps the drawing names ---------------------------------------------------------------


def test_the_steps_are_the_nodes_whose_labels_open_with_an_id(flow):
    assert flow.steps() == {"A": "ch1-1", "B": "ch1-2", "C": "ch1-3"}
    assert flow.step_ids() == {"ch1-1", "ch1-2", "ch1-3"}


def test_a_decision_and_the_terminals_are_not_steps(flow):
    assert not flow.has_step("in stock?") and "Q" not in flow.steps() and "START" not in flow.steps()


def test_a_step_is_found_by_its_id_and_its_id_by_nothing_else(flow):
    assert flow.has_step("ch1-2") and not flow.has_step("ch9-9")
    assert flow.handle_of("ch1-2") == "B"
    assert flow.handle_of("ch9-9") is None


def test_a_parameter_is_not_among_the_steps():
    drawn = diagram([node("P", "ch1-P1 how long", "parameter"), node("A", "ch1-1 take")])
    assert drawn.step_ids() == {"ch1-1"}


def test_the_steps_drawn_as_expanded_elsewhere_are_the_subflows_by_id():
    drawn = diagram([node("A", "ch1-1 take"), node("S", "ch1-3 assess", "subflow"),
                     node("T", "ch1-2 charge", "subflow"), node("U", "no id here", "subflow")])
    assert drawn.subflow_ids() == ("ch1-2", "ch1-3"), "sorted, and only those that carry an id"


# ---- what reaches what ---------------------------------------------------------------------------


def test_every_step_that_reaches_a_step_by_any_path_is_upstream_of_it(flow):
    assert flow.upstream_steps("ch1-2") == {"ch1-1"}, "the decision between them has no id to give"
    assert flow.upstream_steps("ch1-1") == set()


def test_every_step_a_step_reaches_by_any_path_is_downstream_of_it(flow):
    assert flow.downstream_steps("ch1-1") == {"ch1-2", "ch1-3"}
    assert flow.downstream_steps("ch1-3") == set()


def test_a_step_the_drawing_does_not_name_has_nothing_upstream_or_down(flow):
    assert flow.upstream_steps("ch9-9") == set() and flow.downstream_steps("ch9-9") == set()


def test_the_flow_runs_from_one_step_to_another_only_the_way_the_arrows_point(flow):
    assert flow.reaches("ch1-1", "ch1-3")
    assert not flow.reaches("ch1-3", "ch1-1")


def test_two_steps_on_different_branches_do_not_reach_each_other(flow):
    assert not flow.reaches("ch1-2", "ch1-3") and not flow.reaches("ch1-3", "ch1-2")


def test_a_step_the_drawing_does_not_name_reaches_nothing(flow):
    assert not flow.reaches("ch9-9", "ch1-1")


def test_a_step_in_a_cycle_reaches_itself_and_a_step_outside_one_does_not():
    looped = diagram([node("A", "ch1-1 a"), node("B", "ch1-2 b"), node("C", "ch1-3 c")],
                     "A>B B>A B>C")
    assert looped.reaches("ch1-1", "ch1-1") and looped.reaches("ch1-2", "ch1-2")
    assert not looped.reaches("ch1-3", "ch1-3")


def test_ancestors_and_descendants_are_handles_and_include_what_has_no_id(flow):
    assert flow.ancestors("B") == {"Q", "A", "START"}
    assert flow.descendants("A") == {"Q", "B", "C", "END"}
    assert flow.ancestors("START") == set() and flow.descendants("END") == set()


def test_the_ancestors_of_nothing_are_nothing():
    """`handle_of` answers None for a step that is not drawn, and the next question is asked of it."""
    empty = diagram()
    assert empty.ancestors(None) == set() and empty.descendants(None) == set()


# ---- what is next to what ------------------------------------------------------------------------


def test_the_steps_next_to_a_step_are_found_through_a_decision_that_has_no_id(flow):
    assert flow.steps_after("ch1-1") == ["ch1-2", "ch1-3"]
    assert flow.steps_before("ch1-3") == ["ch1-1"]
    assert flow.steps_before("ch1-1") == [] and flow.steps_after("ch1-2") == []


def test_a_step_that_is_not_drawn_has_no_neighbours(flow):
    assert flow.steps_after("ch9-9") == [] and flow.steps_before("ch9-9") == []


def test_a_step_a_chapter_has_no_block_for_is_passed_through_like_a_decision(flow):
    """`among` narrows what counts as a step to the ones the caller can show. `ch1-2` is drawn and
    not expanded, so the step after `ch1-1` is the next one that is."""
    assert flow.steps_after("ch1-1", among={"ch1-1", "ch1-3"}) == ["ch1-3"]


def test_a_step_that_is_itself_outside_among_has_no_neighbours_to_ask_for(flow):
    assert flow.steps_after("ch1-1", among={"ch1-3"}) == []


def test_a_cycle_does_not_make_a_step_its_own_neighbour_nor_loop_forever():
    looped = diagram([node("A", "ch1-1 a"), node("B", "ch1-2 b")], "A>B B>A")
    assert looped.steps_after("ch1-1") == ["ch1-2"] and looped.steps_before("ch1-1") == ["ch1-2"]


# ---- how far from the start ----------------------------------------------------------------------


def test_a_step_is_as_deep_as_the_shortest_way_to_it_from_where_the_flow_begins(flow):
    assert flow.step_depths() == {"ch1-1": 1, "ch1-2": 3, "ch1-3": 3}


def test_the_shortest_way_wins_where_there_are_two():
    drawn = diagram([node("S"), node("A", "ch1-1 a"), node("B", "ch1-2 b"), node("C", "ch1-3 c")],
                    "S>A A>B B>C S>C")
    assert drawn.step_depths() == {"ch1-1": 1, "ch1-2": 2, "ch1-3": 1}


def test_a_flow_with_no_start_has_no_depths_and_a_step_nothing_reaches_is_absent():
    cycle = diagram([node("A", "ch1-1 a"), node("B", "ch1-2 b")], "A>B B>A")
    assert cycle.step_depths() == {}
    orphan = diagram([node("S"), node("A", "ch1-1 a"), node("X", "ch1-9 adrift")], "S>A")
    assert orphan.step_depths() == {"ch1-1": 1}


# ---- the ends ------------------------------------------------------------------------------------


def test_an_edge_names_its_ends_whether_or_not_the_drawing_gave_them_a_shape():
    assert diagram(edges="A>B").terminals() == (["A"], ["B"])


def test_a_node_nothing_joins_is_neither_a_start_nor_an_end():
    """The legend this method asks every chapter to ship is nodes with no edges."""
    assert diagram([node("KEY", "a step")], "A>B").terminals() == (["A"], ["B"])


def test_what_hangs_off_the_flow_is_neither_a_start_nor_an_end():
    """`Q` is an unanswered question B leads to, and `P` a value that feeds B. Neither is where the flow
    ends or begins, so a flow cannot satisfy the check by carrying one."""
    drawn = diagram([node("Q", "?", role="unknown"), node("P", "", "parameter")], "A>B B>Q B>C P>B")
    assert drawn.terminals() == (["A"], ["C"])


def test_a_node_pointed_at_by_something_that_hangs_off_the_flow_is_still_pointed_at():
    assert diagram([node("P", "", "parameter")], "P>A A>B").terminals() == ([], ["B"])


def test_the_terminals_are_the_two_halves_by_name_as_well_as_by_position():
    found = diagram(edges="A>B").terminals()
    assert found.starts == ["A"] and found.ends == ["B"]


def test_a_flow_that_is_all_cycle_has_neither_a_start_nor_an_end():
    assert diagram(edges="A>B B>A").terminals() == ([], [])


# ---- the two directions of the same edges --------------------------------------------------------


def test_leads_to_and_leads_into_are_the_same_edges_read_either_way():
    drawn = diagram(edges="A>B A>C B>C")
    assert drawn.leads_to() == {"A": {"B", "C"}, "B": {"C"}}
    assert drawn.leads_into() == {"B": {"A"}, "C": {"A", "B"}}


def test_an_edge_drawn_twice_is_one_edge_in_what_leads_where():
    assert diagram(edges="A>B A>B").leads_to() == {"A": {"B"}}


# ---- roles and links -----------------------------------------------------------------------------


def test_the_role_names_are_each_name_once_in_the_order_they_were_defined():
    drawn = diagram(roles=[Role("process", 4), Role("good", 5), Role("process", 9)])
    assert drawn.role_names() == ("process", "good")


def test_a_role_and_a_link_are_values_that_know_where_they_are_written():
    assert Role("process", 4).line == 4 and Role("process").line == 0
    assert Link("A", "tests/x.py", 7).line == 7 and Link("A", "tests/x.py").line == 0


# ---- two diagrams of one chapter -----------------------------------------------------------------


def test_two_diagrams_of_one_chapter_read_as_the_one_flow_they_draw_between_them():
    first = diagram([node("A", "ch1-1 a")], "A>B", [Role("x", 3)], line=5)
    second = diagram([node("B", "ch1-2 b")], "B>C", [Role("y", 20)], [Link("B", "t.py", 22)], line=18)
    both = first.merged_with(second)
    assert [n.handle for n in both.nodes] == ["A", "B"]
    assert [(e.source, e.target) for e in both.edges] == [("A", "B"), ("B", "C")]
    assert both.role_names() == ("x", "y") and [l.target for l in both.links] == ["t.py"]
    assert both.line == 5, "it is where the first one opens"


def test_a_node_drawn_in_both_keeps_what_the_first_drawing_gave_it():
    first = diagram([node("A", "ch1-1 first", role="process")])
    second = diagram([node("A", "ch1-1 second", role="good")])
    (kept,) = first.merged_with(second).nodes
    assert (kept.label, kept.role) == ("ch1-1 first", "process")


def test_merging_changes_neither_diagram():
    first, second = diagram([node("A", "ch1-1 a")], "A>B"), diagram([node("B", "ch1-2 b")], "B>C")
    first.merged_with(second)
    assert len(first.nodes) == 1 and len(first.edges) == 1 and len(second.edges) == 1


def test_a_diagram_is_a_value_and_cannot_be_changed_after_it_is_read():
    drawn = diagram([node("A", "ch1-1 a")], "A>B")
    with pytest.raises(AttributeError):
        drawn.line = 9
    with pytest.raises(AttributeError):
        drawn.nodes[0].label = "x"
