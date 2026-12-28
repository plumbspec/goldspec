"""One spec directory, read once.

A gate run used to open each chapter dozens of times: every helper took ``(spec, conv)`` and read the
chapters for itself, and `review` read every sibling again for every chapter it checked. Measured on
this project's own spec, seven chapters were opened 274 times in one run. Two readings of one file can
disagree in what they do with it, which is why a `Chapter` exists to be read once; a `Corpus` is the same
rule for the directory.

It holds the directory, the conventions (and so the dialect) and the disk, and it hands out what is read
from them: the :class:`Source` of a file (its text and the document read from it) and the
:class:`~goldspec.nodes.Chapter` made of that. Each is made the first time it is asked for and is the same
object every time after, so a run answers about one reading and not a mixture of several. **A corpus is
a snapshot**: a file changed after it was first read is not read again, which is what makes two checks of
one run agree about it.

The disk is a collaborator with two methods, so a test can hand in a dictionary and count what was asked.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

from goldspec import nodes
from goldspec.conventions import Conventions, conventions_for
from goldspec.dialect import Dialect
from goldspec.vocabulary import Vocabulary
from goldspec.document import Document


@dataclass(frozen=True)
class Source:
    """What reading one file gave: where it was, its text, and the document read from the text."""

    path: Path
    text: str
    document: Document


class Disk:
    """The files on disk: read as UTF-8, listed in sorted order."""

    def read(self, path: Path) -> str:
        return Path(path).read_text(encoding="utf-8")

    def glob(self, directory: Path, pattern: str) -> list:
        return sorted(Path(directory).glob(pattern))


def _key(path) -> str:
    """Two spellings of one path are one file."""
    return os.path.normpath(os.path.abspath(path))


class Corpus:
    def __init__(self, spec: Path, conv: Conventions, disk=None):
        self.spec = Path(spec)
        self.conv = conv
        self._disk = disk or Disk()
        self._sources: dict = {}
        self._chapters: dict = {}
        self._siblings: dict = {}

    @classmethod
    def loose(cls, dialect: Dialect | None = None, disk=None, vocabulary: Vocabulary | None = None) -> "Corpus":
        """A corpus of no directory: it lists nothing and reads whatever path it is asked for. For a
        caller that has a chapter's path and its siblings' and no spec directory around them."""
        held = {name: value for name, value in (("dialect", dialect), ("vocabulary", vocabulary)) if value is not None}
        return cls(Path("."), Conventions(**held), disk)

    @property
    def dialect(self) -> Dialect:
        return self.conv.dialect

    @property
    def vocabulary(self) -> Vocabulary:
        return self.conv.vocabulary

    def files(self) -> list:
        """The flows of this spec: what its conventions say they are called, where they say they are."""
        return self._disk.glob(self.spec / self.conv.flow_dir, self.conv.flow_glob)

    def source(self, path: Path) -> Source:
        """What the file at ``path`` says, read the first time it is asked for and never again."""
        key = _key(path)
        if key not in self._sources:
            text = self._disk.read(Path(path))
            self._sources[key] = Source(Path(path), text, self.dialect.read(text))
        return self._sources[key]

    def chapter(self, path: Path):
        """The chapter at ``path``, or ``None`` where the file is not written in the node format."""
        key = _key(path)
        if key not in self._chapters:
            source = self.source(path)
            self._chapters[key] = nodes.chapter_of(source.path, source.text, source.document, self.dialect)
        return self._chapters[key]

    def chapters(self) -> dict:
        """Every flow of this spec by file name, ``None`` for a file that is not a chapter."""
        return {path.name: self.chapter(path) for path in self.files()}

    def sibling(self, other: Path) -> "Corpus":
        """Another spec directory of the same corpus, under *its own* conventions and never this one's
        (`spe1-1-2-ur4`). Raises :class:`~goldspec.conventions.ConfigError` where they cannot be read.

        It shares this corpus's disk and its sources and chapters, so a file both reach is read once."""
        key = _key(other)
        if key not in self._siblings:
            theirs = Corpus(Path(other), replace(conventions_for(Path(other)), dialect=self.dialect, vocabulary=self.vocabulary), self._disk)
            theirs._sources, theirs._chapters = self._sources, self._chapters
            self._siblings[key] = theirs
        return self._siblings[key]
