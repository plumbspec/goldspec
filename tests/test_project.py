"""A project: a spec directory, found and read, that answers what is asked of it with values.

The command and the agent's tools used to be one thing wearing two coats. The tools ran the command in
this process, kept what it printed to each stream apart, and read the exit code and the last line of
stderr back to learn what had happened: a use case, reached by rendering it to text and parsing the text.
A `Project` is the use case with no text in it. It finds a spec, reads its conventions, and gives back a
`Checked`, a reading order, a README written or kept, or the parts asked for; the command prints them and
the tools hand them on, and neither runs the other.

**Technical, so in tests and not in the spec:** how the two entry points share what they do is not
something an author of a specification is told. What each prints and returns is held by the wiring tests
in `test_cli.py`, `test_mcp.py` and `test_show.py`, which are unchanged.
"""

import ast
from pathlib import Path

import pytest

from goldspec.conventions import ConfigError, Conventions
from goldspec.finding import Code
from goldspec.project import NoSpecFound, Project, SpecNotThere

SRC = Path(__file__).resolve().parent.parent / "src" / "goldspec"

from test_cli import CLEAN as CHAPTER  # noqa: E402  (the chapter the whole suite agrees is clean)


def spec_in(root: Path, text: str = CHAPTER, name: str = "chapter-1-example.md", toml: str = "") -> Path:
    spec = root / "spec"
    spec.mkdir(parents=True, exist_ok=True)
    (spec / name).write_text(text, encoding="utf-8")
    if toml:
        (spec / "goldspec.toml").write_text(toml, encoding="utf-8")
    return spec


# ---- finding the spec ----------------------------------------------------------------------------


def test_a_named_directory_is_the_spec(tmp_path):
    spec = spec_in(tmp_path)
    assert Project.locate(str(spec), tmp_path).spec == spec


def test_a_named_path_that_is_not_a_directory_is_refused_by_name(tmp_path):
    with pytest.raises(SpecNotThere) as refused:
        Project.locate(str(tmp_path / "absent"), tmp_path)
    assert refused.value.path == tmp_path / "absent"
    assert "no spec directory at" in str(refused.value)


def test_a_spec_is_found_by_its_conventions_file_beside_it_or_inside_it(tmp_path):
    inside = tmp_path / "inside"
    spec_in(inside, toml="[conventions]\n")
    assert Project.locate(None, inside).spec == inside / "spec"
    beside = tmp_path / "beside"
    spec_in(beside)
    (beside / "goldspec.toml").write_text("[conventions]\n", encoding="utf-8")
    assert Project.locate(None, beside).spec == beside / "spec"


def test_standing_in_the_project_the_spec_is_named_as_it_would_be_typed(tmp_path, monkeypatch):
    """So that what a run says about it names `spec/` and not a path nobody typed."""
    spec_in(tmp_path, toml="[conventions]\n")
    monkeypatch.chdir(tmp_path)
    assert Project.locate(None).spec == Path("spec")


def test_a_spec_directory_with_no_conventions_file_is_the_spec_unless_told_not_to(tmp_path):
    """Only a check falls back to `spec/`: a project that took the defaults writes no file, and a
    command that writes into a directory must not guess which one."""
    spec_in(tmp_path)
    assert Project.locate(None, tmp_path).spec == tmp_path / "spec"
    with pytest.raises(NoSpecFound):
        Project.locate(None, tmp_path, guess=False)


def test_where_there_is_nothing_to_find_what_was_looked_for_is_said(tmp_path):
    with pytest.raises(NoSpecFound) as nothing:
        Project.locate(None, tmp_path)
    assert nothing.value.here == tmp_path and nothing.value.beneath == tmp_path / "spec"


def test_the_conventions_are_those_the_spec_directory_names(tmp_path):
    spec = spec_in(tmp_path, toml='[conventions]\nnamespace = "zz"\n')
    assert Project.locate(str(spec), tmp_path).conv.namespace == "zz"


def test_conventions_that_cannot_be_read_are_refused(tmp_path):
    spec = spec_in(tmp_path, toml="[conventions]\nnot = valid")
    with pytest.raises(ConfigError):
        Project.locate(str(spec), tmp_path)


def test_siblings_are_added_to_the_conventions_and_not_instead_of_them(tmp_path):
    spec = spec_in(tmp_path)
    other = tmp_path / "other"
    assert Project.locate(str(spec), tmp_path, siblings=(str(other),)).conv.siblings == (other,)


def test_a_project_is_a_value(tmp_path):
    spec = spec_in(tmp_path)
    one = Project(spec, Conventions())
    assert one == Project(spec, Conventions()) and one != Project(tmp_path, Conventions())


# ---- checking ------------------------------------------------------------------------------------


def test_a_check_gives_the_report_and_says_what_it_judged_by(tmp_path):
    spec = spec_in(tmp_path, toml="[conventions]\n")
    checked = Project.locate(str(spec), tmp_path).check()
    assert checked.report.ok and checked.report.problems == []
    assert checked.basis.startswith("conventions from ") and str(spec / "goldspec.toml") in checked.basis


def test_a_check_with_no_conventions_file_says_it_used_the_defaults(tmp_path):
    spec = spec_in(tmp_path)
    assert "no goldspec.toml found — checking against the defaults" in Project.locate(str(spec), tmp_path).check().basis


def test_the_notes_of_a_check_are_the_basis_then_what_was_read_then_the_next_step(tmp_path):
    spec = spec_in(tmp_path)
    checked = Project.locate(str(spec), tmp_path).check()
    notes = checked.notes()
    assert notes[0] == checked.basis and notes[1:1 + len(checked.report.checked)] == checked.report.checked
    assert all(isinstance(note, str) for note in notes)


def test_a_check_finds_the_faults_the_gates_find(tmp_path):
    spec = spec_in(tmp_path, CHAPTER.replace("START --> TAKE --> CHARGE --> DONE", "START --> TAKE --> CHARGE --> DONE --> START"))
    checked = Project.locate(str(spec), tmp_path).check()
    assert not checked.report.ok and Code.FLOW_NO_START in checked.report.codes()


def test_a_check_asks_for_the_citations_of_the_project_the_spec_sits_in(tmp_path, monkeypatch):
    asked = []
    from goldspec import cited

    monkeypatch.setattr(cited, "ask", lambda project: asked.append(project) or cited.Answer(frozenset(), ""))
    spec = spec_in(tmp_path)
    Project.locate(str(spec), tmp_path).check()
    assert asked == [spec.parent]


def test_a_check_given_no_project_to_ask_about_asks_none(tmp_path, monkeypatch):
    from goldspec import cited

    monkeypatch.setattr(cited, "ask", lambda project: pytest.fail("plumb was asked"))
    spec = spec_in(tmp_path)
    Project.locate(str(spec), tmp_path).check(ask_plumb=False)


# ---- the reading order and the README ------------------------------------------------------------


def test_the_tree_is_the_reading_order_as_text(tmp_path):
    spec = spec_in(tmp_path)
    assert "chapter-1-example.md" in Project.locate(str(spec), tmp_path).tree()


def test_a_readme_is_written_where_there_is_none_and_kept_where_there_is(tmp_path):
    spec = spec_in(tmp_path)
    project = Project.locate(str(spec), tmp_path)
    first = project.readme()
    assert first.wrote and first.path == spec / "README.md" and (spec / "README.md").is_file()
    (spec / "README.md").write_text("mine", encoding="utf-8")
    second = project.readme()
    assert not second.wrote and (spec / "README.md").read_text(encoding="utf-8") == "mine"


# ---- showing a part ------------------------------------------------------------------------------


def test_a_part_is_asked_for_by_id_and_given_with_nothing_missing(tmp_path):
    spec = spec_in(tmp_path)
    shown = Project.locate(str(spec), tmp_path).show(["ch1-1"])
    assert "ch1-1" in shown.text and shown.missing == ()


def test_with_no_id_the_chapters_are_listed(tmp_path):
    spec = spec_in(tmp_path)
    assert "chapter-1-example.md" in Project.locate(str(spec), tmp_path).show([]).text


def test_an_id_that_names_nothing_is_named_in_what_comes_back_and_not_raised(tmp_path):
    spec = spec_in(tmp_path)
    shown = Project.locate(str(spec), tmp_path).show(["ch9-9"])
    assert shown.missing == ("ch9-9",) and shown.text == ""


def test_several_ids_are_answered_in_the_order_asked_and_the_missing_one_is_said_in_its_place(tmp_path):
    from goldspec.show import RULE

    spec = spec_in(tmp_path)
    shown = Project.locate(str(spec), tmp_path).show(["ch1-1", "ch9-9", "ch1-1-ur1"])
    first, second, third = shown.text.split(RULE)
    assert shown.missing == ("ch9-9",)
    assert first.startswith("ch1-1 ") and second.startswith("ch9-9 ") and third.startswith("ch1-1-ur1 ")


# ---- the two entry points share it, and neither runs the other -----------------------------------


def _imports(module: str) -> set:
    found = set()
    for node in ast.walk(ast.parse((SRC / module).read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
    return found


def test_the_agents_tools_do_not_run_the_command():
    """The tools handed their arguments to `cli.main` as a command line and read the answer off its
    streams. A use case reached by printing it and parsing the print is the layering this removes."""
    assert not {name for name in _imports("mcp.py") if name.startswith("goldspec.cli")}
    source = (SRC / "mcp.py").read_text(encoding="utf-8")
    assert "redirect_stdout" not in source and "redirect_stderr" not in source and "_run_cli" not in source


def test_the_command_does_not_locate_a_spec_itself():
    """Finding the spec was written out twice in the command and a third time in the tools."""
    source = (SRC / "cli.py").read_text(encoding="utf-8")
    assert "locate_spec" not in source and "conventions_for" not in source and "check_spec_directory" not in source
