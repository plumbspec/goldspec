"""An author writing through an agent has the gates as a tool (`spe5-ur08`, `spe5-sr11`,
`spe5-sr12`).

Driven through ``goldspec.cli:main``, the declared entry point, in-process: the protocol's streams
are handed in as the process's own ``sys.stdin`` and ``sys.stdout``, which is how a client meets
them. One case runs the server as a separate process, because what it checks — that nothing but
protocol reaches the real stdout — is a property of file descriptors, not of Python objects.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from goldspec import cli

REPO = Path(__file__).resolve().parent.parent

MODERN = "2026-07-28"
LEGACY = "2025-06-18"


def _request(rid, method, params=None, version=MODERN):
    merged = dict(params or {})
    if version:
        merged["_meta"] = {"io.modelcontextprotocol/protocolVersion": version}
    return {"jsonrpc": "2.0", "id": rid, "method": method, "params": merged}


def _serve(monkeypatch, *messages) -> dict:
    stdin = io.TextIOWrapper(io.BytesIO(
        "".join(m if isinstance(m, str) else json.dumps(m) + "\n" for m in messages).encode()))
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, write_through=True))
    assert cli.main(["--mcp"]) == 0
    answers = [json.loads(line) for line in raw.getvalue().decode().splitlines()]
    return {answer.get("id"): answer for answer in answers}


def _text(answer) -> str:
    return "\n".join(item["text"] for item in answer["result"]["content"])


@pytest.mark.proves("spe5", depth="wiring")
def test_a_client_of_either_era_is_served(monkeypatch):
    """The open standard as clients in use speak it: the current revision, stateless with its
    version on every request, and the handshake the earlier revisions open with."""
    answers = _serve(monkeypatch, _request(1, "server/discover"), _request(2, "tools/list"))
    assert MODERN in answers[1]["result"]["supportedVersions"]
    assert answers[1]["result"]["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "goldspec"
    assert [t["name"] for t in answers[2]["result"]["tools"]] == ["chapters", "show", "gates", "list-nodes", "size", "validate", "diagram"]
    assert all("Writes nothing" in t["description"] for t in answers[2]["result"]["tools"])

    answers = _serve(monkeypatch,
                     {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                      "params": {"protocolVersion": LEGACY, "capabilities": {},
                                 "clientInfo": {"name": "a-client", "version": "1"}}},
                     {"jsonrpc": "2.0", "method": "notifications/initialized"},
                     {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert answers[1]["result"]["protocolVersion"] == LEGACY
    assert [t["name"] for t in answers[2]["result"]["tools"]] == ["chapters", "show", "gates", "list-nodes", "size", "validate", "diagram"]

    refused = _serve(monkeypatch, _request(1, "tools/list", version="1900-01-01"))[1]["error"]
    assert refused["code"] == -32022 and MODERN in refused["data"]["supported"]


@pytest.mark.proves("spe5", depth="wiring")
def test_the_gates_tool_hands_back_what_the_command_prints(monkeypatch, capsys, tmp_path):
    """`spe5-sr11`: the faults an agent is handed are the ones the command prints, derived once —
    and a spec with faults is a result to act on, not an error."""
    empty = tmp_path / "spec"
    empty.mkdir()
    answers = _serve(monkeypatch, _request(1, "tools/call",
                                           {"name": "gates", "arguments": {"spec": str(empty)}}))
    handed = _text(answers[1])
    assert answers[1]["result"]["isError"] is False
    assert "declares no subjects at all" in handed and "1 fault(s)" in handed
    assert "What the run read" in handed and "0 subject(s) declared" in handed

    monkeypatch.undo()
    capsys.readouterr()
    assert cli.main([str(empty)]) == 1
    printed = capsys.readouterr().out
    assert handed.startswith(printed.rstrip()), "the faults first, exactly as printed"


@pytest.mark.proves("spe5", depth="wiring")
def test_this_repositorys_own_spec_reads_clean_through_the_tool(monkeypatch):
    monkeypatch.chdir(REPO)
    answers = _serve(monkeypatch, _request(1, "tools/call", {"name": "gates", "arguments": {}}))
    assert answers[1]["result"]["isError"] is False
    assert _text(answers[1]).startswith("0 fault(s) in spec"), _text(answers[1])[:500]


@pytest.mark.proves("spe5", depth="wiring")
def test_a_call_that_cannot_run_is_a_result_naming_why(monkeypatch, tmp_path):
    answers = _serve(monkeypatch,
                     _request(1, "tools/call", {"name": "gates",
                                                "arguments": {"spec": str(tmp_path / "absent")}}),
                     _request(2, "tools/call", {"name": "gates", "arguments": {"siblings": "x"}}),
                     _request(3, "tools/call", {"name": "no-such-tool", "arguments": {}}))
    assert answers[1]["result"]["isError"] is True and "no spec directory" in _text(answers[1])
    assert answers[2]["result"]["isError"] is True and "siblings" in _text(answers[2])
    assert answers[3]["error"]["code"] == -32602


WRITES_PAST_PYTHON = '''
import os, subprocess, sys
from goldspec import mcpwire

def noisy(arguments):
    os.write(1, b"written straight to descriptor 1\\n")
    subprocess.run([sys.executable, "-c", "print('printed by a child that inherited stdout')"])
    return "the result", False

raise SystemExit(mcpwire.stdio([mcpwire.Tool("noisy", "noisy", "writes everywhere", {}, [], noisy)],
                           name="t", version="0", instructions=""))
'''


@pytest.mark.proves("spe5", depth="smoke")
def test_a_write_past_python_lands_on_stderr_and_never_on_the_protocol(tmp_path):
    script = tmp_path / "noisy_server.py"
    script.write_text(WRITES_PAST_PYTHON)
    done = subprocess.run([sys.executable, str(script)], cwd=tmp_path,
                          env={**os.environ, "PYTHONPATH": str(REPO / "src")},
                          input=json.dumps(_request(1, "tools/call",
                                                    {"name": "noisy", "arguments": {}})) + "\n",
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert len(lines) == 1 and "the result" in lines[0], done.stdout
    assert "descriptor 1" in done.stderr and "inherited stdout" in done.stderr, done.stderr


@pytest.mark.proves("spe5", depth="unit")
def test_calls_sent_before_the_last_is_answered_run_in_the_order_sent():
    """A client may send its next call before the last is answered. A call that reads what an
    earlier one did — a story after the board that made it — must run after it, however long the
    earlier one takes. Forty calls wait behind a slow one, which is where a lock alone gives no
    order: the board caught a story answered before the board that made it."""
    import time

    from goldspec import mcpwire

    ran: list[int] = []

    def slow(arguments):
        time.sleep(0.3)
        ran.append(0)
        return "first", False

    def quick(arguments):
        ran.append(int(arguments["n"]))
        return str(len(ran)), False

    tools = [mcpwire.Tool("slow", "slow", "", {}, [], slow),
             mcpwire.Tool("quick", "quick", "", {"n": {"type": "string"}}, ["n"], quick)]
    sent = [_request(0, "tools/call", {"name": "slow", "arguments": {}})] + [
        _request(n, "tools/call", {"name": "quick", "arguments": {"n": str(n)}}) for n in range(1, 41)]
    reader = io.BytesIO("".join(json.dumps(m) + "\n" for m in sent).encode())
    writer = io.BytesIO()
    mcpwire.serve(tools, reader, writer, name="t", version="0", instructions="")
    assert ran == [0, *range(1, 41)], ran


@pytest.mark.proves("spe5", depth="unit")
def test_every_argument_of_every_tool_says_it_may_be_left_out(monkeypatch):
    """`spe5-sr12`: the common call passes nothing, so each optional argument opens by telling the
    model to leave it out and says what is checked without it."""
    for tool in _serve(monkeypatch, _request(1, "tools/list"))[1]["result"]["tools"]:
        assert tool["inputSchema"].get("required", []) == [], tool["name"]
        for name, argument in tool["inputSchema"]["properties"].items():
            assert argument["description"].startswith("omit"), (tool["name"], name)


@pytest.mark.proves("spe1-1", depth="wiring")
def test_an_agent_is_handed_the_chapters_in_reading_order(monkeypatch, tmp_path):
    """`spe1-1-ur2` — the agent asks for the chapters with nothing, and is handed the order the
    command prints, derived once."""
    from goldspec.conventions import conventions_for
    from goldspec.specgate import render_reading_order

    from test_cli import _write, one_tree

    spec = _write(tmp_path, one_tree())
    monkeypatch.chdir(tmp_path)
    answer = _serve(monkeypatch, _request(1, "tools/call", {"name": "chapters", "arguments": {}}))[1]
    assert answer["result"]["isError"] is False
    assert _text(answer).strip() == render_reading_order(spec, conventions_for(spec)).strip()
    assert _text(answer).index("ord-take-an-order.md") < _text(answer).index("ord2-charge-it.md")


@pytest.mark.proves("spe1-1", depth="wiring")
def test_an_agent_in_the_spec_folder_itself_is_served_it(monkeypatch, tmp_path):
    """`spe1-1-ur4`, `spe5-sr14` — the open folder is the spec, among others that are not."""
    from test_cli import _write, one_tree

    spec = _write(tmp_path / "app", one_tree())
    notes = tmp_path / "notes"
    notes.mkdir()
    monkeypatch.chdir(tmp_path)
    answers = _serve(monkeypatch, *_initialize(), _call(1, "gates"), _roots(1, notes, spec),
                     _call(2, "chapters"))
    gates, chapters = _text(answers[1]), _text(answers[2])
    assert f"Serving {spec}" in gates and "2 of 2 chapter(s)" in gates, gates
    assert "ord-take-an-order.md" in chapters and answers[2]["result"]["isError"] is False, chapters


@pytest.mark.proves("spe1-1", depth="wiring")
def test_an_agent_asking_where_nothing_is_marked_is_told_how_to_name_it(monkeypatch, tmp_path):
    """`spe1-1-sr3` — the refusal an agent reads names the argument it has, not only a flag."""
    (tmp_path / "spec").mkdir()
    monkeypatch.chdir(tmp_path)
    answer = _serve(monkeypatch, _request(1, "tools/call",
                                          {"name": "chapters", "arguments": {}}))[1]
    assert answer["result"]["isError"] is True
    assert "goldspec.toml" in _text(answer) and "`spec`" in _text(answer), _text(answer)


# ----------------------------------------------------------------------------------------------
# The folder the client has open (`spe5-ur08`, `spe5-sr13`, `spe5-sr14`)


def _served(*messages) -> list[dict]:
    """Everything the server writes for ``messages``, in order: answers and its own requests."""
    from goldspec import mcpwire

    where = mcpwire.Tool("where", "where", "", {}, [], lambda arguments: (os.getcwd(), False))
    reader = io.BytesIO("".join(json.dumps(m) + "\n" for m in messages).encode())
    writer = io.BytesIO()
    mcpwire.serve([where], reader, writer, name="t", version="0", instructions="", marker="spec")
    return [json.loads(line) for line in writer.getvalue().decode().splitlines()]


def _initialize(roots=True):
    capabilities = {"roots": {"listChanged": True}} if roots else {}
    return [{"jsonrpc": "2.0", "id": "i", "method": "initialize",
             "params": {"protocolVersion": LEGACY, "capabilities": capabilities,
                        "clientInfo": {"name": "a-client", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"}]


def _call(rid, name="where", arguments=None, **params):
    return {"jsonrpc": "2.0", "id": rid, "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}, **params}}


def _roots(rid, *folders):
    """The client's answer to the server's ``rid``-th `roots/list`, ids as the server numbers them."""
    return {"jsonrpc": "2.0", "id": f"roots-{rid}",
            "result": {"roots": [{"uri": Path(f).as_uri(), "name": Path(f).name} for f in folders]}}


def _answer(sent, rid):
    return next(m for m in sent if m.get("id") == rid and "result" in m)


@pytest.mark.proves("spe5", depth="unit")
def test_a_handshake_client_that_declares_roots_is_served_its_open_folder(tmp_path):
    """`spe5-sr13`: asked for when a call needs it, held while nothing changes, and asked for again
    after the client says the roots changed — a call sent after the change sees it."""
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir(), second.mkdir()
    sent = _served(*_initialize(),
                   _call(1), _roots(1, first),
                   _call(2),
                   {"jsonrpc": "2.0", "method": "notifications/roots/list_changed"},
                   _call(3), _roots(2, second))
    asked = [m for m in sent if m.get("method") == "roots/list"]
    assert [m["id"] for m in asked] == ["roots-1", "roots-2"], sent
    assert _text(_answer(sent, 1)) == str(first)
    assert _text(_answer(sent, 2)) == str(first), "nothing changed, so nothing was asked again"
    assert _text(_answer(sent, 3)) == str(second)
    assert os.getcwd() != str(second), "the server's own folder is put back after the call"


@pytest.mark.proves("spe5", depth="unit")
def test_a_current_revision_client_is_asked_for_its_roots_inside_the_call(tmp_path):
    """`spe5-sr13`: the current revision has no server-sent request; the call is answered as
    needing input, naming `roots/list`, and the client's retry carries the roots."""
    folder = tmp_path / "open"
    folder.mkdir()
    declares = {"_meta": {"io.modelcontextprotocol/protocolVersion": MODERN,
                          "io.modelcontextprotocol/clientCapabilities": {"roots": {}}}}
    sent = _served(_call(1, **declares),
                   _call(2, **declares, inputResponses={
                       "roots": {"roots": [{"uri": folder.as_uri()}]}}))
    needs = _answer(sent, 1)["result"]
    assert needs["resultType"] == "input_required", needs
    assert needs["inputRequests"] == {"roots": {"method": "roots/list"}}
    done = _answer(sent, 2)
    assert done["result"]["resultType"] == "complete" and _text(done) == str(folder)


@pytest.mark.proves("spe5", depth="unit")
def test_among_several_roots_the_one_holding_a_spec_is_served_and_named(tmp_path):
    """`spe5-sr14`: the first root holding a `spec` directory, or the first when none does; either
    way the result says which folder it served and why."""
    notes, app, other = tmp_path / "notes", tmp_path / "app", tmp_path / "other"
    for folder in (notes, app, other):
        folder.mkdir()
    (app / "spec").mkdir()
    sent = _served(*_initialize(), _call(1), _roots(1, notes, app, other))
    told = _text(_answer(sent, 1)).splitlines()
    assert told[-1] == str(app), told
    assert str(app) in told[0] and "spec" in told[0] and "3" in told[0], told

    (app / "spec").rmdir()
    sent = _served(*_initialize(), _call(1), _roots(1, notes, app, other))
    told = _text(_answer(sent, 1)).splitlines()
    assert told[-1] == str(notes) and str(notes) in told[0], told


@pytest.mark.proves("spe5", depth="unit")
def test_a_client_that_names_no_folder_is_served_the_one_the_server_started_in(tmp_path, monkeypatch):
    """`spe5-sr13`: no roots declared, roots refused, an empty list, or a client gone before it
    answered — each serves the folder the server was started in, as before roots were asked."""
    monkeypatch.chdir(tmp_path)
    here = str(tmp_path)
    no_roots = _served(*_initialize(roots=False), _call(1))
    assert not [m for m in no_roots if m.get("method") == "roots/list"], "nothing undeclared is asked"
    assert _text(_answer(no_roots, 1)) == here
    refused = _served(*_initialize(), _call(1),
                      {"jsonrpc": "2.0", "id": "roots-1",
                       "error": {"code": -32601, "message": "Method not found"}})
    assert _text(_answer(refused, 1)) == here
    assert _text(_answer(_served(*_initialize(), _call(1), _roots(1)), 1)) == here
    assert _text(_answer(_served(*_initialize(), _call(1)), 1)) == here, "the client closed"
    modern = _served(_call(1, _meta={"io.modelcontextprotocol/protocolVersion": MODERN}))
    assert _answer(modern, 1)["result"]["resultType"] == "complete", "no roots declared, none asked"


@pytest.mark.proves("spe5", depth="wiring")
def test_the_gates_check_the_spec_of_the_folder_the_client_has_open(monkeypatch, tmp_path):
    """`spe5-ur08`: a client that starts its servers with no project folder still has its project's
    spec gated, and no path was typed for it."""
    monkeypatch.chdir(tmp_path)
    answers = _serve(monkeypatch, *_initialize(), _call(1, "gates"), _roots(1, tmp_path, REPO))
    told = _text(answers[1])
    assert answers[1]["result"]["isError"] is False, told
    assert f"Serving {REPO}" in told.splitlines()[0], told[:300]
    assert told.splitlines()[1].startswith("0 fault(s) in spec"), told[:500]


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_list_nodes_tool_lists_nodes_through_mcp(monkeypatch):
    monkeypatch.chdir(REPO)
    answers = _serve(monkeypatch, _request(1, "tools/call", {"name": "list-nodes", "arguments": {}}))
    assert answers[1]["result"]["isError"] is False
    handed = _text(answers[1])
    import json
    data = json.loads(handed)
    assert "nodes" in data
    assert len(data["nodes"]) > 0


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_size_tool_returns_node_facts_through_mcp(monkeypatch):
    monkeypatch.chdir(REPO)
    answers = _serve(monkeypatch, _request(1, "tools/call", {"name": "size", "arguments": {"id": "spe6-3-1"}}))
    assert answers[1]["result"]["isError"] is False
    handed = _text(answers[1])
    import json
    data = json.loads(handed)
    assert "id" in data and "title" in data and "tokens" in data and "requirements" in data and "story_words" in data
    assert "complexity" not in data, "goldspec hands back facts, not a sizing verdict"
    assert data["id"] == "spe6-3-1"


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_validate_tool_returns_pass_for_clean_node_through_mcp(monkeypatch):
    monkeypatch.chdir(REPO)
    answers = _serve(monkeypatch, _request(1, "tools/call", {"name": "validate", "arguments": {"id": "spe6-3-1"}}))
    assert answers[1]["result"]["isError"] is False
    handed = _text(answers[1])
    import json
    data = json.loads(handed)
    assert data["id"] == "spe6-3-1"
    assert data["ok"] is True
    assert data["faults"] == []


@pytest.mark.proves("spe6-3-1", depth="wiring")
def test_diagram_tool_returns_mermaid_diagram_through_mcp(monkeypatch):
    monkeypatch.chdir(REPO)
    answers = _serve(monkeypatch, _request(1, "tools/call", {"name": "diagram", "arguments": {"id": "spe6-3-1"}}))
    assert answers[1]["result"]["isError"] is False
    handed = _text(answers[1])
    import json
    data = json.loads(handed)
    assert data["node_id"] == "spe6-3-1"
    assert data["chapter"] == "spe6-3-answer-an-audience.md"
    assert "flowchart" in data["diagram"] or "classDef" in data["diagram"]
