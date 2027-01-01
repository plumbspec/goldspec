"""Mermaid, read into the primitives goldspec asks of a diagram.

Everything about how Mermaid draws a node, an arrow, a role or a link — and everything that makes a
Mermaid diagram fail to render — is here and nowhere else (`tests/test_design.py` holds that). It was
in two readers that disagreed: one read shapes, classes, dotted and thick arrows and `<-->`, the other
split a line on `-->` and kept the halves that were bare words, and on `A --> B <--> C` they found seven
edges and three.

A notation here is the smallest dialect of Mermaid the method uses, not Mermaid: the arrows the reader
has no reading for are named as faults and never skipped, because a flow read with an arrow missing
answers about a graph the chapter does not draw.

Three small collaborators, each knowing one thing — what a node reference is, what an arrow is, what
stops a diagram rendering — and `Mermaid`, which holds them. Nothing here extends anything.
"""

from __future__ import annotations

import re
from typing import Iterator, NamedTuple, Optional

from goldspec.diagram import Diagram, Edge, Fault, Link, Node, Role
from goldspec.document import Fence
from goldspec.finding import Code

#: Lines that carry names and dashes and draw nothing: a comment, a style, a heading, the front matter
#: fence.
_NOT_A_DRAWING = re.compile(
    r"^\s*(?:%%|---\s*$|classDef\b|class\b|style\b|linkStyle\b|click\b|subgraph\b|end\b|"
    r"flowchart\b|graph\b|direction\b|accTitle\b|accDescr\b)")


class _Ref(NamedTuple):
    """A node as one line of the diagram names it."""

    handle: str
    label: str
    kind: str
    role: str


class _Shapes:
    """Finds the nodes a line gives a shape to: `TAKE[ch1-1 take]:::process`."""

    _REF = re.compile(r"(?<![\w:-])([A-Za-z_]\w*)(\[\[|\(\[|\[\(|\(\(|\{\{|\[|\{|\(|>)")
    _ROLE = re.compile(r":::(\w+)")
    #: An edge label, and the text of the `-- text -->` form: neither names a node.
    _TEXT = re.compile(r"\|[^|]*\||(?<=\s)[-.=]{2}\s[^>\n]*?\s[-.=]{2,}>")

    @staticmethod
    def _closer(opener: str) -> str:
        pairs = (("[[", "]]"), ("([", "])"), ("[(", ")]"), ("((", "))"), ("{{", "}}"),
                 ("[", "]"), ("{", "}"), ("(", ")"), (">", "]"))
        return dict(pairs)[opener]

    @staticmethod
    def _label(inner: str) -> str:
        inner = re.sub(r"<br\s*/?>", " ", inner, flags=re.I)
        inner = re.sub(r"</?[A-Za-z][^>]*>", "", inner).strip()
        if len(inner) > 1 and inner[0] == inner[-1] == '"':
            inner = inner[1:-1]
        return re.sub(r"\s+", " ", inner).strip()

    def on(self, line: str) -> Iterator[_Ref]:
        line, at = self._TEXT.sub(" ", line), 0
        while True:
            found = self._REF.search(line, at)
            if not found:
                return
            opener, inner_from = found.group(2), found.end()
            closer = self._closer(opener)
            quoted = line[inner_from:].lstrip().startswith('"')
            search_from = line.find('"', line.index('"', inner_from) + 1) + 1 if quoted else inner_from
            end = line.find(closer, search_from) if search_from > 0 else -1
            if end == -1:
                at = found.end()
                continue
            after = end + len(closer)
            role = self._ROLE.match(line, after)
            kind = "subflow" if opener == "[[" else "parameter" if opener == ">" else "step"
            yield _Ref(found.group(1), self._label(line[inner_from:end]), kind,
                       role.group(1) if role else "")
            at = role.end() if role else after


class _Arrows:
    """What joins nodes, and the arrows this reader has no reading for."""

    _SHAPE = r"(?:\[\[.*?\]\]|\(\[.*?\]\)|\[.*?\]|\{.*?\}|>.*?\])?"
    #: One hop of a chain: an arrow, an optional label, and the node on the far side. Written as a scan
    #: and not a match of the whole line, because `A --> B --> C` is one line carrying two edges. A `<`
    #: before the arrow makes it two-way (`spe1-sr8`).
    _HOP = re.compile(
        rf"(?P<both><)?[-.=]+[^>\n]*>\s*(?:\|[^|]*\|\s*)?(?P<node>[A-Za-z_][A-Za-z0-9_]*){_SHAPE}")
    #: The node a chain starts from, at the head of the line.
    _HEAD = re.compile(rf"^\s*([A-Za-z_][A-Za-z0-9_]*){_SHAPE}\s*(?=<?[-.=]+[^>\n]*>)", re.M)
    #: An arrow with no reading: a line with no head (`---`, `-.-`, `===`), an invisible one (`~~~`),
    #: and the circle and cross ends (`o--o`, `x--x`, `--o`, `--x`). Each is real Mermaid, and each
    #: would otherwise be skipped (`spe1-sr9`).
    _UNREAD = re.compile(
        r"(?<![\w\-.=~<>|\"])(?:~{3,}|[ox]-{2,}[ox]|-{2,}[ox]|-{3,}|={3,}|-\.+-)(?![\w\-.=~>])")
    #: What is not drawn by the line: a quoted label, an edge label, and the body of a shape.
    _NOT_DRAWN = re.compile(
        r'"[^"]*"|\|[^|]*\||\[\[.*?\]\]|\(\[.*?\]\)|\[.*?\]|\{.*?\}|\(.*?\)')

    #: Where a `;` or an `&` is part of what is written and not of how it is joined.
    _HELD = re.compile(_NOT_DRAWN.pattern + r"|&#?\w+;|#\w+;")
    #: `&` standing between nodes on one side of an arrow.
    _AMPERSAND = re.compile(r"\s&\s")

    def _masked(self, line: str) -> str:
        """The line with labels blanked, each character for one, so positions still hold."""
        return self._HELD.sub(lambda m: "_" * len(m.group(0)), line)

    def statements(self, line: str) -> list:
        """The statements `;` sets apart on one line (`spe1-sr10`)."""
        masked, found, at = self._masked(line), [], 0
        for cut in [i for i, c in enumerate(masked) if c == ";"] + [len(line)]:
            found.append(line[at:cut])
            at = cut + 1
        return [s for s in found if s.strip()]

    def ampersand(self, statement: str) -> bool:
        """Whether nodes are joined with `&` beside an arrow, which `joining` does not read."""
        if _NOT_A_DRAWING.match(statement):
            return False
        masked = self._masked(statement)
        return bool(self._AMPERSAND.search(masked) and re.search(r"[-.=]{2,}>|[-=]{3}", masked))

    def joining(self, line: str) -> list:
        if _NOT_A_DRAWING.match(line) or self.ampersand(line):
            return []
        head = self._HEAD.match(line)
        if not head:
            return []
        found, previous = [], head.group(1)
        for hop in self._HOP.finditer(line, head.end()):
            found.append(Edge(previous, hop.group("node")))
            if hop.group("both"):
                found.append(Edge(hop.group("node"), previous))
            previous = hop.group("node")
        return found

    def unread(self, line: str) -> str:
        """The arrow on this line that `joining` does not read, or `""`."""
        if _NOT_A_DRAWING.match(line):
            return ""
        found = self._UNREAD.search(self._NOT_DRAWN.sub('""', line))
        return found.group(0) if found else ""


class _Rendering:
    """What stops a diagram rendering, which is why a gate that parses the markdown around it passes.

    A flow that does not render is worse than one that is wrong: it fails silently and completely.
    """

    #: Characters an *unquoted* label cannot contain. Mermaid reads each as the start of another shape,
    #: so the parse dies and takes the whole diagram with it. Established against Mermaid's own parser
    #: across every shape — `[]`, `{}`, `{{}}`, `>]` — and quoting fixes all of them.
    _UNQUOTABLE = '"([{'
    #: The parameter shape, `P1>"a label"]`, found where it is unambiguous: a node name at the start
    #: of a line, then `>`. `>` is in every `<b>`, `<br/>` and `-->` on the line, so matching it
    #: anywhere was a false positive on almost every diagram.
    _PARAMETER = re.compile(r"^\s*[A-Za-z_]\w*>(?!=)(.*?)\]\s*(?::::\w+)?\s*$")
    _CLASSDEF = re.compile(r"^\s*classDef\s+(\S+)\s+(.*)$")
    _CLASS_USE = re.compile(r":::(\w+)")

    @staticmethod
    def _closer(opener: str) -> Optional[str]:
        return {"[": "]", "{": "}"}.get(opener)

    def bare_delimiter(self, line: str) -> str:
        """The character breaking an unquoted label, or `""`."""
        index = 0
        while index < len(line):
            closer = self._closer(line[index])
            if closer is None:
                index += 1
                continue
            # `[[gate]]` and `{{hexagon}}` double both ends, so a scan that assumed one character read
            # the label as starting at the second bracket and called every gate a fault.
            run = 2 if line[index + 1:index + 2] == line[index] else 1
            end = line.find(closer * run, index + run)
            if end == -1:
                index += 1
                continue
            label = line[index + run:end]
            # Compound shapes — `([stadium])`, `[(cylinder)]`, `[/slanted/]` — leave one delimiter at
            # each edge of what is otherwise an ordinary label.
            if len(label) > 1 and label[0] in "([{/\\" and label[-1] in ")]}/\\":
                label = label[1:-1]
            if not label.startswith('"'):
                found = [c for c in self._UNQUOTABLE if c in label]
                if found:
                    return found[0]
            index = end + run
        return ""

    def of_line(self, line: str) -> str:
        bare = self.bare_delimiter(line)
        if not bare:
            shaped = self._PARAMETER.match(line)
            if shaped and not shaped.group(1).startswith('"'):
                found_in = [c for c in self._UNQUOTABLE if c in shaped.group(1)]
                bare = found_in[0] if found_in else ""
        return bare

    def classdef(self, line: str):
        return self._CLASSDEF.match(line)

    def classes_used(self, line: str) -> list:
        return self._CLASS_USE.findall(line)


class Mermaid:
    """The `Notation` for Mermaid flowcharts."""

    fence = "mermaid"
    _LINK = re.compile(r"^\s*click\s+(\w+)\s+(?:href\s+)?[\"']([^\"']*)[\"']")

    def __init__(self):
        self._shapes, self._arrows, self._rendering = _Shapes(), _Arrows(), _Rendering()

    def read(self, block: Fence) -> Diagram:
        known: dict = {}
        roles, links, edges = [], [], []
        for offset, line in enumerate(block.source.split("\n"), start=1):
            at = block.line + offset
            defined = self._rendering.classdef(line)
            if defined:
                roles += [Role(name, at) for name in defined.group(1).split(",") if name]
            link = self._LINK.match(line)
            if link:
                links.append(Link(link.group(1), link.group(2), at))
            for statement in self._arrows.statements(line):
                if _NOT_A_DRAWING.match(statement):
                    continue
                for ref in self._shapes.on(statement):
                    self._note(known, ref)
                for edge in self._arrows.joining(statement):
                    edges.append(edge)
                    self._note(known, _Ref(edge.source, "", "step", ""))
                    self._note(known, _Ref(edge.target, "", "step", ""))
        nodes = tuple(Node(*ref) for ref in known.values())
        return Diagram(nodes, tuple(edges), tuple(roles), tuple(links), block.line)

    @staticmethod
    def _note(known: dict, ref: _Ref) -> None:
        """A node named again keeps what it was first given, and gains what it lacked."""
        old = known.get(ref.handle)
        if old is None:
            known[ref.handle] = ref
            return
        known[ref.handle] = _Ref(ref.handle, old.label or ref.label,
                                 old.kind if old.kind != "step" else ref.kind, old.role or ref.role)

    def faults(self, block: Fence) -> list:
        found, defined, used = [], set(), {}
        for offset, line in enumerate(block.source.split("\n"), start=1):
            at = block.line + offset
            bare = self._rendering.of_line(line)
            if bare:
                found.append(Fault(at, f"a bare `{bare}` inside an unquoted label — quote the label or "
                                       f"the whole diagram fails to render: {line.strip()[:70]}", Code.DIAGRAM_BARE_DELIMITER))
            if any(self._arrows.ampersand(s) for s in self._arrows.statements(line)):
                found.append(Fault(at, f"nodes joined with `&` are not read, so the flow is worked out "
                                       f"as if the line were not there — draw one arrow to a line: "
                                       f"{line.strip()[:70]}", Code.DIAGRAM_UNREAD_ARROW))
            unread = self._arrows.unread(line)
            if unread:
                found.append(Fault(at, f"the arrow `{unread}` is one this check does not read, so the "
                                       f"flow is worked out as if the line were not there — draw it "
                                       f"with `-->`, `-.->`, `==>` or `<-->`: {line.strip()[:70]}", Code.DIAGRAM_UNREAD_ARROW))
            declared = self._rendering.classdef(line)
            if declared:
                defined.update(name for name in declared.group(1).split(",") if name)
                if "color:" not in declared.group(2):
                    found.append(Fault(at, f"classDef {declared.group(1)} sets no `color:` — node text "
                                           f"falls back to the reader's theme and vanishes on one of them", Code.DIAGRAM_CLASSDEF_WITHOUT_COLOUR))
            for name in self._rendering.classes_used(line):
                used.setdefault(name, at)
        for name in sorted(set(used) - defined):
            found.append(Fault(used[name], f"`:::{name}` is used but no classDef defines it — the node "
                                           f"renders unstyled and the mistake is invisible", Code.DIAGRAM_CLASS_UNDEFINED))
        return found

    def __eq__(self, other) -> bool:
        return isinstance(other, Mermaid)

    def __hash__(self) -> int:
        return hash("Mermaid")
