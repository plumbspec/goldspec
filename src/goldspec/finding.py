"""What goldspec can find wrong, and one thing found.

A :class:`Code` names a *kind* of fault. A :class:`Finding` is one code with the sentence that says it
for this spec, and prints as that sentence, so what the command prints is what it always was.

A fault used to be a bare sentence in a list. A test could then only ask whether some words were in one,
so improving the wording broke tests that were not about wording, and the check that every kind of fault
had a fixture had to read the source to count the sentences being built. With a code, a test asks what
kind of fault it is, and the check is that every member of this vocabulary has a fixture.

This module imports nothing from goldspec: the diagram contract and every gate may use it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Code(Enum):
    """The kinds of fault, named for the family of thing that is wrong and then what is wrong with it."""

    # ---- the spec as a whole
    SPEC_DECLARES_NOTHING = "spec.declares-nothing"
    SPEC_CHAPTERS_IN_FORMER_DIRECTORY = "spec.chapters-in-former-directory"
    SPEC_SUBJECT_DECLARED_TWICE = "spec.subject-declared-twice"
    SIBLING_UNREADABLE = "sibling.unreadable"
    README_DOES_NOT_LINK_MAIN_FLOW = "readme.does-not-link-main-flow"

    # ---- what a test cites, and what prose names
    CITATION_NAMES_A_PART = "citation.names-a-part"
    CITATION_DECLARED_NOWHERE = "citation.declared-nowhere"
    PROSE_NAMES_AN_UNDECLARED_ID = "prose.names-an-undeclared-id"
    PROSE_BUILD_STATUS = "prose.build-status"
    PROSE_NAMES_THE_TEST = "prose.names-the-test"
    PROSE_ATTRIBUTES_A_FIGURE = "prose.attributes-a-figure"

    # ---- cases
    CASE_FOR_AN_UNDECLARED_STORY = "case.for-an-undeclared-story"
    CASE_NO_KIND = "case.no-kind"
    CASE_NO_EXPECT = "case.no-expect"

    # ---- the flow between chapters
    FLOW_NO_START = "flow.no-start"
    FLOW_NO_END = "flow.no-end"
    FLOW_MAIN_NAMES_NO_FILE = "flow.main-names-no-file"
    FLOW_UNREACHED = "flow.unreached"
    FLOW_LINK_NOT_A_FLOW = "flow.link-not-a-flow"
    FLOW_DRAWN_WITHOUT_A_NODE = "flow.drawn-without-a-node"
    FLOW_NODE_NOT_DRAWN = "flow.node-not-drawn"
    FLOW_NEEDS_WHAT_NOTHING_PRODUCES = "flow.needs-what-nothing-produces"

    # ---- the drawing
    DIAGRAM_NOT_RENDERED = "diagram.not-rendered"
    DIAGRAM_BARE_DELIMITER = "diagram.bare-delimiter"
    DIAGRAM_UNREAD_ARROW = "diagram.unread-arrow"
    DIAGRAM_CLASSDEF_WITHOUT_COLOUR = "diagram.classdef-without-colour"
    DIAGRAM_CLASS_UNDEFINED = "diagram.class-undefined"
    DIAGRAM_BUILD_STATUS_COLOUR = "diagram.build-status-colour"

    # ---- a chapter
    CHAPTER_SECTIONS = "chapter.sections"
    CHAPTER_NO_NODES = "chapter.no-nodes"
    CHAPTER_NO_STAMP = "chapter.no-stamp"
    IDS_PADDED = "ids.padded"

    # ---- an id
    ID_FLOW_LEVEL_NOT_NAMESPACED = "id.flow-level-not-namespaced"
    ID_NODE_NOT_NAMESPACED = "id.node-not-namespaced"
    ID_KINDED_NOT_NAMESPACED = "id.kinded-not-namespaced"
    ID_KINDED_STATED_TWICE = "id.kinded-stated-twice"

    # ---- a node
    NODE_EXPANDED_TWICE = "node.expanded-twice"
    NODE_NO_INFORMATION = "node.no-information"
    NODE_SECTIONS = "node.sections"
    NODE_PRODUCES_NOTHING = "node.produces-nothing"

    # ---- what a node holds
    ROW_UNREADABLE = "row.unreadable"
    ROW_UNDER_THE_WRONG_NODE = "row.under-the-wrong-node"
    ROW_RESTATES_A_STEP = "row.restates-a-step"
    REQUIREMENT_UNREADABLE = "requirement.unreadable"
    REQUIREMENT_UNDER_THE_WRONG_NODE = "requirement.under-the-wrong-node"
    REQUIREMENT_STATED_TWICE = "requirement.stated-twice"

    # ---- where a node's inputs come from
    PROVENANCE_MISSING = "provenance.missing"
    PROVENANCE_UNKNOWN_WAY = "provenance.unknown-way"
    PROVENANCE_NOT_A_STEP = "provenance.not-a-step"
    PROVENANCE_DOES_NOT_PRODUCE = "provenance.does-not-produce"
    PROVENANCE_NOT_REACHED = "provenance.not-reached"

    # ---- a step drawn as a sub-flow, and the chapter it drills into
    SUBFLOW_NOT_EXPANDED = "subflow.not-expanded"
    SUBFLOW_DOES_NOT_TAKE = "subflow.does-not-take"
    SUBFLOW_CLAIMS_TOO_MUCH = "subflow.claims-too-much"
    SUBFLOW_TAKES_THE_UNUSED = "subflow.takes-the-unused"
    SUBFLOW_DOES_NOT_DECLARE = "subflow.does-not-declare"

    @property
    def family(self) -> str:
        """What comes before the first dot: the kind of thing this is a fault of."""
        return self.value.split(".", 1)[0]


@dataclass(frozen=True)
class Finding:
    """One thing found wrong: what kind it is, and the sentence saying it for this spec."""

    code: Code
    message: str

    def __post_init__(self):
        if not isinstance(self.code, Code):
            raise TypeError(f"a finding's code is a Code, not {self.code!r}")
        if not self.message:
            raise ValueError("a finding says what is wrong")

    def __str__(self) -> str:
        return self.message
