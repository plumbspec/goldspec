"""One part of the spec, handed by id (`spe6-3-1`): `goldspec show ID` and the `show` agent tool.

Driven through ``goldspec.cli:main``, as a person meets it, and through the protocol for the tool.
A small corpus is written for each case rather than read from this repository, so what a part says
is checked against what the chapter holds; one case reads this repository's own spec, where a
requirement wraps.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

from goldspec import cli
from goldspec.specgate import readme_text
from goldspec.conventions import conventions_for

REPO = Path(__file__).resolve().parent.parent

TOML = '[conventions]\nnamespace = "ord"\nflow_glob = "*-*.md"\nmain_flow = "ord-take-an-order.md"\n'

CHAPTER = """# ord · take an order

**Last updated** 2026-12-01 v4

> **As a shopper I want my order taken, so that it is mine.**

**Parameter `ord-P2` — a basket lapses after thirty days.**

```mermaid
flowchart TD
    START([START]):::terminal
    TAKE[ord1 take the order]:::process
    OK{is it valid?}:::question
    CHARGE[ord2 charge it]:::process
    KEEP[ord3 keep the receipt]:::process
    DONE([END]):::good
    START --> TAKE --> OK
    OK -->|yes| CHARGE --> KEEP --> DONE
    OK -->|no| DONE
```

## Nodes

### ord1 · take the order

> **As a shopper I want my basket kept, so that I can leave and come back.**

**Decision `ord-D1` — a basket is kept per account, not per device.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ord1-inf1 | In | `basket` | yes | authored |
| ord1-inf2 | Out | `order` | yes | derived |

#### User Requirements
  * ord1-ur1 - a basket survives the shopper leaving

#### System Requirements
  * ord1-sr1 - the basket is kept for thirty days, and a day's grace is given to
    a shopper whose basket would otherwise lapse mid-checkout,
    so that nobody loses an order to a clock

#### Non-Functional Requirements

#### Unknowns
  * ord1-u1 - whether a basket is kept per device is undecided

---

### ord2 · charge it

> **As a shopper I want to be charged once, so that I am not charged twice.**

**Parameter `ord-P1` — a charge is retried at most
three times.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ord2-inf1 | In | `order` | yes | ord1 |
| ord2-inf2 | Out | `charge` | yes | derived |

#### User Requirements
  * ord2-ur1 - one order is charged once

#### System Requirements

#### Non-Functional Requirements

#### Unknowns

---

### ord3 · keep the receipt

> **As a shopper I want a receipt, so that I can show what I paid.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ord3-inf1 | In | `charge` | yes | ord2 |
| ord3-inf2 | Out | `receipt` | yes | derived |

#### User Requirements
  * ord3-ur1 - every charge has a receipt, however often `ord-P1` retried it

#### System Requirements

#### Non-Functional Requirements

#### Unknowns

## Glossary

| Term | Meaning |
|---|---|
| Basket | What a shopper has chosen |
"""


def _corpus(tmp_path: Path, chapter: str = CHAPTER) -> Path:
    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "goldspec.toml").write_text(TOML, encoding="utf-8")
    (spec / "ord-take-an-order.md").write_text(chapter, encoding="utf-8")
    return spec


def _show(capsys, spec: Path, *ident: str):
    code = cli.main(["show", *ident, "--spec", str(spec)])
    out, err = capsys.readouterr()
    return code, out, err


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_a_step_is_handed_with_what_it_takes_to_work_on_it(tmp_path, capsys):
    """`spe6-3-1-sr1`, `spe6-3-1-ur5` — its story and requirements, what it takes and gives, and the
    title and story of the steps the flow runs either side of it, a decision passed through."""
    code, out, _ = _show(capsys, _corpus(tmp_path), "ord2")
    assert code == 0
    assert "ord2 · charge it" in out
    assert "As a shopper I want to be charged once" in out
    assert "ord2-ur1 - one order is charged once" in out
    assert "ord2-inf1" in out and "`order`" in out and "ord2-inf2" in out and "`charge`" in out
    before = out.split("before:")[1].splitlines()[0]
    after = out.split("after:")[1].splitlines()[0]
    assert "ord1" in before and "take the order" in before
    assert "ord3" in after and "keep the receipt" in after
    assert "I want a receipt" in out, "a neighbour is handed with its story"
    assert "ord3-ur1" not in out, "and never with its requirements"


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_a_part_is_plain_text_that_says_where_it_was_read_from(tmp_path, capsys):
    """`spe6-3-1-sr2`, `spe6-3-1-sr6` — never JSON; the chapter file, the lines, the stamp."""
    spec = _corpus(tmp_path)
    _, out, _ = _show(capsys, spec, "ord2")
    assert not out.lstrip().startswith(("{", "["))
    header = out.splitlines()[1]
    assert "ord-take-an-order.md" in header and "2026-12-01 v4" in header
    first, last = (int(n) for n in header.split("lines ")[1].split(" ")[0].split("-"))
    lines = (spec / "ord-take-an-order.md").read_text(encoding="utf-8").splitlines()
    assert lines[first - 1].startswith("### ord2")
    assert lines[last - 1].strip() == "#### Unknowns", "the step's own last line, not the rule after it"


@pytest.mark.proves("spe6-3-1", depth="wiring")
@pytest.mark.parametrize("ident, kind", [("ord1-sr1", "system requirement"),
                                          ("ord1-u1", "unknown"),
                                          ("ord1-ur1", "user requirement")])
def test_a_requirement_or_an_unknown_is_handed_whole_with_its_step(tmp_path, capsys, ident, kind):
    """`spe6-3-1-sr1`, `spe6-3-1-sr5` — wrapped lines joined, the step it belongs to named."""
    code, out, _ = _show(capsys, _corpus(tmp_path), ident)
    assert code == 0
    assert kind in out and "ord1 · take the order" in out
    if ident == "ord1-sr1":
        assert ("ord1-sr1 - the basket is kept for thirty days, and a day's grace is given to a "
                "shopper whose basket would otherwise lapse mid-checkout, so that nobody loses an "
                "order to a clock") in out
        lines = out.splitlines()[1]
        first, last = (int(n) for n in lines.split("lines ")[1].split(" ")[0].split("-"))
        assert last - first == 2, lines


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_a_chapter_is_handed_as_its_step_titles(tmp_path, capsys):
    """`spe6-3-1-ur4` — by file name or by stem, never the chapter's prose."""
    spec = _corpus(tmp_path)
    for named in ("ord-take-an-order.md", "ord-take-an-order"):
        code, out, _ = _show(capsys, spec, named)
        assert code == 0
        assert "ord1 · take the order" in out and "ord3 · keep the receipt" in out
        assert "As a shopper" not in out and "ord1-ur1" not in out


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_with_no_id_the_chapters_are_listed_in_reading_order(tmp_path, capsys):
    """`spe6-3-1-sr1`."""
    code, out, _ = _show(capsys, _corpus(tmp_path))
    assert code == 0
    assert "ord-take-an-order.md — ord · take an order" in out


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_a_part_ends_with_what_can_be_asked_next(tmp_path, capsys):
    """`spe6-3-1-sr4` — a command to run, for each kind of part."""
    spec = _corpus(tmp_path)
    for ident, asks in [("ord2", "goldspec show ord1"), ("ord1-ur1", "goldspec show ord1"),
                        ("ord-take-an-order.md", "goldspec show ord1"), ("", "goldspec show ord-")]:
        _, out, _ = _show(capsys, spec, *([ident] if ident else []))
        last = out.rstrip().splitlines()[-1]
        assert last.startswith("Ask next:") and asks in last, (ident, last)


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_an_id_nothing_declares_is_refused_and_says_where_to_look(tmp_path, capsys):
    code, out, err = _show(capsys, _corpus(tmp_path), "ord9")
    assert code == 1 and out == ""
    assert "ord9" in err and "goldspec show" in err


def _heavy(tmp_path: Path, words: int = 120, reqs: int = 12) -> Path:
    """Neighbours whose stories and a step whose requirements are far longer than any limit."""
    long = " ".join(f"word{n}" for n in range(words))
    chapter = (CHAPTER
               .replace("I want my basket kept, so that I can leave and come back.",
                        f"I want {long}, so that {long}.")
               .replace("I want a receipt, so that I can show what I paid.",
                        f"I want {long}, so that {long}.")
               .replace("  * ord2-ur1 - one order is charged once",
                        "".join(f"  * ord2-ur{n} - {long}\n" for n in range(2, 2 + reqs))
                        + "  * ord2-ur1 - one order is charged once"))
    return _corpus(tmp_path, chapter)


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_a_part_stays_within_its_size_and_says_what_it_left_out(tmp_path, capsys):
    """`spe6-3-1-sr3` — the neighbours' stories go first, then the neighbours, then each
    requirement's tail; each said, with the command that fetches it."""
    from goldspec.show import LIMIT

    spec = _heavy(tmp_path)
    _, out, _ = _show(capsys, spec, "ord2")
    assert len(out.encode()) <= LIMIT, len(out.encode())
    assert "Left out" in out and f"{LIMIT}" in out
    assert "goldspec show ord2-ur2" in out, "a shortened requirement is fetched whole by its id"
    _, whole, _ = _show(capsys, spec, "ord2-ur2")
    assert "word119" in whole, "and is handed whole when asked for"

    # a step that fits is left alone: nothing said to have been left out
    (tmp_path / "a").mkdir()
    _, small, _ = _show(capsys, _corpus(tmp_path / "a"), "ord2")
    assert "Left out" not in small


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_a_neighbours_story_goes_before_a_requirement_does(tmp_path, capsys):
    """`spe6-3-1-sr3` — the order of what is dropped: what is beside the step before the step."""
    spec = _heavy(tmp_path, words=60, reqs=6)
    _, out, _ = _show(capsys, spec, "ord2")
    assert "word59" in out.split("ord2-ur7")[1].splitlines()[0], "every requirement still whole"
    assert "Left out" in out and "stories" in out.split("Left out")[1]
    assert "before: ord1 ·" in out and "word0" not in out.split("before: ord1")[1].splitlines()[0]


@pytest.mark.proves("spe1-1", depth="wiring")
def test_whoever_reads_first_is_told_how_to_ask_for_one_part(tmp_path, capsys):
    """`spe1-1-ur5` — the README, the command's help and the agent tools' descriptions."""
    spec = _corpus(tmp_path)
    assert "goldspec show" in readme_text(spec, conventions_for(spec))
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    assert "goldspec show" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["show", "--help"])
    assert "ID" in capsys.readouterr().out


def _serve(monkeypatch, *messages) -> dict:
    stdin = io.TextIOWrapper(io.BytesIO(
        "".join(json.dumps(m) + "\n" for m in messages).encode()))
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, write_through=True))
    assert cli.main(["--mcp"]) == 0
    return {a.get("id"): a for a in (json.loads(l) for l in raw.getvalue().decode().splitlines())}


def _call(rid, name, arguments):
    return {"jsonrpc": "2.0", "id": rid, "method": "tools/call",
            "params": {"name": name, "arguments": arguments,
                       "_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}}


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_the_show_tool_hands_back_what_the_command_prints(monkeypatch, capsys, tmp_path):
    """`spe6-3-1-sr1` — one part, derived once: the tool and the command say the same."""
    spec = _corpus(tmp_path)
    answers = _serve(monkeypatch,
                     _call(1, "show", {"id": "ord2", "spec": str(spec)}),
                     _call(2, "show", {"spec": str(spec)}),
                     _call(3, "show", {"id": "ord9", "spec": str(spec)}))
    handed = "\n".join(i["text"] for i in answers[1]["result"]["content"])
    assert answers[1]["result"]["isError"] is False
    monkeypatch.undo()
    capsys.readouterr()
    _, printed, _ = _show(capsys, spec, "ord2")
    assert handed.rstrip() == printed.rstrip()
    assert "ord-take-an-order.md" in answers[2]["result"]["content"][0]["text"]
    assert answers[3]["result"]["isError"] is True


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_this_repositorys_own_spec_hands_back_a_wrapped_requirement_whole(capsys):
    """`spe6-3-1-sr5` — read from the spec as written, not from a fixture."""
    code, out, _ = _show(capsys, REPO / "spec", "spe6-3-1-ur4")
    assert code == 0
    assert ("an author or an agent with little context is handed one step, one requirement or one "
            "chapter's step titles by id, without reading a chapter file") in out


@pytest.mark.proves("spe6-3-1", depth="wiring")
@pytest.mark.parametrize("ident, kind, where", [
    ("ord-P1", "parameter", "step ord2"),
    ("ord-D1", "decision", "step ord1"),
    ("ord-P2", "parameter", "the whole flow of ord-take-an-order.md")])
def test_a_decision_or_a_parameter_is_handed_whole_with_where_it_is_stated(
        tmp_path, capsys, ident, kind, where):
    """`spe6-3-1-sr1`, `spe6-3-1-sr7` — the paragraph that states it, wrapped lines joined."""
    spec = _corpus(tmp_path)
    code, out, _ = _show(capsys, spec, ident)
    assert code == 0
    assert kind in out.splitlines()[0] and where in out.splitlines()[0], out
    if ident == "ord-P1":
        assert "a charge is retried at most three times." in out
        first, last = (int(n) for n in out.splitlines()[1].split("lines ")[1].split(" ")[0].split("-"))
        assert last - first == 1, out.splitlines()[1]


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_a_part_says_where_its_id_is_named(tmp_path, capsys):
    """`spe6-3-1-sr8` — by step and line, in rows, requirements and prose; never the drawing, the
    id's own declaration, or a longer id it is the start of."""
    spec = _corpus(tmp_path)
    lines = (spec / "ord-take-an-order.md").read_text().splitlines()

    def named(ident):
        _, out, _ = _show(capsys, spec, ident)
        found = [l for l in out.splitlines() if l.startswith("Named in:")]
        assert len(found) == 1, out
        return found[0]

    # ord2 is named by ord3's Information row; ord1-... ids and the drawing do not count
    line = named("ord2")
    assert "ord3" in line and "ord1" not in line
    at = int(line.split("ord3 (")[1].split(")")[0])
    assert "`ord2`" in lines[at - 1] or "| ord2 |" in lines[at - 1]
    # a parameter is named by a requirement of another step
    assert "ord3" in named("ord-P1")
    # ord1 is named by ord2's row, and not by its own `ord1-ur1`
    assert named("ord1").count("ord2") == 1 and "ord1 (" not in named("ord1")
    # a step nothing names says so
    assert named("ord3") == "Named in: nowhere else in the spec"
    # and the line stays in the part's own size
    assert named("ord-P2") == "Named in: nowhere else in the spec"


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_several_ids_are_answered_in_the_order_asked_each_as_it_would_be_alone(tmp_path, capsys):
    """`spe6-3-1-sr9` — set apart by a rule."""
    spec = _corpus(tmp_path)
    alone = {i: _show(capsys, spec, i)[1] for i in ("ord-P1", "ord1", "ord2-ur1")}
    code, out, _ = _show(capsys, spec, "ord-P1", "ord1", "ord2-ur1")
    assert code == 0
    assert out == "\n---\n\n".join(alone[i] for i in ("ord-P1", "ord1", "ord2-ur1"))


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_an_id_that_names_nothing_is_said_in_its_place_and_stops_nobody(tmp_path, capsys):
    """`spe6-3-1-sr9`."""
    code, out, err = _show(capsys, _corpus(tmp_path), "ord1", "ord9", "ord2")
    assert code == 1
    parts = out.split("\n---\n\n")
    assert [p.splitlines()[0].split(" ·")[0] for p in parts] == ["ord1", "ord9", "ord2"]
    assert "no step, requirement, unknown, decision, parameter or chapter named ord9" in parts[1]
    assert "ord9" not in err


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_several_ids_read_the_spec_once(tmp_path, capsys, monkeypatch):
    """`spe6-3-1-nfr2` — counted, so it holds on any machine; the time it saves is measured by
    `test_show_speed.py`, which runs only with `--slow`."""
    from goldspec import show as module

    built = []
    real = module._Corpus
    monkeypatch.setattr(module, "_Corpus", lambda *a: built.append(1) or real(*a))
    _show(capsys, _corpus(tmp_path), "ord1", "ord2", "ord3", "ord1-ur1", "ord-P1")
    assert len(built) == 1


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_the_show_tool_takes_several_ids(monkeypatch, capsys, tmp_path):
    """`spe6-3-1-sr9` — the same parts the command prints."""
    spec = _corpus(tmp_path)
    answers = _serve(monkeypatch, _call(1, "show", {"ids": ["ord1", "ord9", "ord2"],
                                                    "spec": str(spec)}))
    handed = "\n".join(i["text"] for i in answers[1]["result"]["content"])
    monkeypatch.undo()
    capsys.readouterr()
    _, printed, _ = _show(capsys, spec, "ord1", "ord9", "ord2")
    assert handed.rstrip() == printed.rstrip()
    assert answers[1]["result"]["isError"] is False, "the parts that were found are a result"
