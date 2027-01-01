"""What goldspec asks of a diagram, and nothing about how one is drawn.

goldspec needs a handful of things from a flow: which steps it draws and what they are called, what
joins them, which of them hang off the flow instead of being part of it, which are expanded in a
chapter of their own, and which line it all sits on. A **notation** turns the block a flow is drawn
in into a :class:`Diagram` holding those; the gates read the `Diagram` and ask it, and never see the
drawing.

The values here are immutable and know what they are. The questions the gates used to answer for
themselves — where does the flow start, what leads into this step, what is on either side of it —
are asked of the `Diagram`, so there is one answer to each and five callers cannot come to five.

How a node, an arrow or a role is written is the notation's and is written nowhere else
(`tests/test_design.py` holds that).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple, Optional, Protocol

from goldspec.document import Fence
from goldspec.finding import Code
from goldspec.ids import Grammar

__all__ = ["KINDS", "Node", "Edge", "Role", "Link", "Fault", "Terminals", "Diagram", "Notation"]

#: A step; a step expanded in a chapter of its own; a value or question hanging off the flow. A
#: notation with a dozen shapes maps them onto these three, because goldspec has never needed more.
KINDS = ("step", "subflow", "parameter")

#: Roles for a node that is attached to the flow rather than part of it — a value to discover, a
#: question nobody has answered. Terminal by construction, so neither is an ending the start-and-end
#: check should accept.
_HANGS_OFF = frozenset({"unknown", "parameter"})

#: A step is known by the id its label begins with (`goldspec.ids`).
STANDARD = Grammar.standard()


@dataclass(frozen=True)
class Node:
    #: What the drawing calls it; edges refer to this.
    handle: str
    #: What a reader sees, with the notation's markup gone.
    label: str
    kind: str = "step"
    #: The author's word for what sort of node it is (`process`, `unknown`), or `""`.
    role: str = ""

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"a node's kind is one of {KINDS}, not {self.kind!r}")

    def step_id(self, grammar: Grammar = STANDARD) -> str:
        """The id this node's label opens with, or `""` — a parameter is not a step."""
        return "" if self.kind == "parameter" else grammar.step(self.label)

    def hangs_off_the_flow(self) -> bool:
        return self.kind == "parameter" or self.role in _HANGS_OFF


@dataclass(frozen=True)
class Edge:
    source: str
    target: str


@dataclass(frozen=True)
class Role:
    """A name the diagram gives to a kind of node, and the line it defines it on."""

    name: str
    line: int = 0


@dataclass(frozen=True)
class Link:
    """A link from a node to something outside the diagram."""

    handle: str
    target: str
    line: int = 0


@dataclass(frozen=True)
class Fault:
    """Something the notation cannot render, the line of the file it is on, and what kind of fault it is.

    A notation with nothing finer to say reports :attr:`Code.DIAGRAM_NOT_RENDERED`."""

    line: int
    message: str
    code: Code = Code.DIAGRAM_NOT_RENDERED


class Terminals(NamedTuple):
    starts: list
    ends: list


@dataclass(frozen=True)
class Diagram:
    nodes: tuple
    edges: tuple
    #: The roles the diagram defines, each with the line it is defined on.
    roles: tuple
    links: tuple
    #: The line of the file the diagram opens on.
    line: int = 1

    def terminals(self) -> Terminals:
        """Where the flow begins and where it ends, derived from its edges and not declared.

        A start has a way out and nothing pointing at it; an end is arrived at and leaves nowhere.
        **Both halves are load-bearing.** Asking only *is it pointed at* counts every node that is
        drawn and never connected — a legend, which this dialect asks every chapter to ship, is seven
        of them — so the check had a start and an end on any chapter carrying one, whatever its flow
        did. Whatever hangs off the flow is excluded from both: counting an unanswered question as an
        ending would let a flow satisfy the check by having one.
        """
        known = {node.handle: node for node in self.nodes}
        for edge in self.edges:
            known.setdefault(edge.source, Node(edge.source, ""))
            known.setdefault(edge.target, Node(edge.target, ""))
        sources = {edge.source for edge in self.edges}
        targets = {edge.target for edge in self.edges}
        free = [node.handle for node in known.values() if not node.hangs_off_the_flow()]
        return Terminals([h for h in free if h in sources and h not in targets],
                         [h for h in free if h in targets and h not in sources])

    def hanging(self) -> list:
        """The handles attached to the flow and not part of it: a value or an open question."""
        return [node.handle for node in self.nodes if node.hangs_off_the_flow()]

    def leads_to(self) -> dict:
        """handle -> the handles it points at."""
        found: dict = {}
        for edge in self.edges:
            found.setdefault(edge.source, set()).add(edge.target)
        return found

    def leads_into(self) -> dict:
        """handle -> the handles that point at it."""
        found: dict = {}
        for edge in self.edges:
            found.setdefault(edge.target, set()).add(edge.source)
        return found

    def steps(self) -> dict:
        """handle -> step id, for every node the drawing names by an id."""
        return {node.handle: node.step_id() for node in self.nodes if node.step_id()}

    def subflow_ids(self) -> tuple:
        """The ids of the steps drawn as expanded elsewhere, so nothing re-reads the shapes."""
        return tuple(sorted({node.step_id() for node in self.nodes
                             if node.kind == "subflow" and node.step_id()}))

    def step_ids(self) -> set:
        """Every step id the drawing names."""
        return set(self.steps().values())

    def has_step(self, step_id: str) -> bool:
        return step_id in self.step_ids()

    def handle_of(self, step_id: str) -> Optional[str]:
        """The handle the drawing gives this step, or None where it does not draw it."""
        return next((handle for handle, ident in self.steps().items() if ident == step_id), None)

    def steps_before(self, step_id: str, among: Optional[set] = None) -> list:
        return self._steps_along(step_id, self.leads_into(), among)

    def steps_after(self, step_id: str, among: Optional[set] = None) -> list:
        return self._steps_along(step_id, self.leads_to(), among)

    def upstream_steps(self, step_id: str) -> set:
        """The id of every step that reaches this one by any path."""
        return self._ids_of(self.ancestors(self.handle_of(step_id)), step_id)

    def downstream_steps(self, step_id: str) -> set:
        """The id of every step this one reaches by any path."""
        return self._ids_of(self.descendants(self.handle_of(step_id)), step_id)

    def reaches(self, first: str, second: str) -> bool:
        """Whether the flow runs from the first step to the second, by any path."""
        return first in self.upstream_steps(second) if self.has_step(first) else False

    def _ids_of(self, handles: set, step_id: str) -> set:
        known = self.steps()
        return {known[h] for h in handles if h in known}

    def step_depths(self) -> dict:
        """step id -> how many arrows from where the flow begins, by the shortest way."""
        pointed = {edge.target for edge in self.edges}
        leads = self.leads_to()
        frontier = [h for h in leads if h not in pointed]
        reached = {h: 0 for h in frontier}
        while frontier:
            nearer = []
            for handle in frontier:
                for nxt in sorted(leads.get(handle, ())):
                    if nxt not in reached:
                        reached[nxt] = reached[handle] + 1
                        nearer.append(nxt)
            frontier = nearer
        known = self.steps()
        return {known[h]: depth for h, depth in reached.items() if h in known}

    def _steps_along(self, step_id: str, direction: dict, among: Optional[set] = None) -> list:
        """The steps one is directly followed (or preceded) by, a node with no id passed through.

        ``among`` narrows what counts as a step to the ids a chapter has a block for, so a step
        drawn and never expanded is passed through like a decision.
        """
        known = {h: i for h, i in self.steps().items() if among is None or i in among}
        start = next((handle for handle, ident in known.items() if ident == step_id), None)
        if start is None:
            return []
        found, seen, todo = [], {start}, [start]
        while todo:
            for nxt in sorted(direction.get(todo.pop(0), ())):
                if nxt in seen:
                    continue
                seen.add(nxt)
                if nxt in known:
                    found.append(known[nxt])
                else:
                    todo.append(nxt)
        return found

    def ancestors(self, handle: Optional[str]) -> set:
        """Every handle that reaches this one by any path."""
        return self._reach(handle, self.leads_into())

    def descendants(self, handle: Optional[str]) -> set:
        """Every handle this one reaches by any path."""
        return self._reach(handle, self.leads_to())

    @staticmethod
    def _reach(start: Optional[str], direction: dict) -> set:
        if start is None:
            return set()
        seen, todo = set(), [start]
        while todo:
            for nxt in direction.get(todo.pop(), ()):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen

    def role_names(self) -> tuple:
        return tuple(dict.fromkeys(role.name for role in self.roles))

    def merged_with(self, other: "Diagram") -> "Diagram":
        """Two diagrams of one chapter read as one flow."""
        nodes = {node.handle: node for node in self.nodes}
        for node in other.nodes:
            nodes.setdefault(node.handle, node)
        return Diagram(tuple(nodes.values()), self.edges + other.edges,
                       self.roles + other.roles, self.links + other.links,
                       self.line)


class Notation(Protocol):
    """What a notation is: the word its fence is written under, and two things it does with one.

    A class meets it by having them; it extends nothing.
    """

    fence: str

    def read(self, block: Fence) -> Diagram:
        ...

    def faults(self, block: Fence) -> list:
        ...
