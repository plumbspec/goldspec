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

from dataclasses import dataclass
from pathlib import Path

from goldspec.conventions import Conventions, conventions_for, find_config, locate_spec
from goldspec.specgate import README, Report, check_spec_directory, readme_text, render_reading_order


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
    """What a check found, and what it judged by."""

    report: Report
    basis: str
    spec: Path

    def lines(self) -> list:
        """What a check says: each fault, then how many, in the order found. The command prints these
        and the tools hand them on, so what each says of a spec is one answer."""
        return [*self.report.problems, f"{len(self.report.problems)} fault(s) in {self.spec}"]

    def notes(self) -> list:
        """What the run says about itself, in the order it says it: which conventions it judged by, what
        it read, and the one command that is the author's next step, when there is one."""
        return [self.basis, *self.report.checked, *([f"next: {self.report.next_step}"] if self.report.next_step else [])]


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
            spec = Path(named)
        if not spec.is_dir():
            raise SpecNotThere(spec)
        return cls(spec, conventions_for(spec, siblings=tuple(Path(s) for s in siblings)))

    @staticmethod
    def holds(folder: Path) -> bool:
        """Whether a spec would be found by someone standing in ``folder`` (`spe5-sr14`)."""
        return (Path(folder) / "spec").is_dir() or locate_spec(Path(folder)) is not None

    def check(self, ask_plumb: bool = True) -> Checked:
        """Every gate over the spec. ``ask_plumb`` is whether the tests that cite it are asked of plumb
        (`spe5-sr17`): the project the spec sits in is the one asked about."""
        source = find_config(self.spec)
        basis = (f"conventions from {source}" if source
                 else "no goldspec.toml found — checking against the defaults")
        report = check_spec_directory(self.spec, self.conv, cited_from=self.spec.parent if ask_plumb else None)
        return Checked(report, basis, self.spec)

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
        from goldspec.show import NothingNamed, show, show_all

        ids = list(ids)
        if len(ids) > 1:
            text, missing = show_all(self.spec, self.conv, ids)
            return Shown(text, tuple(missing))
        try:
            return Shown(show(self.spec, self.conv, ids[0] if ids else None), ())
        except NothingNamed:
            return Shown("", (ids[0],))
