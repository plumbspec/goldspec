"""Which ids the project's tests cite — asked of plumb, and read from nowhere else (`spe5-sr17`).

Plumb reads a citation in every language through the adapter for it, so a second reader here would
be a second home for what a citation is. Where plumb cannot answer, this says so and returns no
ids: *cites nothing* and *could not read* are different answers, and passing the second off as the
first would tell an author their tests cite nothing. Plumb is run as a command and never imported,
so a spec stays checkable by a project that has not installed it.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

COMMAND = "plumb"

#: Long enough for an adapter to collect a large suite; it runs no test.
TIMEOUT = 900


@dataclass(frozen=True)
class Answer:
    """What plumb said. ``ids`` is ``None`` when it could not say, and ``why`` is then the reason,
    in words an author can act on."""

    ids: frozenset[str] | None
    why: str = ""


def ask(project: Path) -> Answer:
    """The ids ``plumb board --cited --json`` reports for ``project``."""
    plumb = shutil.which(COMMAND)
    if plumb is None:
        return Answer(None, "plumb is not installed here")
    try:
        done = subprocess.run([plumb, "board", "--cited", "--json", "--project", str(project)],
                              capture_output=True, text=True, timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as unable:
        return Answer(None, f"plumb could not be run: {unable}")
    said = done.stderr.strip().splitlines()
    if done.returncode != 0:
        if "unrecognized arguments" in done.stderr:
            return Answer(None, "this plumb predates `board --cited`; upgrade it")
        return Answer(None, f"plumb could not read what the tests cite (exit {done.returncode})"
                            + (f": {said[-1]}" if said else ""))
    try:
        listed = json.loads(done.stdout)["cited"]
        if not isinstance(listed, list) or not all(isinstance(one, str) for one in listed):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return Answer(None, "plumb's answer was not a list of cited ids")
    return Answer(frozenset(listed))
