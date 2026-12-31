# spe1-1 · enter the method

**Last updated** 2026-12-30 v7

What a team with years of specifications in whatever shape they accumulated does to start using
this method on them — without hand-converting everything first, and without a day where nothing
resolves. Exits to [spe · specify a process](spe-specify-a-process.md), which is what they do
afterwards.

```mermaid
flowchart TD
    IN([<b>START</b> · specifications in whatever shape<br/>they accumulated, and no method yet]):::terminal

    EXTENT[<b>spe1-1-2</b> · state what the corpus is]:::process
    CONV[<b>spe1-1-5</b> · convert one chapter, renumbering nothing]:::process
    HELD[<b>spe1-1-6</b> · judge each chapter by the shape it is written in]:::process

    OUT([<b>END</b> · a corpus the gates read, converted<br/>as far as the team has got]):::good

    IN --> EXTENT --> CONV
    CONV --> HELD
    HELD -->|chapters remain| CONV
    HELD -->|all converted| OUT

    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;
    classDef question fill:#fdf3d8,stroke:#b8860b,color:#0b0b0b;
    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;
```

## Nodes

### spe1-1-2 · state what the corpus is

> **As somebody whose spec cites a neighbouring one I want my spec to say where the rest of the
> corpus is, so that a correct reference to a neighbour is never reported as a reference to
> nothing.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| spe1-1-2-inf2 | Out | `conventions` | yes | authored |
| spe1-1-2-inf3 | Out | `sibling_spec` | yes | authored |

#### User Requirements
  * spe1-1-2-ur1 - a spec names its sibling specs, which are read for the names they define and
    never checked here
  * spe1-1-2-ur2 - a project says what its own subjects are called
  * spe1-1-2-ur3 - the conventions live in one place, read by the command and by whatever the
    project runs as a test
  * spe1-1-2-ur4 - a sibling spec is read under its own conventions, never this one's: each
    project keeps its own conventions file, and a sibling that names its files differently is
    still read

#### System Requirements
  * spe1-1-2-sr1 - what the corpus is cannot be inferred; a gate reading one spec directory is told
    rather than guesses
  * spe1-1-2-sr2 - a project carrying two specs in two namespaces puts a conventions file beside
    each

#### Non-Functional Requirements
  * spe1-1-2-nfr1 - *defined nowhere* means nowhere after the siblings have been read

#### Unknowns


---

### spe1-1-5 · convert one chapter, renumbering nothing

> **As somebody holding a spec in an older shape I want to convert one chapter at a time without
> renumbering anything, so that every citation into it keeps resolving while I work.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| spe1-1-5-inf1 | In | `chapter` | yes | parent |
| spe1-1-5-inf2 | Out | `step` | yes | authored |
| spe1-1-5-inf3 | Out | `requirement` | yes | authored |
| spe1-1-5-inf4 | Out | `open_unknown` | optional | authored |

#### User Requirements
  * spe1-1-5-ur1 - a chapter converts without renumbering
  * spe1-1-5-ur2 - each claim of the older shape is read for what **kinds** of thing are in it, and
    each kind gets its own id
  * spe1-1-5-ur3 - what comes out was already written down, in the one place the older shape had for
    everything
  * spe1-1-5-ur4 - a chapter is brought to the current shape when it is touched

#### System Requirements
  * spe1-1-5-sr1 - a chapter is moved into the current shape first, and its claims are read for
    their kinds after

#### Non-Functional Requirements
  * spe1-1-5-nfr1 - a corpus may be half converted for as long as its owner likes

#### Unknowns


---

### spe1-1-6 · judge each chapter by the shape it is written in

> **As the owner of a corpus written before this format I want a chapter judged by the shape it is
> written in, so that converting is something I can start on a Tuesday with one chapter.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| spe1-1-6-inf1 | In | `fault` | yes | parent |
| spe1-1-6-inf2 | In | `conventions` | yes | spe1-1-2 |
| spe1-1-6-inf3 | Out | `chapter.shape` | yes | derived |

#### User Requirements
  * spe1-1-6-ur1 - a chapter is held to the shape it is written in; one in an older shape is read
    the old way and counted
  * spe1-1-6-ur2 - converting one chapter puts that chapter in scope and no other
  * spe1-1-6-ur3 - nothing has to be declared, unset or remembered for a half-converted corpus to be
    judged correctly
  * spe1-1-6-ur4 - every check the gate carries runs on every spec; there is no flag holding one
    back

#### System Requirements
  * spe1-1-6-sr1 - what a reader must judge is reported and never gated; what has an invariant is
    gated and never merely reported

#### Non-Functional Requirements
  * spe1-1-6-nfr1 - every corpus that exists predates a new format

#### Unknowns

## Glossary

| Term | Meaning |
|---|---|
| Conventions | What a project's subjects are called and where its spec lives. One home, read by the command and by whatever the project runs as a test. |
| Sibling spec | Another spec directory of the same corpus. Read for what it defines, never checked here. |
| Corpus | Every spec directory whose flows exchange information — one body, whatever number of repositories it spans. |
| Spec | One body of specification with a domain of its own. A project may carry several; none restates another. |

---

## Working notes — not part of the chapter

**spe1-1-5 and spe1-1-6 are the phase-in.** A chapter is judged by the shape it is written in, so converting one puts that chapter in scope and no other, and neither half of a half-converted
corpus is failed for being the half it is.

**The ordering question the flow answers.** spe1-1-2 comes before any conversion because *defined
nowhere* cannot be switched on until the corpus extent is stated (spe1-1-2-nfr1) — a conversion run
under an unstated extent reports faults that are references to neighbours.
