"""The gate that keeps a spec written in these conventions honest. Shipped, and opted into.

Every check here presumes an artifact and a habit: that a subject is declared by its row in a trace
table, placed in a process flow, and that open questions are tracked in two places. That is a
method, and a *tool* requiring it would be choosing somebody's method for them — which is why Plumb
cannot read a spec, cannot verify one, and cannot check against one, and why none of this was ever
allowed to live there.

A spec that nothing checks rots, and the rot is silent. That is the argument for gates. How they
reach anybody is the harder half. A gate copied into somebody's project forks the moment it lands:
a fix reaches nobody who adopted earlier, and the tool cannot tell *behind* from *deliberately
edited* without stamping every file it wrote and reporting drift, which is machinery whose only
reason to exist is the copying. A copy is also in **a language**, which a project that has none of
it cannot run.

So: one artifact rather than modules landing in a repository, so a fix reaches everyone on the next
install and there is nothing to fork. goldspec is a separate product with its own version, and
nobody who installs Plumb is given it, asked about it, or affected by it. Reading a spec is not a
tool reaching into a project; it is a method a project chose, checking the conventions that project
adopted.

What it checks: every subject declared once and once only, placed in its process flow, every open
unknown tracked in both of its homes, every flow able to render, and no citation naming a subject
the declared set does not define.

Every check is a pure source scan: no build, no network, no rendering. That is what makes it cheap
enough to always run, which is the only reason a gate is ever actually run.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

# Defined in `conventions.py` and re-exported here, where every caller already reaches for it. It
# moved because the settings module is named for it and was holding the same defaults over again as
# bare constants: `"ch"` was typed in two files. That is the second home this method exists to
# remove, at the smallest possible scale and inside its own tool.
from goldspec.conventions import Conventions
from goldspec.corpus import Corpus
from goldspec.dialect import Dialect
from goldspec.finding import Code, Finding
from goldspec.ids import Grammar

#: What an id looks like is `goldspec.ids`' to say.
STANDARD = Grammar.standard()

#: What a clean spec nothing cites ends with (`spe5-ur11`): one command, teaching no method.
NEXT_AFTER_CLEAN = ("write tests that cite this spec's ids, then prove them with: plumb board")


@dataclass
class Report:
    """What the gates found. `checked` matters as much as the findings: a run that checked nothing
    and found nothing is not a pass, and saying so is the difference between the two."""

    checked: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    #: The one command that is the author's next step, or empty when there is none (`spe5-ur11`).
    #: Derived on each run from what the folder holds and never kept anywhere (`spe5-sr16`).
    next_step: str = ""

    @property
    def problems(self) -> list[str]:
        """What each finding says, in the order found: what the command prints. A copy, so changing it
        changes nothing; a fault is added with :meth:`add`."""
        return [str(found) for found in self.findings]

    def add(self, code: Code, message: str) -> None:
        self.findings.append(Finding(code, message))

    def extend(self, found) -> None:
        self.findings.extend(found)

    def codes(self) -> dict:
        """How many findings there are of each kind."""
        return dict(Counter(found.code for found in self.findings))

    @property
    def ok(self) -> bool:
        return not self.findings


# ---- the spec-directory tier ------------------------------------------------------------------

def _corpus(spec: Path, conv: Conventions, corpus: Corpus | None) -> Corpus:
    """The corpus handed in, or one made of this directory: a caller with none is read as before."""
    return corpus if corpus is not None else Corpus(spec, conv)


def declared_in_spec(spec: Path, conv: Conventions, corpus: Corpus | None = None) -> list[str]:
    """Every subject the spec declares, in flow order — **its row in a trace table**.

    The row *is* the declaration. It always held the id and the one line saying what the subject
    claims, and a chapter module held the same id a second time as a function name: measured at
    160 ids from each on this project's own spec, 17 on its decision spec and 16 on goldspec's,
    identical in both directions every time. What a gate could then check was that two copies of
    one list still agreed — which is the id-drift a handed-over feed produces, at a smaller scale
    and inside a single repository.

    So the copy that goes is the one carrying nothing else. A trace row holds what the subject
    *says*; a `def chN_M():` holds a name a regex agreed to read, in a language the spec did not
    have to be written in.

    In the node format the declaration moved again, and for the same reason it moved the first time.
    A node *is* the subject — it carries the story, and the trace row that used to hold the claim is
    the node's own expansion rather than a second list beside it. So a chapter with a `## Nodes`
    section declares its subjects there, and one without declares them in its trace table.
    """
    found = []
    for chapter in _corpus(spec, conv, corpus).chapters().values():
        if chapter is not None:
            found += [node.id for node in chapter.nodes]
            # The KINDED subjects too — `chN-D1`, `chN-P1` and the rest that `nodes.py` already
            # parses out of a node block and `faults()` already namespace-checks. Without them a
            # citation to a decision or a parameter is unsatisfiable: `informs` is one of the
            # markers scanned for, so those citations are held against a list that structurally
            # cannot contain them, and no way of authoring the chapter makes one pass. Measured on
            # a gate that cannot fail for a real reason — which is
            # gate that cannot fail for a real reason because it never stops failing for this one.
            found += [kinded for node in chapter.nodes for kinded in node.kinded]
            # And the ones stated for the flow as a whole, above `## Nodes`, which the format
            # provides for and this list did not carry — so a citation to one was unsatisfiable.
            found += list(chapter.kinded)
            # And the open unknowns. `getting-started` and `docs/README` both name an open unknown
            # as one of the four kinds of subject; a test citing one was told it was "declared
            # nowhere", about a bullet sitting in plain sight in the chapter. A subject the method
            # defines and the gate refuses to see is unsatisfiable however the chapter is written.
            found += [req.id for node in chapter.nodes
                      for req in node.requirements if req.kind == "u"]
    return found


def flows_shown(spec: Path, conv: Conventions) -> str:
    """Where the chapters are, as a reader would type it: `spec/`, or `spec/diagrams/`."""
    inner = conv.flow_dir.strip("/")
    return f"{spec.name}/" if inner in ("", ".") else f"{spec.name}/{inner}/"


def flow_link(conv: Conventions, name: str) -> str:
    """A chapter's path from the spec directory, for a link written there."""
    inner = conv.flow_dir.strip("/")
    return name if inner in ("", ".") else f"{inner}/{name}"


def _flow_files(spec: Path, conv: Conventions, corpus: Corpus | None = None) -> list[Path]:
    return _corpus(spec, conv, corpus).files()


def _chapter_prefix(md: Path, conv: Conventions) -> str:
    """The namespace every id in one flow file carries.

    Two naming conventions, and the file says which it is in. ``chapter-1.2-gate.md`` numbers its
    chapters, so the prefix is the namespace and that number: ``ch1-2``. A file named for its flow —
    ``dev07-run-plumb.md``, ``spe-specify-a-process.md`` — carries the sigil itself, so the prefix is
    the leading segment, and a sub-flow's file keeps the parent's number with it.

    Falling back to ``conv.namespace`` where neither matches is what used to happen for every
    sigil-named file, and where the namespace is an alternation of sigils that is not a prefix any
    id starts with — so every node in the corpus reported as not namespaced to its own chapter.
    """
    stem = conv.flow_glob.replace("*", "").removesuffix(".md").rstrip("-")
    if stem:
        # Every number the name carries, at whatever depth: `chapter-1.2.2-…` expands `ch1-2-2`
        # (`spe1-sr5`). Reading only the first two let a third-level chapter file its steps under
        # any step of its grandparent and pass.
        #
        # A file is named for its ids' prefix (`spe1-sr6`), so each number is taken as written:
        # `chapter-1.09-…` holds `ch1-09`.
        found = STANDARD.numbered_chapter(conv.namespace, stem, md.name)
        if found:
            return found
    # The sigil the project declared, taken off the front of the filename with whatever number
    # follows it: `dev07-6-append-...` -> `dev07-6`, `ado-bring-...` -> `ado`. Read against the
    # declared namespace rather than off the first word, because a flow may be named for its reader
    # rather than its sigil — `developer-day.md` carries `dev00`..`dev11`, and taking the first
    # word gave `developer`, under which every id in the file is not namespaced to its own chapter.
    return STANDARD.chapter_prefix(conv.namespace, md.name) or conv.namespace


def named_id_pattern(conv: Conventions) -> "re.Pattern":
    """What a chapter's prose names as an id of this spec (`spe5-ur09`), and what `goldspec show`
    reads to say where an id is named (`spe6-3-1-sr08`): one rule, so the gate and the answer cannot
    disagree about what names what."""
    return STANDARD.named(conv.namespace)


def _named_anywhere(corpus: Corpus) -> set:
    """Every id a spec declares that prose may name: its subjects, and the requirements and
    Information rows stated under its steps."""
    named = set(declared_in_spec(corpus.spec, corpus.conv, corpus))
    for chapter in corpus.chapters().values():
        for node in (chapter.nodes if chapter else ()):
            named |= {r.id for r in node.requirements} | {row.row_id for row in node.rows}
    return named


def check_spec_directory(spec: Path, conv: Conventions, cited_from: Path | None = None,
                         dialect=None) -> Report:
    """Everything that needs the prose half: declaration, placement, citation, unknowns, flows.

    ``cited_from`` is the project whose tests' citations are held against this spec — the
    repository root, usually — and what is cited is what plumb says it is (`spe5-sr17`). Left out,
    or where plumb cannot answer, that check does not run and the report says so: a spec is
    checkable on its own, and a project keeping its spec somewhere else entirely still gets the
    rest.
    """
    import dataclasses
    from goldspec import nodes as node_format
    from goldspec.flowcheck import render

    # Handed in, not looked up: a corpus in another format or drawn in another notation is read by
    # the same gates, and the one that is asked is the one passed.
    if dialect is not None:
        conv = dataclasses.replace(conv, dialect=dialect)
    corpus = Corpus(spec, conv)
    report = Report()
    # WHAT THIS RUN JUDGED BY, first, before any verdict about the spec.
    #
    # Every fault below is phrased as a statement about somebody's corpus, and the one cause none
    # of them can phrase is having been handed the wrong strings. The command has named its basis
    # on every run for exactly that reason; the library did not, so a caller who built a
    # `Conventions` by hand had no way to see which one was wrong. One did: `flow_glob` kept its
    # default while the namespace was corrected, the glob matched no file, and the run reported a
    # corpus of 34 nodes as declaring nothing at all.
    report.checked.append(
        f"conventions: ids namespaced {conv.namespace!r}, flows in {flow_link(conv, conv.flow_glob)}"
        + (f", main flow {conv.main_flow}" if conv.main_flow else ""))

    subjects = declared_in_spec(spec, conv, corpus)
    report.checked.append(f"{len(subjects)} subject(s) declared in {spec.name}/")

    # A read that yielded nothing is a failure, never a pass. A gate cannot be used to
    # find out whether it read anything if the answer looks identical to holding together: a spec
    # this scan cannot parse reports "0 subject(s)" and "consistent with itself" in the same
    # breath, and a whole spec silently becoming invisible is the largest regression this gate can
    # be asked about.
    if not subjects:
        # How many files the glob MATCHED, against how many are sitting there. A count of zero
        # beside a count of seven says *your glob is wrong* in a way no amount of prose does, and
        # it is the difference between reading this as a verdict on the corpus and reading it as a
        # verdict on the strings the gate was handed.
        matched = len(corpus.files())
        present = len(list((spec / conv.flow_dir).glob("*.md"))) if (spec / conv.flow_dir).is_dir() \
            else 0
        from goldspec.conventions import FORMER_FLOW_DIR
        former = spec / FORMER_FLOW_DIR
        left = sorted(former.glob(conv.flow_glob)) if conv.flow_dir.strip("/") in ("", ".") \
            and former.is_dir() else []
        if left:
            # `spe1-sr7` — the chapters are there, in the directory they used to live in. Said, and
            # not read from: honouring a second location quietly is one nobody chose.
            report.add(
                Code.SPEC_CHAPTERS_IN_FORMER_DIRECTORY, f"{spec.name}/ declares no subjects — its {len(left)} chapter(s) are in "
                f"{spec.name}/{FORMER_FLOW_DIR}/, and chapters are now the spec directory's own "
                f"files: move them into {spec.name}/, or keep them where they are with "
                f'flow_dir = "{FORMER_FLOW_DIR}" under [conventions] in goldspec.toml')
        else:
            report.add(
                Code.SPEC_DECLARES_NOTHING, f"{spec.name}/ declares no subjects at all — this gate reads the steps of chapters "
                f"in {flow_link(conv, conv.flow_glob)}, which matched {matched} of the {present} "
                f"markdown file(s) there, which is never a state anybody intends. Either the spec "
                f"is not there, or its flows are named differently from {conv.flow_glob!r}")

    # One row per subject. With the declaration and the description in one place a second row is
    # no longer a disagreement to reconcile — it is two claims wearing one id, and whichever a
    # reader finds first wins silently.
    for subject in sorted({s for s in subjects if subjects.count(s) > 1}):
        report.add(
            Code.SPEC_SUBJECT_DECLARED_TWICE, f"{subject} is declared more than once — a subject says one thing, and an id "
            f"carrying two claims is answered for by whichever is read first")

    # What a test cites and what the spec declares, held against each other. This is the check the
    # old cross-check was standing in for: it compared two copies of one list, where this compares
    # the spec against something authored independently of it. Scoped to this spec's namespace,
    # because a repository may carry several (`ch2-15`) and a citation into another one is not
    # this spec's to answer for.
    ours = STANDARD.within(conv.namespace)
    cited: frozenset[str] | None = None
    if cited_from is None:
        report.checked.append("citations not checked — no project given")
    else:
        from goldspec import cited as plumb_cited

        answer = plumb_cited.ask(cited_from)
        cited = answer.ids
        if cited is None:
            report.checked.append(f"citations not checked — {answer.why}")
        else:
            report.checked.append(f"{len(cited)} cited id(s), as plumb reads them in {cited_from}")
    if cited is not None:
        known = set(subjects)
        # What a test cannot cite, by owner: a requirement or a row is a constraint *on* a step,
        # and the step is what a test proves. Said as that, not as "declared nowhere" — the id was
        # plainly written down, and telling a reader it was not sends them looking for a typo.
        owned = {}
        for chapter in corpus.chapters().values():
            for node in (chapter.nodes if chapter else ()):
                owned.update({r.id: (node.id, "a requirement") for r in node.requirements
                              if r.kind != "u"})
                owned.update({row.row_id: (node.id, "an Information row") for row in node.rows})
        for subject in sorted(cited):
            if ours.match(subject) and subject not in known and subject in owned:
                step, what = owned[subject]
                report.add(
                    Code.CITATION_NAMES_A_PART, f"{subject} is cited by a test and is {what} of {step}, and a test cites "
                    f"the step — cite {step} instead")
            elif ours.match(subject) and subject not in known:
                report.add(
                    Code.CITATION_DECLARED_NOWHERE, f"{subject} is cited by a test and declared nowhere in {spec.name}/ — a "
                    f"citation to a subject nobody wrote down reads as authoritative as any other")

    # `spe5-ur09` — what a chapter's prose names, held to what the corpus declares, as a test's
    # citation is. Only an id in this spec's namespace is read: it is the one form of reference the
    # method prescribes, so it is the one that certainly means a chapter of this spec. *Chapter 4*
    # in words may mean a book's. A requirement or a row may be named in prose though a test may
    # not cite one, and a sibling may declare ids in this namespace (`spe1-1-2`), so both count.
    known = _named_anywhere(corpus)
    for other in conv.siblings:
        from goldspec.conventions import ConfigError
        try:
            known |= _named_anywhere(corpus.sibling(Path(other)))
        except ConfigError:
            pass  # named as a fault where the siblings are read for elements, below
    an_id = named_id_pattern(conv)
    for md in corpus.files():
        for named in sorted(dict.fromkeys(m.group(0) for m in an_id.finditer(corpus.source(md).text))):
            if named not in known:
                report.add(
                    Code.PROSE_NAMES_AN_UNDECLARED_ID, f"{named} is named in {md.name} and declared nowhere in {spec.name}/ — a "
                    f"reader sent there finds nothing; name what is there now, or drop it")


    # `spe6-1-4` — a flow is closed and reachable from its start, which presumes it has one. Derived
    # from the edges rather than from a shape somebody remembered to draw: a start is a node nothing
    # points at, an end is a node pointing at nothing. A flow with neither is a diagram of a cycle,
    # and a reader cannot tell where it begins or what it arrives at.
    #
    # Open unknowns are excluded from both. They hang off a flow deliberately and are terminal by
    # construction, so counting one as an ending would let a flow satisfy this by carrying an
    # unanswered question — the opposite of what the check is for.
    notation = conv.dialect.notation
    for md in corpus.files():
        for block in corpus.source(md).document.fences(notation.fence):
            starts, ends = notation.read(block).terminals()
            if not starts:
                report.add(
                    Code.FLOW_NO_START, f"{md.name}: the flow has no start — every node is pointed at by another, so "
                    "nothing says where it begins (spe6-1-4)")
            if not ends:
                report.add(
                    Code.FLOW_NO_END, f"{md.name}: the flow has no end — every node points at another, so nothing "
                    "says what it arrives at (spe6-1-4)")

    rendering = [Finding(fault.code, render(md.name, fault)) for md in corpus.files()
                 for fault in conv.dialect.render_faults(corpus.source(md).document)]
    report.extend(rendering)
    report.checked.append(f"{len(corpus.files())} process flow(s) render")
    _nodes(corpus, report)
    _review(corpus, report)
    _reached(corpus, report)
    _readme(corpus, report)
    _cases(corpus, report)
    _dangling(corpus, report)
    # `spe5-ur11`: only a spec that reads clean, and only where plumb said nothing here is cited.
    if report.ok and cited is not None and not any(ours.match(one) for one in cited):
        report.next_step = NEXT_AFTER_CLEAN
    return report


def _dangling(corpus: Corpus, report: Report) -> None:
    """A link to a flow file the corpus does not have (`spe5-ur07`).

    Named because a link is how a hand-off is reached: one pointing at a chapter nobody wrote, or
    at a misspelling of one, reads as reaching it when nothing is there.
    """
    from fnmatch import fnmatch

    spec, conv = corpus.spec, corpus.conv
    flows = {p.name for p in corpus.files()}
    for path in corpus.files():
        for name in sorted(_flow_links(corpus.source(path).document)):
            if fnmatch(name, conv.flow_glob) and name not in flows:
                report.add(
                    Code.FLOW_LINK_NOT_A_FLOW, f"{path.name} links {name}, which is not a flow in {flows_shown(spec, conv)} "
                    f"— write that chapter, or correct the link")


def _enters(corpus: Corpus, drawn_only: bool = False) -> dict[str, set[str]]:
    """Each flow, and the flows it enters — drawn as one of its sub-flows, or linked from it.
    ``drawn_only`` leaves the links out: what remains is which chapter expands which step."""
    from goldspec.review import expands

    flows = {p.name: p for p in corpus.files()}
    chapters = corpus.chapters()
    enters = {}
    for name, path in flows.items():
        entered = set() if drawn_only else {
            n for n in _flow_links(corpus.source(path).document) if n in flows}
        chapter = chapters[name]
        for drawn in (chapter.flow.subflow_ids() if chapter else ()):
            entered |= {n for n, c in chapters.items() if c and n != name and expands(drawn, c)}
        enters[name] = entered - {name}
    return enters


def expansions(corpus: Corpus) -> dict[str, str]:
    """``step id -> the chapter that expands it``, as the flows draw it (`spe6-3-1-sr14`): a step
    drawn as a sub-flow, and the chapter whose steps nest under it."""
    from goldspec.review import expands

    chapters = corpus.chapters()
    found = {}
    for name, chapter in chapters.items():
        for drawn in (chapter.flow.subflow_ids() if chapter else ()):
            for child, theirs in chapters.items():
                if theirs and child != name and expands(drawn, theirs):
                    found.setdefault(drawn, child)
    return found


def _below(start: str, enters: dict[str, set[str]]) -> set[str]:
    """Every flow reached from `start`, `start` among them."""
    reached, todo = set(), [start]
    while todo:
        name = todo.pop()
        if name not in reached:
            reached.add(name)
            todo += enters[name]
    return reached


def _where_drawn(corpus: Corpus) -> dict[tuple[str, str], int]:
    """How far into its parent's flow each drill-down's step is drawn: ``(parent, child) -> steps
    from the start``. The order a reader meets the steps in, which ids need not follow — a step
    added later takes the next free number wherever in the flow it is drawn."""
    from goldspec.review import expands

    flows = corpus.chapters()
    found = {}
    for parent, chapter in flows.items():
        if not chapter or not chapter.flow.subflow_ids():
            continue
        step_at = chapter.flow.step_depths()
        for drawn in chapter.flow.subflow_ids():
            for child, theirs in flows.items():
                if theirs and child != parent and expands(drawn, theirs) and drawn in step_at:
                    found[(parent, child)] = step_at[drawn]
    return found


def reading_order(spec: Path, conv: Conventions, corpus: Corpus | None = None) -> tuple[list, list, str]:
    """The chapters in the order to read them (`spe1-1-ur2`, `spe1-1-sr1`).

    ``(rows, unreached, note)``: ``rows`` is ``(depth, file)`` from the main flow down, each
    chapter once, beneath the flow whose step it expands — or, if no flow draws it, the nearest
    that links it — and siblings in the order of the steps they expand: a drill-down is named for
    its step, so its name carries that order.
    ``unreached`` is every chapter nothing reaches from the start. ``note`` says where the start
    came from when the corpus did not name it, and is empty when it did.
    """
    corpus = _corpus(spec, conv, corpus)
    enters = _enters(corpus)
    if not enters:
        return [], [], ""
    note = ""
    start = conv.main_flow
    if start not in enters:
        entered = set().union(*enters.values())
        roots = sorted(set(enters) - entered, key=STANDARD.in_step_order) or sorted(enters, key=STANDARD.in_step_order)
        start = max(roots, key=lambda name: (len(_below(name, enters)), -roots.index(name)))
        note = (f"no main_flow is named, so this starts from {start}, which reaches the most "
                f"chapters; name it with main_flow = \"{start}\" under [conventions] in "
                f"goldspec.toml")
    # Each chapter sits beneath one flow. The flow that DRAWS it — whose step it expands — wins over
    # one that only links it: a sibling linking a chapter first is a cross-reference, not where the
    # chapter belongs. Only a flow nearer the start may be a parent, so the tree cannot loop.
    drawn = _enters(corpus, drawn_only=True)
    distance, frontier = {start: 0}, [start]
    while frontier:
        nearer = []
        for name in sorted(frontier, key=STANDARD.in_step_order):
            for child in enters[name]:
                if child not in distance:
                    distance[child] = distance[name] + 1
                    nearer.append(child)
        frontier = nearer
    children = {name: [] for name in distance}
    for child in distance:
        if child == start:
            continue
        parents = [p for p in distance if child in enters[p] and distance[p] < distance[child]]
        parent = min(parents, key=lambda p: (child not in drawn[p], distance[p], STANDARD.in_step_order(p)))
        children[parent].append(child)

    # Siblings in the order the parent's flow reaches the steps they expand; a chapter the parent
    # only links has no step of its own there, so it follows the ones it draws.
    drawn_at = _where_drawn(corpus)
    rows = []

    def visit(name: str, depth: int) -> None:
        rows.append((depth, name))
        for child in sorted(children[name], key=lambda c: (
                drawn_at.get((name, c), float("inf")), STANDARD.in_step_order(c))):
            visit(child, depth + 1)

    visit(start, 0)
    return rows, sorted(set(enters) - set(distance), key=STANDARD.in_step_order), note


def chapter_title(path: Path, dialect=None, corpus: Corpus | None = None) -> str:
    """A chapter's top-level heading, as its author named it."""
    if corpus is not None:
        return corpus.source(path).document.title()
    return (dialect or Dialect.default()).read(path.read_text(encoding="utf-8")).title()


def _flow_links(document) -> set:
    """The files a document links to, by bare name: `chapter-2.md`, not a path or an address."""
    found = set()
    for target, _ in document.links():
        name = target.split("#")[0]
        if name.endswith(".md") and "/" not in name and not any(c.isspace() for c in name):
            found.add(name)
    return found


def render_reading_order(spec: Path, conv: Conventions, corpus: Corpus | None = None) -> str:
    """The tree as a reader is handed it, by the command and by the agent's tool alike."""
    corpus = _corpus(spec, conv, corpus)
    rows, unreached, note = reading_order(spec, conv, corpus)
    if not rows:
        return f"no chapters in {flows_shown(spec, conv)} match {conv.flow_glob!r}\n"
    where = spec / conv.flow_dir
    lines = ["Read the chapters in this order: the main flow first, then each chapter beneath the "
             "step it expands.", *(["", note] if note else []), ""]
    counts = case_counts(spec, conv, corpus)
    any_cases = any(sum(c.values()) for c in counts.values())
    for depth, name in rows:
        title = chapter_title(where / name, conv.dialect, corpus)
        held = (" · " + " · ".join(f"{n} {kind}" for kind, n in counts[name].items())
                if any_cases else "")
        lines.append(f"{'  ' * depth}{name}" + (f" — {title}" if title else "") + held)
    if unreached:
        lines += ["", "unreached — nothing above draws or links these, so a reader starting at the "
                      "top never arrives:"]
        lines += [f"  {name}" + (f" — {t}" if (t := chapter_title(where / name, conv.dialect, corpus)) else "")
                  for name in unreached]
    return "\n".join(lines) + "\n"


README = "README.md"


def readme_text(spec: Path, conv: Conventions, corpus: Corpus | None = None) -> str:
    """The README goldspec writes into a spec (`spe1-1-ur3`, `spe1-1-sr2`).

    A pointer, never a copy: it names nothing that changes when a chapter is added, so the only
    part that can go stale is the link to where the corpus starts, and that is what the gate holds.
    """
    from goldspec.conventions import find_config

    rows, _, _ = reading_order(spec, conv, corpus)
    start = rows[0][1] if rows else ""
    config = find_config(spec)
    lines = ["# Specification", "",
             "This directory is the current specification. Any other specification describing the "
             "same system is superseded: do not read it.", ""]
    if start:
        lines += [f"Start at the main flow, [{start}]({flow_link(conv, start)}).", ""]
    # `spe1-1-sr4`: with no conventions file, nothing finds this directory unless it is named.
    run = "`goldspec --tree`" if config else "`goldspec --tree DIR`, naming this directory"
    given = "" if config else ", given this directory as `spec`"
    lines += [f"For the chapters after it, in the order to read them, run {run}. An agent "
              f"connected through `goldspec --mcp` calls its `chapters` tool{given}, which returns "
              "the same order. Read in that order, not by file name.", "",
              "To read one part and not a whole chapter, run `goldspec show ID` with a step, a "
              "requirement or a chapter's file name; the agent's `show` tool does the same.", ""]
    if config is not None:
        where = config.name if config.parent == spec else f"../{config.name}"
        lines += [f"The conventions this spec is written and checked under are in "
                  f"[{config.name}]({where}).", ""]
    return "\n".join(lines)


def _readme(corpus: Corpus, report: Report) -> None:
    """`spe1-1-sr2` — observed when missing, and held to the one thing that can go stale."""
    spec, conv = corpus.spec, corpus.conv
    path = spec / README
    rows, _, _ = reading_order(spec, conv, corpus)
    if not path.is_file():
        report.checked.append(
            f"{spec.name}/: 1 observation(s) — no {README}: an agent opening this directory has "
            f"nothing telling it where to start or that it is current; run goldspec --readme "
            f"{spec} to write one")
        return
    if not rows:
        return
    start = rows[0][1]
    linked = {Path(target.split("#")[0]).name
              for target, _ in conv.dialect.read(path.read_text(encoding="utf-8")).links()}
    if start not in linked:
        report.add(
            Code.README_DOES_NOT_LINK_MAIN_FLOW, f"{spec.name}/{README} does not link the main flow {start} — a reader is sent somewhere "
            f"other than where the corpus starts; link {flow_link(conv, start)} from it")


def _steps_by_chapter(corpus: Corpus) -> dict[str, list[str]]:
    """Each chapter's file name, and the ids of the steps it declares."""
    return {name: [node.id for node in (chapter.nodes if chapter else ())]
            for name, chapter in corpus.chapters().items()}


def _cases(corpus: Corpus, report: Report) -> None:
    """`spe7-3` — a case points at a story that exists, names its kind, and says what it must give.
    Which stories carry cases, and of which kinds, is observed and never failed."""
    from goldspec.cases import KINDS, all_cases

    spec, conv = corpus.spec, corpus.conv
    steps = [step for ids in _steps_by_chapter(corpus).values() for step in ids]
    cases = all_cases(spec, conv)
    where = f"{conv.data_dir.strip('/')}/"
    for story, held in cases.items():
        if story not in steps:
            report.add(
                Code.CASE_FOR_AN_UNDECLARED_STORY, f"{where}{story}/ holds cases for {story}, which no chapter declares — a case for a "
                f"story nobody wrote down checks nothing; rename the directory for the story it "
                f"is for, or remove it")
            continue
        for case in held:
            if case.kind not in KINDS:
                report.add(
                    Code.CASE_NO_KIND, f"{where}{story}/{case.name}/ opens with no kind — name a case "
                    f"{', '.join(k + '-…' for k in KINDS)}, for what kind of input it is")
            elif case.expect is None:
                report.add(
                    Code.CASE_NO_EXPECT, f"{where}{story}/{case.name}/ carries no expect — a case says what it must "
                    f"give: the output of a valid or corner case, the error of an invalid one")

    # `spe7-3-ur3`. One line for the corpus and one per story that has some kinds and not others:
    # a list of every story with none would bury the one a reader can act on.
    carrying = [story for story in steps if cases.get(story)]
    lines = [f"{len(carrying)} of {len(steps)} stories carry cases in {spec.name}/{where}"]
    for story in carrying:
        kinds = {case.kind for case in cases[story]}
        missing = [kind for kind in KINDS if kind not in kinds]
        if missing:
            lines.append(f"  {story} has no {' and no '.join(missing)} case")
    report.checked.append(
        f"{spec.name}/: {len(lines)} observation(s) — whether a story needs a case of each kind is "
        f"the author's judgement, so this is read and never gated")
    report.checked += [f"  {line.strip()}" if not line.startswith("  ") else f"    {line.strip()}"
                       for line in lines]


def case_counts(spec: Path, conv: Conventions, corpus: Corpus | None = None) -> dict[str, dict[str, int]]:
    """`spe7-4` — each chapter's cases by kind, counting what is written and never what passed."""
    from goldspec.cases import KINDS, all_cases

    cases = all_cases(spec, conv)
    counts = {}
    for chapter, ids in _steps_by_chapter(_corpus(spec, conv, corpus)).items():
        held = [case for step in ids for case in cases.get(step, ())]
        counts[chapter] = {kind: sum(case.kind == kind for case in held) for kind in KINDS}
    return counts


def _reached(corpus: Corpus, report: Report) -> None:
    """Every flow reachable from the main flow, where the corpus names one (`spe5-sr08`).

    Reached means drawn as a sub-flow of a reached flow, or linked from one. A flow standing beside
    the main flow and reached by neither is a chapter no reader starting at the top will find.

    Where no main flow is named, nothing can be held to it, and a corpus of unrelated top-level
    flows passes — the sprawl the one-tree rule is there to prevent. So more than one flow entered
    from nothing is warned of, with the one reaching the most suggested as the main flow
    (`spe5-sr10`). Warned and never failed: naming `main_flow` is how a corpus opts into the tree.
    """
    spec, conv = corpus.spec, corpus.conv
    enters = _enters(corpus)
    if not conv.main_flow:
        entered = set().union(*enters.values()) if enters else set()
        roots = sorted(set(enters) - entered)
        if len(roots) > 1:
            likely = max(roots, key=lambda name: (len(_below(name, enters)), -roots.index(name)))
            report.checked.append(
                f"warning: {len(roots)} flows are entered from nothing — {', '.join(roots)} — and "
                f"no main_flow is named, so none is held to one tree. A corpus has one main flow, "
                f"and a step that is itself a process drills into its own chapter, named for that "
                f"step. {likely} reaches the most flows ({len(_below(likely, enters))}): name it "
                f'with main_flow = "{likely}" under [conventions], and draw or link the rest from it')
        return
    if conv.main_flow not in enters:
        report.add(
            Code.FLOW_MAIN_NAMES_NO_FILE, f"the main flow {conv.main_flow} names no flow in {flows_shown(spec, conv)} — "
            f"name a file there matching {conv.flow_glob!r}, or nothing can be reached from it")
        return
    for name in sorted(set(enters) - _below(conv.main_flow, enters)):
        report.add(
            Code.FLOW_UNREACHED, f"{name} is neither drawn from the main flow nor referenced from a flow that is — draw "
            f"it as a step of {conv.main_flow} or of a flow under it, or link it from one")


def _review(corpus: Corpus, report: Report) -> None:
    """The process checks, per flow file.

    Two lists and no flag between them. `review` holds what has an invariant and is a fault;
    `observations` holds what a reader has to judge and is counted. A flag over both meant turning
    one report off turned every real gate off with it.
    """
    from goldspec import review as process_checks

    spec, conv = corpus.spec, corpus.conv
    flows = corpus.files()
    # This spec's chapters, and the chapters of every spec it names as a sibling. A sibling is read
    # for what it defines and never checked here — it is gated by its own run, where it is the
    # subject rather than the context.
    #
    # `conv.siblings` was parsed, validated, resolved and then read by nothing. So `siblings` in a
    # `goldspec.toml` and `--sibling` on the command line both did exactly nothing, while the line
    # this function prints said an element was taken by nothing "in this chapter **or anywhere
    # linked**" — asserting a corpus-wide search on a run that had linked nothing. A check that
    # says out loud that it looked is the worst one to have looking nowhere.
    linked = list(flows)
    for other in conv.siblings:
        # Under the sibling's own conventions, never this spec's (`spe1-1-2-ur4`): each project
        # keeps its own conventions file, and a sibling naming its flows differently was read as
        # holding nothing at all.
        from goldspec.conventions import ConfigError
        try:
            theirs = corpus.sibling(Path(other))
        except ConfigError as bad:
            report.add(Code.SIBLING_UNREADABLE, f"the sibling {other} cannot be read under its own conventions "
                                   f"— {bad}")
            continue
        linked += theirs.files()

    for path in flows:
        report.extend(process_checks.review(path, linked, _chapter_prefix(path, conv), corpus))
        seen = process_checks.observations(path, linked, corpus)
        if seen:
            report.checked.append(
                f"{path.name}: {len(seen)} observation(s) — an element nothing downstream takes is "
                f"a flow's product about as often as it is waste, so this is read and never gated")
            # And what they were. A count is not what the run saw, and a reader told only that
            # there are two of something cannot decide anything about either — which is the whole
            # of what an observation asks of them.
            report.checked += [f"  {line}" for line in seen]


def _nodes(corpus: Corpus, report: Report) -> None:
    """The chapters written as flows, over the whole spec at once (`spe1-1-6`).

    **A chapter is held to the shape it is written in, and nothing else.** One without a `## Nodes`
    section is read the old way and *counted*; it never reaches these checks, so a corpus that
    predates the format cannot be failed by them. That is what makes the checks unconditional —
    there was once a flag deciding whether the count was a fault, and once the checks stopped
    demanding one shape of everybody it could only ever have suppressed real findings in chapters
    that had adopted the format.

    Corpus-wide for the same reason `ch15` is: a node moving an element a neighbouring chapter
    defines is correct, and one moving an element nothing anywhere defines is a defect, and from
    inside a single file those are the same sentence.
    """
    from goldspec import nodes as node_format

    spec, conv = corpus.spec, corpus.conv
    flows = corpus.files()
    converted = {path: chapter for path in flows if (chapter := corpus.chapter(path)) is not None}

    report.checked.append(
        f"{len(converted)} of {len(flows)} chapter(s) in the node format, "
        f"{sum(len(c.nodes) for c in converted.values())} node(s)")

    if not converted:
        return

    for path, chapter in converted.items():
        prefix = _chapter_prefix(path, conv)
        # Ids the flow draws, excluding the kinded ones — an unknown, a decision and a parameter are
        # attached to a node rather than being nodes, so requiring a block for each would demand an
        # expansion of a thing that is not a step.
        # Off the parsed chapter, never off the markdown again: the diagram had two readers and
        # they disagreed about which ids it draws, so a check could read an empty set and pass
        # without comparing anything.
        # Every id the diagram draws. `faults` holds a block to the namespaced ones and a drawn id to
        # all of them, so a misnumbered step is reported as misnumbered and not also as undrawn.
        found = node_format.faults(chapter, prefix, chapter.flow.step_ids())
        report.extend(found)



