"""A story's cases, kept with the spec (`spe7`).

``spec/data/<story-id>/<kind>-<what-it-shows>/`` is one case: its input is the files in it, as the
code under test reads them, and ``expect`` beside them is what it must give (`spe7-1`, `spe7-2`).
The kinds are the ones testing already names (`spe7-1-ur3`).

A project's own test loads a story's cases from here, in whatever way it likes to run them::

    @pytest.mark.parametrize("case", story_cases("ch1-3"), ids=lambda c: c.name)
    def test_charging(case): ...
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

#: valid: an input in a valid partition, and its known output. invalid: an input outside one, or
#: past a boundary, and the error it must give. corner: an input meeting several conditions at
#: once, and which rule wins.
KINDS = ("valid", "invalid", "corner")

#: What a case must give, beside its input. ``expect`` or ``expect.<ext>``, so it may be written in
#: the format the output is in.
EXPECT = "expect"


@dataclass(frozen=True)
class Case:
    story: str
    name: str
    #: The case's directory, which holds its input as files.
    input: Path

    @property
    def kind(self) -> str:
        return self.name.split("-", 1)[0]

    @property
    def expect(self) -> Path | None:
        found = sorted(p for p in self.input.iterdir()
                       if p.is_file() and (p.name == EXPECT or p.stem == EXPECT))
        return found[0] if found else None

    def expected(self) -> str:
        """What the case must give, as written (`spe7-2-sr1`: comparing is the test's)."""
        if self.expect is None:
            raise FileNotFoundError(f"{self.input} carries no {EXPECT}")
        return self.expect.read_text(encoding="utf-8").rstrip("\n")


def data_directory(spec: Path, conv) -> Path:
    return Path(spec) / conv.data_dir


def all_cases(spec: Path, conv) -> dict[str, list[Case]]:
    """Every story directory under the data directory, and the case directories in it."""
    root = data_directory(spec, conv)
    if not root.is_dir():
        return {}
    found = {}
    for story in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        found[story.name] = [Case(story.name, d.name, d) for d in _ordered(story)]
    return found


def _ordered(story: Path) -> list[Path]:
    """Case directories by kind in the order testing lists them, then by name."""
    cases = [d for d in story.iterdir() if d.is_dir() and not d.name.startswith(".")]
    rank = {kind: i for i, kind in enumerate(KINDS)}
    return sorted(cases, key=lambda d: (rank.get(d.name.split("-", 1)[0], len(KINDS)), d.name))


def story_cases(story: str, spec: Path | str = "spec") -> list[Case]:
    """One story's cases, under the conventions the spec's own ``goldspec.toml`` names."""
    from goldspec.conventions import conventions_for

    return all_cases(Path(spec), conventions_for(Path(spec))).get(story, [])
