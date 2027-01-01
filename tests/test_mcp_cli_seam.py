"""The command and the agent tools serve one answer (`spe8`, `spe6-3-1-sr12` to `sr16`, `spe5-sr18`).

Each question is put to both, through ``goldspec.cli:main`` and through the protocol, over a small
corpus with one drill-down, so what is handed back is checked against what the chapters hold.
"""

from __future__ import annotations

import json

import pytest

from goldspec.cli import main
from tests.test_cli import _write, one_tree
from tests.test_mcp import _request, _serve, _text


def _spec(tmp_path, **extra):
    return str(_write(tmp_path, one_tree(**extra)))


def _command(capsys, *argv):
    capsys.readouterr()
    code = main(list(argv))
    said = capsys.readouterr()
    return code, said.out, said.err


def _tool(monkeypatch, capsys, name, **arguments):
    answer = _serve(monkeypatch, _request(1, "tools/call", {"name": name, "arguments": arguments}))[1]
    monkeypatch.undo()
    capsys.readouterr()
    return answer["result"]["isError"], _text(answer)


def _steps(capsys, spec, *ids):
    code, out, err = _command(capsys, "steps", *ids, "--spec", spec, "--json")
    assert code == 0, out + err
    return {step["id"]: step for step in json.loads(out)["steps"]}


@pytest.mark.proves("spe8", depth="wiring")
@pytest.mark.parametrize("argv, tool, arguments", [
    (["tree"], "chapters", {}),
    (["show", "ord1", "ord2"], "show", {"ids": ["ord1", "ord2"]}),
    (["show", "ord1"], "show", {"ids": ["ord1"]}),
    (["steps"], "steps", {}),
    (["steps", "ord1"], "steps", {"ids": ["ord1"]}),
    (["diagram", "ord2"], "diagram", {"id": "ord2"}),
    (["diagram"], "diagram", {}),
])
def test_a_question_has_one_answer_from_the_command_and_the_tool(
        monkeypatch, capsys, tmp_path, argv, tool, arguments):
    spec = _spec(tmp_path)
    code, out, err = _command(capsys, *argv, "--spec", spec)
    assert code == 0, out + err
    failed, handed = _tool(monkeypatch, capsys, tool, spec=spec, **arguments)
    assert not failed, handed
    assert handed.rstrip() == out.rstrip()


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_steps_are_part_of_what_the_flows_draw_them_into(capsys, tmp_path):
    """`spe6-3-1-sr14`."""
    steps = _steps(capsys, _spec(tmp_path))
    assert steps["ord2"]["expanded_by"] == "ord2-charge-it.md"
    assert steps["ord2-1"]["part_of"] == "ord2"
    assert steps["ord1"]["part_of"] is None and steps["ord1"]["expanded_by"] is None


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_a_steps_size_is_its_whole_block_and_only_the_steps_named_are_listed(capsys, tmp_path):
    """`spe6-3-1-sr12`, `spe6-3-1-sr13`."""
    spec = _spec(tmp_path)
    alone = _steps(capsys, spec, "ord1")
    assert list(alone) == ["ord1"]
    assert alone["ord1"]["tokens"] > alone["ord1"]["story_words"] * 2


@pytest.mark.proves("spe6-3-1", depth="wiring")
@pytest.mark.parametrize("asked, chapter", [
    (None, "ord-take-an-order.md"),
    ("ord2", "ord2-charge-it.md"),
    ("ord1", "ord-take-an-order.md"),
    ("ord2-charge-it.md", "ord2-charge-it.md"),
])
def test_the_diagram_is_the_flow_that_expands_a_step_or_else_draws_it(capsys, tmp_path, asked, chapter):
    """`spe6-3-1-sr16`."""
    code, out, _ = _command(capsys, "diagram", *([asked] if asked else []), "--spec", _spec(tmp_path), "--json")
    assert code == 0
    told = json.loads(out)
    assert told["chapter"] == chapter and told["diagram"].lstrip().startswith("flowchart")


@pytest.mark.proves("spe8", depth="wiring")
@pytest.mark.parametrize("argv, tool, arguments", [
    (["steps", "ord9"], "steps", {"ids": ["ord9"]}),
    (["diagram", "ord9"], "diagram", {"id": "ord9"}),
    (["check", "--only", "ord9"], "gates", {"id": "ord9"}),
    (["check", "--only", "ord"], "gates", {"id": "ord"}),
])
def test_an_id_the_spec_does_not_have_is_said_and_never_passed(
        monkeypatch, capsys, tmp_path, argv, tool, arguments):
    """`spe8-sr3`."""
    spec = _spec(tmp_path)
    code, out, err = _command(capsys, *argv, "--spec", spec)
    assert code == 1 and arguments.get("id", "ord9") in err and "fault(s)" not in out, out + err
    failed, handed = _tool(monkeypatch, capsys, tool, spec=spec, **arguments)
    assert failed and "named" in handed, handed


def _broken(tmp_path):
    """A requirement of `ord1` that names a step nothing declares."""
    tree = one_tree()
    chapter = tree["spec/ord-take-an-order.md"]
    at = chapter.index("### ord1")
    first = chapter.index("  * ord1-", at)
    end = chapter.index("\n", first)
    tree["spec/ord-take-an-order.md"] = chapter[:end] + " as ord9 says" + chapter[end:]
    return str(_write(tmp_path, tree))


@pytest.mark.proves("spe5", depth="wiring")
def test_one_ids_faults_are_the_ones_that_name_it(monkeypatch, capsys, tmp_path):
    """`spe5-sr18`: ``ord1``'s fault is not ``ord2``'s, though one chapter holds both."""
    spec = _broken(tmp_path)
    code, whole, _ = _command(capsys, "check", "--spec", spec)
    assert code == 1
    fault = next(line for line in whole.splitlines() if "ord9" in line)
    assert "ord1" not in fault, "a fault of an id nothing declares names the chapter, not the step"

    code, own, _ = _command(capsys, "check", "--spec", spec, "--only", "ord1")
    assert code == 1 and fault in own
    code, other, _ = _command(capsys, "check", "--spec", spec, "--only", "ord2")
    assert code == 0 and fault not in other
    assert "0 fault(s) naming ord2" in other and "other fault(s)" in other

    failed, handed = _tool(monkeypatch, capsys, "gates", spec=spec, id="ord1")
    assert not failed and handed.startswith(own.rstrip())


@pytest.mark.proves("spe8", depth="wiring")
def test_every_verb_takes_the_spec_the_same_way(capsys, tmp_path):
    """`spe8-sr3`."""
    spec = _spec(tmp_path)
    for argv in (["check"], ["tree"], ["show"], ["steps"], ["diagram", "ord1"]):
        code, out, err = _command(capsys, *argv, "--spec", spec)
        assert code == 0, f"{argv}: {out}{err}"
    assert _command(capsys, "--spec", spec)[:2] == _command(capsys, spec)[:2]
    assert _command(capsys, "--tree", spec)[1] == _command(capsys, "tree", spec)[1]


@pytest.mark.proves("spe8", depth="wiring")
def test_a_folder_with_no_spec_is_named(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    for argv in (["check"], ["tree"], ["show"], ["steps"], ["diagram", "ord1"]):
        code, out, err = _command(capsys, *argv)
        assert code == 2 and str(tmp_path) in err and "None" not in err, f"{argv}: {out}{err}"


@pytest.mark.proves("spe6-3-1", depth="wiring")
@pytest.mark.parametrize("ident", ["ord1", "ord1-inf1", "ord-take-an-order.md"])
def test_source_is_the_chapters_own_lines_and_where_they_are(capsys, tmp_path, ident):
    """`spe6-3-1-sr15`: what is handed back is what is there, so it can be written back."""
    spec = _spec(tmp_path)
    code, out, err = _command(capsys, "show", "--source", "--json", ident, "--spec", spec)
    assert code == 0, out + err
    part, = json.loads(out)["parts"]
    written = open(part["file"], encoding="utf-8").read().splitlines()
    assert part["source"] == "\n".join(written[part["start"] - 1:part["end"]])
    assert ident.removesuffix(".md") in part["source"] or ident.startswith("ord-take")


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_source_is_one_answer_from_the_command_and_the_tool(monkeypatch, capsys, tmp_path):
    spec = _spec(tmp_path)
    code, out, _ = _command(capsys, "show", "--source", "ord1", "ord9", "--spec", spec)
    assert code == 1 and "### ord1" in out and "ord9" in out
    failed, handed = _tool(monkeypatch, capsys, "show", spec=spec, ids=["ord1", "ord9"], source=True)
    assert not failed and handed.rstrip() == out.rstrip()


@pytest.mark.proves("spe8", depth="wiring")
@pytest.mark.parametrize("argv", [["{}"], ["check", "{}"], ["tree", "{}"], ["steps", "--spec", "{}"]])
def test_the_conventions_file_names_its_spec(capsys, tmp_path, argv):
    """`spe8-sr7`."""
    spec = _spec(tmp_path)
    by_dir = _command(capsys, *[a.format(spec) for a in argv])
    by_file = _command(capsys, *[a.format(spec + "/goldspec.toml") for a in argv])
    assert by_file[:2] == by_dir[:2] and by_file[0] == 0, by_file


@pytest.mark.proves("spe8", depth="wiring")
def test_a_conventions_file_beside_its_spec_names_it_too(capsys, tmp_path):
    spec = tmp_path / "spec"
    _spec(tmp_path)
    (spec / "goldspec.toml").rename(tmp_path / "goldspec.toml")
    code, out, err = _command(capsys, str(tmp_path / "goldspec.toml"))
    assert code == 0 and f"0 fault(s) in {spec}" in out, out + err


@pytest.mark.proves("spe8", depth="wiring")
def test_another_toml_file_is_refused_by_name(capsys, tmp_path):
    (tmp_path / "other.toml").write_text("")
    with pytest.raises(SystemExit):
        main(["check", str(tmp_path / "other.toml")])
    assert "goldspec.toml" in capsys.readouterr().err
