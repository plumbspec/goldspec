# spe7 · give each story the cases that show it holds

**Last updated** 2026-12-15 v1

What somebody does so that a story comes with the data that shows it holds: inputs that are valid,
inputs that are not, and inputs where the rules meet, each with what it must give. Entered from
[spe · specify a process](spe-specify-a-process.md) once a story's constraints have ids, and handed
back to its gates.

```mermaid
flowchart TD
    IN([<b>START</b> · a story with its constraints stated]):::terminal

    KEEP[<b>spe7-1</b> · keep a story's cases in a directory of its own]:::process
    EXPECT[<b>spe7-2</b> · say what each case must give]:::process
    HOLD[<b>spe7-3</b> · hold the cases to the corpus]:::process
    SHOW[<b>spe7-4</b> · show what each story carries]:::process

    OUT([<b>END</b> · cases a test in any language can run,<br/>and a count a reader can see]):::good

    IN --> KEEP --> EXPECT --> HOLD --> SHOW --> OUT
    HOLD -->|faults| KEEP

    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;
    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;
```

## Nodes

### spe7-1 · keep a story's cases in a directory of its own

> **As somebody about to check a story against the code I want its cases in one place named for
> it, so that finding them needs nothing but the story's id.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| spe7-1-inf1 | In | `step` | yes | parent |
| spe7-1-inf2 | In | `requirement` | yes | parent |
| spe7-1-inf3 | Out | `story_case` | yes | authored |
| spe7-1-inf4 | Out | `story_case.kind` | yes | authored |
| spe7-1-inf5 | Out | `story_case.input` | yes | authored |

#### User Requirements
  * spe7-1-ur1 - a story's cases are in one directory named for the story, under the spec's data
    directory: `spec/data/ch1-3/` holds the cases of `ch1-3`
  * spe7-1-ur2 - a case is a directory named for its kind and for what it shows, such as
    `invalid-past-the-limit/`, and its input is the files the code under test reads, as they are,
    so an input may be one value or a whole source tree
  * spe7-1-ur3 - a case's kind is one testing already names, never a word of this method's: `valid`,
    `invalid` or `corner`

#### System Requirements
  * spe7-1-sr1 - where the data directory is, is a convention like where the chapters are: named
    `data_dir` in the conventions, and `data` when it is not named
  * spe7-1-sr2 - nothing under the data directory is read as a chapter, and a case is not a subject:
    it is cited as its story and its name, so a story stays what a test proves

#### Non-Functional Requirements
  * spe7-1-nfr1 - data kept inside one test's code is invisible to a reader of the spec and to a
    test written in any other language

#### Unknowns
  * spe7-1-u1 - whether a case two stories both need is kept once and named by both, or kept under
    each, is undecided

---

### spe7-2 · say what each case must give

> **As whoever writes the test for a story I want each case to say what it must give, so that the
> test compares against the spec rather than against what the code happened to do.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| spe7-2-inf1 | In | `story_case` | yes | spe7-1 |
| spe7-2-inf2 | In | `story_case.kind` | yes | spe7-1 |
| spe7-2-inf3 | Out | `story_case.expect` | yes | authored |

#### User Requirements
  * spe7-2-ur1 - every case carries what it must give in one `expect` beside its input: the output
    of a valid or a corner case, and the error of an invalid one
  * spe7-2-ur2 - an invalid case's expectation is what the person meeting the error is told, so the
    message is something the spec decides and not a detail of the code
  * spe7-2-ur3 - a corner case's expectation says which rule wins where they meet, because that is
    the decision the case exists to record

#### System Requirements
  * spe7-2-sr1 - `expect` is written as the output is; how a test compares the two, exactly or in
    part, is the test's to choose and to say

#### Non-Functional Requirements

#### Unknowns

---

### spe7-3 · hold the cases to the corpus

> **As somebody trusting a story's cases I want the gates to tell me when one points at nothing or
> says nothing, so that a case I rely on is a case that checks something.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| spe7-3-inf1 | In | `story_case` | yes | spe7-1 |
| spe7-3-inf2 | In | `story_case.kind` | yes | spe7-1 |
| spe7-3-inf3 | In | `story_case.expect` | yes | spe7-2 |
| spe7-3-inf4 | Out | `fault` | yes | derived |

#### User Requirements
  * spe7-3-ur1 - a directory of cases named for a story the corpus does not declare is a fault, as an
    id in prose that nothing declares is
  * spe7-3-ur2 - a case whose name opens with no kind, or that carries no `expect`, is a fault
  * spe7-3-ur3 - a story with no cases, or with no case of a kind, is observed and never failed,
    because whether it needs one is the author's judgement

#### System Requirements

#### Non-Functional Requirements

#### Unknowns

---

### spe7-4 · show what each story carries

> **As a reader deciding where to look first I want to see how many cases of each kind a chapter's
> stories carry, so that a story with none stands out before anybody relies on it.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| spe7-4-inf1 | In | `story_case` | yes | spe7-1 |
| spe7-4-inf2 | In | `story_case.kind` | yes | spe7-1 |
| spe7-4-inf3 | Out | `case_count` | yes | derived |

#### User Requirements
  * spe7-4-ur1 - the reading order shows, beside each chapter, how many cases of each kind its
    stories carry, and the agent's `chapters` tool hands over the same
  * spe7-4-ur2 - which of a story's cases a run exercised is the run's to report and not the
    spec's, so the counts here say what is written and never what passed

#### System Requirements

#### Non-Functional Requirements

#### Unknowns

---

## Glossary

| Term | Meaning |
|---|---|
| Case | One input a story must handle and what it must give, kept as data with the spec. |
| Valid | A case whose input is in a valid partition, with its known output. |
| Invalid | A case whose input is outside a valid partition or past a boundary, with the error it must give. |
| Corner | A case whose input meets several conditions at once, where the rules meet; its expectation says which wins. |
| Data directory | The directory under the spec holding each story's cases, one directory per story. |
