"""The command is a view over the gate's report, and `spe6-3-7` is what it owes.

> **No view may assert what its source does not** — a projection may summarize, aggregate and omit;
> it may never state a status, a completion, or a date the spec and its run do not support. The
> whole framework is worthless if the number shown upward is not the number the gate produced.

That is the story this file proves, and the defect it was written for is the literal reading of its
last clause: `main` read `report.faults`, an attribute `Report` does not define, through a `getattr`
default. The number shown upward was `0 fault(s)` for every spec ever checked. The number the gate
produced was whatever it actually found, and no caller could tell the two apart.

So the property asserted here is **correspondence**, not a worked example. A test that feeds in one
broken spec and asserts a non-zero exit is satisfied by a command hard-wired to fail, and would have
been satisfied by the broken one for the clean case too. What `spe6-3-7` asks for is that the view
carries its source upward *without alteration* — every problem, verbatim, in order, with a count
that matches and an exit code that agrees — and that is a property of every spec rather than of one.

**The data is organised by fault class**, one fixture per thing the gate can say, because a
correspondence proved only over specs that happen to be clean proves nothing. `test_every_fault_class_is_covered`
is what stops that set from silently falling behind the gate: it counts the classes in the gate's
own source and fails when one arrives here uncovered, which is the same *assert the check actually
checked* rule the gate already applies to itself one layer down.

**Two things the board says about this file are true, and neither is a defect to fix.**

`grounding.reached-outside` — the correspondence test drives the entry point *and* calls
`check_spec_directory` directly, so the grounding does not vouch for all of it, and the board
suggests splitting. Splitting is wrong here: the oracle has to be the live gate. The alternative is
a stored list of expected problems, which is the second copy this file exists to avoid, and it goes
stale in the direction that passes. The signal is accurate and accepted rather than silenced.

`22/57` mutants killed, and the shortfall is structural rather than slack. A correspondence is
invariant under mutations of the thing it compares against: change a message inside the gate and
both sides of the assertion change together, so the mutant lives. This property proves the view
faithful to its source and can never prove the source right. What pins the gate's own behaviour is
`EXPECTED` — the per-class substrings — and those assertions belong to no story yet. Read the score
as a floor on `spe6-3-7`, never as a verdict on the gate.
"""

import ast
import re
from pathlib import Path

import pytest

from goldspec.cli import main
from goldspec.conventions import CITATION_MARKER, conventions_for
from goldspec.specgate import check_spec_directory

SRC = Path(__file__).resolve().parent.parent / "src" / "goldspec"

#: The one clean chapter every fixture is derived from. There is one format, so there is one of
#: these; `CLEAN` and `CLEAN` are the same text under two names while callers are updated.
CLEAN = """# Chapter 1 — a customer places an order

**Last updated** 2026-09-15 v1

> **As a customer I want to place an order and be told it was accepted, so that I know I will be
> charged for something that is actually coming.**

```mermaid
flowchart TD
    START([START]):::terminal
    TAKE[ch1-1 take the order]:::process
    CHARGE[ch1-2 charge once]:::process
    DONE([END]):::good
    START --> TAKE --> CHARGE --> DONE

    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;
    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;
```

## Nodes

### ch1-1 · take the order

> **As a customer I want my basket recorded as I chose it, so that nothing is reconstructed later.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ch1-1-inf1 | In | `basket` | yes | authored |
| ch1-1-inf2 | Out | `order` | yes | derived |

#### User Requirements
  * ch1-1-ur1 - the basket is recorded as the customer chose it

#### System Requirements

#### Non-Functional Requirements

#### Unknowns


---

### ch1-2 · charge once

> **As a customer I want to be charged exactly once, so that a retry does not cost me twice.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ch1-2-inf1 | In | `order` | yes | ch1-1 |
| ch1-2-inf2 | Out | `charge` | yes | observed |

#### User Requirements
  * ch1-2-ur1 - a retry charges nothing a second time

#### System Requirements

#### Non-Functional Requirements

#### Unknowns

**Decision `ch1-D1` — the processor's reconciliation window closes at 02:00.**

## Glossary

| Term | Meaning |
|---|---|
| Basket | What a customer chose, before it is an order |
"""

#: A conventions file naming the sibling, so a fixture that cites across a corpus resolves.
NODE_FORMAT_ON = '[conventions]\nsiblings = ["../neighbour"]\n'

#: The other half of that corpus. Read for the one name it defines and never checked, so it needs
#: to be no more than a table — which is also the smallest demonstration that a sibling may be in
#: either shape.
NEIGHBOUR = """# Chapter 3 — people

**Last updated** 2026-09-15 v1

> **As a shop I want the person behind an order recorded, so that there is somebody to tell.**

```mermaid
flowchart TD
    START([START]):::terminal
    WHO[ch3-1 record who asked]:::process
    DONE([END]):::good
    START --> WHO --> DONE

    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;
    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;
```

## Nodes

### ch3-1 · record who asked

> **As a shop I want the customer recorded, so that an order has somebody behind it.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ch3-1-inf1 | In | `enquiry` | yes | authored |
| ch3-1-inf2 | Out | `customer` | yes | derived |

#### User Requirements
  * ch3-1-ur1 - the customer is recorded against the order

#### System Requirements

#### Non-Functional Requirements

#### Unknowns

## Glossary

| Term | Meaning |
|---|---|
| Customer | The person an order belongs to |
"""


def nodes_case(text: str, with_neighbour: bool = True) -> dict:
    """A node-format spec tree: the chapter, the file that holds it to the format, and the corpus.

    `with_neighbour=False` drops the sibling and leaves the import naming a home that does not
    exist, which is its own fault class.
    """
    tree = {"spec/chapter-1-example.md": text, "spec/goldspec.toml": NODE_FORMAT_ON}
    if with_neighbour:
        tree["neighbour/chapter-3-people.md"] = NEIGHBOUR
    return tree

#: A parent whose `ch1-2` drills down, and the chapter that expands it. The cross-flow checks
#: compare the two, so a fixture for them is a pair rather than a file.
PARENT = CLEAN.replace(
    "    CHARGE[ch1-2 charge once]:::process",
    "    CHARGE[[ch1-2 charge once]]:::subroutine").replace(
    "    classDef good", "    classDef subroutine fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;\n"
                         "    classDef good")

CHILD = """# Chapter 1.2 — charging

**Last updated** 2026-09-15 v1

> **As a customer I want one charge, so that a retry costs me nothing.**

```mermaid
flowchart TD
    START([START]):::terminal
    ONE[ch1-2-1 take the reference]:::process
    TWO[ch1-2-2 charge against it]:::process
    DONE([END]):::good
    START --> ONE --> TWO --> DONE

    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;
    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;
```

## Nodes

### ch1-2-1 · take the reference

> **As the charging step I want the order's reference, so that the charge can be keyed by it.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ch1-2-1-inf1 | In | `order` | yes | parent |
| ch1-2-1-inf2 | Out | `reference` | yes | derived |

#### User Requirements
  * ch1-2-1-ur1 - the reference comes from the order rather than being minted here

#### System Requirements

#### Non-Functional Requirements

#### Unknowns


---

### ch1-2-2 · charge against it

> **As a customer I want the charge keyed to my order, so that a retry is the same charge.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ch1-2-2-inf1 | In | `reference` | yes | ch1-2-1 |
| ch1-2-2-inf2 | Out | `charge` | yes | observed |

#### User Requirements
  * ch1-2-2-ur1 - one order is charged once

#### System Requirements

#### Non-Functional Requirements

#### Unknowns

## Glossary

| Term | Meaning |
|---|---|
| Reference | The handle a charge is keyed by |
"""



#: A third chapter that reads what the child makes, so an element transiting the parent is one the
#: parent has to declare.
LEDGER = """# Chapter 2 — the ledger

**Last updated** 2026-09-15 v1

> **As a bookkeeper I want each charge against its reference, so that the books reconcile.**

```mermaid
flowchart TD
    START([START]):::terminal
    POST[ch2-1 post the charge]:::process
    DONE([END]):::good
    START --> POST --> DONE

    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;
    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;
    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;
```

## Nodes

### ch2-1 · post the charge

> **As a bookkeeper I want the charge posted under its reference, so that the books reconcile.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ch2-1-inf1 | In | `reference` | yes | authored |
| ch2-1-inf2 | Out | `posting` | yes | derived |

#### User Requirements
  * ch2-1-ur1 - every charge is posted under the reference it was keyed by

#### System Requirements

#### Non-Functional Requirements

#### Unknowns

## Glossary

| Term | Meaning |
|---|---|
| Posting | A line in the books |
"""


def subflow_case(parent: str = PARENT, child: str = CHILD, neighbour: str = None) -> dict:
    """A parent, the chapter it drills into, and optionally a third that reads what the child makes."""
    tree = {"spec/chapter-1-example.md": parent,
            "spec/chapter-1.2-charging.md": child,
            "spec/goldspec.toml": NODE_FORMAT_ON,
            "neighbour/chapter-3-people.md": NEIGHBOUR}
    if neighbour is not None:
        tree["spec/chapter-2-ledger.md"] = neighbour
    return tree




def with_row(text: str, row: str) -> str:
    """Append a trace row, which now sits mid-file rather than at the end."""
    return text.replace("\n\n## Input → process → output",
                        "\n" + row + "\n## Input → process → output", 1)

#: One fixture per thing the gate can say. The value is the spec tree: relative path -> content,
#: written under `tmp_path`, with the spec itself at `spec/`. Anything outside `spec/` is there to
#: be read as a citation source, which is `cited_from` in the CLI's own call.
# ---- a main flow -------------------------------------------------------------------------------
#
# One tree: the main flow is `ord`, its step `ord2` drills into `ord2-charge-it.md`, and that file
# is named for the step it expands, so the names alone show where it sits (`spe1-sr5`).

ORDERING = (CLEAN.replace("# Chapter 1 — a customer places an order", "# ord · take an order")
            .replace("ch1-D1", "ord-D1").replace("ch1-1", "ord1").replace("ch1-2", "ord2")
            .replace("    CHARGE[ord2 charge once]:::process", "    CHARGE[[ord2 charge once]]:::subroutine")
            .replace("    classDef good", "    classDef subroutine fill:#e9eef5,stroke:#2a78d6,"
                                          "color:#0b0b0b;\n    classDef good"))


def drill_down(step: str, title: str) -> str:
    """The chapter a step drills into: it takes the order from its parent, keeps a ledger line of
    its own, and leaves with the charge."""
    return (CLEAN.replace("# Chapter 1 — a customer places an order", f"# {step} · {title}")
            .replace("ch1-D1", f"{step}-D1").replace("ch1-1", f"{step}-1").replace("ch1-2", f"{step}-2")
            .replace("`order`", "`ledger_line`")
            .replace(f"| {step}-1-inf1 | In | `basket` | yes | authored |",
                     f"| {step}-1-inf1 | In | `order` | yes | parent |"))


PAYING = (CLEAN.replace("# Chapter 1 — a customer places an order", "# pay · take payment")
          .replace("ch1-D1", "pay-D1").replace("ch1-1", "pay1").replace("ch1-2", "pay2"))

TREE = '[conventions]\nnamespace = "(?:ord|pay)"\nflow_glob = "*-*.md"\nmain_flow = "ord-take-an-order.md"\n'


def one_tree(**extra: str) -> dict:
    """A main flow and the one chapter its `ord2` drills into, plus whatever a case adds."""
    return {"spec/goldspec.toml": TREE,
            "spec/ord-take-an-order.md": ORDERING,
            "spec/ord2-charge-it.md": drill_down("ord2", "charge it"),
            **{f"spec/{name}": text for name, text in extra.items()}}


CASES: dict[str, dict[str, str]] = {
    "clean": {
        "spec/chapter-1-example.md": CLEAN,
    },
    "main_flow_leaves_a_flow_unreached": one_tree(**{"pay-take-payment.md": PAYING}),
    "main_flow_names_no_flow": {**one_tree(),
                                "spec/goldspec.toml": TREE.replace("ord-take-an-order.md", "nowhere.md")},
    "flow_without_a_start": {
        # A and B point at each other, so neither is a start; C is reached and reaches nothing,
        # so an end exists and only the start is missing.
        "spec/chapter-1-example.md":
            CLEAN.replace("""    START([START]):::terminal
    TAKE[ch1-1 take the order]:::process
    CHARGE[ch1-2 charge once]:::process
    DONE([END]):::good
    START --> TAKE --> CHARGE --> DONE""",
                          "    A[a] --> B[b]\n    B --> A\n    B --> C[c]"),
    },
    "flow_without_an_end": {
        "spec/chapter-1-example.md":
            CLEAN.replace("""    START([START]):::terminal
    TAKE[ch1-1 take the order]:::process
    CHARGE[ch1-2 charge once]:::process
    DONE([END]):::good
    START --> TAKE --> CHARGE --> DONE""",
                          "    A[a] --> B[b]\n    B --> C[c]\n    C --> B"),
    },
    "no_subjects": {
        # A flow directory with nothing the glob matches: the gate refuses to read this as a pass.
        "spec/notes.md": "not a chapter, and not matched by chapter-*.md\n",
    },
    "rendering": {
        "spec/chapter-1-example.md":
            CLEAN.replace("TAKE[ch1-1 take the order]:::process",
                          "TAKE[ch1-1 take the order]:::nosuchclass"),
    },
    "bare_delimiter": {
        "spec/chapter-1-example.md":
            CLEAN.replace("TAKE[ch1-1 take the order]", "TAKE[ch1-1 take the order (once)]"),
    },
    "classdef_without_colour": {
        "spec/chapter-1-example.md":
            CLEAN.replace("    TAKE[ch1-1 take the order]:::process",
                          "    TAKE[ch1-1 take the order]:::process\n"
                          "    classDef process fill:#e9eef5,stroke:#2a78d6;"),
    },
    "arrow_not_read": {
        # An undirected line on a line of its own: skipped by the reader, so named by the gate.
        "spec/chapter-1-example.md":
            CLEAN.replace("    START --> TAKE --> CHARGE --> DONE",
                          "    START --> TAKE --> CHARGE --> DONE\n    TAKE --- CHARGE"),
    },

    # ---- the node format (`ch16`), which needs the flag as well as the chapter ----------------
    "node_clean": nodes_case(CLEAN),
    "node_sections_incomplete": nodes_case(
        CLEAN.replace("#### System Requirements\n", "")),
    "requirement_named_for_another_node": nodes_case(
        CLEAN.replace("* ch1-1-ur1 -", "* ch9-9-ur1 -")),
    "requirement_stated_twice": nodes_case(CLEAN.replace(
        "  * ch1-2-ur1 - a retry charges nothing a second time",
        "  * ch1-1-ur1 - a retry charges nothing a second time")),
    "colours_by_build_status": nodes_case(CLEAN.replace(
        "    classDef good", "    classDef done fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;\n"
                             "    classDef good")),
    "subflow_parent_hides_a_transit": subflow_case(
        parent=PARENT.replace("| ch1-2-inf2 | Out | `charge` | yes | observed |\n", ""),
        neighbour=LEDGER.replace("| ch2-1-inf1 | In | `reference` | yes | authored |",
                                 "| ch2-1-inf1 | In | `charge` | yes | authored |")),
    "subject_declared_twice": {
        "spec/chapter-1-example.md": CLEAN,
        "spec/chapter-1.9-again.md": CLEAN.replace(
            "# Chapter 1 — a customer places an order", "# Chapter 1.9 — the same ids again"),
        "spec/goldspec.toml": NODE_FORMAT_ON,
        "neighbour/chapter-3-people.md": NEIGHBOUR,
    },
    "link_to_no_flow": one_tree(**{"ord-take-an-order.md": ORDERING.replace(
        "## Nodes", "Paid for in [pay · take payment](pay-take-payment.md).\n\n## Nodes")}),
    "chapters_left_in_the_former_directory": {
        "spec/goldspec.toml": TREE, "spec/diagrams/ord-take-an-order.md": ORDERING,
        "spec/diagrams/ord2-charge-it.md": drill_down("ord2", "charge it")},
    "cases_for_an_undeclared_story": {**one_tree(), "spec/data/ord9/valid-x/expect": "ok"},
    "case_with_no_kind": {**one_tree(), "spec/data/ord1/good-x/expect": "ok"},
    "case_with_no_expect": {**one_tree(), "spec/data/ord1/valid-x/input.txt": "x"},
    "readme_does_not_link_the_main_flow": {
        **one_tree(), "spec/README.md": "# Spec\n\nStart at [it](ord2-charge-it.md).\n"},
    "named_in_prose_and_declared_nowhere": one_tree(**{"ord-take-an-order.md": ORDERING.replace(
        "## Nodes", "As ord9 asks.\n\n## Nodes")}),
    "sibling_conventions_unreadable": {
        "spec/chapter-1-example.md": CLEAN,
        "spec/goldspec.toml": NODE_FORMAT_ON,
        "neighbour/goldspec.toml": '[conventions]\nflows = "story-*.md"\n',
        "neighbour/chapter-3-people.md": NEIGHBOUR,
    },
    "cited_a_requirement": {
        "spec/chapter-1-example.md": CLEAN,
        "spec/goldspec.toml": NODE_FORMAT_ON,
        "neighbour/chapter-3-people.md": NEIGHBOUR,
        "tests/test_something.py": (
            "import pytest\n\n\n"
            "@pytest.mark.proves(\"ch1-1-ur1\")\ndef test_a_requirement_rather_than_its_step():\n    pass\n"),
    },
    "cited_and_declared_nowhere": {
        "spec/chapter-1-example.md": CLEAN,
        "spec/goldspec.toml": NODE_FORMAT_ON,
        "neighbour/chapter-3-people.md": NEIGHBOUR,
        "tests/test_something.py": (
            "import pytest\n\n\n"
            "@pytest.mark.proves(\"ch1-9\")\ndef test_a_subject_nobody_wrote_down():\n    pass\n"),
    },
    "subflow_parent_short": subflow_case(
        child=CHILD.replace("| ch1-2-1-inf1 | In | `order` | yes | parent |",
                            "| ch1-2-1-inf1 | In | `token` | yes | parent |")),
    "subflow_parent_overclaims": subflow_case(
        parent=PARENT.replace("| ch1-2-inf2 | Out | `charge` | yes | observed |",
                              "| ch1-2-inf2 | Out | `receipt` | yes | observed |")),
    "subflow_parent_takes_unused": subflow_case(
        parent=PARENT.replace("| ch1-2-inf1 | In | `order` | yes | ch1-1 |",
                              "| ch1-2-inf1 | In | `order` | yes | ch1-1 |\n"
                              "| ch1-2-inf9 | In | `basket` | optional | ch1-1 |")),
    "restates_a_step": nodes_case(CLEAN.replace(
        "| ch1-1-inf1 | In | `basket` | yes | authored |",
        "| ch1-1-inf1 | In | take the order from the customer | yes | authored |")),
    "subflow_expanded_nowhere": nodes_case(CLEAN.replace(
        "    CHARGE[ch1-2 charge once]:::process",
        "    CHARGE[[ch1-2 charge once]]:::subroutine")),
    # ---- the process checks, each driving one class -------------------------------------------
    "chain_break": nodes_case(CLEAN.replace(
        "| ch1-2-inf1 | In | `order` | yes | ch1-1 |",
        "| ch1-2-inf1 | In | `order` | yes | ch1-1 |\n"
        "| ch1-2-inf3 | In | `coupon` | yes | ch1-1 |")),
    "attributed_figure": nodes_case(CLEAN.replace(
        "> charged for something that is actually coming.**",
        "> charged for something that is actually coming.**\n\n"
        "Measured on a customer's suite: 308 orders a second.")),
    "unpadded_series": nodes_case(CLEAN.replace(
        "| ch1-1-inf2 | Out | `order` | yes | derived |",
        "| ch1-1-inf2 | Out | `order` | yes | derived |\n"
        "| ch1-1-inf10 | Out | `receipt` | optional | derived |")),
    "no_stamp": nodes_case(CLEAN.replace("\n**Last updated** 2026-09-15 v1\n", "")),
    "reports_build_status": nodes_case(CLEAN.replace(
        "  * ch1-1-ur1 - the basket is recorded as the customer chose it",
        "  * ch1-1-ur1 - the basket is recorded as the customer chose it, and nothing "
        "implements one")),
    "carries_its_own_proof": nodes_case(CLEAN.replace(
        "## Glossary",
        "| test method | subject |\n|---|---|\n| takesTheOrder | ch1-1 |\n\n## Glossary", 1)),
    "provenance_missing": nodes_case(CLEAN.replace(
        "| ch1-1-inf1 | In | `basket` | yes | authored |",
        "| ch1-1-inf1 | In | `basket` | yes |  |")),
    "provenance_out_is_not_a_way_of_making": nodes_case(CLEAN.replace(
        "| ch1-1-inf2 | Out | `order` | yes | derived |",
        "| ch1-1-inf2 | Out | `order` | yes | ch1-1 |")),
    "provenance_names_no_step": nodes_case(CLEAN.replace(
        "| ch1-2-inf1 | In | `order` | yes | ch1-1 |",
        "| ch1-2-inf1 | In | `order` | yes | ch9-9 |")),
    "provenance_step_does_not_produce_it": nodes_case(CLEAN.replace(
        "| ch1-1-inf1 | In | `basket` | yes | authored |",
        "| ch1-1-inf1 | In | `basket` | yes | ch1-2 |")),
    "provenance_flow_does_not_reach": nodes_case(CLEAN.replace(
        "| ch1-1-inf1 | In | `basket` | yes | authored |",
        "| ch1-1-inf1 | In | `charge` | yes | ch1-2 |")),
    "prohibition_as_a_step": nodes_case(CLEAN.replace(
        "### ch1-2 · charge once", "### ch1-2 · never charge twice").replace(
        "CHARGE[ch1-2 charge once]", "CHARGE[ch1-2 never charge twice]").replace(
        "| ch1-2-inf2 | Out | `charge` | yes | observed |\n", "")),
    "node_sections_out_of_order": nodes_case(
        CLEAN.replace("## Nodes", "## Glossary\n\n## Nodes", 1)),
    "node_chapter_with_no_nodes": nodes_case(
        CLEAN.split("## Nodes")[0] + "## Nodes\n\n## Glossary\n"),
    "node_not_namespaced": nodes_case(CLEAN.replace("### ch1-2 ·", "### ch2-9 ·")),
    "node_expanded_twice": nodes_case(CLEAN.replace(
        "## Glossary",
        "### ch1-1 · take the order again\n\n#### Information\n\n"
        "| Information | IO | Description | Required | Provenance |\n|---|---|---|---|---|\n"
        "| ch1-1-inf9 | In | `order` | yes | ch1-1 |\n\n## Glossary", 1)),
    "node_moves_nothing": nodes_case(CLEAN.replace(
        "| ch1-2-inf1 | In | `order` | yes | ch1-1 |\n"
        "| ch1-2-inf2 | Out | `charge` | yes | observed |\n", "")),
    "node_kinded_id_not_namespaced": nodes_case(CLEAN.replace("`ch1-D1`", "`ch9-D1`")),
    # A constraint the format puts ABOVE `## Nodes`, because it is genuinely not one step's. It
    # was parsed only inside node blocks, so one written where the tutorial says to write it was
    # declared nowhere and held to no namespace — `zz9-D9` there passed a clean spec.
    "flow_level_kinded_not_namespaced": nodes_case(CLEAN.replace(
        "## Nodes",
        "**Decision `zz9-D9` — the round closes on a fixed date.** External.\n\n## Nodes", 1)),
    "flow_level_kinded_restated_at_a_node": nodes_case(CLEAN.replace(
        "## Nodes",
        "**Decision `ch1-D1` — the round closes on a fixed date.** External.\n\n## Nodes", 1)),
    # The separator between a requirement's id and its text is load-bearing, and its absence was
    # silent: the bullet parsed as nothing, so every check over requirements went quiet on a line
    # that looks exactly right.
    "requirement_nothing_can_read": nodes_case(
        CLEAN.replace("ch1-1-ur1 - ", "ch1-1-ur1: ", 1)),
    # The same silent drop, one table over: a row with no id, or an `IO` outside the set, matched
    # nothing and vanished before every downstream check.
    "table_row_nothing_can_read": nodes_case(
        CLEAN.replace("| ch1-1-inf1 | In |", "|  | In |", 1)),
    "row_named_for_another_step": nodes_case(
        CLEAN.replace("| ch1-2-inf1 |", "| ch1-1-inf9 |", 1)),
    "node_drawn_and_never_expanded": nodes_case(
        CLEAN.replace("    DONE([END]):::good",
                            "    REFUND[ch1-3 refund]:::process\n    DONE([END]):::good")
        .replace("CHARGE --> DONE", "CHARGE --> REFUND --> DONE")),
    "node_expanded_and_not_in_the_flow": nodes_case(
        CLEAN.replace("    CHARGE[ch1-2 charge once]:::process\n", "")
        .replace("START --> TAKE --> CHARGE --> DONE", "START --> TAKE --> DONE")),
}

#: Classes the command cannot reach, each with the reason it cannot.
#:
#: **Listing is not excusing.** A class lands here only with a reason, and the count below still
#: has to add up, so a new class cannot arrive unnoticed by being quietly unreachable.
#:
#: One entry. `review.unconsumed` is an **observation** rather than a check: it reports an element
#: nothing downstream takes, which is a flow's product about as often as it is waste, so it is
#: counted on every run and never made a fault. No fixture can drive it through `main` as a
#: problem, because nothing can. Everything else the gate carries runs through the command on
#: every spec, so a class this file cannot trigger is a class nothing exercises.
FLAG_GATED: set[str] = {"leaves with ... which nothing in ... takes"}

#: What each fixture is here to make the gate say. Matched as a substring of one problem, so the
#: wording may be improved without this file objecting — only the class disappearing fails it.
EXPECTED: dict[str, str] = {
    "no_subjects": "declares no subjects at all",
    "flow_without_a_start": "the flow has no start",
    "flow_without_an_end": "the flow has no end",
    "rendering": "no classDef defines it",
    "bare_delimiter": "inside an unquoted label",
    "classdef_without_colour": "sets no `color:`",
    "arrow_not_read": "is one this check does not read",
    "node_sections_out_of_order": "not ['Nodes', 'Glossary']",
    "node_chapter_with_no_nodes": "a Nodes section that declares no nodes",
    "node_not_namespaced": "expected ch1-<n>, or the file name",
    "node_expanded_twice": "is expanded more than once",
    "node_moves_nothing": "states no information at all",
    "node_kinded_id_not_namespaced": "#ch9-D1 is not namespaced to its chapter",
    "flow_level_kinded_not_namespaced": "is stated for the whole flow and is not namespaced",
    "flow_level_kinded_restated_at_a_node": "#ch1-D1 is stated more than once",
    "requirement_nothing_can_read": "is written in a shape nothing reads",
    "table_row_nothing_can_read": "has a table row nothing can read",
    "row_named_for_another_step": "a row is filed on the step that moves it",
    "node_drawn_and_never_expanded": "is drawn in the flow and has no node block",
    "node_expanded_and_not_in_the_flow": "has a node block and is not in the flow",
    "chain_break": "which no earlier step produces",
    "attributed_figure": "attributes a figure",
    "unpadded_series": "where the largest needs",
    "no_stamp": "no stamp under the title",
    "reports_build_status": "reports its own build status",
    "colours_by_build_status": "colours the diagram by build status",
    "node_sections_incomplete": "a reader looking for what constrains a step",
    "requirement_named_for_another_node": "a constraint is filed on the step it constrains",
    "requirement_stated_twice": "is stated more than once",
    "carries_its_own_proof": "names the test that proves it",
    "provenance_missing": "does not say where",
    "provenance_out_is_not_a_way_of_making": "which is not a way a step makes something",
    "provenance_names_no_step": "which is neither a step of this chapter",
    "provenance_step_does_not_produce_it": "which does not produce it",
    "provenance_flow_does_not_reach": "which the flow does not reach it from",
    "prohibition_as_a_step": "produces nothing and reads as a prohibition",
    "restates_a_step": "names a step this chapter already has",
    "subflow_expanded_nowhere": "is drawn as a sub-flow and no chapter expands it",
    "subflow_parent_short": "which the chapter it drills into needs and cannot make for itself",
    "subflow_parent_overclaims": "claims to leave with",
    "subflow_parent_takes_unused": "which no step of the chapter it drills into consumes",
    "subflow_parent_hides_a_transit": "does not declare",
    "subject_declared_twice": "is declared more than once —",
    "cited_and_declared_nowhere": "declared nowhere in spec/",
    "cited_a_requirement": "is a requirement of ch1-1, and a test cites the step",
    "link_to_no_flow": "which is not a flow in",
    "chapters_left_in_the_former_directory": "move them into spec/, or keep them where they are",
    "cases_for_an_undeclared_story": "which no chapter declares — a case for a story",
    "case_with_no_kind": "opens with no kind",
    "case_with_no_expect": "carries no expect",
    "readme_does_not_link_the_main_flow": "README.md does not link the main flow",
    "named_in_prose_and_declared_nowhere": "ord9 is named in ord-take-an-order.md and declared nowhere",
    "sibling_conventions_unreadable": "cannot be read under its own conventions",
    "main_flow_leaves_a_flow_unreached": "is neither drawn from the main flow nor referenced",
    "main_flow_names_no_flow": "names no flow in",
}


def _write(root: Path, tree: dict) -> Path:
    for relative, text in tree.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root / "spec"


def _build(root: Path, case: str) -> Path:
    return _write(root, CASES[case])


def _gate(spec: Path):
    """The oracle, built the way the command builds it.

    Through `conventions_for` rather than a `Conventions(...)` written here, because a fixture may
    carry a `goldspec.toml` — the node-format cases do, since that flag is what decides whether a
    node fault is a problem at all. Constructed by hand, the oracle would judge those fixtures under
    conventions the command never uses, and the correspondence test would fail on a difference in
    *configuration* while reporting it as the view altering its source.
    """
    return check_spec_directory(spec, conventions_for(spec), cited_from=spec.parent)


@pytest.mark.proves("spe6-3-7", depth="wiring")
@pytest.mark.parametrize("case", sorted(CASES))
def test_the_command_says_exactly_what_the_gate_found(case, tmp_path, capsys):
    """`spe6-3-7` — every problem carried upward verbatim, in order, counted and exited on.

    Asserted against the gate's own report rather than against a list written here, because a
    second copy of the expected problems is the authored status this method exists to remove: it
    would go stale the moment a message is reworded, and the direction it goes stale in is the
    dangerous one — a shorter expectation passes.
    """
    spec = _build(tmp_path, case)
    expected = _gate(spec).problems

    code = main([str(spec)])
    printed = capsys.readouterr().out.splitlines()

    assert printed[:-1] == expected, (
        "the command did not carry the gate's problems upward unaltered — a view stating something "
        f"its source does not is spe6-3-7's one prohibition:\n  gate said: {expected}\n"
        f"  command said: {printed[:-1]}")
    assert printed[-1] == f"{len(expected)} fault(s) in {spec}", (
        "the number shown upward is not the number the gate produced, which is the sentence spe6-3-7 "
        f"ends on:\n  {printed[-1]}\n  gate found {len(expected)}")
    assert code == (1 if expected else 0), (
        f"the exit code disagrees with what was printed: {len(expected)} problem(s), exit {code}. "
        "A gate read by a script is read through this number and nothing else")


@pytest.mark.parametrize("case", sorted(EXPECTED))
def test_each_fixture_still_produces_the_fault_it_is_here_for(case, tmp_path):
    """The correspondence test passes vacuously against a spec that stopped being broken.

    Every fixture above is hand-written, and a gate whose wording or parsing moves can quietly stop
    finding the thing one was built to trigger. Correspondence would still hold — nothing printed,
    nothing expected, zero equals zero — and the class would be untested with every test green.
    """
    problems = _gate(_build(tmp_path, case)).problems

    assert any(EXPECTED[case] in problem for problem in problems), (
        f"the {case!r} fixture no longer makes the gate say {EXPECTED[case]!r}, so the "
        f"correspondence proved for it is proved over a clean spec:\n{problems}")


def test_no_fixture_is_broken_by_accident(tmp_path):
    """The clean case must be clean, or the suite cannot tell a fault from a fixture."""
    assert _gate(_build(tmp_path, "clean")).problems == []


#: The lists a fault message is appended to. `report.problems` is the gate's own; the other three
#: are the local names `datadef`, `nodes` and `flowcheck` collect into before handing back.
FAULT_LISTS = {"problems", "found", "conflicting", "duplicated"}


def authored_fault_classes(module: Path) -> int:
    """How many distinct fault messages one module writes.

    Parsed rather than grepped, and this is the fourth shape of a guard that has been too narrow
    three times. It first counted only `.append(` and missed the `+=` family; it then counted only
    `specgate` while eight data-definition classes were being written in `datadef`; then `nodes`
    arrived with eleven classes and `flowcheck` with three, and the count carried a literal `+ 1`
    for the whole of `flowcheck` and nothing at all for `nodes` — so the node format shipped with
    every one of its checks outside this guard.

    A regex cannot survive that, because each fix was a new spelling: a different list name, a
    wrapped call, an argument on the next line.

    **Counting only `.append` was the fourth time it was too narrow**, and the checks moved out
    from under it: a check that `return`s a list comprehension of f-strings emits exactly as many
    classes as one that appends them, and eleven of them had become invisible here. So what is
    counted is the *message* — a string or an f-string that becomes an element of a list this
    module hands back as faults — however it gets there.
    """
    tree = ast.parse(module.read_text(encoding="utf-8"))

    def is_message(node) -> bool:
        # A message, not a record: a node appending `Element(...)` to a list it happens to call
        # `found` is a parse step, and counting it would demand a fixture for something that
        # reports nothing.
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Fault" and node.args:
            # A notation reports a fault as a value carrying the line and the message; the message
            # is the class.
            return is_message(node.args[-1])
        return isinstance(node, ast.JoinedStr) or (
            isinstance(node, ast.Constant) and isinstance(node.value, str))

    faults = 0
    for node in ast.walk(tree):
        # Appended to a list of faults …
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "append" and node.args):
            target = node.func.value
            name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", None)
            if name in FAULT_LISTS and is_message(node.args[0]):
                faults += 1
            continue
        # … or built inline: returned, assigned to a fault list, or added to one. All three are the
        # same act, and counting only the first spelling is how eleven classes went unexercised.
        built = None
        if isinstance(node, ast.Return):
            built = node.value
        elif isinstance(node, (ast.Assign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            named = {t.id for t in targets if isinstance(t, ast.Name)}
            if named & FAULT_LISTS:
                built = node.value
        if isinstance(built, ast.ListComp):
            faults += 1 if is_message(built.elt) else 0
        elif isinstance(built, ast.List):
            faults += sum(1 for part in built.elts if is_message(part))
    return faults


def test_every_fault_class_is_covered():
    """A class the gate can emit and this file cannot trigger is an untested branch.

    Counted out of the gate's own source across every module of it, so a class arriving in a module
    this file has never heard of fails here rather than shipping unexercised — which is exactly
    what happened to the eleven node-format classes and two of flowcheck's three.
    """
    emitted = sum(authored_fault_classes(module) for module in sorted(SRC.glob("*.py")))
    # Distinct *classes*, not fixtures: several fixtures may drive one class, and counting cases
    # would make adding a second route to an already-covered fault look like a coverage gain.
    covered = set(EXPECTED.values())

    assert len(covered) + len(FLAG_GATED) == emitted, (
        f"the gate emits {emitted} fault class(es); this file has data for {len(covered)} and "
        f"records {len(FLAG_GATED)} as unreachable from the command. An uncovered class is a "
        "branch nothing here would notice breaking — add a fixture, or say why it cannot fire")


# ---- the same faults, through the entry point ------------------------------------------------
#
# `test_nodes.py` proves the library: it calls `read()` and `faults()` and asserts what they
# return. That is a real test and it is not evidence the story holds where it is used — the board
# said so, in as many words: *every citation passed, and none of them reached the wired system*.
# A gate's subjects are about the gate, and the gate is reached through `main`.
#
# So the citations live here, at wiring depth, on tests that hand argv to the command and read
# stdout and the exit code back. The library tests keep the same coverage and cite nothing.


def run(case, tmp_path, capsys):
    """Drive the command over a fixture and return what a caller would see."""
    spec = _build(tmp_path, case)
    code = main([str(spec)])
    return code, capsys.readouterr().out









# ---- the node format, through the same entry point -------------------------------------------
#
# `spe` describes the format `nodes.py` implements, and `test_nodes.py` proves that module by
# calling it. The chapter's subjects are about what an
# author is held to, and an author is held to it by running the command, so the citations are here.
#
# Three of the ten nodes are cited by nothing, and deliberately. `spe4` is the closing argument,
# which carries no id and is checked by no one — that is `spe4-nfr1`, stated rather than papered over.
# `spe1` is the page-length rule, whose threshold is `spe1-nfr1` and unmeasured, so the gate holds
# nobody to it. `spe1-1-5` is the conversion, which is a guide rather than a check; `test_docs.py`
# holds the guide and its worked pair together. An absent subject is the honest reading of all three.


@pytest.mark.proves("spe1", depth="wiring")
def test_the_command_requires_a_flow_that_starts_and_ends(tmp_path, capsys):
    """`spe1` — draw it first, because a box has to connect to something.

    The two fixtures are a cycle with nothing entering it and a cycle with nothing leaving it,
    which is what a step half-mentioned in prose looks like once it has to be a box.
    """
    for case, expected in (("flow_without_a_start", "the flow has no start"),
                           ("flow_without_an_end", "the flow has no end")):
        code, out = run(case, tmp_path / case, capsys)
        assert code != 0 and expected in out, f"{case}: {out}"



@pytest.mark.proves("spe2", depth="wiring")
def test_the_command_holds_the_drawing_and_the_expansion_together(tmp_path, capsys):
    """`spe2` — both failures, because they are opposite and only one of them looks wrong.

    A step drawn and never expanded leaves a diagram that looks complete, which is the half that
    goes unnoticed; a block with no box is a step nothing reaches.
    """
    for case, expected in (
            ("node_drawn_and_never_expanded", "is drawn in the flow and has no node block"),
            ("node_expanded_and_not_in_the_flow", "has a node block and is not in the flow")):
        code, out = run(case, tmp_path / case, capsys)
        assert code != 0 and expected in out, f"{case}: {out}"



@pytest.mark.proves("spe4", depth="wiring")
def test_the_command_namespaces_a_parameter_and_a_decision_to_their_chapter(tmp_path, capsys):
    """`spe4` — the id exists so a room can point at the same constraint, which needs it to
    resolve from outside the chapter that wrote it."""
    code, out = run("node_kinded_id_not_namespaced", tmp_path, capsys)
    assert code != 0 and "#ch9-D1 is not namespaced to its chapter" in out, out


@pytest.mark.proves("spe5", depth="wiring")
def test_the_command_holds_the_sections_in_order(tmp_path, capsys):
    """`spe5` — the set and the order both, and a Nodes section that states no nodes."""
    for case, expected in (
            ("node_sections_out_of_order", "not ['Nodes', 'Glossary']"),
            ("node_chapter_with_no_nodes", "a Nodes section that declares no nodes")):
        code, out = run(case, tmp_path / case, capsys)
        assert code != 0 and expected in out, f"{case}: {out}"



@pytest.mark.proves("spe1", depth="wiring")
def test_a_flow_is_named_for_the_step_it_expands(tmp_path, capsys):
    """`spe1-ur5`, `spe1-sr5` — one tree. A chapter named for the step it expands takes its place
    under it; the same chapter named for nothing in the tree expands no step, and the step it was
    meant for is reported."""
    code = main([str(_write(tmp_path / "named", one_tree()))])
    out = capsys.readouterr().out
    assert code == 0, out

    stray = {k: v for k, v in one_tree().items() if not k.endswith("ord2-charge-it.md")}
    stray["spec/pay-charge-it.md"] = drill_down("pay", "charge it")
    code = main([str(_write(tmp_path / "stray", stray))])
    out = capsys.readouterr().out
    assert code != 0 and "ord-take-an-order.md#ord2 is drawn as a sub-flow and no chapter expands it" in out, out


@pytest.mark.proves("spe5", depth="wiring")
def test_a_flow_nobody_reaches_from_the_main_flow_fails_the_command(tmp_path, capsys):
    """`spe5-sr08` — a flow beside the main flow and reached from nothing is a fault, and one
    referenced from a reached flow is not."""
    code, out = run("main_flow_leaves_a_flow_unreached", tmp_path / "unreached", capsys)
    assert code != 0 and ("pay-take-payment.md is neither drawn from the main flow nor "
                          "referenced") in out, out

    referenced = one_tree(**{"pay-take-payment.md": PAYING,
                             "ord-take-an-order.md": ORDERING.replace(
                                 "## Nodes", "Paid for in [pay · take payment](pay-take-payment.md).\n\n## Nodes")})
    code = main([str(_write(tmp_path / "referenced", referenced))])
    out = capsys.readouterr().out
    assert code == 0, out

    code, out = run("main_flow_names_no_flow", tmp_path / "nowhere", capsys)
    assert code != 0 and "nowhere.md names no flow in" in out, out


@pytest.mark.proves("spe5", depth="wiring")
def test_what_a_sub_flow_makes_and_takes_below_itself_never_left_it(tmp_path, capsys):
    """`spe5-sr09` — `ord2-2` drills further, and what its own chapter makes and takes is not owed
    at the main flow. The chapter below the sub-flow is not *another chapter*, so a three-level
    corpus is never told to declare its own interior at the top."""
    middle = (drill_down("ord2", "charge it")
              .replace("    CHARGE[ord2-2 charge once]:::process",
                       "    CHARGE[[ord2-2 charge once]]:::subroutine")
              .replace("    classDef good", "    classDef subroutine fill:#e9eef5,stroke:#2a78d6,"
                                            "color:#0b0b0b;\n    classDef good")
              .replace("| ord2-2-inf2 | Out | `charge` | yes | observed |",
                       "| ord2-2-inf2 | Out | `charge` | yes | observed |\n"
                       "| ord2-2-inf3 | Out | `receipt` | yes | derived |"))
    below = (drill_down("ord2-2", "post it").replace("`ledger_line`", "`receipt`")
             .replace("| ord2-2-1-inf1 | In | `order` | yes | parent |",
                      "| ord2-2-1-inf1 | In | `ledger_line` | yes | parent |"))
    tree = one_tree(**{"ord2-charge-it.md": middle, "ord2-2-post-it.md": below})
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code == 0, out


@pytest.mark.proves("spe1", depth="wiring")
def test_a_chapter_three_levels_down_is_held_to_its_whole_number(tmp_path, capsys):
    """`spe1-sr5` — `chapter-1.2.2-….md` expands `ch1-2-2`, so its steps are `ch1-2-2-1`, … and
    not merely anything under `ch1-2`. Reading only the first two numbers let a step file itself
    under the wrong parent and pass."""
    deep = (CLEAN.replace("# Chapter 1 — a customer places an order", "# Chapter 1.2.2 — deeper")
            .replace("ch1-D1", "ch1-2-2-D1").replace("ch1-1", "ch1-2-9").replace("ch1-2", "ch1-2-8")
            .replace("ch1-2-8-9", "ch1-2-9"))
    tree = {"spec/chapter-1-example.md": CLEAN,
            "spec/chapter-1.2.2-deeper.md": deep}
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code != 0 and "expected ch1-2-2-<n>" in out, out


@pytest.mark.proves("spe5", depth="wiring")
def test_a_misnumbered_file_is_reported_as_misnumbered_and_nothing_else(tmp_path, capsys):
    """`spe5-ur01` — a fault says what to do about it. A chapter whose file name carries the wrong
    number has steps that are drawn and connected; telling the reader they are not in the flow sends
    them to the diagram, and the namespace fault is the one that names the fix — either side."""
    tree = {"spec/chapter-2-example.md": CLEAN}
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code != 0 and "expected ch2-<n>" in out and "or the file name" in out, out
    assert "is not in the flow" not in out, out


def test_the_run_says_which_main_flow_it_judged_by(tmp_path):
    """The conventions line is how a reader confirms what the run read; `main_flow` is on it."""
    spec = _write(tmp_path, one_tree())
    checked = _gate(spec).checked
    assert any("main flow ord-take-an-order.md" in line for line in checked), checked


@pytest.mark.proves("spe5", depth="wiring")
def test_a_requirement_in_a_dash_or_numbered_bullet_is_named_not_skipped(tmp_path, capsys):
    """`spe5-sr04` — a requirement written as `- id - …` or `1. id - …`, the way most documents
    being converted already write them, is named as unread rather than silently dropped."""
    for bullet in ("  - ch1-1-ur1 - ", "1. ch1-1-ur1 - "):
        tree = {"spec/chapter-1-example.md": CLEAN.replace("  * ch1-1-ur1 - ", bullet)}
        code = main([str(_write(tmp_path / bullet.strip()[0], tree))])
        out = capsys.readouterr().out
        assert code != 0 and "ch1-1-ur1" in out and "shape nothing reads" in out, (bullet, out)


@pytest.mark.proves("spe5", depth="wiring")
def test_a_link_to_a_chapter_nobody_wrote_is_reported(tmp_path, capsys):
    """A hand-off linked before its chapter exists, or to a misspelled file, is named rather than
    passed over: the corpus reads as reaching a chapter that is not there."""
    tree = one_tree(**{"ord-take-an-order.md": ORDERING.replace(
        "## Nodes", "Paid for in [pay · take payment](pay-take-payment.md).\n\n## Nodes")})
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code != 0 and "pay-take-payment.md" in out and "not a flow" in out, out


@pytest.mark.proves("spe1", depth="wiring")
def test_a_parameter_is_never_the_end_of_a_flow_whatever_its_style(tmp_path, capsys):
    """A parameter hangs off the step it tunes; it is not where the flow arrives. Drawn without its
    `:::parameter` class it was counted as an ending, so a flow that never ended passed."""
    tree = {"spec/chapter-1-example.md": CLEAN.replace(
        """    START([START]):::terminal
    TAKE[ch1-1 take the order]:::process
    CHARGE[ch1-2 charge once]:::process
    DONE([END]):::good
    START --> TAKE --> CHARGE --> DONE""",
        """    A[a] --> B[b]\n    B --> C[c]\n    C --> B\n    P1>"ch1-P1 a value"]\n    B -.tuned by.-> P1""")}
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code != 0 and "the flow has no end" in out, out


@pytest.mark.proves("spe1-1-2", depth="wiring")
def test_a_sibling_is_read_under_its_own_conventions(tmp_path, capsys):
    """`spe1-1-2-ur4` — each project keeps its own conventions file. A sibling that names its flows
    `story-*.md` is read under its own file, not under this spec's `chapter-*.md`, so what this
    spec hands it is seen to be taken there."""
    takes_the_charge = (NEIGHBOUR.replace("`enquiry` | yes | authored", "`charge` | yes | authored"))
    tree = {"spec/chapter-1-example.md": CLEAN,
            "spec/goldspec.toml": '[conventions]\nsiblings = ["../neighbour"]\n',
            "neighbour/goldspec.toml": '[conventions]\nflow_glob = "story-*.md"\n',
            "neighbour/story-3-people.md": takes_the_charge}
    spec = _write(tmp_path, tree)
    code = main([str(spec)])
    said = capsys.readouterr()
    assert code == 0, said.out
    assert "leaves with charge" not in said.err, said.err


@pytest.mark.proves("spe1-1-6", depth="wiring")
def test_a_finding_in_a_flow_chapter_fails_the_command(tmp_path, capsys):
    """`spe1-1-6` — a chapter written as a flow is held to what a flow owes, through `main`.

    Through the command rather than the library, because what a corpus actually meets is the exit
    code. There is no flag between the finding and the fault: a chapter that has adopted the format
    is checked against it, and one that has not never reaches these checks at all.
    """
    broken = CLEAN.replace("| ch1-2-inf1 | In | `order` | yes | ch1-1 |",
                                 "| ch1-2-inf1 | In | `order` | yes | ch1-1 |\n"
                                 "| ch1-2-inf3 | In | `coupon` | yes | ch1-1 |")

    code = main([str(_write(tmp_path / "on", nodes_case(broken)))])
    out = capsys.readouterr().out

    assert code != 0 and "coupon" in out, \
        f"a finding in a converted chapter is not a fault:\n{out}"

def test_the_command_says_what_it_read_and_not_only_what_was_wrong(tmp_path, capsys):
    """`0 fault(s)` is the same sentence whether the gate read four nodes or found no chapters.

    `Report.checked` says of itself that it matters as much as `problems` — a run that checked
    nothing and found nothing is not a pass — and the command computed every one of those lines
    and dropped them. So the observations three pages of documentation promise a reader ("the run
    says what it saw and you decide") were never said, by the command those pages tell them to run.

    On stderr, with the conventions and for the same reason: stdout is exactly the gate's problems
    and their count (`spe6-3-7`), and context printed there would be a view stating something its
    source does not.
    """
    spec = _build(tmp_path, "clean")
    expected = _gate(spec)

    code = main([str(spec)])
    out, err = capsys.readouterr()

    assert code == 0 and out.splitlines() == [f"0 fault(s) in {spec}"], (
        f"stdout is no longer exactly the gate's report:\n{out}")
    for line in expected.checked:
        assert line in err, (
            f"the command dropped what the gate said it read:\n  missing: {line}\n  said: {err}")


@pytest.mark.proves("spe5", depth="wiring")
def test_more_than_one_flow_entered_from_nothing_is_warned_where_no_main_flow_is_named(tmp_path, capsys):
    """`spe5-sr10` — a corpus of unrelated top-level flows is the sprawl the one-tree rule prevents,
    and with no `main_flow` named the gate cannot fail it. So it says so, names the flows nothing
    drills into or links to, and suggests the one that reaches the most. A warning, never a fault."""
    unnamed = TREE.replace('main_flow = "ord-take-an-order.md"\n', "")
    sprawl = {**one_tree(**{"pay-take-payment.md": PAYING}), "spec/goldspec.toml": unnamed}
    code = main([str(_write(tmp_path / "sprawl", sprawl))])
    captured = capsys.readouterr()
    assert code == 0, captured.out
    warning = [line for line in captured.err.splitlines() if "warning" in line]
    assert len(warning) == 1, captured.err
    assert "ord-take-an-order.md, pay-take-payment.md" in warning[0]
    assert "ord2-charge-it.md" not in warning[0].split("—")[0], "a drill-down is entered from its step"
    assert 'main_flow = "ord-take-an-order.md"' in warning[0], "it reaches two flows, the other one"

    one_root = {**one_tree(), "spec/goldspec.toml": unnamed}
    main([str(_write(tmp_path / "one", one_root))])
    assert "warning" not in capsys.readouterr().err, "one flow entered from nothing is the main flow"

    main([str(_write(tmp_path / "named", one_tree(**{"pay-take-payment.md": PAYING})))])
    assert "warning" not in capsys.readouterr().err, "with main_flow named it is a fault instead"


def _numbered_flow(steps: int, drawn: int) -> str:
    """A chapter-numbered flow of `steps` steps, padded as the gate requires, whose step `drawn`
    is a sub-flow. Each step takes what the one before it left."""
    width = len(str(steps))
    ids = [f"ch1-{n:0{width}d}" for n in range(1, steps + 1)]
    names = [f"S{n}" for n in range(1, steps + 1)]
    shapes = [f"    {name}[[{i} step]]:::subroutine" if n == drawn else f"    {name}[{i} step]:::process"
              for n, (name, i) in enumerate(zip(names, ids), 1)]
    nodes = []
    for n, i in enumerate(ids, 1):
        taken = "| {i}-inf1 | In | `basket` | yes | authored |" if n == 1 else \
            f"| {{i}}-inf1 | In | `{'order' if n == drawn else 'charge' if n == drawn + 1 else f'e{n - 1}'}` | yes | {ids[n - 2]} |"
        # Into the sub-flow goes the order its chapter takes, and out comes the charge it makes.
        left = "order" if n == drawn - 1 else "charge" if n == drawn else f"e{n}"
        nodes.append(f"""### {i} · step {n}

> **As a customer I want step {n} done, so that the next one can start.**

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
{taken.format(i=i)}
| {i}-inf2 | Out | `{left}` | yes | derived |

#### User Requirements
  * {i}-ur1 - step {n} is done once

#### System Requirements

#### Non-Functional Requirements

#### Unknowns
""")
    return (f"# Chapter 1 — {steps} steps\n\n**Last updated** 2026-10-31 v1\n\n"
            "> **As a customer I want an order taken in steps, so that each can be checked.**\n\n"
            "```mermaid\nflowchart TD\n    START([START]):::terminal\n" + "\n".join(shapes)
            + "\n    DONE([END]):::good\n    START --> " + " --> ".join(names) + " --> DONE\n\n"
            "    classDef terminal fill:#eef0ee,stroke:#52514e,color:#0b0b0b;\n"
            "    classDef process fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;\n"
            "    classDef subroutine fill:#e9eef5,stroke:#2a78d6,color:#0b0b0b;\n"
            "    classDef good fill:#e2f2e2,stroke:#0ca30c,color:#0b0b0b;\n```\n\n## Nodes\n\n"
            + "\n---\n\n".join(nodes)
            + "\n## Glossary\n\n| Term | Meaning |\n|---|---|\n| Step | One thing a person does |\n")


@pytest.mark.proves("spe1", depth="wiring")
def test_a_padded_step_drills_into_a_file_named_for_its_number_as_written(tmp_path, capsys):
    """`spe1-sr6` — a file is named for its ids' prefix. Ten steps are `ch1-01` … `ch1-10`, and
    step `ch1-09` drills into `chapter-1.09-….md`, whose steps are `ch1-09-1`, …."""
    tree = {"spec/goldspec.toml": '[conventions]\nmain_flow = "chapter-1-ten-steps.md"\n',
            "spec/chapter-1-ten-steps.md": _numbered_flow(10, drawn=9),
            "spec/chapter-1.09-step-nine.md": drill_down("ch1-09", "step nine")}
    code = main([str(_write(tmp_path / "padded", tree))])
    out = capsys.readouterr().out
    assert code == 0, out

    # The name is the prefix, chapter number included.
    from goldspec.conventions import Conventions
    from goldspec.specgate import _chapter_prefix
    conv = Conventions()
    assert [_chapter_prefix(Path(name), conv) for name in
            ("chapter-1-x.md", "chapter-1.3-x.md", "chapter-1.09-x.md", "chapter-1.09.2-x.md",
             "chapter-01-x.md", "chapter-01.3-x.md")] == \
        ["ch1", "ch1-3", "ch1-09", "ch1-09-2", "ch01", "ch01-3"]


@pytest.mark.proves("spe5", depth="wiring")
def test_an_id_in_prose_that_no_chapter_declares_is_reported(tmp_path, capsys):
    """`spe5-ur09` — a chapter whose prose names a step, a requirement or a decision that is no
    longer there is pointing a reader at nothing; each stale id is named, in any form an id takes."""
    stale = "As ord9 asks, and ord1-ur9 says; see `ord-D7`.\n\n## Nodes"
    tree = one_tree(**{"ord-take-an-order.md": ORDERING.replace("## Nodes", stale)})
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code != 0, out
    for gone in ("ord9", "ord1-ur9", "ord-D7"):
        assert f"{gone} is named in ord-take-an-order.md and declared nowhere" in out, (gone, out)


@pytest.mark.proves("spe5", depth="wiring")
def test_prose_naming_what_the_corpus_declares_or_a_chapter_in_words_passes(tmp_path, capsys):
    """`spe5-ur09` — an id the corpus declares, a requirement's included, reads clean; and *Chapter
    4* in words is not read, because nothing says it means a chapter of this spec."""
    named = "As ord2 asks and ord1-ur1 says, under `ord-D1`; see Chapter 4.\n\n## Nodes"
    tree = one_tree(**{"ord-take-an-order.md": ORDERING.replace("## Nodes", named)})
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code == 0 and "declared nowhere" not in out, out


# ---- the chapters in reading order --------------------------------------------------------------

def _tree_lines(out: str) -> list[tuple[int, str]]:
    """(indent, file) for each chapter line the tree prints, in order."""
    rows = []
    for line in out.splitlines():
        found = re.match(r"^(\s*)(\S+\.md)\b", line)
        if found:
            rows.append((len(found.group(1)), found.group(2)))
    return rows


@pytest.mark.proves("spe1-1", depth="wiring")
def test_the_chapters_are_handed_over_main_flow_first(tmp_path, capsys):
    """`spe1-1-ur2`, `spe1-1-sr1` — the main flow first, each chapter beneath the flow that reaches
    it, and a chapter nothing reaches last and said to be unreached. Sorted by spelling, the
    drill-down `ord2-…` and the orphan `ord0-…` would both come before nothing in particular."""
    linked = ORDERING.replace("## Nodes", "Paid for in [pay · take payment](pay-take-payment.md)."
                                          "\n\n## Nodes")
    tree = one_tree(**{"ord-take-an-order.md": linked, "pay-take-payment.md": PAYING,
                       "ord0-left-behind.md": drill_down("ord0", "left behind")})
    assert main(["--tree", str(_write(tmp_path, tree))]) == 0
    out = capsys.readouterr().out
    rows = _tree_lines(out)
    assert [name for _, name in rows] == ["ord-take-an-order.md", "ord2-charge-it.md",
                                          "pay-take-payment.md", "ord0-left-behind.md"], out
    depth = dict((name, indent) for indent, name in rows)
    assert depth["ord2-charge-it.md"] > depth["ord-take-an-order.md"], out
    assert depth["pay-take-payment.md"] == depth["ord2-charge-it.md"], out
    assert "ord · take an order" in out and "unreached" in out.split("ord0-left-behind.md")[0], out


@pytest.mark.proves("spe1-1", depth="wiring")
def test_with_no_main_flow_the_tree_starts_where_most_is_reached_and_says_so(tmp_path, capsys):
    """`spe1-1-sr1` — nothing named, so the flow reaching the most is put first, and the run says it
    chose it rather than presenting a guess as the corpus's own."""
    tree = one_tree(**{"pay-take-payment.md": PAYING})
    tree["spec/goldspec.toml"] = TREE.replace('main_flow = "ord-take-an-order.md"\n', "")
    assert main(["--tree", str(_write(tmp_path, tree))]) == 0
    out = capsys.readouterr().out
    assert [name for _, name in _tree_lines(out)][:2] == ["ord-take-an-order.md",
                                                         "ord2-charge-it.md"], out
    assert "no main_flow" in out and "main_flow = \"ord-take-an-order.md\"" in out, out


@pytest.mark.proves("spe1-1", depth="wiring")
def test_a_chapter_sits_beneath_the_step_it_expands_not_a_sibling_that_links_it(tmp_path, capsys):
    """`spe1-1-sr1` — found on goldspec's own spec, where `spe6-2` links `spe6-3` and printed it
    beneath itself. `ord0-aside` sorts first and links the chapter `ord2` draws; the chapter still
    reads beneath the main flow, because the main flow's step is what it expands."""
    main_flow = ORDERING.replace("## Nodes", "Aside: [ord0 · aside](ord0-aside.md).\n\n## Nodes")
    aside = drill_down("ord0", "aside").replace(
        "## Nodes", "Charging is [ord2 · charge it](ord2-charge-it.md).\n\n## Nodes")
    tree = one_tree(**{"ord-take-an-order.md": main_flow, "ord0-aside.md": aside})
    assert main(["--tree", str(_write(tmp_path, tree))]) == 0
    # Both beneath the main flow. `ord2` first: its step is drawn there, and a chapter the main
    # flow only links has no step of its own to be ordered by, so it follows.
    assert _tree_lines(capsys.readouterr().out) == [(0, "ord-take-an-order.md"),
                                                     (2, "ord2-charge-it.md"), (2, "ord0-aside.md")]


@pytest.mark.proves("spe1-1", depth="wiring")
@pytest.mark.parametrize("config, stand_in", [
    ("spec/goldspec.toml", "spec"),  # in the working directory, which is the spec
    ("goldspec.toml", "."),          # in the working directory, describing the spec/ beside it
    ("spec/goldspec.toml", "."),     # not in the working directory, so looked for under spec/
])
def test_the_tree_is_found_from_the_spec_or_the_project_that_holds_it(
        tmp_path, capsys, monkeypatch, config, stand_in):
    """`spe1-1-ur4`, `spe1-1-sr3` — no path typed, the same chapters from either place."""
    tree = one_tree()
    tree[config] = tree.pop("spec/goldspec.toml")
    _write(tmp_path, tree)
    monkeypatch.chdir(tmp_path / stand_in)
    assert main(["--tree"]) == 0
    assert _tree_lines(capsys.readouterr().out) == [(0, "ord-take-an-order.md"),
                                                     (2, "ord2-charge-it.md")]


@pytest.mark.proves("spe1-1", depth="wiring")
def test_a_spec_found_where_the_reader_stands_is_called_by_its_name(tmp_path, capsys, monkeypatch):
    """`spe1-1-sr3` — found on a real spec with no chapters yet, which was reported as `/`."""
    (tmp_path / "sdk-spec").mkdir()
    (tmp_path / "sdk-spec" / "goldspec.toml").write_text(TREE, encoding="utf-8")
    monkeypatch.chdir(tmp_path / "sdk-spec")
    assert main(["--tree"]) == 0
    assert "no chapters in sdk-spec/ match" in capsys.readouterr().out


@pytest.mark.proves("spe1-1", depth="wiring")
def test_a_tree_with_no_conventions_says_where_it_looked_and_stops(tmp_path, capsys, monkeypatch):
    """`spe1-1-ur4`, `spe1-1-sr3` — one line, both places, exit 2. The parent holds a conventions
    file and is not searched; `spec/` holds chapters and is not read under conventions nobody
    chose, until it is named."""
    tree = one_tree()
    config = tree.pop("spec/goldspec.toml")
    here = tmp_path / "project"
    _write(here, tree)
    (tmp_path / "goldspec.toml").write_text(config, encoding="utf-8")
    monkeypatch.chdir(here)
    assert main(["--tree"]) == 2
    said = capsys.readouterr()
    assert said.out == "" and len(said.err.splitlines()) == 1, said
    assert str(here / "goldspec.toml") in said.err, said.err
    assert str(here / "spec" / "goldspec.toml") in said.err, said.err
    assert main(["--tree", "spec"]) == 0


@pytest.mark.proves("spe1-1", depth="wiring")
@pytest.mark.parametrize("command", [[], ["--readme"]])
@pytest.mark.parametrize("config, stand_in", [
    ("spec/goldspec.toml", "spec"),
    ("goldspec.toml", "."),
    ("spec/goldspec.toml", "."),
])
def test_the_gates_and_the_readme_find_the_spec_too(
        tmp_path, capsys, monkeypatch, command, config, stand_in):
    """`spe1-1-ur4`, `spe1-1-sr3` — one lookup, whichever thing is asked for."""
    tree = one_tree()
    tree[config] = tree.pop("spec/goldspec.toml")
    spec = _write(tmp_path, tree)
    monkeypatch.chdir(tmp_path / stand_in)
    assert main(command) == 0, capsys.readouterr()
    if command:
        assert (spec / "README.md").is_file()
    else:
        assert "2 of 2 chapter(s)" in capsys.readouterr().err


@pytest.mark.proves("spe1-1", depth="wiring")
def test_with_no_conventions_the_gates_read_spec_and_the_readme_stops(
        tmp_path, capsys, monkeypatch):
    """`spe1-1-sr3` — a project on the defaults writes no file and is still gated; a README is not
    written into a directory nothing marked."""
    spec = tmp_path / "spec"
    spec.mkdir()
    monkeypatch.chdir(tmp_path)
    assert main([]) == 1
    assert "1 fault(s) in spec" in capsys.readouterr().out
    assert main(["--readme"]) == 2
    said = capsys.readouterr()
    assert said.out == "" and len(said.err.splitlines()) == 1, said
    assert str(spec / "goldspec.toml") in said.err and not (spec / "README.md").exists()

    spec.rmdir()
    assert main([]) == 2
    said = capsys.readouterr()
    assert said.out == "" and len(said.err.splitlines()) == 1, said
    assert str(tmp_path / "goldspec.toml") in said.err and "no spec directory" in said.err


@pytest.mark.proves("spe1-1", depth="wiring")
def test_a_readme_for_a_spec_on_the_defaults_names_the_directory(tmp_path):
    """`spe1-1-sr4` — a bare `goldspec --tree` would not find this spec."""
    spec = tmp_path / "spec"
    spec.mkdir()
    assert main(["--readme", str(spec)]) == 0
    readme = (spec / "README.md").read_text()
    assert "`goldspec --tree DIR`, naming this directory" in readme, readme
    assert "as `spec`" in readme, readme


# ---- the README a reader opens first ------------------------------------------------------------

@pytest.mark.proves("spe1-1", depth="wiring")
def test_a_spec_without_a_readme_is_observed_and_never_failed(tmp_path, capsys):
    """`spe1-1-sr2` — a corpus that predates the README still passes; the run says what is missing
    and the command that writes it."""
    assert main([str(_write(tmp_path, one_tree()))]) == 0
    said = capsys.readouterr()
    assert "no README.md" in said.err and "goldspec --readme" in said.err, said


@pytest.mark.proves("spe1-1", depth="wiring")
def test_the_readme_goldspec_writes_says_where_to_start_and_what_is_current(tmp_path, capsys):
    """`spe1-1-ur3`, `spe1-1-sr2` — written on request, never over one already there: it says this
    is the current spec and any other is superseded, links the main flow and the conventions, and
    sends the reader to the derived order rather than carrying a copy of it."""
    spec = _write(tmp_path, one_tree())
    assert main(["--readme", str(spec)]) == 0
    readme = (spec / "README.md").read_text()
    assert "(ord-take-an-order.md)" in readme and "(goldspec.toml)" in readme, readme
    assert "superseded" in readme and "goldspec --tree" in readme and "`chapters`" in readme
    assert "ord2-charge-it.md" not in readme, "the order is derived, never copied"

    (spec / "README.md").write_text(readme + "\nOur own note.\n")
    capsys.readouterr()
    assert main(["--readme", str(spec)]) == 0
    assert (spec / "README.md").read_text().endswith("Our own note.\n")
    assert "left as it is" in capsys.readouterr().out

    assert main([str(spec)]) == 0
    assert "no README.md" not in capsys.readouterr().err


@pytest.mark.proves("spe1-1", depth="wiring")
def test_a_readme_that_does_not_link_the_main_flow_is_a_fault(tmp_path, capsys):
    """`spe1-1-sr2` — the one part that can go stale: a README sending a reader to a flow that is
    not where the corpus starts is pointing them at the wrong place."""
    tree = one_tree()
    tree["spec/README.md"] = "# Spec\n\nStart at [charge it](diagrams/ord2-charge-it.md).\n"
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code != 0 and "README.md does not link the main flow ord-take-an-order.md" in out, out


# ---- where the chapters live ----------------------------------------------------------------------

@pytest.mark.proves("spe1", depth="wiring")
def test_the_chapters_are_the_spec_directorys_own_files(tmp_path, capsys):
    """`spe1-sr7` — beside the README and the conventions, with no directory of their own."""
    tree = {f"spec/{name.split('/')[-1]}": text for name, text in one_tree().items()}
    assert main([str(_write(tmp_path, tree))]) == 0
    assert "2 of 2 chapter(s)" in capsys.readouterr().err


@pytest.mark.proves("spe1", depth="wiring")
def test_chapters_left_in_a_directory_nobody_named_are_found_and_not_read(tmp_path, capsys):
    """`spe1-sr7` — a corpus from before the move is told where its chapters are and both fixes,
    and nothing is read from there: a second location honoured quietly is one nobody chose."""
    tree = {name.replace("spec/", "spec/diagrams/") if name.endswith(".md") else name: text
            for name, text in one_tree().items()}
    code = main([str(_write(tmp_path, tree))])
    out = capsys.readouterr().out
    assert code != 0, out
    assert "spec/diagrams/" in out and "move them into spec/" in out, out
    assert 'flow_dir = "diagrams"' in out, out


@pytest.mark.proves("spe1", depth="wiring")
def test_a_corpus_that_names_its_directory_is_read_from_it(tmp_path, capsys):
    """`spe1-sr7` — keeping `diagrams/` is one line, and then it is simply where the chapters are."""
    tree = {name.replace("spec/", "spec/diagrams/") if name.endswith(".md") else name: text
            for name, text in one_tree().items()}
    tree["spec/goldspec.toml"] = TREE + 'flow_dir = "diagrams"\n'
    assert main([str(_write(tmp_path, tree))]) == 0


@pytest.mark.proves("spe1-1", depth="wiring")
def test_drill_downs_are_read_in_the_order_their_parent_runs(tmp_path, capsys):
    """`spe1-1-sr1` — siblings in the order of the steps they expand, which is the order the
    parent's flow reaches them and not the order their ids sort. Found on goldspec's own spec,
    where `spe7` is drawn before the gates and was listed after `spe6-3`."""
    runs_two_first = (ORDERING
                      .replace("    TAKE[ord1 take the order]:::process",
                               "    TAKE[[ord1 take the order]]:::subroutine")
                      .replace("START --> TAKE --> CHARGE --> DONE",
                               "START --> CHARGE --> TAKE --> DONE"))
    assert runs_two_first != ORDERING and "CHARGE --> TAKE" in runs_two_first
    tree = one_tree(**{"ord-take-an-order.md": runs_two_first,
                       "ord1-take-it.md": drill_down("ord1", "take it")})
    assert main(["--tree", str(_write(tmp_path, tree))]) == 0
    assert [name for _, name in _tree_lines(capsys.readouterr().out)] == [
        "ord-take-an-order.md", "ord2-charge-it.md", "ord1-take-it.md"]
