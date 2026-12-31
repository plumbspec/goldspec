# spe6-1 · gate a proposed flow

**Last updated** 2026-12-30 v3

What somebody does to a proposed approach before adopting it: hold it to the checks an adopted flow is held
to. Reads the flows [spe · specify a process](spe-specify-a-process.md) produced, and hands a checked one back
to it.

```mermaid
flowchart TD
    IN([<b>START</b> · a flow somebody proposes<br/>and nobody has adopted]):::terminal

    GATE[<b>spe6-1-4</b> · gate a flow nobody has adopted yet]:::process

    OUT([<b>END</b> · a proposal that is closed, or the reason it is not]):::good

    IN --> GATE --> OUT

    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;
    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;
```

## Nodes

### spe6-1-4 · gate a flow nobody has adopted yet

> **As somebody handed a proposed redesign I want it checked before I adopt it, so that accepting a
> suggestion is not the step where its faults become mine.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| spe6-1-4-inf1 | In | `flow` | yes | parent |
| spe6-1-4-inf3 | Out | `flow_completeness` | yes | derived |

#### User Requirements
  * spe6-1-4-ur1 - the same closure checks run against a flow nobody has accepted yet
  * spe6-1-4-ur2 - a proposal that fails closure is rejected

#### System Requirements
  * spe6-1-4-sr1 - these checks need a source flow, so producing an ideal from a blank sheet is
    ungated

#### Non-Functional Requirements
  * spe6-1-4-nfr1 - whoever proposes does not dispose; the mechanical checks do

#### Unknowns
  * spe6-1-4-u1 - whether the closure properties known to matter are the whole set is not established;
    settled by a flow failing closure in a way none of them names

---

## Glossary

| Term | Meaning |
|---|---|
| Closed flow | Reachable from its start, terminating on every path, every declared step placed, every decision arm handled. |
