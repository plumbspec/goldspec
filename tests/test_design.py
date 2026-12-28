"""How the seams are built, held as checks rather than as advice.

The diagram and document contracts (`test_diagram_contract`, `test_document_contract`) say what
goldspec asks of a notation and a format. This file says how the code that does the asking and the
answering is shaped. These are technical decisions, so they live here: a rule nobody can run is a
rule that wears down, and the two-reader defect these seams came from was exactly that — five
callers each doing their own sum on a bag of fields, because nothing said whose sum it was.

The rules, and why each is a rule:

* **Composition over inheritance.** A `Dialect` holds a format and a notation. Neither is a base
  class of anything. A notation or a format is a structural `Protocol`: a class meets it by having
  the methods, so a third party's class does without importing ours.
* **Behaviour lives with the data it is about** (tell, don't ask). A `Diagram` says where a flow
  starts; a `Document` says where a section ends. The gates call those, and do not read `.edges` or
  `.blocks` to work it out, because the day the data's shape changes every one of them is wrong at
  once, quietly.
* **Values are immutable.** What a notation hands over is read once and looked at; nothing a gate
  does can change what the next gate sees.
* **Nothing global.** No registry to add to, no module-level dict or list that something mutates. A
  collaborator is handed in, which is also what makes a test able to hand in another.
* **Dependencies point at the contract.** The two contracts import nothing of ours but each other;
  the two implementations import only the contracts. So the gates can be read without either
  implementation, and an implementation cannot reach into a gate.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "goldspec"

#: The four modules the seams are made of, and the one that holds them together.
CONTRACTS = ("diagram.py", "document.py", "finding.py")
IMPLEMENTATIONS = ("mermaid.py", "markdown.py")
JOINT = ("dialect.py",)
#: The protocol layer an agent's tools are served through: a leaf, and the same text in plumb (`test_mcpwire`).
WIRE = ("mcpwire.py",)
#: The words the prose checks listen for: a leaf, so a vocabulary is made and held without a corpus.
WORDS = ("vocabulary.py",)
#: What an id looks like: a leaf, so a grammar is made and held without a corpus.
SHAPE = ("ids.py",)
NEW = CONTRACTS + IMPLEMENTATIONS + JOINT + WIRE + WORDS + SHAPE

#: What each may import from this package. The standard library is not restricted.
MAY_IMPORT = {
    "document.py": {"ids"},
    "ids.py": set(),
    "finding.py": set(),
    "mcpwire.py": set(),
    "vocabulary.py": set(),
    "diagram.py": {"document", "finding", "ids"},
    "markdown.py": {"document"},
    "mermaid.py": {"diagram", "document", "finding"},
    #: The one place the concrete pair is chosen — the composition root — so the one place that may
    #: know the implementations. Nothing else may.
    "dialect.py": {"diagram", "document", "markdown", "mermaid"},
}


def _tree(name: str) -> ast.Module:
    path = SRC / name
    assert path.is_file(), f"goldspec/{name} does not exist yet"
    return ast.parse(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", NEW)
def test_a_class_extends_nothing_but_a_protocol_a_named_tuple_or_an_error(name):
    """Composition over inheritance, as a check. Sharing code by inheriting it is how a notation
    would come to depend on the quirks of another; sharing it by holding a collaborator is not."""
    allowed = {"Protocol", "NamedTuple", "Enum"}
    for node in ast.walk(_tree(name)):
        if isinstance(node, ast.ClassDef):
            for base in node.bases:
                label = base.id if isinstance(base, ast.Name) else getattr(base, "attr", "?")
                assert label in allowed or label.endswith("Error"), (
                    f"{name}: class {node.name} extends {label} — hold it instead of inheriting from it")


@pytest.mark.parametrize("name", NEW)
def test_a_value_object_is_frozen(name):
    """A dataclass here is a value: made once, compared by what it holds, never changed."""
    for node in ast.walk(_tree(name)):
        if not isinstance(node, ast.ClassDef):
            continue
        for decorator in node.decorator_list:
            call = decorator if isinstance(decorator, ast.Call) else None
            label = ast.unparse(call.func if call else decorator)
            if label.endswith("dataclass"):
                frozen = call and any(k.arg == "frozen" and getattr(k.value, "value", None) is True
                                      for k in call.keywords)
                assert frozen, f"{name}: dataclass {node.name} is not frozen"


@pytest.mark.parametrize("name", NEW)
def test_nothing_is_global_and_nothing_at_module_level_is_mutable(name):
    """No `global`, and no module-level dict, list or set for something to add to. A table of
    constants is a tuple, a frozenset or a compiled pattern."""
    tree = _tree(name)
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Global)], f"{name} uses `global`"
    mutable = (ast.Dict, ast.List, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(
            node, ast.AnnAssign) else []
        value = getattr(node, "value", None)
        names = [t.id for t in targets if isinstance(t, ast.Name)]
        if not names or names == ["__all__"]:
            continue
        built = isinstance(value, ast.Call) and getattr(value.func, "id", "") in {"dict", "list", "set"}
        assert not (isinstance(value, mutable) or built), (
            f"{name}: module-level {names[0]} is a mutable {type(value).__name__} — make it a "
            "tuple or a frozenset, or hold it on an object")


@pytest.mark.parametrize("name", NEW)
def test_a_module_imports_only_what_it_is_allowed_to_know_of(name):
    """The dependency points at the contract: documents know nothing of diagrams, diagrams know the
    document they sit in, and an implementation knows only the contract it implements."""
    allowed = MAY_IMPORT[name]
    for node in ast.walk(_tree(name)):
        modules = []
        if isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or "").startswith("goldspec"):
            parts = node.module.split(".")
            modules = [parts[1]] if len(parts) > 1 else [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level:
            modules = [node.module] if node.module else [alias.name for alias in node.names]
        elif isinstance(node, ast.Import):
            modules = [a.name.split(".")[1] for a in node.names if a.name.startswith("goldspec.")]
        for module in modules:
            assert module in allowed, f"{name} imports goldspec.{module}, which it may not know of"


#: The attributes that are the *shape* of the data, which a gate reads to work something out. Asking
#: the object is the rule; these are read only by the object that owns them.
FLOW_INTERNALS = {"edges", "var2id", "id2var", "subflows"}
DOCUMENT_INTERNALS = {"blocks"}


def _reaches_into(attributes: set[str], owners: set[str]) -> list[str]:
    found = []
    for module in sorted(SRC.glob("*.py")):
        if module.name in owners:
            continue
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and node.attr in attributes:
                found.append(f"{module.name}:{node.lineno}: .{node.attr}")
    return found


def test_the_gates_ask_a_chapter_about_its_flow_and_do_not_read_the_fields_of_it():
    """`review`, `show` and `specgate` each walked `chapter.edges` to answer what leads where, and
    each did it a little differently. The chapter has a flow, and the flow answers."""
    found = _reaches_into(FLOW_INTERNALS, owners={"nodes.py", "diagram.py"})
    assert not found, "read a flow's fields instead of asking it:\n  " + "\n  ".join(found)


def test_nothing_reads_the_blocks_of_a_document_but_the_document_and_its_format():
    found = _reaches_into(DOCUMENT_INTERNALS, owners={"document.py", "markdown.py", "dialect.py"})
    assert not found, "read a document's blocks instead of asking it:\n  " + "\n  ".join(found)
