"""`goldspec` — run the methodology's gates over a spec directory.

Deliberately thin, and deliberately separate from `plumb`. The gates are ordinarily run as tests in
your own suite, which is what lets Plumb observe them without learning they are methodology gates.
This command exists for the other moment: checking a spec directory before you have wired anything,
or from a shell while authoring.
"""

from __future__ import annotations

import argparse
import json
import sys

from goldspec import __version__
from goldspec.conventions import CONFIG_NAME, ConfigError
from goldspec.project import NoSpecFound, Project, SpecNotThere, no_flow
from goldspec.show import LIMIT, NothingNamed, nothing_named

SPEC_HELP = f"the spec directory (default: found by its {CONFIG_NAME}, here or in spec/)"

#: Each verb and what it does, as `--help` lists them.
VERBS = (("check [DIR]", "run the gates (what `goldspec [DIR]` does); --only ID for one id's faults"),
         ("tree [DIR]", "the chapters in the order to read them"),
         ("show [ID...]", "the content of one or more ids; --source for the lines as written"),
         ("steps [ID...]", "each step's size and where it sits"),
         ("diagram [ID]", "the flow a step or chapter draws"),
         ("mcp", "serve the same to an agent over the Model Context Protocol"))


def _parser(verb: str, description: str, **more) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=f"goldspec {verb}", description=description,
                                     formatter_class=argparse.RawDescriptionHelpFormatter, **more)
    parser.add_argument("--spec", metavar="DIR", help=SPEC_HELP)
    return parser


def _read(parser: argparse.ArgumentParser, args, verb: str) -> Project | None:
    """The project a read is about, or ``None`` once it has been said that there is none. A read
    writes nothing, so a `spec/` may be guessed."""
    try:
        return Project.locate(args.spec, guess=True, typed=False)
    except NoSpecFound as none:
        print(f"goldspec: no {none.here / CONFIG_NAME} or {none.beneath / CONFIG_NAME} — name the "
              f"spec: goldspec {verb} --spec DIR", file=sys.stderr)
        return None
    except (SpecNotThere, ConfigError) as bad:
        parser.error(str(bad))


def _show(argv: list[str]) -> int:
    """`goldspec show [ID]` — one part of the spec by id, for a reader with little context
    (`spe6-3-1-sr01`)."""
    parser = _parser("show",
        "Print one part of the spec, as plain text of at most "
        f"{LIMIT} bytes, without reading a chapter file.",
        epilog="ID is a step (spe6-3-1), a requirement or unknown (spe6-3-1-ur4), an information "
               "row (spe6-3-1-inf01), a decision or parameter, a glossary term, or a chapter's file name. With no ID, the chapters in reading order. "
               "Each part ends with what to ask next.")
    parser.add_argument("ids", nargs="*", metavar="ID",
                        help="what to show; several are answered in one call, in the order asked")
    parser.add_argument("--source", action="store_true",
                        help="the id's lines as the chapter writes them, with the file and the first "
                             "and last line, to edit and write back")
    parser.add_argument("--json", action="store_true", help="with --source, the same as JSON")
    args = parser.parse_args(argv)
    if (project := _read(parser, args, "show ID")) is None:
        return 2
    if args.json and not args.source:
        parser.error("--json goes with --source")
    if args.source:
        if not args.ids:
            parser.error("--source needs an ID")
        written = project.source(args.ids)
        print(json.dumps(written.as_json(), indent=2) if args.json else written.text(), end="")
        for ident in written.missing:
            print(f"goldspec: {nothing_named(ident)}", file=sys.stderr)
        return 1 if written.missing else 0
    shown = project.show(args.ids)
    if len(args.ids) > 1:
        print(shown.text, end="")
        return 1 if shown.missing else 0
    if shown.missing:
        print(f"goldspec: {nothing_named(shown.missing[0])}", file=sys.stderr)
        return 1
    print(shown.text, end="")
    return 0


def _steps(argv: list[str]) -> int:
    """`goldspec steps [ID...]` (`spe6-3-1-sr12`)."""
    parser = _parser("steps", "One line per step: its size, and where it sits.")
    parser.add_argument("ids", nargs="*", metavar="ID", help="the steps wanted (default: all)")
    parser.add_argument("--json", action="store_true", help="the same facts as JSON")
    args = parser.parse_args(argv)
    if (project := _read(parser, args, "steps")) is None:
        return 2
    steps = project.steps(args.ids)
    print(json.dumps(steps.as_json(), indent=2) if args.json else steps.text())
    if steps.missing:
        print(f"goldspec: no step named {', '.join(steps.missing)}", file=sys.stderr)
    return 1 if steps.missing else 0


def _diagram(argv: list[str]) -> int:
    """`goldspec diagram ID` (`spe6-3-1-sr16`)."""
    parser = _parser("diagram", "The flow a chapter draws; for a step, the flow that expands it, "
                                "or if none does, the one it is drawn in.")
    parser.add_argument("id", nargs="?", metavar="ID",
                        help="a step id or a chapter file name (default: the main flow)")
    parser.add_argument("--json", action="store_true", help="the same as JSON")
    args = parser.parse_args(argv)
    if (project := _read(parser, args, "diagram")) is None:
        return 2
    try:
        flow = project.flow(args.id)
    except NothingNamed:
        print(f"goldspec: {no_flow(args.id)}", file=sys.stderr)
        return 1
    print(json.dumps(flow.as_json(), indent=2) if args.json else flow.text())
    return 0


READS = {"show": _show, "steps": _steps, "diagram": _diagram}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] and argv[0] in READS:
        return READS[argv[0]](argv[1:])
    # `check`, `tree` and `mcp` are the bare command's forms under a verb's name.
    verb = argv[0] if argv[:1] and argv[0] in ("check", "tree", "mcp") else ""
    if verb:
        argv = argv[1:] if verb == "check" else [f"--{verb}", *argv[1:]]

    parser = argparse.ArgumentParser(
        prog=f"goldspec {verb}".strip(), description=__doc__.splitlines()[0],
        epilog="verbs:\n" + "\n".join(f"  goldspec {name:<14}  {does}" for name, does in VERBS),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"goldspec {__version__}")
    parser.add_argument("spec", nargs="?",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or "
                              "in spec/; a check with no such file reads spec/)")
    parser.add_argument("--spec", dest="named", metavar="DIR", help="the same, as every verb takes it")
    parser.add_argument("--only", metavar="ID",
                        help="only the faults naming this step, requirement, row or chapter, with a "
                             "count of the others; every gate still runs")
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
    if args.spec and args.named:
        parser.error("name the spec once: DIR or --spec DIR")
    args.spec = args.spec or args.named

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
    try:
        checked = project.check(only=args.only)
    except NothingNamed:
        print(f"goldspec: {nothing_named(args.only)}", file=sys.stderr)
        return 1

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
    return 1 if checked.problems else 0


if __name__ == "__main__":
    raise SystemExit(main())