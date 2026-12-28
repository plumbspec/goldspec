"""A finding is a value: a code that names what kind of fault it is, and the sentence that says it.

Until now a fault was a bare f-string in a list. Two things followed. A test could only ask whether some
substring of a sentence was there, so improving the wording broke tests that were not about wording; and
the guard that every kind of fault has a fixture had to parse the source with `ast` to count the strings
being appended, which had been too narrow four times as the strings moved from `.append` to `return`s of
comprehensions to `Fault(...)` calls.

A `Code` is the vocabulary of what goldspec can find wrong. A `Finding` is one `Code` with the sentence
saying it for this spec. `str(finding)` is the sentence, so what the command prints does not change.

**Technical, so in tests and not in the spec:** how a fault is represented is not something an author of a
specification is told. What the command prints and exits with is held by the existing wiring tests.
"""

import ast
import dataclasses
import re
from pathlib import Path

import pytest

from goldspec.finding import Code, Finding
from goldspec.specgate import Report

SRC = Path(__file__).resolve().parent.parent / "src" / "goldspec"


# ---- the codes -----------------------------------------------------------------------------------


def test_a_code_is_a_dotted_lowercase_name_for_the_kind_of_thing_that_is_wrong():
    for code in Code:
        assert re.fullmatch(r"[a-z]+(\.[a-z0-9]+(-[a-z0-9]+)*)+", code.value), code


def test_no_two_codes_share_a_name():
    values = [code.value for code in Code]
    assert len(values) == len(set(values))


def test_a_code_is_found_by_its_name():
    assert Code("flow.no-start") is Code.FLOW_NO_START


def test_a_code_belongs_to_a_family_named_by_what_comes_before_the_first_dot():
    assert Code.FLOW_NO_START.family == "flow"
    assert Code.NODE_EXPANDED_TWICE.family == "node"


# ---- a finding -----------------------------------------------------------------------------------


def test_a_finding_is_a_code_and_the_sentence_saying_it():
    found = Finding(Code.FLOW_NO_START, "a.md: the flow has no start")
    assert found.code is Code.FLOW_NO_START and found.message == "a.md: the flow has no start"


def test_a_finding_prints_as_its_sentence():
    assert str(Finding(Code.FLOW_NO_END, "the flow has no end")) == "the flow has no end"


def test_a_finding_is_a_value_that_compares_and_hashes_by_what_it_holds():
    a = Finding(Code.FLOW_NO_START, "x")
    assert a == Finding(Code.FLOW_NO_START, "x") and hash(a) == hash(Finding(Code.FLOW_NO_START, "x"))
    assert a != Finding(Code.FLOW_NO_END, "x") and a != Finding(Code.FLOW_NO_START, "y")
    assert len({a, Finding(Code.FLOW_NO_START, "x")}) == 1


def test_a_finding_cannot_be_changed():
    found = Finding(Code.FLOW_NO_START, "x")
    with pytest.raises(dataclasses.FrozenInstanceError):
        found.message = "y"


def test_a_finding_made_with_anything_but_a_code_is_refused():
    """A name that is not in the vocabulary is a fault class nobody wrote a fixture for."""
    with pytest.raises(TypeError):
        Finding("flow.no-start", "x")
    with pytest.raises(TypeError):
        Finding(None, "x")


def test_a_finding_made_with_no_sentence_is_refused():
    with pytest.raises(ValueError):
        Finding(Code.FLOW_NO_START, "")


# ---- the report ----------------------------------------------------------------------------------


def test_a_report_with_no_findings_is_ok():
    assert Report().ok and Report().problems == [] and Report().findings == []


def test_a_finding_added_to_a_report_is_kept_in_order_and_makes_it_not_ok():
    report = Report()
    report.add(Code.FLOW_NO_END, "second kind, first found")
    report.add(Code.FLOW_NO_START, "first kind, second found")
    assert [f.code for f in report.findings] == [Code.FLOW_NO_END, Code.FLOW_NO_START]
    assert not report.ok


def test_the_problems_of_a_report_are_the_sentences_of_its_findings_in_order():
    report = Report()
    report.add(Code.FLOW_NO_END, "one")
    report.extend([Finding(Code.FLOW_NO_START, "two"), Finding(Code.NODE_EXPANDED_TWICE, "three")])
    assert report.problems == ["one", "two", "three"]


def test_the_problems_of_a_report_are_a_copy_so_that_adding_to_them_changes_nothing():
    report = Report()
    report.add(Code.FLOW_NO_END, "one")
    report.problems.append("not a finding")
    assert report.problems == ["one"] and len(report.findings) == 1


def test_a_report_says_which_codes_it_found_and_how_often():
    report = Report()
    for message in ("a", "b"):
        report.add(Code.NODE_EXPANDED_TWICE, message)
    report.add(Code.FLOW_NO_START, "c")
    assert report.codes() == {Code.NODE_EXPANDED_TWICE: 2, Code.FLOW_NO_START: 1}


def test_the_notes_of_a_report_are_not_findings():
    """`checked` says what was read and is never a fault, whatever it says."""
    report = Report()
    report.checked.append("3 subject(s) declared")
    assert report.ok and report.findings == []


# ---- every fault the source can make is a finding of a code --------------------------------------


def _calls(name):
    """Every call of ``name`` in the source, as (module, node)."""
    for module in sorted(SRC.glob("*.py")):
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == name:
                yield module, node


def _is_written_out(node) -> bool:
    return isinstance(node, ast.Attribute) and getattr(node.value, "id", None) == "Code"


def test_a_fault_is_made_with_a_code_written_out_at_the_place_that_finds_it():
    """`report.add(Code.X, ...)` and `Fault(..., Code.X)`, never a code held in a variable: the kind of a
    fault is what is read at the place it is found, and a code passed along by a name is a guess.

    Two places hand a code on, and each hands on one that was written out where the fault was found:
    `Report.add` is the sink the first form calls, and the gate wraps a notation's `Fault` as a finding
    with the code the notation gave it."""
    wrong = []
    for module, node in _calls("Fault"):
        code = node.args[-1] if len(node.args) == 3 else None
        if module.name != "diagram.py" and not _is_written_out(code):
            wrong.append(f"{module.name}:{node.lineno}")
    for module in sorted(SRC.glob("*.py")):
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "add" and getattr(node.func.value, "id", None) == "report"):
                if not (node.args and _is_written_out(node.args[0])):
                    wrong.append(f"{module.name}:{node.lineno}")
    for module, node in _calls("Finding"):
        first = node.args[0] if node.args else None
        handed_on = isinstance(first, ast.Attribute) and first.attr == "code"   # a notation's, as it was written
        passed_to_sink = module.name == "specgate.py" and isinstance(first, ast.Name) and first.id == "code"
        if not (_is_written_out(first) or handed_on or passed_to_sink) and module.name != "finding.py":
            wrong.append(f"{module.name}:{node.lineno}")
    assert wrong == [], f"a fault whose code is not written as Code.<NAME> where it is found: {wrong}"


def test_every_code_is_found_by_something_in_the_source():
    """A code nothing makes is a kind of fault the vocabulary promises and the gate cannot find."""
    used = set()
    for module in sorted(SRC.glob("*.py")):
        if module.name == "finding.py":
            continue
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and getattr(node.value, "id", None) == "Code":
                used.add(node.attr)
    assert {code.name for code in Code} - used == set()


#: Modules that turn a result into the lines a person reads. `project.py` builds the sentence "N fault(s) in
#: DIR" beside the faults it was handed; that sentence is not a fault.
RENDERS_RESULTS = {"project.py"}


def test_no_module_collects_bare_sentences_as_faults_any_more():
    """The shape the old guard counted: a string, or an f-string, appended to a list of faults."""
    lists = {"problems", "found", "conflicting", "duplicated"}
    bare = []
    for module in sorted(SRC.glob("*.py")):
        if module.name in RENDERS_RESULTS:
            continue
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "append" and node.args):
                target = node.func.value
                name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", None)
                if name in lists and isinstance(node.args[0], (ast.JoinedStr, ast.Constant)):
                    bare.append(f"{module.name}:{node.lineno}")
            if isinstance(node, ast.Return) and isinstance(node.value, (ast.List, ast.ListComp)):
                parts = node.value.elts if isinstance(node.value, ast.List) else [node.value.elt]
                if any(isinstance(part, ast.JoinedStr) for part in parts):
                    bare.append(f"{module.name}:{node.lineno}")
    assert bare == [], f"a fault written as a bare sentence: {bare}"
