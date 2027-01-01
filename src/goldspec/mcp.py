"""``goldspec --mcp`` — the gates, served to an agent over the Model Context Protocol (`spe5-ur08`).

**An open standard, and no client named.** Whatever agent an author writes through, on a model
they run themselves or one they reach, speaks the protocol; nothing here knows or prefers which.
Both eras of it are served from one process, as the protocol's own compatibility rules describe:
the current revision is stateless, every request carrying its version in ``_meta``, and the
earlier revisions open with an ``initialize`` handshake that clients in use still send.

**One answer for both** (`spe8`, `spe5-sr11`). Each tool asks the :class:`~goldspec.project.Project`
the command asks, and hands back the text it gives, so an agent and an author are never told
different things.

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
from goldspec.mcpwire import Tool, stdio

INSTRUCTIONS = (
    "goldspec checks a written specification against its method's gates. Call `chapters` first, "
    "and read the spec in the order it returns, the main flow first; to read one part and not a "
    "whole chapter, call `show` with a step, a requirement, an information row, a glossary term or a chapter's file name. "
    "Call `steps` for every step's size and where it sits, and `diagram` for the flow a step or chapter draws. Call `gates` after "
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
    return str(why)


def _holds_spec(folder: Path) -> bool:
    """Whether the command, run in ``folder``, would find a spec there (`spe5-sr14`)."""
    from goldspec.project import Project

    return Project.holds(folder)


def _gates(arguments: dict) -> tuple[str, bool]:
    from goldspec.conventions import ConfigError
    from goldspec.project import NoSpecFound, SpecNotThere
    from goldspec.show import NothingNamed, nothing_named

    try:
        project = _project(arguments, siblings=arguments.get("siblings", []))
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        named = arguments.get("spec", "this project's spec")
        return f"goldspec could not check {named}: {_cannot(arguments, cannot)}", True
    try:
        checked = project.check(only=arguments.get("id"))
    except NothingNamed:
        return f"goldspec: {nothing_named(arguments['id'])}", True
    read = "\n".join(f"goldspec: {note}" for note in checked.notes() if note.strip())
    return "\n".join(checked.lines()) + f"\n\nWhat the run read, and saw:\n{read}", False


def _asked(arguments: dict, answer) -> tuple[str, bool]:
    """``answer`` of the project a read is about, or why there is no project."""
    from goldspec.conventions import ConfigError
    from goldspec.project import NoSpecFound, SpecNotThere

    try:
        project = _project(arguments, typed=False)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        return _cannot(arguments, cannot), True
    return answer(project)


def _show(arguments: dict) -> tuple[str, bool]:
    from goldspec.show import nothing_named

    def answer(project):
        if arguments.get("source") and arguments.get("ids"):
            written = project.source(arguments["ids"])
            return written.text().rstrip(), not written.found
        shown = project.show(arguments.get("ids", []))
        if shown.text:
            # Several ids and one named nothing: the others were answered, and the one that was not is
            # said in its place, so what was found is a result and not an error.
            return shown.text.rstrip(), False
        return f"goldspec: {nothing_named(shown.missing[0])}", True

    return _asked(arguments, answer)


def _steps(arguments: dict) -> tuple[str, bool]:
    def answer(project):
        steps = project.steps(arguments.get("ids", []))
        return steps.text(), bool(steps.missing and not steps.found)

    return _asked(arguments, answer)


def _diagram(arguments: dict) -> tuple[str, bool]:
    from goldspec.project import no_flow
    from goldspec.show import NothingNamed

    def answer(project):
        try:
            return project.flow(arguments.get("id")).text(), False
        except NothingNamed:
            return f"goldspec: {no_flow(arguments['id'])}", True

    return _asked(arguments, answer)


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
                  "description": "omit to list the chapters; otherwise each a step, a requirement or "
                                 "unknown, an information row, a glossary term or a chapter file "
                                 "name, answered in the order given"},
          "source": {"type": "boolean",
                     "description": "omit for the reading form; true, with ids, for each one's lines "
                                    "as written, with the file and first and last line, to edit"},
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
                                      "then that spec's directories, read and not checked"},
          "id": {"type": "string",
                 "description": "omit to get every fault; give a step, requirement, row or chapter "
                                "to get the faults naming it and a count of the others"}},
         [], _gates),
    Tool("steps", "List the steps and their sizes",
         "One line per step of this project's spec: id, title, chapter, estimated tokens of its "
         "block, requirements, unknowns, story words, the step it is part of and the chapter that "
         "expands it. Facts to size work from, with no verdict. Writes nothing.",
         {"ids": {"type": "array", "items": {"type": "string"},
                  "description": "omit to list every step; otherwise the steps wanted"},
          "spec": {"type": "string",
                   "description": "omit to list this project's spec; give a directory only to "
                                  "list a different one"}},
         [], _steps),
    Tool("diagram", "Read the flow a step or chapter draws",
         "The flow drawing of a chapter, or of a step: the flow that expands the step, or if none "
         "does, the flow it is drawn in. Use it to see how steps connect without reading a chapter. "
         "Writes nothing.",
         {"id": {"type": "string",
                 "description": "omit for the main flow; otherwise a step id or a chapter file name"},
          "spec": {"type": "string",
                   "description": "omit to read this project's spec; give a directory only to "
                                  "read a different one"}},
         [], _diagram),
]


def main() -> int:
    return stdio(TOOLS, name="goldspec", version=__version__, instructions=INSTRUCTIONS,
                 marker="a spec", holds=_holds_spec)
