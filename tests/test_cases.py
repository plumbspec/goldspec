"""A story's cases, kept with the spec (`spe7`): where they live, what each must give, what the gates
hold them to, and what a reader is shown.

Driven through ``goldspec.cli:main`` where the command is what a person meets, and through
``goldspec.cases`` where a project's own test loads its cases.
"""

import pytest

from goldspec.cli import main
from test_cli import TREE, _write, one_tree


def _with_cases(**cases: str) -> dict:
    """The one-tree fixture plus case files, given as ``"ord1/valid-one-item/expect": text``."""
    return {**one_tree(), **{f"spec/data/{path}": text for path, text in cases.items()}}


@pytest.mark.proves("spe7-1", depth="unit")
def test_a_storys_cases_are_read_from_its_own_directory(tmp_path):
    """`spe7-1-ur1`, `spe7-1-ur2`, `spe7-1-ur3` — named for the story, each case a directory named
    for its kind and what it shows, its input the files as they are."""
    from goldspec.cases import story_cases

    spec = _write(tmp_path, _with_cases(**{
        "ord1/valid-one-item/basket.json": '{"items": 1}', "ord1/valid-one-item/expect": "accepted",
        "ord1/invalid-empty-basket/basket.json": "{}", "ord1/invalid-empty-basket/expect": "empty",
        "ord1/corner-limit-and-discount/basket.json": "{}",
        "ord1/corner-limit-and-discount/expect": "the limit wins"}))
    cases = story_cases("ord1", spec)
    assert [(c.kind, c.name) for c in cases] == [
        ("valid", "valid-one-item"), ("invalid", "invalid-empty-basket"),
        ("corner", "corner-limit-and-discount")]
    first = cases[0]
    assert (first.input / "basket.json").read_text() == '{"items": 1}'
    assert first.expected() == "accepted"
    assert story_cases("ord2", spec) == []


@pytest.mark.proves("spe7-1", depth="unit")
def test_the_data_directory_is_a_convention(tmp_path):
    """`spe7-1-sr1` — `data` unless the conventions name another."""
    from goldspec.cases import story_cases

    tree = {**one_tree(), "spec/cases/ord1/valid-x/expect": "ok"}
    tree["spec/goldspec.toml"] = TREE + 'data_dir = "cases"\n'
    assert [c.name for c in story_cases("ord1", _write(tmp_path, tree))] == ["valid-x"]


@pytest.mark.proves("spe7-3", depth="wiring")
def test_cases_for_a_story_nobody_declared_are_a_fault(tmp_path, capsys):
    """`spe7-3-ur1` — a directory of cases pointing at nothing, as a stale id in prose is."""
    spec = _write(tmp_path, _with_cases(**{"ord9/valid-x/expect": "ok"}))
    assert main([str(spec)]) != 0
    assert "data/ord9/ holds cases for ord9, which no chapter declares" in capsys.readouterr().out


@pytest.mark.proves("spe7-3", depth="wiring")
@pytest.mark.parametrize("case, says", [
    ("good-x/expect", "opens with no kind"),
    ("valid-x/input.txt", "carries no expect"),
])
def test_a_case_with_no_kind_or_no_expect_is_a_fault(tmp_path, capsys, case, says):
    """`spe7-3-ur2` — a case that names no kind, or says nothing it must give, checks nothing."""
    spec = _write(tmp_path, _with_cases(**{f"ord1/{case}": "x"}))
    assert main([str(spec)]) != 0
    out = capsys.readouterr().out
    assert says in out and "ord1/" in out, out


@pytest.mark.proves("spe7-3", depth="wiring")
def test_a_story_without_cases_is_observed_and_never_failed(tmp_path, capsys):
    """`spe7-3-ur3` — whether a story needs a case of each kind is the author's judgement."""
    spec = _write(tmp_path, _with_cases(**{"ord1/valid-x/expect": "ok"}))
    assert main([str(spec)]) == 0
    err = capsys.readouterr().err
    assert "1 of 4 stories carry cases" in err, err
    assert "ord1 has no invalid and no corner case" in err, err


@pytest.mark.proves("spe7-4", depth="wiring")
def test_the_reading_order_shows_what_each_chapter_carries(tmp_path, capsys):
    """`spe7-4-ur1` — counts beside each chapter, of what is written and never of what passed."""
    spec = _write(tmp_path, _with_cases(**{
        "ord1/valid-x/expect": "ok", "ord1/invalid-y/expect": "no",
        "ord2-1/valid-z/expect": "ok"}))
    assert main(["--tree", str(spec)]) == 0
    out = capsys.readouterr().out
    lines = {line.split(" — ")[0].strip(): line for line in out.splitlines() if " — " in line}
    assert lines["ord-take-an-order.md"].endswith("1 valid · 1 invalid · 0 corner"), out
    assert lines["ord2-charge-it.md"].endswith("1 valid · 0 invalid · 0 corner"), out
