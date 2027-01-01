# goldspec

The **gold-spec methodology** — a process flow whose every step is a user story, carrying the
information it moves, the requirements that hold it and the questions still open, and the gates that
keep all of it honest.

**A chapter is a process flow, and a corpus is one main flow with one tree under it.** A step that
is itself a process drills into its own chapter, named for that step — `chapter-1.3-charging.md`
expands step `ch1-3` of `chapter-1-ordering.md` — so the file names alone show where every chapter
sits. Not a set of top-level flows side by side: name the one the corpus starts from with
`main_flow`, and the gate fails any flow that is not reached from it; leave it unnamed, and the gate
warns when more than one flow is entered from nothing, and suggests which is the main one.
[One main flow](docs/getting-started.md#one-main-flow) says when to draw a drill-down and when to
link another process instead.

**New here?** [Getting started](docs/getting-started.md) walks one complete chapter part by part and
gets the gate green; [Cite the spec from a test](docs/getting-started.md#10-cite-the-spec-from-a-test)
shows the mark a test carries to say which story it proves. [All the documentation](docs/README.md).
goldspec runs on Python 3.9 or later.

**Already have a document?** [Bringing in a document you already have](docs/getting-started.md#13-bringing-in-a-document-you-already-have)
says where each part of it goes — steps, requirements, open questions, measured numbers — and what
is dropped.

**Already using it?** [CHANGELOG.md](CHANGELOG.md) says what each release changed and whether
taking it asks anything of you.

## This is not plumb, and nothing plumb ships imports it

[`plumb`](https://github.com/plumbspec/plumb) observes a run and derives a board. It works for any
project with any workflow, and requires no spec. **Nothing under its `src/` may import this
package**, and a project adopts a methodology by installing one — never by being handed one with its
tooling.

**The line is about delivery.** The two specs may cite one another; nothing plumb ships may import
this package. The import half is enforced by a test in each repository that reads the other's
shipped modules as source data.

That separation is not a preference. Everything here presumes *conventions*: how a subject is
declared, where flows live, what a chapter looks like. To check that every story is described and
placed on a flow, a tool must decide what a story is and where it lives — which is mandating a
workflow. Opted into, the identical checks are simply the method a project chose.

A declared set handed over as data is a second home for subjects the spec already owns, and it
drifts from the moment either moves.

## The dependency runs one way

`goldspec` reads a project's spec and the test sources that cite it, and imports nothing from
`plumb` — a test in this repository holds it to that. Nothing under
`plumb`'s `src/` may import `goldspec`, and that is enforced rather than promised —
`test_nothing_shipped_imports_the_methodology` in plumb's own suite reads its source as data and
fails on a single import.

## How it is delivered

The gates are **tests**. A project runs them in its own suite, so `plumb` observes a test that ran
and passed, exactly as it observes any other, and never learns the test was a methodology gate. No
new interface was needed for any of this.

Two artifacts ship from the same release, listed in one `SHA256SUMS` and covered by one signature:

| | what it is for |
| --- | --- |
| `goldspec.pyz` | the **command**. Checking a spec by hand, or before anything is wired up. Install it by following the [instructions on the site](https://gold.plumbspec.org/), which check its checksum and signature; it needs no project of yours to be a Python one |
| `goldspec-<version>-py3-none-any.whl` | the **library**. `pip install` it and import `check_spec_directory` into your own test — which is what the paragraph above actually describes |

If you are reading a spec, take the command. If you are holding a spec to its gates on every run,
take the library.

    goldspec [SPEC_DIR] [--sibling DIR]…

With no `SPEC_DIR`, goldspec looks for `goldspec.toml` where you are, then in
`spec/`; where neither has one, a check reads `spec/` on the defaults. `--sibling` is the command-line form of the `siblings` key below,
repeatable, and adds to any the file names.

**Reading a spec you did not write?** Start with `goldspec tree`. It prints the chapters in the
order to read them: the main flow first, then each chapter beneath the step it expands. It checks
nothing. With no directory named, it looks for `goldspec.toml` where you are, then in `spec/`, and if
neither has one it says where it looked and exits `2`. A spec on the defaults, with no such file, is named: `goldspec --tree spec`.
`goldspec --readme`, which finds the spec the same way, writes a README into it saying it is the current
spec and linking the main flow, so whoever opens the directory first knows where to start.

**Too little context to read a chapter?** `goldspec show ID` prints one part of the spec as plain text: a
step with its story, requirements and neighbours, a requirement, unknown, information row, decision or parameter whole, a glossary term with its meaning, or a chapter's step
titles. Each says where else the spec names its id, and several IDs may be given at once. With no ID it lists the chapters. Each part names the file and lines it came from and ends
with what to ask next. An agent calls it as the `show` tool.

**Sizing or placing work?** `goldspec steps` prints one line per step: its size, its requirements and
unknowns, and which step it is part of. `goldspec diagram ord2` prints the flow `ord2` expands into.
`goldspec check --only ord2` prints the faults naming `ord2` and counts the others. Every verb takes
the spec as `--spec DIR`, or as the path of its `goldspec.toml`. To edit a step, `goldspec show --source
ord2` prints its Markdown as written, with the file and the first and last line.

**Writing through an agent?** `goldspec mcp` serves the gates to any agent client over the
[Model Context Protocol](https://modelcontextprotocol.io), the open standard agent clients speak, on
stdin and stdout. Configure your client to start it — most take it as
`{"command": "goldspec", "args": ["mcp"]}` — and the agent gets five tools. `chapters` is the
reading order `goldspec tree` prints, so an agent starts at the main flow rather than at whichever file name
sorts first. `show`, `steps` and `diagram` are the verbs of those names. `gates` is the faults exactly as the command prints them, then what the run read. A spec with faults is a result to act
on, not an error. It writes nothing, opens no port and needs nothing beyond goldspec itself. Every tool reads
the spec of the folder your client has open, so you type no path: a client that shares its open
folders is asked for them; with several open, the first holding a spec is read and the
answer names it; a client that shares none gets the folder it started goldspec in. The
current protocol revision and the handshake revisions before it are both served. Paired with
`plumb mcp`, an agent checks a spec before writing the tests that cite it.

**Checking text from your own program?** `from goldspec import read_diagram, diagram_faults,
requirement_id, read_chapter` asks the gates' own readers about a flowchart, a requirement line or a
chapter file, with no spec directory needed.

## Your conventions, in one place both forms read

Adopting goldspec means adopting the **shape** — a subject is declared once, where it is written, and
placed in a flow — and never our particular strings. Ids namespaced `REQ` or `sh`, flows in a directory called something
else, chapters named to suit you: all of it is yours, and the gates check it just the same.

Say so in a `goldspec.toml`, **inside your spec directory or beside it** — those two places and no
other, so a file that is being ignored is a file in a place you can see is wrong:

```toml
[conventions]
namespace = "sh"                  # the prefix every subject id carries
flow_dir  = "flows"               # where the process flows live, relative to the spec
flow_glob = "story-*.md"          # how a flow file is named
data_dir  = "cases"               # where each story's cases live, relative to the spec
siblings = ["../other/spec"]      # more of this corpus, read for what it defines, never checked
main_flow = "story-1-orders.md"  # the one flow the corpus starts from; every flow must be reached from it
```

Those six keys are the whole set — shown here with values that differ from the defaults
(`ch`, chapters in the spec directory itself, `chapter-*.md`, cases in `data`, no siblings, no main
flow), because a file states only what
differs. A key this version does not read stops the run rather than being ignored. Once
`main_flow` is named, every other flow is a drill-down named for the step it is entered from, and a
flow neither drawn from the main flow nor linked from a flow that is reached fails the gate.

**A chapter is held to the shape it is written in.** Written as a flow, its information lives with
the node that moves it — a `## Nodes` section where each node carries its story and states what it
takes and leaves, each row saying where it came from. Written in the older shape, with one
`## Input → process → output` and one `## Data definitions` per chapter, it is **counted and not
held to the node format's checks**. So a corpus converts a chapter at a time and an unconverted
chapter is not failed for the shape it is in; there is no flag to set, and none to remember to
unset.

Two limits on that, because they are real and a reader should meet them here rather than in a
run. **An unconverted chapter declares no subjects**, so a test citing one is reported as citing
something nobody wrote down, and **a spec in which nothing is converted fails** — the gate finds no
subjects at all, which it refuses rather than calls a pass. Convert the chapters your tests cite
first and the rest follow at their own pace.

Every key is optional and the defaults are our habits, so a project that took them writes no file
at all. **The command reads it and so does the library** — `conventions_for(spec)` is what both
call — because a project that states its conventions twice has two gates over one spec that cannot
see each other, which is the defect this whole method exists to remove.

Two locations, in that order, and deliberately not a search up to the filesystem root: an upward
search finds a file you did not write, in a directory you may not own, and reports its conventions
as yours. Put the file *inside* the spec directory if one repository holds more than one spec — a
file beside it is found for every spec directory next to it, which is right for a project with one
spec and wrong for a project with two.

A file anywhere else is not read and nothing says so, because nothing can: a directory with no
`goldspec.toml` in it and a project that took the defaults are the same thing. The run's first line
is what tells you which happened.

Every run says which conventions it judged by, and where they came from:

    goldspec: conventions from spec/goldspec.toml
    goldspec: conventions: ids namespaced 'sh', flows in flows/story-*.md, main flow story-1-orders.md

The second line ends with the main flow only where `main_flow` is named. Both are worth reading
when a fault surprises you: every message this gate emits is phrased as a verdict on your spec, and
the one cause it cannot phrase is having been handed the wrong strings.

