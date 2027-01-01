"""A project: a spec directory, found and read, that answers what is asked of it with values.

The command and the agent's tools are two ways of asking the same questions. The tools used to run the
command in this process, keep what it printed to each stream apart, and read the exit code and the last
line of stderr back to learn what had happened: a use case reached by rendering it as text and parsing the
text. A :class:`Project` is the use case with no text in it. It finds a spec, reads its conventions, and
gives back a :class:`Checked`, a reading order, a README written or kept, or the parts asked for. The
command prints them and the tools hand them on; neither runs the other.

Held, not inherited: a project holds the :class:`~goldspec.conventions.Conventions` it was read under,
and those hold the dialect, so a corpus in another format reaches every answer here unchanged.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

from goldspec.conventions import (CONFIG_NAME, ConfigError, Conventions, conventions_for, find_config,
                                  locate_spec)
from goldspec.corpus import Corpus
from goldspec.ids import Grammar
from goldspec.show import NothingNamed, nothing_named, show, show_all, sources
from goldspec.specgate import (README, Report, _named_anywhere, check_spec_directory, expansions,
                               named_id_pattern, readme_text, reading_order,
                               render_reading_order)


class NoSpecFound(Exception):
    """No spec was named and none is where a reader standing in ``here`` would look."""

    def __init__(self, here: Path, beneath: Path):
        super().__init__(f"no spec found in {here}")
        self.here, self.beneath = here, beneath


class SpecNotThere(Exception):
    """A spec was named and is not a directory."""

    def __init__(self, path: Path):
        super().__init__(f"no spec directory at {path}")
        self.path = path


@dataclass(frozen=True)
class Checked:
    """What a check found, and what it judged by; all of it, or the faults of one id."""

    report: Report
    basis: str
    spec: Path
    #: The id the faults were asked for, and those of them that are its; ``None`` for all of them.
    only: str | None = None
    own: tuple = ()

    @property
    def problems(self) -> list:
        return list(self.report.problems if self.only is None else self.own)

    def lines(self) -> list:
        """What a check says: each fault, then how many, in the order found. The command prints these
        and the tools hand them on, so what each says of a spec is one answer."""
        if self.only is None:
            return [*self.problems, f"{len(self.problems)} fault(s) in {self.spec}"]
        rest = len(self.report.problems) - len(self.own)
        hidden = f"; {rest} other fault(s) not shown — check with no id for all" if rest else ""
        return [*self.own, f"{len(self.own)} fault(s) naming {self.only} in {self.spec}{hidden}"]

    def notes(self) -> list:
        """What the run says about itself, in the order it says it: which conventions it judged by, what
        it read, and the one command that is the author's next step, when there is one."""
        return [self.basis, *self.report.checked, *([f"next: {self.report.next_step}"] if self.report.next_step else [])]


@dataclass(frozen=True)
class StepFacts:
    """What a reader sizes one step from (`spe6-3-1-sr12`)."""

    id: str
    title: str
    chapter: str
    tokens: int
    requirements: int
    unknowns: int
    story_words: int
    part_of: str | None
    expanded_by: str | None

    def line(self) -> str:
        said = (f"{self.id} · {self.title} — {self.chapter} · ~{self.tokens} tokens · "
                f"{self.requirements} requirement(s) · {self.unknowns} unknown(s) · "
                f"{self.story_words} story word(s)")
        if self.part_of:
            said += f" · part of {self.part_of}"
        if self.expanded_by:
            said += f" · expanded by {self.expanded_by}"
        return said


@dataclass(frozen=True)
class Steps:
    found: tuple
    missing: tuple = ()

    def text(self) -> str:
        return "\n".join([s.line() for s in self.found]
                         + [f"{i} · {_no_step(i)}" for i in self.missing])

    def as_json(self) -> dict:
        return {"steps": [asdict(s) for s in self.found], "missing": list(self.missing)}


@dataclass(frozen=True)
class Sources:
    """Parts as the chapters write them, and the ids that named nothing."""

    found: tuple
    missing: tuple = ()

    def text(self) -> str:
        parts = [f"{s.id} · {s.file} lines {s.start}-{s.end}\n\n{s.source}\n" for s in self.found]
        return "\n".join(parts + [f"{i} · {nothing_named(i)}\n" for i in self.missing])

    def as_json(self) -> dict:
        return {"parts": [asdict(s) for s in self.found], "missing": list(self.missing)}


@dataclass(frozen=True)
class Flow:
    """The flow asked for, and the chapter that draws it (`spe6-3-1-sr16`)."""

    id: str
    chapter: str
    diagram: str

    def text(self) -> str:
        return f"{self.id} · flow drawn in {self.chapter}\n\n{self.diagram}"

    def as_json(self) -> dict:
        return asdict(self)


def _no_step(ident: str) -> str:
    return f"no step named {ident}; steps, with no id, lists them"


def no_flow(ident: str) -> str:
    return f"no step or chapter named {ident}; tree lists the chapters"


@dataclass(frozen=True)
class Wrote:
    """A README, written or kept."""

    path: Path
    wrote: bool


@dataclass(frozen=True)
class Shown:
    """The parts asked for, as text, and the ids that named nothing."""

    text: str
    missing: tuple


def _directory_of(named: Path) -> Path:
    """The spec ``named`` means: itself, or for its conventions file, the spec a reader standing
    beside that file would mean (`spe8-sr7`)."""
    if named.suffix != ".toml" or not named.is_file():
        return named
    if named.name != CONFIG_NAME:
        raise ConfigError(f"{named}: conventions are read from a file named {CONFIG_NAME} — name "
                          "one, or the spec directory")
    spec = locate_spec(named.parent)
    used = find_config(spec)
    if used.resolve() != named.resolve():
        raise ConfigError(f"{named} does not govern {spec}, which is checked under {used} — name "
                          "that file, or the spec directory")
    return spec


def _names(ident: str, more: str = "") -> "re.Pattern":
    """``ident`` as a whole id, never the start of a longer one: `ch1-1` is not `ch1-1-2`."""
    return re.compile(rf"(?<![\w-]){re.escape(ident)}{more}(?![\w-])")


@dataclass(frozen=True)
class Project:
    spec: Path
    conv: Conventions

    @classmethod
    def locate(cls, named=None, here=None, *, guess: bool = True, typed: bool = True,
               siblings=()) -> "Project":
        """The project ``named`` is, or the one a reader standing in ``here`` means (`spe1-1-sr3`).

        Found by its conventions file, in ``here`` and then in ``here/spec``. With ``guess``, a ``spec``
        directory holding no such file is the spec as well: a project that took the defaults writes no
        file, and only a command that writes nothing should guess. Standing in the project, the spec is
        named as it would be typed, so a run's lines say ``spec/`` and not a path nobody typed; ``typed``
        is whether one *found by its file* is named so too. A guessed ``spec/`` always is.
        """
        cwd = Path.cwd()
        base = cwd if here is None else Path(here)
        if named is None:
            beneath = base / "spec"
            spec = locate_spec(base)
            as_typed = typed
            if spec is None and guess and beneath.is_dir():
                spec, as_typed = beneath, True
            if spec is None:
                raise NoSpecFound(base, beneath)
            if spec == beneath and as_typed and base == cwd:
                spec = Path("spec")
        else:
            spec = _directory_of(Path(named))
        if not spec.is_dir():
            raise SpecNotThere(spec)
        siblings = [_directory_of(Path(s)) for s in siblings]
        return cls(spec, conventions_for(spec, siblings=tuple(Path(s) for s in siblings)))

    @staticmethod
    def holds(folder: Path) -> bool:
        """Whether a spec would be found by someone standing in ``folder`` (`spe5-sr14`)."""
        return (Path(folder) / "spec").is_dir() or locate_spec(Path(folder)) is not None

    def check(self, ask_plumb: bool = True, only: str | None = None) -> Checked:
        """Every gate over the spec. ``ask_plumb`` is whether the tests that cite it are asked of plumb
        (`spe5-sr17`): the project the spec sits in is the one asked about.

        With ``only``, the faults of that id (`spe5-sr18`), every gate still run over the whole spec.
        Raises :class:`~goldspec.show.NothingNamed` for an id the spec does not have.
        """
        belongs = None if only is None else self._belonging(only)
        source = find_config(self.spec)
        basis = (f"conventions from {source}" if source
                 else "no goldspec.toml found — checking against the defaults")
        report = check_spec_directory(self.spec, self.conv, cited_from=self.spec.parent if ask_plumb else None)
        if belongs is None:
            return Checked(report, basis, self.spec)
        return Checked(report, basis, self.spec, only, tuple(p for p in report.problems if belongs(p)))

    def _belonging(self, ident: str):
        """Whether a fault is ``ident``'s: it names it or a part of it, or, for a step, it is about an
        id written in the step's block that nothing declares — a fault which names the chapter and
        not the step that wrote it."""
        corpus = Corpus(self.spec, self.conv)
        parts = "|".join([*Grammar.standard().sigils, "inf", "D", "P"])
        for chapter in corpus.chapters().values():
            if chapter is None:
                continue
            if ident in (chapter.path.name, chapter.path.stem):
                return lambda fault, name=chapter.path.name: name in fault
            for node in chapter.nodes:
                if node.id == ident:
                    return self._of_step(corpus, chapter, node, parts)
                if ident in node.kinded or any(ident == r.id for r in (*node.requirements,)) \
                        or any(ident == row.row_id for row in node.rows):
                    return _names(ident).search
            if ident in chapter.kinded:
                return _names(ident).search
        raise NothingNamed(ident)

    def _of_step(self, corpus: Corpus, chapter, node, parts: str):
        named = _names(node.id, rf"(?:-(?:{parts})\d+)?")
        first, last = node.span
        block = "\n".join(chapter.text.splitlines()[first - 1:last])
        written = {m.group(0) for m in named_id_pattern(self.conv).finditer(block)}
        dangling = [_names(i) for i in written - _named_anywhere(corpus)]
        name = chapter.path.name
        return lambda fault: bool(named.search(fault)) or (
            name in fault and any(d.search(fault) for d in dangling))

    def source(self, ids) -> Sources:
        """The lines each id is written on, as written (`spe6-3-1-sr15`)."""
        found, missing = sources(self.spec, self.conv, list(ids))
        return Sources(tuple(found), tuple(missing))

    def steps(self, ids=()) -> Steps:
        """Each step's facts, or those of the ids named, in the order asked."""
        corpus = Corpus(self.spec, self.conv)
        expanded = expansions(corpus)
        into = {chapter: step for step, chapter in expanded.items()}
        facts = {}
        for name, chapter in corpus.chapters().items():
            if chapter is None:
                continue
            lines = chapter.text.splitlines()
            for node in chapter.nodes:
                first, last = node.span
                unknowns = sum(r.kind == "u" for r in node.requirements)
                facts[node.id] = StepFacts(
                    node.id, node.title, name,
                    tokens=len("\n".join(lines[first - 1:last])) // 4,
                    requirements=len(node.requirements) - unknowns, unknowns=unknowns,
                    story_words=len(node.story.split()),
                    part_of=into.get(name), expanded_by=expanded.get(node.id))
        ids = list(ids)
        if not ids:
            return Steps(tuple(facts.values()))
        return Steps(tuple(facts[i] for i in ids if i in facts),
                     tuple(i for i in ids if i not in facts))

    def flow(self, ident: str | None = None) -> Flow:
        """The flow a chapter draws; for a step, the one that expands it, else the one that draws
        it; with no id, the main flow. Raises :class:`~goldspec.show.NothingNamed`."""
        corpus = Corpus(self.spec, self.conv)
        chapters = {n: c for n, c in corpus.chapters().items() if c is not None}
        if not ident:
            ident = reading_order(self.spec, self.conv, corpus)[0][0][1]
        name = next((n for n, c in chapters.items() if ident in (n, c.path.stem)), None)
        if name is None:
            holder = next((n for n, c in chapters.items() if c.node(ident)), None)
            if holder is None:
                raise NothingNamed(ident)
            name = expansions(corpus).get(ident, holder)
        fence = self.conv.dialect.notation.fence
        blocks = chapters[name].document.fences(fence)
        return Flow(ident, name, "\n\n".join(b.source.strip("\n") for b in blocks))

    def tree(self) -> str:
        """The chapters in the order to read them, as text."""
        return render_reading_order(self.spec, self.conv)

    def readme(self) -> Wrote:
        """The README goldspec writes into a spec, never over one already there (`spe1-1-sr2`)."""
        where = self.spec / README
        if where.exists():
            return Wrote(where, False)
        where.write_text(readme_text(self.spec, self.conv), encoding="utf-8")
        return Wrote(where, True)

    def show(self, ids) -> Shown:
        """The parts asked for, in the order asked, and which ids named nothing. With none, the chapters."""
        ids = list(ids)
        if len(ids) > 1:
            text, missing = show_all(self.spec, self.conv, ids)
            return Shown(text, tuple(missing))
        try:
            return Shown(show(self.spec, self.conv, ids[0] if ids else None), ())
        except NothingNamed:
            return Shown("", (ids[0],))
