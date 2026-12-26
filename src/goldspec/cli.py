"""`goldspec` — run the methodology's gates over a spec directory.

Deliberately thin, and deliberately separate from `plumb`. The gates are ordinarily run as tests in
your own suite, which is what lets Plumb observe them without learning they are methodology gates.
This command exists for the other moment: checking a spec directory before you have wired anything,
or from a shell while authoring.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from goldspec import __version__
from goldspec.conventions import CONFIG_NAME, ConfigError, conventions_for, find_config, locate_spec
from goldspec.specgate import check_spec_directory


def _show(argv: list[str]) -> int:
    """`goldspec show [ID]` — one part of the spec by id, for a reader with little context
    (`spe6-3-1-sr1`)."""
    from goldspec.show import LIMIT, NothingNamed, nothing_named, show, show_all

    parser = argparse.ArgumentParser(
        prog="goldspec show", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Print one part of the spec, as plain text of at most "
                    f"{LIMIT} bytes, without reading a chapter file.",
        epilog="ID is a step (spe6-3-1), a requirement or unknown (spe6-3-1-ur4), a decision or "
               "parameter, or a chapter's file name. With no ID, the chapters in reading order. "
               "Each part ends with what to ask next.")
    parser.add_argument("ids", nargs="*", metavar="ID",
                        help="what to show; several are answered in one call, in the order asked")
    parser.add_argument("--spec", metavar="DIR",
                        help=f"the spec directory (default: found by its {CONFIG_NAME}, here or in spec/)")
    args = parser.parse_args(argv)
    here = Path.cwd()
    spec = Path(args.spec) if args.spec else (
        locate_spec(here) or (Path("spec") if (here / "spec").is_dir() else None))
    if spec is None:
        print(f"goldspec: no {here / CONFIG_NAME} or {here / 'spec' / CONFIG_NAME} — name the "
              "spec: goldspec show ID --spec DIR", file=sys.stderr)
        return 2
    if not spec.is_dir():
        parser.error(f"no spec directory at {spec}")
    try:
        conv = conventions_for(spec)
    except ConfigError as bad:
        parser.error(str(bad))
    if len(args.ids) > 1:
        text, missing = show_all(spec, conv, args.ids)
        print(text, end="")
        return 1 if missing else 0
    try:
        print(show(spec, conv, args.ids[0] if args.ids else None), end="")
    except NothingNamed:
        print(f"goldspec: {nothing_named(args.ids[0])}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["show"]:
        return _show(argv[1:])
    parser = argparse.ArgumentParser(prog="goldspec", description=__doc__.splitlines()[0],
                                     epilog="goldspec show [ID] [--spec DIR] prints one part of "
                                            "the spec by id: a step, a requirement or a chapter's "
                                            "step titles.",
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

    if args.spec is None:
        # `spe1-1-sr3`: a reader is as likely to be standing in the spec as beside it.
        here = Path.cwd()
        beneath = here / "spec"
        spec = locate_spec(here)
        # Only a check falls back to the defaults: a project that took them writes no file.
        checking = not (args.tree or args.readme)
        if spec is None and checking and beneath.is_dir():
            spec = beneath
        if spec is None:
            flag = " --tree" if args.tree else " --readme" if args.readme else ""
            print(f"goldspec: no {here / CONFIG_NAME} or {beneath / CONFIG_NAME}"
                  f"{' and no spec directory' if checking else ''} — name the spec: "
                  f"goldspec{flag} DIR", file=sys.stderr)
            return 2
        if spec == beneath:
            spec = Path("spec")  # as it is typed, so the run's lines name it that way
    else:
        spec = Path(args.spec)
    if not spec.is_dir():
        parser.error(f"no spec directory at {spec} — goldspec checks a spec you have written")

    # The project's own conventions, from the project's own file, by the loader an adopter's
    # gate-as-test calls too. This line used to build them from the module defaults with no way to
    # override, so the only specs the command could read were the ones whose ids already looked like
    # ours: a spec namespaced `sh` was told it "declares no subjects at all", which reads as a
    # verdict on the spec rather than as the command having been handed the wrong strings.
    try:
        conv = conventions_for(spec, siblings=tuple(Path(s) for s in args.sibling))
    except ConfigError as bad:
        parser.error(str(bad))

    if args.tree:
        # `spe1-1-ur2`: where to start, and the order after it. A reading aid, so it checks nothing
        # and always exits 0; whether the corpus is one tree is the gate's to say.
        from goldspec.specgate import render_reading_order

        print(render_reading_order(spec, conv), end="")
        return 0

    if args.readme:
        # `spe1-1-sr2`: written on request, and never over one the author already has.
        from goldspec.specgate import README, readme_text

        where = spec / README
        if where.exists():
            print(f"kept     {where}  (already present — left as it is)")
        else:
            where.write_text(readme_text(spec, conv), encoding="utf-8")
            print(f"wrote    {where}")
        return 0

    # Which strings this run judged the spec by, on stderr so stdout stays exactly the gate's report
    # (`spe6-3-7`). Printed on every run, including the clean ones: every fault this command can report
    # is phrased as a verdict on the spec, and where the real cause is a convention mismatch the
    # reader has no way to suspect it. Naming the basis is what makes a wrong verdict diagnosable
    # instead of a reason to conclude the method does not fit.
    source = find_config(spec)
    print(f"goldspec: conventions from {source}" if source
          else f"goldspec: no {CONFIG_NAME} found — checking against the defaults", file=sys.stderr)
    # The strings themselves now travel on the report, so a library caller sees the same basis the
    # command does. Only WHICH FILE they came from is the command's to say — `check_spec_directory`
    # is handed a `Conventions` and never learns where it was read from.

    report = check_spec_directory(spec, conv, cited_from=spec.parent)

    # What the run actually read, on stderr beside the conventions and for the same reason: stdout
    # is exactly the gate's problems and their count (`spe6-3-7`), and a line of context there would be
    # a view stating something its source does not.
    #
    # Printed at all because `Report.checked` says of itself that it matters as much as `problems`
    # — a run that checked nothing and found nothing is not a pass — and the command had been
    # computing every one of these lines and dropping them. So `0 fault(s)` was the whole output
    # whether the gate had read seven chapters or none, and the observations three pages of
    # documentation promise a reader ("the run says what it saw and you decide") were never said.
    for line in report.checked:
        print(f"goldspec: {line}", file=sys.stderr)
    # `spe5-ur11`: the one command that is the author's next step, said once and only when there is one.
    if report.next_step:
        print(f"goldspec: next: {report.next_step}", file=sys.stderr)

    # Read straight off the report, never through `getattr(report, ..., default)`. This line spent
    # its whole life as `getattr(report, "faults", None) or []` — an attribute `Report` has never
    # had — so every run printed no faults and exited 0 whatever the spec contained. The guard is
    # what made it silent: a plain attribute access on a name that moved raises, and a crash on the
    # first run is cheap. A default turns the same mistake into a gate that passes unconditionally,
    # which is the one failure this command exists to make impossible.
    for problem in report.problems:
        print(problem)
    print(f"{len(report.problems)} fault(s) in {spec}")
    return 1 if report.problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
