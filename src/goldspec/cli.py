"""`goldspec` — run the methodology's gates over a spec directory.

Deliberately thin, and deliberately separate from `plumb`. The gates are ordinarily run as tests in
your own suite, which is what lets Plumb observe them without learning they are methodology gates.
This command exists for the other moment: checking a spec directory before you have wired anything,
or from a shell while authoring.
"""

from __future__ import annotations

import argparse
import sys

from goldspec import __version__
from goldspec.api import SpecNotFound
from goldspec.conventions import CONFIG_NAME, ConfigError
from goldspec.project import NoSpecFound, Project, SpecNotThere


def _show(argv: list[str]) -> int:
    """`goldspec show [ID]` — one part of the spec by id, for a reader with little context
    (`spe6-3-1-sr01`)."""
    from goldspec.show import LIMIT, nothing_named

    parser = argparse.ArgumentParser(
        prog="goldspec show", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Print one part of the spec, as plain text of at most "
                    f"{LIMIT} bytes, without reading a chapter file.",
        epilog="ID is a step (spe6-3-1), a requirement or unknown (spe6-3-1-ur4), an information "
               "row (spe6-3-1-inf01), a decision or parameter, a glossary term, or a chapter's file name. With no ID, the chapters in reading order. "
               "Each part ends with what to ask next.")
    parser.add_argument("ids", nargs="*", metavar="ID",
                        help="what to show; several are answered in one call, in the order asked")
    parser.add_argument("--spec", metavar="DIR",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or in spec/)")
    args = parser.parse_args(argv)
    try:
        project = Project.locate(args.spec, guess=True, typed=False)
    except NoSpecFound as none:
        print(f"goldspec: no {none.here / CONFIG_NAME} or {none.beneath / CONFIG_NAME} — name the "
              "spec: goldspec show ID --spec DIR", file=sys.stderr)
        return 2
    except (SpecNotThere, ConfigError) as bad:
        parser.error(str(bad))
    shown = project.show(args.ids)
    if len(args.ids) > 1:
        print(shown.text, end="")
        return 1 if shown.missing else 0
    if shown.missing:
        print(f"goldspec: {nothing_named(shown.missing[0])}", file=sys.stderr)
        return 1
    print(shown.text, end="")
    return 0


def _list_nodes(argv: list[str]) -> int:
    """`goldspec list-nodes [--spec DIR]` — recursively list all node ids with token estimates and requirement counts."""
    from goldspec.api import list_nodes
    parser = argparse.ArgumentParser(
        prog="goldspec list-nodes",
        description="List all nodes in the spec with the facts a consumer sizes them from.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--spec", metavar="DIR",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or in spec/)")
    args = parser.parse_args(argv)
    try:
        result = list_nodes(spec_dir=args.spec)
        import json
        print(json.dumps(result.as_json(), indent=2))
        return 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def _size(argv: list[str]) -> int:
    """`goldspec size <id> [--spec DIR]` — token count, requirement count, story word count for one node."""
    from goldspec.api import size
    parser = argparse.ArgumentParser(
        prog="goldspec size",
        description="Show the facts a consumer sizes one node from.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("id", help="node id to size")
    parser.add_argument("--spec", metavar="DIR",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or in spec/)")
    args = parser.parse_args(argv)
    try:
        result = size(spec_dir=args.spec, node_id=args.id)
        import json
        print(json.dumps({
            "id": result.id,
            "title": result.title,
            "tokens": result.tokens,
            "requirements": result.requirements,
            "story_words": result.story_words,
        }, indent=2))
        return 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def _validate(argv: list[str]) -> int:
    """`goldspec validate <id> [--spec DIR]` — run goldspec's internal node-shape validator, return PASS/FAIL with details."""
    from goldspec.api import validate
    parser = argparse.ArgumentParser(
        prog="goldspec validate",
        description="Validate one node using the spec gates.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("id", help="node id to validate")
    parser.add_argument("--spec", metavar="DIR",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or in spec/)")
    args = parser.parse_args(argv)
    try:
        result = validate(spec_dir=args.spec, node_id=args.id)
        import json
        print(json.dumps({
            "id": result.id,
            "ok": result.ok,
            "faults": result.faults,
        }, indent=2))
        return 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def _diagram(argv: list[str]) -> int:
    """`goldspec diagram <id> [--spec DIR]` — extract the diagram for a node's chapter."""
    from goldspec.api import mermaid
    parser = argparse.ArgumentParser(
        prog="goldspec diagram",
        description="Extract diagram for a node's chapter.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("id", help="node id to get diagram for")
    parser.add_argument("--spec", metavar="DIR",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or in spec/)")
    args = parser.parse_args(argv)
    try:
        result = mermaid(spec_dir=args.spec, node_id=args.id)
        import json
        print(json.dumps({
            "node_id": result.node_id,
            "chapter": result.chapter,
            "diagram": result.diagram,
        }, indent=2))
        return 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def _gates(argv: list[str]) -> int:
    """`goldspec gates [--spec DIR]` — run the full spec-gate report over the whole directory."""
    from goldspec.api import check_spec
    parser = argparse.ArgumentParser(
        prog="goldspec gates",
        description="Run the spec gates over a spec directory.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--spec", metavar="DIR",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or in spec/)")
    parser.add_argument("--sibling", action="append", default=[], metavar="DIR",
                        help="another spec directory of the same corpus")
    args = parser.parse_args(argv)
    try:
        result = check_spec(spec_dir=args.spec, siblings=args.sibling)
        for line in result.text.splitlines():
            print(line)
        if result.notes:
            for note in result.notes:
                if note.strip():
                    print(f"goldspec: {note}", file=sys.stderr)
        return 1 if result.problems else 0
    except (SpecNotFound, ConfigError) as e:
        print(f"goldspec: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        return 1


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv

    # Route subcommands
    if argv[:1] == ["show"]:
        return _show(argv[1:])
    if argv[:1] == ["list-nodes"]:
        return _list_nodes(argv[1:])
    if argv[:1] == ["size"]:
        return _size(argv[1:])
    if argv[:1] == ["validate"]:
        return _validate(argv[1:])
    if argv[:1] == ["diagram"]:
        return _diagram(argv[1:])
    if argv[:1] == ["gates"]:
        return _gates(argv[1:])

    parser = argparse.ArgumentParser(prog="goldspec", description=__doc__.splitlines()[0],
                                     epilog="goldspec show [ID] [--spec DIR] prints one part of "
                                            "the spec by id: a step, a requirement or a chapter's "
                                            "step titles.\n"
                                            "goldspec list-nodes [--spec DIR] lists all nodes with sizing.\n"
                                            "goldspec size <id> [--spec DIR] shows sizing for one node.\n"
                                            "goldspec validate <id> [--spec DIR] validates one node.\n"
                                            "goldspec diagram <id> [--spec DIR] extracts the diagram for a node's chapter.\n"
                                            "goldspec gates [--spec DIR] runs the full spec-gate report over the whole directory.",
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"goldspec {__version__}")
    parser.add_argument("spec", nargs="?",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or "
                              "in spec/; a check with no such file reads spec/)")
    parser.add_argument(
        "--sibling", action="append", default=[], metavar="DIR",
        help="another spec directory of the same corpus, read for the elements it defines and not "
             "checked. Repeatable. A corpus that spans repositories has to say so, because a gate "
             "seeing half of one cannot tell a wrong reference from a distant one")
    parser.add_argument(
        "--tree", action="store_true",
        help="print the chapters in the order to read them, the main flow first, and check "
             "nothing")
    parser.add_argument(
        "--readme", action="store_true",
        help="write README.md into the spec directory, saying it is the current spec and where "
             "to start; never over one already there")
    parser.add_argument(
        "--mcp", action="store_true",
        help="serve the gates to an agent over the Model Context Protocol, on stdin and stdout — "
             "the command an agent client is configured to start")
    args = parser.parse_args(argv)

    if args.mcp:
        # `spe5-ur08`: the gates as a tool, for an author writing through an agent.
        from goldspec import mcp

        return mcp.main()

    # `spe1-1-sr3`: a reader is as likely to be standing in the spec as beside it. Only a check falls back
    # to a `spec/` holding no conventions file: a project that took the defaults writes no file, and a
    # command that writes into a directory must not guess which one.
    checking = not (args.tree or args.readme)
    try:
        # The project's own conventions, from the project's own file, by the loader an adopter's
        # gate-as-test calls too: a spec namespaced `sh` was once told it "declares no subjects at all",
        # which reads as a verdict on the spec when the command had been handed the wrong strings.
        project = Project.locate(args.spec, guess=checking, siblings=args.sibling)
    except NoSpecFound as none:
        flag = " --tree" if args.tree else " --readme" if args.readme else ""
        print(f"goldspec: no {none.here / CONFIG_NAME} or {none.beneath / CONFIG_NAME}"
              f"{' and no spec directory' if checking else ''} — name the spec: "
              f"goldspec{flag} DIR", file=sys.stderr)
        return 2
    except SpecNotThere as gone:
        parser.error(f"{gone} — goldspec checks a spec you have written")
    except ConfigError as bad:
        parser.error(str(bad))

    if args.tree:
        # `spe1-1-ur2`: where to start, and the order after it. A reading aid, so it checks nothing
        # and always exits 0; whether the corpus is one tree is the gate's to say.
        print(project.tree(), end="")
        return 0

    if args.readme:
        # `spe1-1-sr2`: written on request, and never over one the author already has.
        done = project.readme()
        print(f"wrote    {done.path}" if done.wrote
              else f"kept     {done.path}  (already present — left as it is)")
        return 0

    # Which strings this run judged the spec by, on stderr so stdout stays exactly the gate's report
    # (`spe6-3-7`). Printed on every run, including the clean ones: every fault this command can report
    # is phrased as a verdict on the spec, and where the real cause is a convention mismatch the
    # reader has no way to suspect it. Naming the basis is what makes a wrong verdict diagnosable
    # instead of a reason to conclude the method does not fit.
    checked = project.check()

    # What the run judged by and what it read, on stderr and for the same reason: stdout is exactly the
    # gate's problems and their count (`spe6-3-7`), and a line of context there would be a view stating
    # something its source does not. Printed on every run, including the clean ones: every fault is
    # phrased as a verdict on the spec, and where the real cause is a convention mismatch the reader has
    # no way to suspect it. `Report.checked` matters as much as the faults — a run that checked nothing
    # and found nothing is not a pass — and the command had once computed these lines and dropped them.
    for note in checked.notes():
        print(f"goldspec: {note}", file=sys.stderr)

    # Read straight off the report, never through `getattr(report, ..., default)`: that line once spent
    # its whole life reading an attribute `Report` never had, so every run printed no faults and exited 0
    # whatever the spec contained. A default turns the same mistake into a gate that passes
    # unconditionally, which is the one failure this command exists to make impossible.
    for line in checked.lines():
        print(line)
    return 1 if checked.report.problems else 0


if __name__ == "__main__":
    raise SystemExit(main())