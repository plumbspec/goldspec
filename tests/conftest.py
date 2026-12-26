"""A stand-in `plumb` on PATH, so the suite never depends on the one the machine has.

Goldspec asks plumb which ids the project's tests cite and reads nothing itself (`spe5-sr17`). The
stand-in answers `plumb board --cited [--json] --project DIR` the way plumb does, and as a test
double it is allowed to answer by looking at DIR's files with a pattern, which is the one thing
goldspec is not. A test that needs plumb to say something else, or to be absent, or to fail,
installs its own body with `plumb_says`.
"""

from __future__ import annotations

import os
import stat
import sys
import textwrap
from pathlib import Path

import pytest

#: What the double runs for `board --cited`: every id a `proves`/`informs` mark or a `@Proves`
#: annotation names under the project, as `plumb board --cited --json` prints them.
SCANNING = '''
import json, re, sys
from pathlib import Path

args = sys.argv[1:]
if args[:1] != ["board"] or "--cited" not in args:
    sys.exit(2)
root = Path(args[args.index("--project") + 1]) if "--project" in args else Path(".")
patterns = (r"mark\\.(?:proves|informs)\\(\\s*[\\"']([^\\"']+)[\\"']",
            r'@(?:Proves|Informs)\\(\\s*(?:value\\s*=\\s*)?"([^"]+)"')
found = set()
for path in root.rglob("*"):
    if path.suffix in (".py", ".java") and path.is_file():
        for pattern in patterns:
            found.update(re.findall(pattern, path.read_text(errors="replace")))
print(json.dumps({"cited": sorted(found)}))
'''


def _install(directory: Path, body: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    script = directory / "plumb"
    script.write_text(f"#!{sys.executable}\n" + textwrap.dedent(body).lstrip("\n"))
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return directory


@pytest.fixture(autouse=True)
def plumb_on_path(tmp_path_factory, monkeypatch):
    """Every test sees a plumb that scans, unless it says otherwise."""
    shim = _install(tmp_path_factory.mktemp("plumb-double"), SCANNING)
    monkeypatch.setenv("PATH", f"{shim}{os.pathsep}{os.environ['PATH']}")


@pytest.fixture
def plumb_says(tmp_path_factory, monkeypatch):
    """Replace plumb with a program of the test's own: `plumb_says("print('...')")`. Calling it
    with `None` leaves no plumb at all."""
    def install(body: str | None) -> None:
        kept = [part for part in os.environ["PATH"].split(os.pathsep)
                if not (Path(part) / "plumb").exists()]
        monkeypatch.setenv("PATH", os.pathsep.join(kept))
        if body is not None:
            shim = _install(tmp_path_factory.mktemp("plumb-says"), body)
            monkeypatch.setenv("PATH", f"{shim}{os.pathsep}{os.environ['PATH']}")
    return install


# Slow tests: ones that measure rather than check. They are collected and skipped unless asked for
# with `--slow`, so a board or a suite run does not pay for them and a person who wants the numbers
# runs `pytest --slow tests/test_show_speed.py -s`.
def pytest_addoption(parser):
    parser.addoption("--slow", action="store_true", default=False,
                     help="also run the slow tests, which measure time")


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: measures time; runs only with --slow")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--slow"):
        return
    skip = pytest.mark.skip(reason="a slow test: run with --slow")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)
