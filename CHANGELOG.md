# Changelog

What each release gives you, and what to change to take it.

## Unreleased — ask goldspec about a diagram, a line or a chapter from your own program

```python
from goldspec import read_diagram, diagram_faults, requirement_id, read_chapter

flow = read_diagram(text)          # a bare flowchart, or Markdown holding one
flow.nodes, flow.edges             # what is drawn, and the arrows
flow.terminals(), flow.hanging()   # starts and ends; what hangs off the flow
diagram_faults(text)               # [Fault(line, message, code)]
requirement_id("  * ch1-1-ur1 - what it requires")   # "ch1-1-ur1", or None
read_chapter("spec/ord-take-an-order.md").nodes      # its steps
```

Use these in place of your own patterns and of `goldspec.nodes.read`. `diagram_faults` reports what goldspec's gates report, which is less than a Mermaid parser checks.

**Arrows that were read wrongly or not at all.** `A --> B` at the start of a line, and `flowchart LR; A-->B`, drew nothing; `A-->B; C-->D` was read as an arrow from `B` to `D`. All three are now read as written. `A & B --> C` drew nothing and said nothing; it is now a fault naming the line, so a chapter that used it gets a new fault: draw one arrow to a line.

## Unreleased — one name for each thing you can ask, from the shell or through an agent

| You want | Command | Agent tool |
|---|---|---|
| the chapters in reading order | `goldspec tree` | `chapters` |
| the content of ids: `goldspec show ord1 ord1-ur1` | `goldspec show ID...` | `show` with `ids` |
| each step's size and where it sits: `goldspec steps ord2` | `goldspec steps [ID...]` | `steps` |
| the flow a step or chapter draws: `goldspec diagram ord2` | `goldspec diagram [ID]` | `diagram` |
| the faults, all or one id's: `goldspec check --only ord1` | `goldspec check [DIR]` | `gates`, with `id` |

- `goldspec show --source ord1` prints the step's Markdown as written, with its file and first and last line; add `--json` to write it back from a program. The `show` tool takes `source: true`.
- Wherever a spec directory is named, its `goldspec.toml` can be: `goldspec services/review/goldspec.toml`.
- Every verb takes the spec as `--spec DIR`; `check` and `tree` also take it as `goldspec check spec`.
- A command exits `0` when it answered and found nothing wrong, `1` for faults or an id the spec does not have, `2` when there is no spec to read.
- `steps` gives facts to size work from and no verdict. A step's token estimate covers its whole block. `--json` gives the same as JSON.
- `check --only` runs every gate and prints the faults naming the id, or naming an id written in the step that nothing declares, then the count of the others.
- `goldspec spec`, `--tree` and `--mcp` work as before. A spec directory named like a verb is written as a path: `goldspec ./tree`.
- **To change:** the `show` tool takes `ids`, a list; replace `{"id": "ord1"}` with `{"ids": ["ord1"]}`.

## Unreleased — `goldspec show` answers an information row and a glossary term

`goldspec show ord2-inf1` prints the row as the step states it: its direction, what it names, whether it is required and where it comes
from, the file and line it is on, the step that holds it and where else the spec names it. `goldspec show Basket` prints a glossary
term with its meaning and the line it is stated on; the term matches whatever its case, an id of any other kind is answered before a
term of the same spelling, and a term stated in two chapters is printed once for each. Both go through the `show` tool as well and mix
with any other id in one call. A decision or parameter (`ord-P1`) was already answered.

## Unreleased — a flow's arrows are all read, or named

A flowchart drawn with a two-way arrow was read as if the arrow were not there, and so was one drawn
with any line the reader has no reading for. Neither said so. Found by a team checking a key built
from its own flowcharts against an independent parse of them: 39 of 40 agreed, and the one that did
not was `CONVERSE <--> ASK`.

**A two-way arrow is an arrow each way.** `A <--> B`, `A <==> B`, `A <-.-> B`, and the labelled
forms `A <-->|text| B` and `A <-- text --> B`, are read as `A --> B` and `B --> A`, wherever the flow
is read: the gate that finds a flow's start and end, `goldspec`'s own checks, and anything built on
`goldspec.flowcheck`. Inside a chain, `A --> B <--> C` gives `A→B`, `B→C` and `C→B`; it was half
read before, with one direction kept and the other lost, which is worse than losing both because the
diagram then looked consistent. A flow that used one had a step with no way in, or an ending that was
not one, and nothing pointed at the line.

**An arrow the reader does not read is named, with its line.** Mermaid draws lines the gate has no
reading for: `---`, `-.-` and `===` (no arrowhead), `~~~` (invisible), and `o--o`, `x--x`, `--o` and
`--x` (circle and cross ends). Each was skipped. Each is now a fault saying which arrow and on which
line, and to draw it with `-->`, `-.->`, `==>` or `<-->`. Text that only looks like an arrow is not
one: a quoted label, an edge label, a comment, a `classDef`, `style` or `linkStyle` line, and the
front matter fence.

**Every check reads a flow the same way.** Two readers of one diagram had come to different answers:
the start-and-end gate read shapes, classes, `-.->`, `==>` and two-way arrows, and the checks that
follow a flow (what a step may take from the steps before it, what a step hands on, which sub-flow is
drawn at which depth) split each line on `-->` and kept only bare names. On
`START --> TAKE <--> PAY --> ASK` the first found seven edges and the second three, losing
`START --> TAKE` as well. There is now one reader, so a flow drawn as `TAKE[ch1-1 take] -.-> PAY`, as
`A ==> B`, with an edge label or with a quoted label gives the same answer to every check. A step
those checks could not reach before, because the line that joined it was written one of those ways,
is now reached, and a take the earlier steps do not supply is now named where it used to pass.

**A fault is a kind and a sentence, for anyone using goldspec as a library.** `check_spec_directory`
returns a `Report` whose `findings` are `Finding`s: a `goldspec.finding.Code` naming the kind of fault
(`Code.FLOW_NO_START`, `Code.NODE_EXPANDED_TWICE`, 56 in all) and the sentence saying it for this spec.
`report.problems` is still there and still the sentences in order, and what the command prints and
exits with is unchanged, on every spec in this repository and on each of the 57 broken ones the tests
keep. Two things differ. `report.problems` is now a copy, so appending to it changes nothing; add a
fault with `report.add(Code.X, message)`. And `nodes.faults`, the `goldspec.review` checks and a
notation's `Fault` now give a `Finding` (or carry a `code`) where they gave a string. A test or a
caller that asks which kind of fault it was no longer breaks when a sentence is reworded.

**The agent's tools no longer run the command.** `goldspec --mcp`'s `gates`, `show` and `chapters`
tools used to hand their arguments to `goldspec` as a command line and read the answer back off its
output and exit code. A spec is now found and read by `goldspec.project.Project`, which both the
command and the tools ask, and each prints or returns what it is given. What the command prints and
exits with is unchanged, and so is what the tools return, with one difference: naming a directory that
is not there is now `no spec directory at X`, where it also carried the command's own
`goldspec: error:` prefix and its hint about the command.

**What to change.** A flow drawn only with `-->`, `-.->` and `==>`, which is every flow in the method's
own specifications and in `docs/`, changes nothing. A flow that used `---`, `~~~`, `o--o` or `x--x`
now fails the gate on that line: redraw it with an arrow. A flow that used `<-->` gets a start and an
end it did not get before, so a chapter that passed because its two-way arrow was skipped may now
report one.

## 0.8.0 — goldspec show hands back one part of the spec

An agent, or a person, can now ask for one step, one requirement or one decision and be given just
that, with where it came from and where else it is named, without reading the chapter. It needs
plumb 0.11.0 or later, as 0.7.0 did, for the citations. 0.7.0 was tagged and never published, so
this release carries it: read its entry below as well.

**`goldspec show ID` prints one part of the spec, so a chapter need not be read.** ID is a step
(`ord2`), a requirement or an unknown (`ord2-ur1`), or a chapter's file name (`ord-take-an-order.md`);
with none, it lists the chapters in reading order. A step comes with its story, what it takes and
gives, its requirements, and the title and story of the steps the flow runs either side of it. A
requirement comes whole, its wrapped lines joined. Every part is plain text of at most 4000 bytes,
names the file and lines it was read from and the chapter's stamp, says what it left out to stay
small and the `goldspec show` that fetches it, and ends with `Ask next:`. An agent calls the same
as the `show` tool.

    $ goldspec show ord2-ur1 --spec spec

A decision or a parameter (`ord-P1`) is answered too: the paragraph that states it and the step it
is stated under. Every part now says where else its id is named, by step and line, read by the rule
the gate holds a named id to: `Named in: ord3 (62), ord4 (80, 91)`, or `Named in: nowhere else in
the spec`. It reads the spec; a test that cites an id is plumb's to say, with `plumb board --cited`.

**`goldspec show` takes several ids**, `goldspec show ord1 ord2-ur1 ord-P1`, and the `show` tool takes
`ids`. Each part is as it would be alone, in the order asked, set apart by a line of `---`; an id that
names nothing is said in its place and the others are still answered. The spec is read once however
many are asked, which is most of what asking for one costs: on this repository's spec, eight ids as
eight commands took about 740 ms and as one command about 140 ms.

## 0.7.0 — plumb says what your tests cite

goldspec no longer reads your tests. It asks plumb which ids they cite, holds the answer against
your spec, and a clean spec now ends with the next thing to do. This release needs plumb 0.11.0 or
later for the first of those.

**Which ids your tests cite now comes from `plumb board --cited --json`.** goldspec no longer reads
your `.py`, `.java`, `.kt`, `.groovy` and `.scala` files for marks itself, so a .NET project's
citations are read for the first time, and a mark inside a string no longer counts.

**A clean spec ends with its next step, and plumb says what your tests cite.** When the gates
find no faults and no test cites the spec yet, the run ends with one line, on stderr beside what the
run read, and in the `gates` result an agent is handed:

    goldspec: next: write tests that cite this spec's ids, then prove them with: plumb board

It is worked out on every run and kept nowhere, so it goes once a test cites the spec. A spec with
faults gets its faults and no next step.

**`goldspec --tree` works from inside a spec directory that holds its `goldspec.toml`.** With no directory named, it looks for
`goldspec.toml` where you are, then in `spec/`. If neither has one it says where it looked, in one
line, and exits `2`.

**So do `goldspec`, `goldspec --readme` and the agent's tools.** With several folders open, the
first holding a spec is served, including a folder that is the spec itself.

**`goldspec --help` and the README no longer carry the paragraph about plumbspec's services.** The
command describes the tool and nothing else.

**What to change.**

- **Install plumb 0.11.0 or later.** It is the first with `board --cited`. Without a plumb, the run
  says `citations not checked — plumb is not installed here`, and with an older one ``this plumb
  predates `board --cited`; upgrade it``. Either way it checks nothing about citations, rather than
  reading your tests itself.
- **A fault about a citation no longer names the file that cites it,** because plumb reports ids
  and not places.
- **A spec with no `goldspec.toml` is no longer found** by `goldspec --tree`, `goldspec --readme` or
  the `chapters` tool alone: name it, `goldspec --tree spec`, or give the tool `spec`. Checking such
  a spec is unchanged.
- **goldspec's own `spe5-ur1` to `spe5-ur9` are now `spe5-ur01` to `spe5-ur09`**, to make room for
  a tenth. If you cite one, add the zero.

## 0.6.0 — the gates as an agent's tool

**The gates as an agent's tool are pre-alpha: try them, and expect them to change.**
`goldspec --mcp` serves the gates over the [Model Context Protocol](https://modelcontextprotocol.io),
the open standard agent clients speak, so a coding agent can check the spec it writes. Point the
client at the command `goldspec` with the argument `--mcp`. It speaks over stdin and stdout, opens
no port, and needs nothing beyond the Python goldspec already runs on.

- **`chapters`** returns the chapters in reading order, main flow first.
- **`gates`** returns the faults exactly as `goldspec` prints them, then what the run read. A spec
  with faults is a result to act on, not an error.
- **Both are called with nothing.** Each argument says to leave it out.
- **The spec read is the one in the folder your client has open**, so you type no path. A client
  that shares its open folders is asked for them. With several open, the first holding a `spec`
  directory is read, and the answer names it. A client that shares none gets the folder it started
  `goldspec --mcp` in.

The current protocol revision and the earlier handshake revisions are both served from the same
command. Which tools a small model running on your own machine calls reliably is still being
measured, and their names, arguments and wording can change before they leave pre-alpha.

**`goldspec --tree` prints the chapters in the order to read them**: the main flow first, then
each chapter beneath the step it expands, siblings in the order the flow reaches them. It checks
nothing. **`goldspec --readme`** writes a README into the spec directory that says it is the current
spec and links the main flow; the gate checks only that it still links it.

**A story's cases live with the spec**, one directory per story under `spec/data/`, each case named
for its kind (`valid-`, `invalid-`, `corner-`) with an `expect` beside its input. In Python,
`goldspec.cases.story_cases("ch1-3")` hands a test its story's cases. A directory for an undeclared
story, a case with no kind and a case with no `expect` are faults; which kinds a story lacks is an
observation. `data_dir` in `goldspec.toml` moves them.

**What to change.**

- **Chapters in `spec/diagrams/`:** move them up into `spec/`, where their links to one another
  keep working, or add `flow_dir = "diagrams"` to `goldspec.toml`. Until you do, the spec fails with
  *declares no subjects*, naming where the chapters are.
- **An id named in a chapter's prose that no chapter declares** is now a fault, as a test's
  citation is: `ch4-2` in prose must be declared somewhere in the corpus. Fix the id, or declare it.

## 0.5.1 — where plumbspec's services are

**`goldspec --help` and the README name where plumbspec's services are listed**, at
[plumbspec.org](https://plumbspec.org), and the one command that enrols:
`plumb account open --email you@example.com`. The gates are unchanged.

**What to change.** Nothing.

## 0.5.0 — a file is named for its ids' prefix

**A file is named for its ids' prefix.** `chapter-1-….md` holds `ch1`, `chapter-1.09-….md` holds
`ch1-09`, and `chapter-01-….md` holds `ch01`.

**Every id in a series has the same number of digits**, as many as its largest needs. Every
reference to it carries the same digits: the id where it is declared, a test's citation, a link,
and a file name. A series is one kind of id under one parent:

| series | up to nine | ten or more |
|---|---|---|
| chapters | `ch1` … `ch9`, in `chapter-1-….md` | `ch01` … `ch10`, in `chapter-01-….md` |
| a flow's steps | `ch1-1` … `ch1-9` | `ch1-01` … `ch1-10` |
| a drill-down's file | `chapter-1.3-….md` | `chapter-1.03-….md` |
| a drill-down's steps | `ch1-3-1` … `ch1-3-9` | `ch1-3-01` … `ch1-3-10` |
| one step's user requirements | `ch1-3-ur1` … `ur9` | `ch1-3-ur01` … `ur10` |
| one step's system requirements | `ch1-3-sr1` … `sr9` | `ch1-3-sr01` … `sr10` |
| one step's non-functional requirements | `ch1-3-nfr1` … `nfr9` | `ch1-3-nfr01` … `nfr10` |
| one step's unknowns | `ch1-3-u1` … `u9` | `ch1-3-u01` … `u10` |
| one step's Information rows | `ch1-3-inf1` … `inf9` | `ch1-3-inf01` … `inf10` |
| a chapter's decisions | `ch1-D1` … `D9` | `ch1-D01` … `D10` |
| a chapter's parameters | `ch1-P1` … `P9` | `ch1-P01` … `P10` |

Reaching ten renumbers the whole series and every reference to it. A tenth step turns
`@pytest.mark.proves("ch1-3")` into `proves("ch1-03")`, turns `[charging](chapter-1.3-charging.md)`
into `[charging](chapter-1.03-charging.md)`, and turns the requirement `ch1-3-ur1` into
`ch1-03-ur1`.

**To take it:** rename a file whose name carries a zero its ids don't. `chapter-01-ordering.md`
holding `ch1` becomes `chapter-1-ordering.md`, and `main_flow` and any links naming it change with
it. The gate names every file that needs it.

## 0.4.0 — one main flow, said on the front page and by the gate

**A corpus of top-level flows side by side is warned of.** Where no `main_flow` is named, the gate
cannot hold a corpus to one tree, so a set of unrelated flows passed silently. The run now warns
when more than one flow is entered from nothing, names them, and suggests the one that reaches the
most as the main flow. It is a warning on stderr; the exit code is unchanged. Naming `main_flow`
still turns an unreached flow into a fault.

**The rule is on the README's front page.** A chapter is a process flow, and a step that is itself a
process drills into its own chapter, named for that step. The worked example names its main flow,
and Getting started opens with its main flow and drill-down.

**goldspec lives at [gold.plumbspec.org](https://gold.plumbspec.org/).**

Nothing to change to take it. goldspec's own spec numbers `spe5`'s system requirements `sr01`…`sr10`;
that matters only to something citing goldspec's own ids.

## 0.3.1 — how to verify it, and where to report

**New.** `SECURITY.md` says how to check a release against its checksums and signature, and names
the signing key. `CONTRIBUTING.md` says how to run the suite and the gate. Vulnerability reports
and proposals for a large change go to [support.plumbspec.org](https://support.plumbspec.org).
The package links to plumbspec.org and its source.

## 0.3.0 — one tree, and a gate a newcomer can follow

**One main flow, and one tree under it.** Name the flow a corpus starts from with `main_flow` in
`goldspec.toml`. Every other flow is a drill-down of the step it is entered from, named for that
step, so the file names alone show where each chapter sits. Once the main flow is named, a flow
neither drawn from it nor linked from a flow that is fails the gate.

**What a sub-flow makes and takes below itself never left it.** A step was told to declare an
element its sub-flow's own drill-down consumed, because the chapter below the sub-flow counted as
another chapter. Found by the first corpus three levels deep.

**A chapter is held to every number its name carries.** `chapter-01.2.2-….md` expands `ch1-2-2`;
the gate read only the first two numbers, so a third-level chapter could file its steps under any
step of its grandparent and pass.

**Citing a requirement names the step to cite instead.** A test citing `ch1-1-ur1` was told the id
was declared nowhere, though it plainly was; it is now told the requirement belongs to `ch1-1`, and
that a test cites the step.

**A misnumbered chapter is reported as misnumbered.** Its steps were also reported as not in the
flow, though they were drawn and connected; the namespace fault now says the file name may be the
side that is wrong. The conventions line names the main flow when one is set.

**A requirement in a `-` or numbered bullet is named, not skipped.** Documents being converted
write requirements as `- R1 …` or `1. R1 …`; those were silently ignored, so no check held them.
They are now reported as written in a shape nothing reads.

**A link to a chapter nobody wrote is reported.** A hand-off linked before its chapter exists, or to
a misspelling of one, read as reaching it.

**A parameter is never a flow's end.** Drawn without its `:::parameter` class it was counted as one,
so a flow that never ended passed the check for having a value to tune.

**A sibling spec is read under its own conventions.** It was read with this spec's file pattern, so
a sibling that named its chapters differently was read as holding nothing, and every word borrowed
from it looked defined nowhere.

## 0.2.0 — chapters that are stories, and one Python

**A chapter is a set of stories, not a table.** Every step of a flow is somebody's story — a role,
what they want, and what it gets them — and each step carries its own requirements: what the person
needs, what the system must do, and what holds whatever the design. They sit with the step they
constrain, so you can read a step on its own.

**References nest.** A subject drilled into carries its parent's id, so `dev07-1-3` tells you where
it sits and you keep no second index in step with it.

**Information traces between diagrams.** Each step states what it takes in and what it leaves
behind, and every row says where it came from. An element produced in one flow and consumed in
another reads as that, so you can follow a corpus end to end.

**One Python.** goldspec runs on 3.9, down from 3.11. On RHEL 9 and Ubuntu 22.04 the `python3` you
already have is enough.

### Convert at your own pace

Chapters in the older shape still pass. Convert a chapter at a time and the gate fails neither half
for being the half it is — no flag to set, none to remember to unset.

### The run now tells you what it read

`0 fault(s)` used to be the whole answer whether the gate had parsed six subjects or found no
chapters at all. Every run now says how many subjects it declared, how many flows it read and how
many chapters it parsed — so a spec the gate cannot see reads as that rather than as a pass. It
also prints the observations it finds: information a step leaves with that nothing downstream
takes, which is counted and never fails a run.

Those lines go to stderr, so `goldspec spec > report.txt` still captures exactly the faults and
their count.

### Checks that were looking at nothing

**`siblings` did nothing.** Naming another spec directory — in `goldspec.toml` or with
`--sibling` — was parsed, validated and then read by no check, while the run said an element was
taken by nothing "in this chapter **or anywhere linked**". A corpus that spans repositories is now
actually read across them.

**Padding was dead for a renamed flow.** The check took its id prefix from the file name, so a
project whose flows are `story-*.md` had it looking for ids beginning `story` — it found no series
and passed. It uses your conventions now, like every other check.

**A diagram indented by anything but exactly four spaces read as naming no nodes.** That silently
turned off the chain, the provenance reachability check and the unconsumed report together, while
reporting every node in the chapter as absent from its own flow.

**What the parser could not read, it dropped.** A table row with no id, or an `IO` outside the set,
vanished before every check — so an unidentified required input from a step that does not exist
passed clean. A requirement bullet written `ch1-2-ur1: …` instead of `ch1-2-ur1 - …` did the same,
and took the ownership and duplicate checks with it. Both are named now. `-`, `–` and `—` all read
the same in a bullet, as they already did in a heading.

**An open unknown can be cited.** It is one of the four kinds of subject and was the one kind the
declared set could not contain, so a test citing one was told it was declared nowhere.

### Two checks that could not fail

**A flow's start and end.** `A --> B --> C` on one line is two edges and only the first was read,
so the check was answering about a graph your chapter does not have. A node drawn and never
connected also counted as both a start and an end — and the legend this method asks every chapter
to ship is seven of those, so any chapter carrying one passed whatever its flow did.

**A constraint stated for the whole flow.** A decision or parameter written between the diagram and
`## Nodes`, which is where the format puts one that is genuinely not any single step's, was not
read at all: it could not be cited, and it was held to no namespace. It is a subject now, sharing
one number series with the ones at a node.

### A chapter named by its sigil can declare a decision

`ch1-D1` read and `snd-D1` did not: the pattern required a number after the sigil, which is true of
`chapter-01-ordering.md` and false of a corpus that names its flows `hol-…` or `snd-…` and numbers
its nodes `hol1`, `snd1`. A decision spelled the only way consistent with those nodes was declared
nowhere, held to no namespace, and reported as no fault — the gate could not see it to refuse it.

### A run says what it judged by, whichever door you came in

Every fault this gate emits is a statement about your corpus, and the one cause none of them can
phrase is having been handed the wrong strings. The command has named its basis on every run for
that reason; the library had no equivalent, so a project calling `check_spec_directory` with a
`Conventions` it built itself had nothing to check it against.

The report now opens with the conventions it read by, and a glob that matched nothing says so
against what is actually there:

    conventions: ids namespaced 'ch', flows in diagrams/chapter-*.md
    spec/ declares no subjects at all — … matched 0 of the 7 markdown file(s) there …

Reported by a project whose corpus of 34 nodes came back as declaring nothing: the namespace had
been corrected and `flow_glob` left at its default, so the glob matched no file and the verdict
read as being about their spec.

### One dotted-name rule, read the same way by both checks

A name and its parts relate one way per question: a producer of the whole supplies a taker of a
part, and a taker of a part reads a producer of the whole. Neither reverses.

`cross_flow` had it backwards in one direction — any chapter consuming `order` made every `order.*`
a sub-flow produced look wanted, so a parent was told to declare a transit because an unrelated
flow elsewhere took the whole. The fault landed in a chapter whose author had not touched it.

The rule was implemented twice and written down nowhere, which is how the two copies came to
disagree. It is `spe5-sr7` now.

### Smaller things

- `goldspec --version` answers with the version you installed, where it could answer with an older
  one.
- The documentation was rewritten against the tool. Four writers built a chapter from it and the
  gate passed all four first time; what they found on the way is fixed — the node block as it is
  actually shaped, which provenance is legal on an `In` and which on an `Out`, what a drill-down's
  ids look like, the stamp every chapter is checked for, and one table of everything the gate
  refuses.
