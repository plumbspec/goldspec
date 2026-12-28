"""``goldspec --mcp`` — the gates, served to an agent over the Model Context Protocol (`spe5-ur08`).

**An open standard, and no client named.** Whatever agent an author writes through, on a model
they run themselves or one they reach, speaks the protocol; nothing here knows or prefers which.
Both eras of it are served from one process, as the protocol's own compatibility rules describe:
the current revision is stateless, every request carrying its version in ``_meta``, and the
earlier revisions open with an ``initialize`` handshake that clients in use still send.

**The tool is the command** (`spe5-sr11`). ``gates`` is ``goldspec`` called in this process, and
hands back exactly what it prints: the faults and their count, then what the run read. A fault is
derived once, so an agent and an author are never told different things.

**The folder the client has open is served** (`spe5-ur08`, `spe5-sr13`, `spe5-sr14`). A client that declares roots
is asked for them — in the handshake era by a ``roots/list`` this server sends when a call needs
them, held until the client says they changed; in the current revision inside the call itself, as
its multi-round-trip requests are — and each call runs in the folder chosen, so the tool reads what
it would had it been started there. A client that names none is served the folder the server
started in.

**stdout is the protocol's alone.** Where stdout is a real descriptor, the protocol takes a private
copy of it and descriptor 1 is pointed at stderr, so anything else written lands where a client
logs it.

Written on the standard library, so it runs on goldspec's floor. The protocol layer is the same
text plumb serves its board with; the two products share no code, so each carries its own copy.
"""

from __future__ import annotations

import io
import json
import os
import queue
import sys
import threading
from pathlib import Path
from typing import Any, BinaryIO, Callable
from urllib.parse import urlparse
from urllib.request import url2pathname

from goldspec import __version__

#: The revisions served. The current one first; the handshake revisions after it, newest first,
#: so a handshake asking for one we do not speak is offered the newest we do.
MODERN = ("2026-07-28",)
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
VERSION_KEY = "io.modelcontextprotocol/protocolVersion"

PARSE_ERROR, INVALID_REQUEST, NO_SUCH_METHOD, INVALID_PARAMS = -32700, -32600, -32601, -32602
UNSUPPORTED_VERSION = -32022
CAPABILITIES_KEY = "io.modelcontextprotocol/clientCapabilities"

#: How long a call waits for a handshake-era client to answer ``roots/list`` — long enough for a
#: client to ask its user before it shares a folder — before the server's own folder is served.
ROOTS_WAIT = 60.0

INSTRUCTIONS = (
    "goldspec checks a written specification against its method's gates. Call `chapters` first, "
    "and read the spec in the order it returns, the main flow first; to read one part and not a "
    "whole chapter, call `show` with a step, a requirement or a chapter's file name. Call `gates` after "
    "writing or changing a spec chapter, before writing the tests that cite it: it returns every "
    "fault with the file, the id and what to do about it, then what the run read. Faults are a "
    "result, not an error; fix them and call it again until it reports 0. When the result names a "
    "next step, that is the command to run next; tests that cite the spec are run and proven with "
    "plumb's `board`, not with the test runner alone.")


class Tool:
    """One verb as the protocol lists it, and the function that answers a call to it."""

    def __init__(self, name: str, title: str, description: str, properties: dict,
                 required: list[str], run: Callable[[dict], tuple[str, bool]]):
        self.name, self.title, self.description = name, title, description
        self.properties, self.required, self.run = properties, required, run

    def listed(self) -> dict:
        return {"name": self.name, "title": self.title, "description": self.description,
                "inputSchema": {"type": "object", "properties": self.properties,
                                "required": self.required, "additionalProperties": False}}

    def refused(self, arguments: Any) -> str | None:
        """What is wrong with the arguments, said so a model can correct the call — or nothing."""
        if not isinstance(arguments, dict):
            return "arguments must be an object"
        for name in self.required:
            if name not in arguments:
                return f"`{name}` is required"
        for name, value in arguments.items():
            declared = self.properties.get(name)
            if declared is None:
                return f"`{name}` is not an argument of {self.name}; it takes {', '.join(self.properties)}"
            kind = declared["type"]
            if kind == "string" and not isinstance(value, str):
                return f"`{name}` must be a string"
            if kind == "boolean" and not isinstance(value, bool):
                return f"`{name}` must be true or false"
            if kind == "array" and not (isinstance(value, list)
                                        and all(isinstance(v, str) for v in value)):
                return f"`{name}` must be a list of strings"
        return None


def _folders(roots: Any) -> list[Path]:
    """The folders a ``roots/list`` result names that exist here; anything else is passed over."""
    found = []
    for root in roots if isinstance(roots, list) else []:
        uri = root.get("uri") if isinstance(root, dict) else None
        parsed = urlparse(uri) if isinstance(uri, str) else None
        if parsed is None or parsed.scheme != "file":
            continue
        folder = Path(url2pathname(parsed.path))
        if folder.is_dir():
            found.append(folder)
    return found


def _choose(folders: list[Path], marker: str,
            holds: Callable[[Path], bool] | None = None) -> tuple[Path | None, str]:
    """The folder to serve, and — when the client has more than one open — a line saying why."""
    if len(folders) < 2:
        return (folders[0] if folders else None), ""
    holds = holds or (lambda folder: (folder / marker).exists())
    holding = [folder for folder in folders if holds(folder)]
    chosen = holding[0] if holding else folders[0]
    why = (f"the first holding {marker}" if holding else f"none holds {marker}, so the first")
    return chosen, f"Serving {chosen}: {why} of the {len(folders)} folders the client has open."


def serve(tools: list[Tool], reader: BinaryIO, writer: BinaryIO, *, name: str, version: str,
          instructions: str, marker: str = "",
          holds: Callable[[Path], bool] | None = None) -> None:
    """Answer requests from ``reader`` on ``writer`` until the client closes its end.

    Tool calls run on one worker, in the order they arrived, so a ping is still answered while a
    suite runs and a call sent after another sees what the first one did — a client may send its
    next call before the last is answered. One at a time, too, because a board is a whole suite.
    A client's word that its roots changed joins the same queue, so it lands between the calls it
    was sent between. ``marker`` is what the tools' common call reads in a project, by which one
    root is chosen among several, and ``holds`` says whether a root has it where a path of that
    name is not the whole test.
    """
    by_name = {tool.name: tool for tool in tools}
    out = threading.Lock()
    calls: "queue.Queue[tuple | None]" = queue.Queue()
    handshake: list[str] = []  # the legacy revision an `initialize` chose, once one has
    declared: list[bool] = []  # whether that `initialize` declared the roots capability
    held: list[list] = []  # the roots a handshake-era client last named, until it says they changed
    replies: dict = {}  # answers to this server's own requests, by id
    replied = threading.Condition()
    closed: list[bool] = []
    numbered = [0]

    def send(message: dict) -> None:
        line = json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n"
        with out:
            writer.write(line.encode("utf-8"))
            writer.flush()

    def answer(rid, result: dict, modern: bool) -> None:
        send({"jsonrpc": "2.0", "id": rid,
              "result": {"resultType": "complete", **result} if modern else result})

    def fail(rid, code: int, message: str, data: Any = None) -> None:
        error = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        send({"jsonrpc": "2.0", "id": rid, "error": error})

    def ask_for_roots() -> list:
        """A handshake-era client's roots: what it last named, or asked for now and held."""
        if held:
            return held[0]
        numbered[0] += 1
        rid = f"roots-{numbered[0]}"
        send({"jsonrpc": "2.0", "id": rid, "method": "roots/list"})
        with replied:
            replied.wait_for(lambda: rid in replies or bool(closed), timeout=ROOTS_WAIT)
            reply = replies.pop(rid, None)
        result = reply.get("result") if isinstance(reply, dict) else None
        roots = result.get("roots") if isinstance(result, dict) else None
        held[:] = [roots if isinstance(roots, list) else []]
        return held[0]

    def call(rid, params: dict, modern: bool) -> None:
        tool = by_name.get(params.get("name"))
        if tool is None:
            fail(rid, INVALID_PARAMS, f"Unknown tool: {params.get('name')}; this server has "
                                      f"{', '.join(by_name)}")
            return
        arguments = params.get("arguments") or {}
        refused = tool.refused(arguments)
        if refused:
            answer(rid, {"content": [{"type": "text", "text": refused}], "isError": True}, modern)
            return
        roots: Any = []
        if modern:
            meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
            capabilities = meta.get(CAPABILITIES_KEY)
            if isinstance(capabilities, dict) and "roots" in capabilities:
                given = params.get("inputResponses")
                if not isinstance(given, dict) or "roots" not in given:
                    send({"jsonrpc": "2.0", "id": rid,
                          "result": {"resultType": "input_required",
                                     "inputRequests": {"roots": {"method": "roots/list"}}}})
                    return
                roots = given["roots"].get("roots") if isinstance(given["roots"], dict) else []
        elif declared:
            roots = ask_for_roots()
        folder, why = _choose(_folders(roots), marker, holds)
        started = os.getcwd()
        try:
            if folder is not None:
                os.chdir(folder)
            text, is_error = tool.run(arguments)
        except Exception as broke:  # a defect of ours, said as one rather than dropped
            text, is_error = f"{tool.name} failed inside {name}: {type(broke).__name__}: {broke}", True
        finally:
            os.chdir(started)
        if why:
            text = f"{why}\n{text}"
        answer(rid, {"content": [{"type": "text", "text": text}], "isError": is_error}, modern)

    def work() -> None:
        while True:
            taken = calls.get()
            if taken is None:
                return
            if taken == ("roots changed",):
                held.clear()
                continue
            call(*taken)

    worker = threading.Thread(target=work, daemon=True)
    worker.start()

    for raw in reader:
        line = raw.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            fail(None, PARSE_ERROR, "Parse error: each line must be one JSON-RPC message")
            continue
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            fail(message.get("id") if isinstance(message, dict) else None, INVALID_REQUEST,
                 "Invalid request: expected one JSON-RPC 2.0 object")
            continue
        method = message.get("method")
        if method is None and "id" in message:
            with replied:  # an answer to this server's own request
                replies[message["id"]] = message
                replied.notify_all()
            continue
        if method == "notifications/roots/list_changed":
            calls.put(("roots changed",))
            continue
        if not isinstance(method, str) or "id" not in message:
            continue  # a notification no answer is owed for
        rid = message["id"]
        params = message.get("params") if isinstance(message.get("params"), dict) else {}

        if method == "initialize":
            asked = params.get("protocolVersion")
            chosen = asked if asked in LEGACY else LEGACY[0]
            handshake[:] = [chosen]
            capabilities = params.get("capabilities")
            declared[:] = [True] if isinstance(capabilities, dict) and isinstance(
                capabilities.get("roots"), dict) else []
            answer(rid, {"protocolVersion": chosen,
                         "capabilities": {"tools": {"listChanged": False}},
                         "serverInfo": {"name": name, "version": version},
                         "instructions": instructions}, False)
            continue

        requested = (params.get("_meta") or {}).get(VERSION_KEY) \
            if isinstance(params.get("_meta"), dict) else None
        if requested is None and handshake:
            modern = False
        elif requested in MODERN:
            modern = True
        else:
            fail(rid, UNSUPPORTED_VERSION, "Unsupported protocol version",
                 {"supported": [*MODERN, *LEGACY], "requested": requested})
            continue

        if method == "server/discover":
            answer(rid, {"supportedVersions": [*MODERN, *LEGACY],
                         "capabilities": {"tools": {"listChanged": False}},
                         "_meta": {"io.modelcontextprotocol/serverInfo":
                                   {"name": name, "version": version}},
                         "instructions": instructions}, modern)
        elif method == "ping":
            answer(rid, {}, modern)
        elif method == "tools/list":
            answer(rid, {"tools": [tool.listed() for tool in tools]}, modern)
        elif method == "tools/call":
            calls.put((rid, params, modern))
        else:
            fail(rid, NO_SUCH_METHOD, f"Method not found: {method}")

    with replied:  # nothing more will be answered: a call waiting on the client stops waiting
        closed.append(True)
        replied.notify_all()
    calls.put(None)  # the client closed its end: finish what it asked for, then stop
    worker.join()


def stdio(tools: list[Tool], **identity) -> int:
    """Serve on this process's stdin and stdout, keeping stdout for the protocol alone."""
    sys.stdout.flush()
    try:
        descriptor = sys.stdout.fileno()
    except (AttributeError, OSError, io.UnsupportedOperation):
        descriptor = None
    if descriptor is None:
        # Not a descriptor — a stream handed in whole. Nothing else can write to it but Python.
        writer = sys.stdout.buffer
    else:
        writer = os.fdopen(os.dup(descriptor), "wb", buffering=0)
        os.dup2(sys.stderr.fileno(), descriptor)
    serve(tools, sys.stdin.buffer, writer, **identity)
    return 0


# ----------------------------------------------------------------------------------------------
# goldspec's own tool


def _project(arguments: dict, **how):
    """The project a call is about: the one named by ``spec``, or the one this process stands in."""
    from goldspec.project import Project

    return Project.locate(arguments.get("spec"), **how)


def _cannot(arguments: dict, why: Exception) -> str:
    """Why a project could not be found, as a sentence an agent can act on."""
    from goldspec.conventions import CONFIG_NAME
    from goldspec.project import NoSpecFound

    if isinstance(why, NoSpecFound):
        return (f"no {CONFIG_NAME} in {why.here} or {why.beneath}, and no spec directory there")
    return str(why)


def _holds_spec(folder: Path) -> bool:
    """Whether the command, run in ``folder``, would find a spec there (`spe5-sr14`)."""
    from goldspec.project import Project

    return Project.holds(folder)


def _gates(arguments: dict) -> tuple[str, bool]:
    from goldspec.conventions import ConfigError
    from goldspec.project import NoSpecFound, SpecNotThere

    try:
        project = _project(arguments, siblings=arguments.get("siblings", []))
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        named = arguments.get("spec", "this project's spec")
        return f"goldspec could not check {named}: {_cannot(arguments, cannot)}", True
    checked = project.check()
    read = "\n".join(f"goldspec: {note}" for note in checked.notes() if note.strip())
    return "\n".join(checked.lines()) + f"\n\nWhat the run read, and saw:\n{read}", False


def _show(arguments: dict) -> tuple[str, bool]:
    from goldspec.conventions import ConfigError
    from goldspec.project import NoSpecFound, SpecNotThere
    from goldspec.show import nothing_named

    asked = [arguments["id"]] if arguments.get("id") else []
    ids = [*asked, *arguments.get("ids", [])]
    try:
        project = _project(arguments, typed=False)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        return _cannot(arguments, cannot), True
    shown = project.show(ids)
    if shown.text:
        # Several ids and one named nothing: the others were answered, and the one that was not is said
        # in its place, so what was found is a result and not an error.
        return shown.text.rstrip(), False
    if shown.missing:
        return f"goldspec: {nothing_named(shown.missing[0])}", True
    return "", False


def _chapters(arguments: dict) -> tuple[str, bool]:
    from goldspec.conventions import ConfigError
    from goldspec.project import NoSpecFound, SpecNotThere

    try:
        # As `goldspec --tree` does: only a check falls back to a `spec/` holding no conventions file.
        project = _project(arguments, guess=False)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        how = "" if "spec" in arguments else " Call again with `spec` naming the directory."
        return f"goldspec could not read {arguments.get('spec', 'this project')}: {_cannot(arguments, cannot)}{how}", True
    return project.tree().rstrip(), False


TOOLS = [
    Tool("chapters", "List the chapters in reading order",
         "This project's spec chapters in the order to read them: the main flow first, then each "
         "chapter beneath the step it expands, and any chapter nothing reaches last. Call it with "
         "no arguments before reading the spec, and read in this order, not by file name. To read "
         "one part of it, call `show`. Writes nothing.",
         {"spec": {"type": "string",
                   "description": "omit to list this project's spec; give a directory only to "
                                  "list a different one"}},
         [], _chapters),
    Tool("show", "Read one part of the spec",
         "One part, or several in one call, of this project's spec as compact plain text, so a chapter need not be read: a "
         "step by its id, a requirement or an unknown by its id, or a chapter by its file name "
         "for its step titles. A step comes with its story, what it takes and gives, its "
         "requirements and its neighbours. With no id, the chapters in reading order. Every part "
         "says the file and lines it was read from, says what it left out to stay small and the "
         "call that fetches it, and ends with what to ask next. Writes nothing.",
         {"ids": {"type": "array", "items": {"type": "string"},
                  "description": "omit unless several parts are wanted: each is answered in the "
                                 "order given, in one call, so the spec is read once"},
          "id": {"type": "string",
                 "description": "omit to list the chapters; otherwise a step, a requirement or "
                                "unknown, or a chapter file name"},
          "spec": {"type": "string",
                   "description": "omit to read this project's spec; give a directory only to "
                                  "read a different one"}},
         [], _show),
    Tool("gates", "Run the spec gates",
         "Run the method's gates over this project's spec; call it with no arguments. Returns "
         "every fault — the file, the id and what to do — and the count, then what the run read "
         "and observed. A spec with faults is a result, not an error: fix them and call again. "
         "Writes nothing; reads only the spec and the tests that cite it.",
         {"spec": {"type": "string",
                   "description": "omit to check this project's spec; give a directory only to "
                                  "check a different one"},
          "siblings": {"type": "array", "items": {"type": "string"},
                       "description": "omit unless this spec uses names another spec defines; "
                                      "then that spec's directories, read and not checked"}},
         [], _gates),
]


def main() -> int:
    return stdio(TOOLS, name="goldspec", version=__version__, instructions=INSTRUCTIONS,
                 marker="a spec", holds=_holds_spec)
