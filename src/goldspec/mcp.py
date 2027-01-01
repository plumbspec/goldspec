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

Written on the standard library, so it runs on goldspec's floor. The protocol layer is
:mod:`goldspec.mcpwire`, the same text plumb serves its board with; the two products share no code, so each
carries its own copy. What is here is goldspec's alone: what its tools say, and what each does.
"""

from __future__ import annotations

from pathlib import Path

from goldspec import __version__
from goldspec.api import (
    check_spec, show_spec, list_chapters, list_nodes, size, validate, mermaid,
    SpecNotFound, ConfigError,
)
from goldspec.mcpwire import Tool, stdio

INSTRUCTIONS = (
    "goldspec checks a written specification against its method's gates. Call `chapters` first, "
    "and read the spec in the order it returns, the main flow first; to read one part and not a "
    "whole chapter, call `show` with a step, a requirement, an information row, a glossary term or a chapter's file name. Call `gates` after "
    "writing or changing a spec chapter, before writing the tests that cite it: it returns every "
    "fault with the file, the id and what to do about it, then what the run read. Faults are a "
    "result, not an error; fix them and call it again until it reports 0. When the result names a "
    "next step, that is the command to run next; tests that cite the spec are run and proven with "
    "plumb's `board`, not with the test runner alone.")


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
    # Handle API layer's SpecNotFound which wraps the message
    msg = str(why)
    if CONFIG_NAME not in msg:
        msg = f"{CONFIG_NAME} — {msg}"
    return msg


def _holds_spec(folder: Path) -> bool:
    """Whether the command, run in ``folder``, would find a spec there (`spe5-sr14`)."""
    from goldspec.project import Project

    return Project.holds(folder)


def _gates(arguments: dict) -> tuple[str, bool]:
    from goldspec.conventions import ConfigError
    from goldspec.project import NoSpecFound, SpecNotThere

    try:
        result = check_spec(
            arguments.get("spec"),
            siblings=arguments.get("siblings", []),
        )
    except (SpecNotFound, ConfigError) as cannot:
        named = arguments.get("spec", "this project's spec")
        return f"goldspec could not check {named}: {_cannot(arguments, cannot)}", True
    read = "\n".join(f"goldspec: {note}" for note in result.notes if note.strip())
    return result.text + f"\n\nWhat the run read, and saw:\n{read}", False


def _show(arguments: dict) -> tuple[str, bool]:
    from goldspec.conventions import ConfigError
    from goldspec.project import NoSpecFound, SpecNotThere
    from goldspec.show import nothing_named

    asked = [arguments["id"]] if arguments.get("id") else []
    ids = [*asked, *arguments.get("ids", [])]

    try:
        result = show_spec(
            arguments.get("spec"),
            ids if ids else None,
        )
    except (SpecNotFound, ConfigError) as cannot:
        return _cannot(arguments, cannot), True
    shown = result.text
    if shown:
        # Several ids and one named nothing: the others were answered, and the one that was not is said
        # in its place, so what was found is a result and not an error.
        return shown.rstrip(), False
    if result.missing:
        return f"goldspec: {nothing_named(result.missing[0])}", True
    return "", False


def _chapters(arguments: dict) -> tuple[str, bool]:
    from goldspec.conventions import ConfigError
    from goldspec.project import NoSpecFound, SpecNotThere

    try:
        # As `goldspec --tree` does: only a check falls back to a `spec/` holding no conventions file.
        result = list_chapters(arguments.get("spec"))
    except (SpecNotFound, ConfigError) as cannot:
        how = "" if "spec" in arguments else " Call again with `spec` naming the directory."
        return f"goldspec could not read {arguments.get('spec', 'this project')}: {_cannot(arguments, cannot)}{how}", True
    return result.text.rstrip(), False


def _list_nodes(arguments: dict) -> tuple[str, bool]:
    from json import dumps
    try:
        result = list_nodes(arguments.get("spec"))
        return dumps(result.as_json(), indent=2), False
    except (SpecNotFound, ConfigError) as cannot:
        return _cannot(arguments, cannot), True
    except Exception as e:
        import traceback
        return f"goldspec: {traceback.format_exc()}", True


def _size(arguments: dict) -> tuple[str, bool]:
    from json import dumps
    try:
        node_id = arguments.get("id", "")
        result = size(arguments.get("spec"), node_id)
        return dumps({
            "id": result.id,
            "title": result.title,
            "tokens": result.tokens,
            "requirements": result.requirements,
            "story_words": result.story_words,
        }, indent=2), False
    except (SpecNotFound, ConfigError) as cannot:
        return _cannot(arguments, cannot), True
    except Exception as e:
        import traceback
        return f"goldspec: {traceback.format_exc()}", True


def _validate(arguments: dict) -> tuple[str, bool]:
    from json import dumps
    try:
        node_id = arguments.get("id", "")
        result = validate(arguments.get("spec"), node_id)
        return dumps({
            "id": result.id,
            "ok": result.ok,
            "faults": result.faults,
        }, indent=2), False
    except (SpecNotFound, ConfigError) as cannot:
        return _cannot(arguments, cannot), True
    except Exception as e:
        import traceback
        return f"goldspec: {traceback.format_exc()}", True


def _diagram(arguments: dict) -> tuple[str, bool]:
    from json import dumps
    try:
        node_id = arguments.get("id", "")
        result = mermaid(arguments.get("spec"), node_id)
        return dumps({
            "node_id": result.node_id,
            "chapter": result.chapter,
            "diagram": result.diagram,
        }, indent=2), False
    except (SpecNotFound, ConfigError) as cannot:
        return _cannot(arguments, cannot), True
    except Exception as e:
        import traceback
        return f"goldspec: {traceback.format_exc()}", True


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
                                "unknown, an information row, a glossary term, or a chapter "
                                "file name"},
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
    Tool("list-nodes", "List all nodes with facts to size from",
         "Recursively list all nodes in the spec with token estimates and requirement counts in machine-readable JSON; each node includes its id, title, chapter, token estimate, requirement count, and story word count. Writes nothing.",
         {"spec": {"type": "string",
                   "description": "omit to list this project's spec; give a directory only to "
                                  "list a different one"},
                  "ids": {"type": "array", "items": {"type": "string"},
                        "description": "omit unless specific node IDs are wanted: each is listed in the order given"}},
         [], _list_nodes),
    Tool("size", "Show sizing for one node",
         "Show token count, requirement count, and story word count for one node. Writes nothing.",
         {"id": {"type": "string", "description": "omit unless a node id is given"},
          "spec": {"type": "string",
                   "description": "omit to size this project's spec node; give a directory only to "
                                "size a different one"}},
         [], _size),
    Tool("validate", "Validate one node using the spec gates",
         "Run goldspec's internal node-shape validator for one node and return PASS/FAIL with details. Writes nothing.",
         {"id": {"type": "string", "description": "omit unless a node id is given"},
          "spec": {"type": "string",
                   "description": "omit to validate this project's spec node; give a directory only to "
                                "validate a different one"}},
         [], _validate),
    Tool("diagram", "Extract the diagram for a node's chapter",
         "Extract the diagram for a node's chapter; neighbour references live inside the chapter markdown's diagram block, not in goldspec show output. Writes nothing.",
         {"id": {"type": "string", "description": "omit unless a node id is given"},
          "spec": {"type": "string",
                   "description": "omit to get diagram from this project's spec; give a directory only to "
                                "get diagram from a different one"}},
         [], _diagram),
]


def main() -> int:
    return stdio(TOOLS, name="goldspec", version=__version__, instructions=INSTRUCTIONS,
                 marker="a spec", holds=_holds_spec)
