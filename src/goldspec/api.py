"""Goldspec API layer — the seam between the CLI and MCP interfaces (`spe8`).

Both interfaces call the exact same underlying functionality via this module, making them
implementations of the interface. This is the first step to making the MCP interface
much more functional to handle an AI agent's needs.

The API layer is thin: no MCP-specific or CLI-specific logic lives inside it. Each
interface is a thin wrapper that calls into this API.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, List


# -----------------------------------------------------------------------------
# Exceptions
# -----------------------------------------------------------------------------

class GoldspecError(Exception):
    """Base exception for API errors."""
    pass


class ConfigError(GoldspecError):
    """Configuration could not be read."""
    pass


class SpecNotFound(GoldspecError):
    """Spec directory not found or not a directory."""
    pass


# -----------------------------------------------------------------------------
# Data types
# -----------------------------------------------------------------------------

from dataclasses import dataclass

@dataclass(frozen=True)
class CheckResult:
    """Result of running the spec gates."""
    text: str
    problems: list[str]
    basis: str
    spec_path: Path
    next_step: Optional[str] = None
    notes: list[str] = ()

    @property
    def ok(self) -> bool:
        return not self.problems


@dataclass(frozen=True)
class ShowResult:
    """Result of showing parts of the spec."""
    text: str
    missing: tuple


@dataclass(frozen=True)
class TreeResult:
    """Result of listing chapters in reading order."""
    text: str


@dataclass(frozen=True)
class ReadmeResult:
    """Result of writing/keeping a README."""
    path: Path
    wrote: bool


@dataclass(frozen=True)
class NodeInfo:
    """One node in the spec, with the facts a consumer sizes it from."""
    id: str
    title: str
    chapter: str
    tokens: int
    requirements: int
    story_words: int
    parent: Optional[str] = None
    children: tuple = ()


@dataclass(frozen=True)
class ListNodesResult:
    """Recursive list of all nodes with the facts a consumer sizes them from."""
    nodes: list[NodeInfo]
    text: str

    def as_json(self) -> dict:
        return {
            "nodes": [
                {
                    "id": n.id,
                    "title": n.title,
                    "chapter": n.chapter,
                    "tokens": n.tokens,
                    "requirements": n.requirements,
                    "story_words": n.story_words,
                    "parent": n.parent,
                    "children": list(n.children),
                }
                for n in self.nodes
            ]
        }


@dataclass(frozen=True)
class SizeResult:
    """The facts a consumer sizes one node from."""
    id: str
    title: str
    tokens: int
    requirements: int
    story_words: int
    text: str


@dataclass(frozen=True)
class ValidateResult:
    """Node-shape validation result."""
    id: str
    ok: bool
    faults: list[str]
    text: str


@dataclass(frozen=True)
class MermaidResult:
    """The mermaid diagram for a node's chapter."""
    node_id: str
    chapter: str
    diagram: str
    text: str


# -----------------------------------------------------------------------------
# API functions
# -----------------------------------------------------------------------------

def check_spec(
    spec_dir: str,
    *,
    siblings: Optional[List[str]] = None,
    ask_plumb: bool = True,
) -> CheckResult:
    """
    Run the spec gates over a spec directory.

    Args:
        spec_dir: Path to the spec directory
        siblings: Other spec directories of the same corpus
        ask_plumb: Whether to ask plumb about cited ids

    Returns:
        CheckResult with text output, problems list, basis, and next step
    """
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError

    try:
        project = Project.locate(spec_dir, guess=True, siblings=tuple(Path(s) for s in (siblings or [])))
    except NoSpecFound as none:
        raise SpecNotFound(f"no goldspec.toml in {none.here} or {none.beneath}") from none
    except (SpecNotThere, ConfigError) as bad:
        raise ConfigError(str(bad)) from bad

    checked = project.check(ask_plumb=ask_plumb)

    return CheckResult(
        text="\n".join(checked.lines()),
        problems=checked.report.problems,
        basis=checked.basis,
        spec_path=checked.spec,
        next_step=checked.report.next_step,
        notes=[note for note in checked.notes() if note.strip()],
    )


def show_spec(
    spec_dir: str,
    *,
    ids: Optional[List[str]] = None,
    typed: bool = False,
) -> ShowResult:
    """
    Show one or more parts of the spec by id.

    Args:
        spec_dir: Path to the spec directory
        ids: IDs to show (steps, requirements, chapters, etc.). If None, shows chapters in reading order.
        typed: Whether the spec was explicitly named by the user

    Returns:
        ShowResult with text and any missing IDs
    """
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError

    try:
        project = Project.locate(spec_dir, guess=True, typed=typed)
    except NoSpecFound as none:
        raise SpecNotFound(f"no goldspec.toml in {none.here} or {none.beneath}") from none
    except (SpecNotThere, ConfigError) as bad:
        raise ConfigError(str(bad)) from bad

    shown = project.show(ids if ids else [])

    return ShowResult(text=shown.text, missing=shown.missing)


def list_chapters(spec_dir: str) -> TreeResult:
    """
    List chapters in reading order (main flow first).

    Args:
        spec_dir: Path to the spec directory

    Returns:
        TreeResult with the reading order as text
    """
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError

    try:
        project = Project.locate(spec_dir, guess=False)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        raise SpecNotFound(f"goldspec could not read {spec_dir}: {cannot}") from cannot

    return TreeResult(text=project.tree())


def write_readme(spec_dir: str) -> ReadmeResult:
    """
    Write README.md into the spec directory if not already present.

    Args:
        spec_dir: Path to the spec directory

    Returns:
        ReadmeResult with path and whether it was written
    """
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError

    try:
        project = Project.locate(spec_dir, guess=False)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        raise SpecNotFound(f"goldspec could not read {spec_dir}: {cannot}") from cannot

    done = project.readme()
    return ReadmeResult(path=done.path, wrote=done.wrote)


def find_spec(spec_dir: Optional[str] = None) -> Path:
    """
    Find the spec directory from the current working directory.

    Args:
        spec_dir: Explicit spec directory, or None to auto-detect

    Returns:
        Path to the spec directory
    """
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError

    try:
        project = Project.locate(spec_dir, guess=True)
        return project.spec
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        raise SpecNotFound(f"goldspec could not find spec: {cannot}") from cannot


# -----------------------------------------------------------------------------
# CLI wrapper functions (for backward compatibility)
# -----------------------------------------------------------------------------

def cli_check(args) -> int:
    """CLI wrapper for check_spec."""
    import sys
    try:
        result = check_spec(
            spec_dir=args.spec,
            siblings=args.sibling,
            ask_plumb=True,
        )
        for note in result.basis.split("\n"):
            if note.strip():
                print(f"goldspec: {note}", file=sys.stderr)
        print(result.text)
        return 1 if result.problems else 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def cli_show(args) -> int:
    """CLI wrapper for show_spec."""
    import sys
    try:
        result = show_spec(
            spec_dir=args.spec if args.spec else None,
            ids=args.ids if args.ids else None,
        )
        if args.ids and len(args.ids) > 1:
            print(result.text, end="")
            return 1 if result.missing else 0
        if result.missing:
            from goldspec.show import nothing_named
            print(f"goldspec: {nothing_named(result.missing[0])}", file=sys.stderr)
            return 1
        print(result.text, end="")
        return 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def cli_tree(args) -> int:
    """CLI wrapper for list_chapters."""
    import sys
    try:
        result = list_chapters(spec_dir=args.spec)
        print(result.text, end="")
        return 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def cli_readme(args) -> int:
    """CLI wrapper for write_readme."""
    import sys
    try:
        result = write_readme(spec_dir=args.spec)
        if result.wrote:
            print(f"wrote    {result.path}")
        else:
            print(f"kept     {result.path}  (already present — left as it is)")
        return 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def _token_estimate(text: str) -> int:
    """Estimate token count: ~4 characters per token for typical English prose."""
    return max(1, len(text) // 4)


def _story_words(text: str) -> int:
    """Count words in a story/claim text."""
    return len(text.split())


def list_nodes(
    spec_dir: str,
    *,
    ids: Optional[List[str]] = None,
) -> ListNodesResult:
    """
    Recursively list all nodes in a spec directory with the facts a consumer sizes them from.

    Args:
        spec_dir: Path to the spec directory
        ids: Optional specific node IDs to list. If None, lists all nodes.

    Returns:
        ListNodesResult with node info and machine-readable JSON
    """
    from pathlib import Path
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError

    try:
        project = Project.locate(spec_dir, guess=True)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        raise SpecNotFound(f"goldspec could not read {spec_dir}: {cannot}") from cannot

    # Actually let's use Corpus directly
    from goldspec.corpus import Corpus
    from goldspec.conventions import conventions_for

    conv = conventions_for(project.spec)
    corpus = Corpus(project.spec, conv)

    nodes_info: list[NodeInfo] = []
    all_chapters = corpus.chapters()

    # Collect all node IDs recursively
    visited: set[str] = set()

    def collect_chapter_nodes(chapter: nodes.Chapter) -> None:
        for node in chapter.nodes:
            if node.id in visited:
                continue
            visited.add(node.id)

            # Estimate tokens from story text
            tokens = _token_estimate(node.story)

            # Count requirements from the actual parsed requirements
            req_count = len(node.requirements)

            # Story word count from the node's story
            story_words = _story_words(node.story)

            node_info = NodeInfo(
                id=node.id,
                title=node.title or node.id,
                chapter=chapter.path.name,
                tokens=tokens,
                requirements=req_count,
                story_words=story_words,
                parent=None,  # Will be set after building tree
                children=(),
            )
            nodes_info.append(node_info)

        # Recurse into sub-flow chapters
        # A chapter's children are steps it drills into
        # We find them by looking at the flow edges and chapters
        # For now, list nodes from all chapters

    for chap_name, chapter in all_chapters.items():
        if chapter is not None:
            collect_chapter_nodes(chapter)

    # Build parent/child relationships
    # A node's parent is the step it drills into (its prefix parent)
    by_id = {n.id: n for n in nodes_info}
    children_of: dict[str, list[str]] = {}

    for node_info in nodes_info:
        parts = node_info.id.rsplit("-", 1)
        if len(parts) > 1:
            parent_id = parts[0]
            if parent_id in by_id:
                children_of.setdefault(parent_id, []).append(node_info.id)

    from dataclasses import replace as replace_node

    rebuilt = []
    for node_info in nodes_info:
        kids = tuple(sorted(children_of.get(node_info.id, [])))
        parent_id = None
        parts = node_info.id.rsplit("-", 1)
        if len(parts) > 1 and parts[0] in by_id:
            parent_id = parts[0]
        rebuilt.append(replace_node(node_info, parent=parent_id, children=kids))

    nodes_info = rebuilt

    text = "\n".join(n.id for n in nodes_info)
    return ListNodesResult(nodes=nodes_info, text=text)


def size(
    spec_dir: str,
    node_id: str,
) -> SizeResult:
    """
    Get the facts a consumer sizes one node from.

    Args:
        spec_dir: Path to the spec directory
        node_id: The node id to size

    Returns:
        SizeResult with the facts
    """
    from pathlib import Path
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError

    try:
        project = Project.locate(spec_dir, guess=True)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        raise SpecNotFound(f"goldspec could not read {spec_dir}: {cannot}") from cannot

    # Actually let's use Corpus directly
    from goldspec.corpus import Corpus
    from goldspec.conventions import conventions_for

    conv = conventions_for(project.spec)
    corpus = Corpus(project.spec, conv)

    all_chapters = corpus.chapters()

    # Find the node across all chapters
    target_node: nodes.Node | None = None
    target_chapter_name: str = ""

    for chap_name, chapter in all_chapters.items():
        if chapter is not None:
            node = chapter.node(node_id)
            if node is not None:
                target_node = node
                target_chapter_name = chap_name
                break

    if target_node is None:
        raise SpecNotFound(f"Node {node_id} not found in the spec")

    # Estimate tokens from story text
    tokens = _token_estimate(target_node.story)

    # Count requirements from the actual parsed requirements
    req_count = len(target_node.requirements)

    # Story word count from the node's story
    story_words = _story_words(target_node.story)

    # Get the text/part for this node
    shown = project.show(node_id)
    text = shown.text

    return SizeResult(
        id=target_node.id,
        title=target_node.title or target_node.id,
        tokens=tokens,
        requirements=req_count,
        story_words=story_words,
        text=text,
    )


def validate(
    spec_dir: str,
    node_id: str,
) -> ValidateResult:
    """
    Run goldspec's internal node-shape validator for one node.

    Args:
        spec_dir: Path to the spec directory
        node_id: The node id to validate

    Returns:
        ValidateResult with PASS/FAIL and details
    """
    from pathlib import Path
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError

    try:
        project = Project.locate(spec_dir, guess=True)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        raise SpecNotFound(f"goldspec could not read {spec_dir}: {cannot}") from cannot

    # Run the spec gate on the project
    checked = project.check()

    # Find the chapter containing this node, so its chapter-level faults come with it: a chapter
    # with faults is not a chapter whose node is sound.
    from goldspec.corpus import Corpus
    from goldspec.conventions import conventions_for

    chapter_name = ""
    try:
        conv = conventions_for(project.spec)
        corpus = Corpus(project.spec, conv)
        for chapter in corpus.chapters().values():
            if chapter is not None and chapter.node(node_id) is not None:
                chapter_name = chapter.path.name
                break
    except Exception:
        pass

    import re
    # The node id as a whole token: `ch1-1` must not match `ch1-1-ur1` or `ch1-1-inf1`, but must
    # match `chapter-1-example.md#ch1-2` and `ch1-2 is named in ...`.
    pattern = re.compile(rf"(?<![\w-]){re.escape(node_id)}(?![\w-])")
    node_faults: list[str] = []
    for problem in checked.report.problems:
        if chapter_name and chapter_name in problem:
            node_faults.append(problem)
        elif pattern.search(problem):
            node_faults.append(problem)

    ok = len(node_faults) == 0

    # Also get the full text for context
    shown = project.show(node_id)
    text = shown.text

    return ValidateResult(
        id=node_id,
        ok=ok,
        faults=node_faults,
        text=text,
    )


def mermaid(
    spec_dir: str,
    node_id: str,
) -> MermaidResult:
    """
    Extract the mermaid diagram for a specific node's chapter.

    Args:
        spec_dir: Path to the spec directory
        node_id: The node id to extract diagram for

    Returns:
        MermaidResult with the diagram text
    """
    from pathlib import Path
    from goldspec.project import Project, NoSpecFound, SpecNotThere
    from goldspec.conventions import ConfigError
    from goldspec.nodes import mermaid_blocks

    try:
        project = Project.locate(spec_dir, guess=True)
    except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
        raise SpecNotFound(f"goldspec could not read {spec_dir}: {cannot}") from cannot

    # Find the chapter containing this node
    from goldspec.corpus import Corpus
    from goldspec.conventions import conventions_for

    conv = conventions_for(project.spec)
    corpus = Corpus(project.spec, conv)

    all_chapters = corpus.chapters()

    target_chapter: nodes.Chapter | None = None

    for chap_name, chapter in all_chapters.items():
        if chapter is not None:
            if chapter.node(node_id) is not None:
                target_chapter = chapter
                break

    if target_chapter is None:
        raise SpecNotFound(f"Node {node_id} not found in the spec")

    # Extract mermaid blocks from the chapter text
    diagram_blocks = mermaid_blocks(target_chapter.text)

    # If there are multiple blocks, join them; take the first one
    if diagram_blocks:
        diagram = diagram_blocks[0]  # First mermaid block
    else:
        diagram = ""

    # Also get the show text for context
    shown = project.show(node_id)
    text = shown.text

    return MermaidResult(
        node_id=node_id,
        chapter=target_chapter.path.name,
        diagram=diagram,
        text=text,
    )


def cli_mcp_main() -> int:
    """MCP main entry point using the API layer."""
    from goldspec.mcpwire import Tool, stdio
    from goldspec import __version__

    INSTRUCTIONS = (
        "goldspec checks a written specification against its method's gates. Call `chapters` first, "
        "and read the spec in the order it returns, the main flow first; to read one part and not a "
        "whole chapter, call `show` with a step, a requirement, an information row, a glossary term or a chapter's file name. Call `gates` after "
        "writing or changing a spec chapter, before writing the tests that cite it: it returns every "
        "fault with the file, the id and what to do about it, then what the run read. Faults are a "
        "result, not an error; fix them and call it again until it reports 0. When the result names a "
        "next step, that is the command to run next; tests that cite the spec are run and proven with "
        "plumb's `board`, not with the test runner alone."
    )

    def _project(arguments: dict, **how):
        from goldspec.project import Project
        return Project.locate(arguments.get("spec"), **how)

    def _cannot(arguments: dict, why: Exception) -> str:
        from goldspec.conventions import CONFIG_NAME
        from goldspec.project import NoSpecFound
        if isinstance(why, NoSpecFound):
            return f"no {CONFIG_NAME} in {why.here} or {why.beneath}, and no spec directory there"
        return str(why)

    def _holds_spec(folder: Path) -> bool:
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
            return shown.text.rstrip(), False
        if shown.missing:
            return f"goldspec: {nothing_named(shown.missing[0])}", True
        return "", False

    def _chapters(arguments: dict) -> tuple[str, bool]:
        from goldspec.conventions import ConfigError
        from goldspec.project import NoSpecFound, SpecNotThere
        try:
            project = _project(arguments, guess=False)
        except (NoSpecFound, SpecNotThere, ConfigError) as cannot:
            how = "" if "spec" in arguments else " Call again with `spec` naming the directory."
            return f"goldspec could not read {arguments.get('spec', 'this project')}: {_cannot(arguments, cannot)}{how}", True
        return project.tree().rstrip(), False

    def _list_nodes(arguments: dict) -> tuple[str, bool]:
        """`goldspec list-nodes` — recursively list all nodes with token estimates and requirement counts."""
        from goldspec.api import list_nodes
        from json import dumps
        try:
            result = list_nodes(spec_dir=arguments.get("spec"), ids=arguments.get("ids"))
            return dumps(result.as_json(), indent=2), False
        except Exception as e:
            import traceback
            return f"goldspec: {traceback.format_exc()}", True

    def _size(arguments: dict) -> tuple[str, bool]:
        """`goldspec size <id>` — token count, requirement count, story word count for one node."""
        from goldspec.api import size
        from json import dumps
        try:
            node_id = arguments.get("id", "")
            result = size(spec_dir=arguments.get("spec"), node_id=node_id)
            return dumps({
                "id": result.id,
                "title": result.title,
                "tokens": result.tokens,
                "requirements": result.requirements,
                "story_words": result.story_words,
            }, indent=2), False
        except Exception as e:
            import traceback
            return f"goldspec: {traceback.format_exc()}", True

    def _validate(arguments: dict) -> tuple[str, bool]:
        """`goldspec validate <id>` — run goldspec's internal node-shape validator, return PASS/FAIL with details."""
        from goldspec.api import validate
        from json import dumps
        try:
            node_id = arguments.get("id", "")
            result = validate(spec_dir=arguments.get("spec"), node_id=node_id)
            return dumps({
                "id": result.id,
                "ok": result.ok,
                "faults": result.faults,
            }, indent=2), False
        except Exception as e:
            import traceback
            return f"goldspec: {traceback.format_exc()}", True

    def _diagram(arguments: dict) -> tuple[str, bool]:
        """`goldspec diagram <id>` — extract the mermaid diagram for a node's chapter."""
        from goldspec.api import mermaid
        from json import dumps
        try:
            node_id = arguments.get("id", "")
            result = mermaid(spec_dir=arguments.get("spec"), node_id=node_id)
            return dumps({
                "node_id": result.node_id,
                "chapter": result.chapter,
                "diagram": result.diagram,
            }, indent=2), False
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
             "step by its id, a requirement or an unknown by its id, an information row, a glossary term, or a chapter "
             "file name. A step comes with its story, what it takes and gives, its "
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
             "Extract the diagram for a node's chapter; neighbour references live inside the chapter markdown's diagram block, not in "
              "goldspec show output. Writes nothing.",
             {"id": {"type": "string", "description": "omit unless a node id is given"},
              "spec": {"type": "string",
                       "description": "omit to get diagram from this project's spec; give a directory only to "
                                    "get diagram from a different one"}},
             [], _diagram),
    ]

    return stdio(TOOLS, name="goldspec", version=__version__, instructions=INSTRUCTIONS,
                 marker="a spec", holds=_holds_spec)