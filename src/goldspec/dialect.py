"""The two halves a specification is read through: the format it is written in, and the notation its
flows are drawn in.

A `Dialect` holds one of each. It extends neither, it names neither concretely except in
:meth:`default`, and a gate is handed the one it reads through — there is no registry and no global to
set, so a test hands in another and the default is the one place the pair is chosen.
"""

from __future__ import annotations

from dataclasses import dataclass

from goldspec.diagram import Diagram, Fault, Notation
from goldspec.document import Document, Format
from goldspec.markdown import Markdown
from goldspec.mermaid import Mermaid


@dataclass(frozen=True)
class Dialect:
    document: Format
    notation: Notation

    @classmethod
    def default(cls) -> "Dialect":
        return cls(Markdown(), Mermaid())

    def read(self, text: str) -> Document:
        return self.document.read(text)

    def flow(self, document: Document) -> Diagram:
        """Every diagram in the document, read as the one flow they draw between them."""
        drawn = [self.notation.read(block) for block in document.fences(self.notation.fence)]
        flow = drawn[0] if drawn else Diagram((), (), (), ())
        for other in drawn[1:]:
            flow = flow.merged_with(other)
        return flow

    def render_faults(self, document: Document) -> list:
        """What stops a diagram in this document rendering, each with the line it is on."""
        found: list[Fault] = []
        for block in document.fences(self.notation.fence):
            found += self.notation.faults(block)
        return found
