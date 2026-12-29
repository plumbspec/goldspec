"""What asking for parts costs, and what asking for several at once saves (`spe6-3-1-nfr2`).

**Slow: runs only with `--slow`**, and says its numbers on the terminal whatever `-s` is:

    pytest --slow tests/test_show_speed.py

It measures this repository's own spec, so the figures move with the spec and the machine. What it
asserts is only the shape of them: reading the spec once beats reading it per id, and one process
beats one process per id. The measured claim behind it — that most of a call is starting Python and
parsing the chapters, and little is the lookup — is printed for a reader to judge.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

from goldspec import show as module
from goldspec.conventions import conventions_for

REPO = Path(__file__).resolve().parent.parent
SPEC = REPO / "spec"
IDS = ["spe6-3-1", "spe6-3-1-ur4", "spe6-3-1-sr02", "spe6-3-1-u7",
       "spe6-3-2", "spe6-3-3", "spe6-3-7", "spe1-1"]


def _ms(call, times: int = 1) -> float:
    started = time.perf_counter()
    for _ in range(times):
        call()
    return (time.perf_counter() - started) / times * 1000


def _process(*ids: str) -> None:
    code = f"from goldspec.cli import main; raise SystemExit(main(['show', *{list(ids)!r}, " \
           f"'--spec', {str(SPEC)!r}]))"
    subprocess.run([sys.executable, "-c", code], capture_output=True, check=True,
                   env={"PYTHONPATH": str(REPO / "src"), "PATH": ""})


@pytest.mark.slow
@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_what_a_part_costs_and_what_asking_for_several_saves(capsys):
    """`spe6-3-1-nfr2`."""
    conv = conventions_for(SPEC)
    rows = {}
    rows["a bare Python start and import"] = _ms(
        lambda: subprocess.run([sys.executable, "-c", "import goldspec.cli"],
                               capture_output=True, env={"PYTHONPATH": str(REPO / "src")}), 5)
    rows["one `show ID`, a fresh process"] = _ms(lambda: _process(IDS[0]), 5)
    rows["one show(), spec read each call"] = _ms(lambda: module.show(SPEC, conv, IDS[0]), 20)
    rows["  reading and parsing the chapters"] = _ms(lambda: module._Corpus(SPEC, conv), 20)
    held = module._Corpus(SPEC, conv)
    rows["  a step part, spec already read"] = _ms(
        lambda: module._step(held, *held.step(IDS[0])), 20)
    rows["  the Named-in scan alone"] = _ms(lambda: module._named_in(held, IDS[0]), 20)
    separate = _ms(lambda: [_process(i) for i in IDS])
    each = _ms(lambda: [module.show(SPEC, conv, i) for i in IDS], 3)
    once = _ms(lambda: module.show_all(SPEC, conv, IDS), 3)
    together = _ms(lambda: _process(*IDS), 3)
    rows[f"{len(IDS)} ids, {len(IDS)} fresh processes"] = separate
    rows[f"{len(IDS)} ids, one process, spec read per id"] = each
    rows[f"{len(IDS)} ids, one process, spec read once"] = once
    rows[f"{len(IDS)} ids, one call from the command line"] = together

    with capsys.disabled():
        print(f"\n\n{'show, on ' + str(len(held.chapters)) + ' chapters':<48}{'ms':>8}")
        for name, ms in rows.items():
            print(f"{name:<48}{ms:>8.1f}")
        print()

    assert once < each * 0.8, "reading the spec once is the saving inside a process"
    assert together < separate * 0.5, "and one process is the saving at the command line"
