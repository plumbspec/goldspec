"""An author writing through an agent has the gates as a tool (`spe5-ur8`, `spe5-sr11`,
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
    assert [t["name"] for t in answers[2]["result"]["tools"]] == ["chapters", "gates"]
    assert all("Writes nothing" in t["description"] for t in answers[2]["result"]["tools"])

    answers = _serve(monkeypatch,
                     {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                      "params": {"protocolVersion": LEGACY, "capabilities": {},
                                 "clientInfo": {"name": "a-client", "version": "1"}}},
                     {"jsonrpc": "2.0", "method": "notifications/initialized"},
                     {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert answers[1]["result"]["protocolVersion"] == LEGACY
    assert [t["name"] for t in answers[2]["result"]["tools"]] == ["chapters", "gates"]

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
from goldspec import mcp

def noisy(arguments):
    os.write(1, b"written straight to descriptor 1\\n")
    subprocess.run([sys.executable, "-c", "print('printed by a child that inherited stdout')"])
    return "the result", False

raise SystemExit(mcp.stdio([mcp.Tool("noisy", "noisy", "writes everywhere", {}, [], noisy)],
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

    from goldspec import mcp

    ran: list[int] = []

    def slow(arguments):
        time.sleep(0.3)
        ran.append(0)
        return "first", False

    def quick(arguments):
        ran.append(int(arguments["n"]))
        return str(len(ran)), False

    tools = [mcp.Tool("slow", "slow", "", {}, [], slow),
             mcp.Tool("quick", "quick", "", {"n": {"type": "string"}}, ["n"], quick)]
    sent = [_request(0, "tools/call", {"name": "slow", "arguments": {}})] + [
        _request(n, "tools/call", {"name": "quick", "arguments": {"n": str(n)}}) for n in range(1, 41)]
    reader = io.BytesIO("".join(json.dumps(m) + "\n" for m in sent).encode())
    writer = io.BytesIO()
    mcp.serve(tools, reader, writer, name="t", version="0", instructions="")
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
