"""Which ids the tests cite is plumb's to say, and a clean spec names the next step (`spe5-ur11`,
`spe5-ur12`, `spe5-sr16`, `spe5-sr17`).

Goldspec reads no test and keeps no record. It asks `plumb board --cited --json`, holds the answer
against the spec, and where plumb cannot answer it says nothing about citations rather than
answering from a reading of its own.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from test_cli import CASES, _write

from goldspec import cli, mcp
from goldspec.conventions import conventions_for
from goldspec.specgate import check_spec_directory


def _check(tmp_path, case="clean"):
    spec = _write(tmp_path, CASES[case])
    return check_spec_directory(spec, conventions_for(spec), cited_from=spec.parent)


def _says(ids):
    return f"import json\nprint(json.dumps({{'cited': {sorted(ids)!r}}}))\n"


@pytest.mark.proves("spe5", depth="wiring")
def test_what_is_cited_is_what_plumb_says_and_not_what_the_files_hold(tmp_path, plumb_says):
    plumb_says(_says(["ch1-9"]))
    report = _check(tmp_path)  # no test file anywhere cites ch1-9

    assert any("ch1-9" in problem and "declared nowhere" in problem for problem in report.problems)


@pytest.mark.proves("spe5", depth="wiring")
def test_a_citation_in_a_file_plumb_does_not_report_is_not_held_against_the_spec(tmp_path,
                                                                                plumb_says):
    plumb_says(_says([]))
    report = _check(tmp_path, "cited_and_declared_nowhere")  # a file cites ch1-9; plumb says not

    assert not any("ch1-9" in problem for problem in report.problems)


@pytest.mark.proves("spe5", depth="wiring")
@pytest.mark.parametrize("body", [
    None,
    "import sys\nprint('plumb: no adapter', file=sys.stderr)\nsys.exit(2)\n",
    "print('not json')\n",
    "import sys\nprint('error: unrecognized arguments: --cited', file=sys.stderr)\nsys.exit(2)\n",
], ids=["absent", "cannot-read", "unreadable-answer", "predates-the-flag"])
def test_where_plumb_cannot_answer_citations_are_not_checked_and_nothing_is_claimed(
        tmp_path, plumb_says, body):
    plumb_says(body)
    report = _check(tmp_path, "cited_and_declared_nowhere")

    assert report.ok, report.problems
    assert any(line.startswith("citations not checked") for line in report.checked)
    assert report.next_step == ""


@pytest.mark.proves("spe5", depth="wiring")
def test_a_clean_spec_nothing_cites_ends_with_the_next_step(tmp_path, plumb_says):
    plumb_says(_says([]))
    report = _check(tmp_path)

    assert report.ok
    assert "plumb board" in report.next_step
    assert report.next_step.count("\n") == 0


@pytest.mark.proves("spe5", depth="wiring")
def test_a_spec_that_tests_already_cite_is_told_nothing(tmp_path, plumb_says):
    plumb_says(_says(["ch1-1"]))
    report = _check(tmp_path)

    assert report.ok and report.next_step == ""


@pytest.mark.proves("spe5", depth="wiring")
def test_a_spec_with_faults_is_told_its_faults_and_no_next_step(tmp_path, plumb_says):
    plumb_says(_says([]))
    report = _check(tmp_path, "main_flow_names_no_flow")

    assert not report.ok and report.next_step == ""


@pytest.mark.proves("spe5", depth="wiring")
def test_the_next_step_is_derived_each_run_and_withdraws_when_done(tmp_path, plumb_says):
    spec = _write(tmp_path, CASES["clean"])
    gates = lambda: check_spec_directory(spec, conventions_for(spec), cited_from=spec.parent)

    plumb_says(_says([]))
    assert gates().next_step
    plumb_says(_says(["ch1-1"]))
    assert gates().next_step == ""
    assert not [p for p in tmp_path.rglob("*") if p.name.startswith(".goldspec")], \
        "a record of what was said was written somewhere"


@pytest.mark.proves("spe5", depth="wiring")
def test_the_command_says_the_next_step_beside_what_it_read(tmp_path, plumb_says, capsys):
    plumb_says(_says([]))
    spec = _write(tmp_path, CASES["clean"])

    code = cli.main([str(spec)])
    out = capsys.readouterr()

    assert code == 0
    assert "0 fault(s)" in out.out and "next:" not in out.out
    assert "goldspec: next:" in out.err and "plumb board" in out.err


@pytest.mark.proves("spe5", depth="wiring")
def test_the_gates_tool_hands_an_agent_the_same_next_step(tmp_path, plumb_says):
    plumb_says(_says([]))
    spec = _write(tmp_path, CASES["clean"])

    text, failed = mcp._gates({"spec": str(spec)})

    assert not failed and "next:" in text and "plumb board" in text


@pytest.mark.proves("spe5", depth="wiring")
def test_the_server_tells_an_agent_where_the_tests_are_proven():
    assert "plumb" in mcp.INSTRUCTIONS


@pytest.mark.skipif(shutil.which("plumb") is None
                    or "--cited" not in subprocess.run(
                        ["plumb", "board", "--help"], capture_output=True, text=True).stdout
                    if shutil.which("plumb") else True,
                    reason="no plumb on PATH that has `board --cited`")
@pytest.mark.proves("spe5", depth="wiring")
def test_a_real_plumb_answers_the_same_question(tmp_path, monkeypatch):
    """Not the double: the plumb on PATH, over a project whose test cites one id."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "plumb.toml").write_text('adapter = "python"\n')
    (root / "test_it.py").write_text("import pytest\n@pytest.mark.proves('ch1-1')\ndef test_a(): pass\n")
    # The double is first on PATH in every test; this one wants the real thing.
    monkeypatch.setenv("PATH", ":".join(
        part for part in __import__("os").environ["PATH"].split(":") if "plumb-double" not in part))

    done = subprocess.run(["plumb", "board", "--cited", "--json", "--project", str(root)],
                          capture_output=True, text=True)

    assert json.loads(done.stdout) == {"cited": ["ch1-1"]}
