"""The corpus: one spec directory, read once.

A gate run over this repository's own spec read its seven chapter files 274 times, about 39 each. Every
helper took `(spec, conv)` and opened the chapters again, and `review` opened every sibling for every
chapter it checked. Two readings of one file can disagree in what they do with it, which is why a
`Chapter` exists to be read once; this is the same rule one level up.

A `Corpus` holds the directory, the conventions and the dialect, and hands out what is read from them.
**Technical, so in tests and not in the spec:** how many times a file is opened is not something an
author of a specification is told.

The first half holds the corpus on its own, over a disk that is a dictionary and counts what is asked of
it. The second holds the gates to it: a real run over real files opens each chapter once.
"""

from collections import Counter
from pathlib import Path

import pytest

from goldspec.conventions import Conventions, ConfigError
from goldspec.corpus import Corpus, Disk, Source
from goldspec.dialect import Dialect
from goldspec.document import Document, Heading, Text

CHAPTER = """\
# Chapter

**Last updated** 2026-09-15 v1

> as a customer I want a thing

## Nodes

### ch1-1 · take

#### Information

| Information | IO | Description | Required | Provenance |
|---|---|---|---|---|
| ch1-1-inf1 | Out | `order` | yes | authored |
"""

OLD = "# An older chapter\n\n## Input → process → output\n"


class Memory:
    """A disk that is a dictionary, and counts. A collaborator with the two methods and no base."""

    def __init__(self, texts):
        self.texts = {str(Path(p)): t for p, t in texts.items()}
        self.reads = Counter()

    def read(self, path):
        self.reads[str(Path(path))] += 1
        return self.texts[str(Path(path))]

    def glob(self, directory, pattern):
        found = [Path(p) for p in self.texts if Path(p).parent == Path(directory) and Path(p).match(pattern)]
        return sorted(found)


def corpus_of(texts, conv=None, spec="spec"):
    disk = Memory(texts)
    return Corpus(Path(spec), conv or Conventions(), disk), disk


TWO = {"spec/chapter-1-a.md": CHAPTER, "spec/chapter-2-b.md": CHAPTER.replace("ch1", "ch2"),
       "spec/README.md": "# readme\n", "spec/notes.txt": "not a chapter"}


# ---- which files are the corpus ------------------------------------------------------------------


def test_the_files_of_a_corpus_are_the_flows_its_conventions_name_in_the_order_they_sort():
    corpus, _ = corpus_of(TWO)
    assert [p.name for p in corpus.files()] == ["chapter-1-a.md", "chapter-2-b.md"]


def test_the_flow_directory_and_glob_are_the_conventions_and_not_assumed():
    texts = {"spec/diagrams/flow-a.md": CHAPTER, "spec/chapter-1.md": CHAPTER}
    corpus, _ = corpus_of(texts, Conventions(flow_dir="diagrams", flow_glob="flow-*.md"))
    assert [p.name for p in corpus.files()] == ["flow-a.md"]


def test_a_corpus_with_no_flows_has_no_files_and_reads_nothing():
    corpus, disk = corpus_of({"spec/README.md": "# r\n"})
    assert corpus.files() == [] and corpus.chapters() == {} and not disk.reads


# ---- a file is read once -------------------------------------------------------------------------


def test_a_file_is_read_once_however_often_it_is_asked_for():
    corpus, disk = corpus_of(TWO)
    path = Path("spec/chapter-1-a.md")
    first = corpus.source(path)
    for _ in range(5):
        assert corpus.source(path) is first
        corpus.chapter(path)
    assert disk.reads[str(path)] == 1


def test_a_source_is_the_text_and_the_document_read_from_it_and_where_it_was():
    corpus, _ = corpus_of(TWO)
    source = corpus.source(Path("spec/chapter-1-a.md"))
    assert isinstance(source, Source) and source.path == Path("spec/chapter-1-a.md")
    assert source.text == CHAPTER and source.document.title() == "Chapter"


def test_a_chapter_is_made_of_the_source_that_was_read_and_not_of_a_second_reading():
    corpus, disk = corpus_of(TWO)
    path = Path("spec/chapter-1-a.md")
    chapter = corpus.chapter(path)
    assert chapter.text == corpus.source(path).text and chapter.document is corpus.source(path).document
    assert disk.reads[str(path)] == 1


def test_the_chapter_of_a_file_is_the_same_chapter_each_time_it_is_asked_for():
    corpus, _ = corpus_of(TWO)
    path = Path("spec/chapter-1-a.md")
    assert corpus.chapter(path) is corpus.chapter(path) and corpus.chapter(path).nodes[0].id == "ch1-1"


def test_a_file_not_in_the_node_format_is_not_a_chapter_and_is_still_read_once():
    corpus, disk = corpus_of({"spec/chapter-1-old.md": OLD})
    path = Path("spec/chapter-1-old.md")
    assert corpus.chapter(path) is None and corpus.chapter(path) is None
    assert disk.reads[str(path)] == 1


def test_the_chapters_are_every_file_by_name_with_none_for_the_ones_that_are_not_chapters():
    corpus, disk = corpus_of({**TWO, "spec/chapter-3-old.md": OLD})
    found = corpus.chapters()
    assert list(found) == ["chapter-1-a.md", "chapter-2-b.md", "chapter-3-old.md"]
    assert found["chapter-1-a.md"].nodes and found["chapter-3-old.md"] is None
    assert corpus.chapters() == found
    assert all(count == 1 for count in disk.reads.values()) and len(disk.reads) == 3


def test_asking_for_the_chapters_and_then_a_source_or_a_chapter_opens_nothing_more():
    corpus, disk = corpus_of(TWO)
    corpus.chapters()
    for path in corpus.files():
        corpus.source(path), corpus.chapter(path)
    assert sum(disk.reads.values()) == 2


def test_a_path_outside_the_spec_directory_is_read_through_the_same_corpus_and_once():
    """A sibling spec's chapters are read for what they define, and are the same cost as ours."""
    corpus, disk = corpus_of({**TWO, "elsewhere/chapter-9-z.md": CHAPTER})
    other = Path("elsewhere/chapter-9-z.md")
    assert corpus.chapter(other) is corpus.chapter(other) and disk.reads[str(other)] == 1
    assert other not in corpus.files()


def test_two_spellings_of_one_path_are_one_file():
    corpus, disk = corpus_of({"spec/chapter-1-a.md": CHAPTER})
    corpus.chapter(Path("spec/chapter-1-a.md"))
    corpus.chapter(Path("spec/./chapter-1-a.md"))
    assert sum(disk.reads.values()) == 1


def test_what_is_read_is_the_state_of_the_files_when_they_were_first_read_and_not_after():
    """A corpus is a snapshot: a gate run answers about one reading, not a mixture of several."""
    corpus, disk = corpus_of({"spec/chapter-1-a.md": CHAPTER})
    path = Path("spec/chapter-1-a.md")
    before = corpus.chapter(path)
    disk.texts[str(path)] = OLD
    assert corpus.chapter(path) is before and corpus.source(path).text == CHAPTER


# ---- the dialect is the corpus's and is the only one used ----------------------------------------


class Handed:
    def __init__(self, document):
        self.document, self.asked = document, 0

    def read(self, text):
        self.asked += 1
        return self.document


class NoDrawings:
    fence = "draw"

    def read(self, block):
        raise AssertionError("nothing was drawn")

    def faults(self, block):
        return []


def test_every_file_is_read_through_the_dialect_the_corpus_was_given_and_the_format_is_asked_once():
    document = Document((Heading(2, Text("Nodes"), 1), Heading(3, Text("ch1-5 · other"), 2)), "")
    format_ = Handed(document)
    conv = Conventions(dialect=Dialect(format_, NoDrawings()))
    corpus, _ = corpus_of({"spec/chapter-1-a.md": "x"}, conv)
    path = Path("spec/chapter-1-a.md")
    assert [n.id for n in corpus.chapter(path).nodes] == ["ch1-5"]
    corpus.source(path), corpus.chapter(path)
    assert format_.asked == 1


def test_a_corpus_made_for_no_directory_reads_any_path_it_is_asked_for():
    disk = Memory({"anywhere/chapter-1.md": CHAPTER})
    corpus = Corpus.loose(disk=disk)
    assert corpus.chapter(Path("anywhere/chapter-1.md")).nodes[0].id == "ch1-1"
    assert corpus.files() == []


# ---- siblings ------------------------------------------------------------------------------------


def test_a_sibling_spec_is_a_corpus_of_its_own_read_under_its_own_conventions(tmp_path):
    other = tmp_path / "other" / "spec"
    other.mkdir(parents=True)
    (other / "goldspec.toml").write_text('[conventions]\nflow_glob = "flow-*.md"\n', encoding="utf-8")
    (other / "flow-a.md").write_text(CHAPTER, encoding="utf-8")
    (other / "chapter-ignored.md").write_text(CHAPTER, encoding="utf-8")
    corpus = Corpus(tmp_path / "spec", Conventions())
    sibling = corpus.sibling(other)
    assert [p.name for p in sibling.files()] == ["flow-a.md"]
    assert sibling.conv.flow_glob == "flow-*.md"


def test_a_sibling_is_the_same_corpus_each_time_and_shares_what_this_one_has_read(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / "chapter-1.md").write_text(CHAPTER, encoding="utf-8")
    corpus = Corpus(tmp_path / "spec", Conventions())
    assert corpus.sibling(other) is corpus.sibling(other)
    assert corpus.sibling(other).chapter(other / "chapter-1.md") is corpus.chapter(other / "chapter-1.md")


def test_a_sibling_is_written_in_the_dialect_this_corpus_is_since_that_is_how_a_corpus_is_written(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    dialect = Dialect(Handed(Document((), "")), NoDrawings())
    corpus = Corpus(tmp_path / "spec", Conventions(dialect=dialect))
    assert corpus.sibling(other).dialect is dialect


def test_a_sibling_whose_conventions_cannot_be_read_is_refused_by_name(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / "goldspec.toml").write_text("[conventions]\nnot = valid", encoding="utf-8")
    with pytest.raises(ConfigError):
        Corpus(tmp_path / "spec", Conventions()).sibling(other)


# ---- the disk ------------------------------------------------------------------------------------


def test_the_disk_reads_a_file_as_utf8_and_lists_a_directory_in_sorted_order(tmp_path):
    (tmp_path / "b.md").write_text("caf\u00e9", encoding="utf-8")
    (tmp_path / "a.md").write_text("x", encoding="utf-8")
    disk = Disk()
    assert disk.read(tmp_path / "b.md") == "caf\u00e9"
    assert [p.name for p in disk.glob(tmp_path, "*.md")] == ["a.md", "b.md"]
    assert disk.glob(tmp_path / "missing", "*.md") == []


# ---- the gates read each chapter once ------------------------------------------------------------

from test_cli import CASES, _build  # noqa: E402  (fixtures the whole suite shares)


@pytest.fixture
def opened(monkeypatch):
    """Every `.md` file the process reads, counted by name, from the moment this fixture is asked for."""
    seen = Counter()
    real = Path.read_text

    def counting(self, *args, **kwargs):
        if self.suffix == ".md":
            seen[self.name] += 1
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", counting)
    return seen


def chapters_read(seen):
    """The flows: every markdown file read but the README and the files a fixture keeps for itself."""
    return {name: n for name, n in seen.items() if name != "README.md" and not name.startswith("old-")}


@pytest.mark.parametrize("case", sorted(CASES))
def test_one_gate_run_opens_each_chapter_once_whatever_it_finds(case, tmp_path, opened):
    from goldspec.conventions import conventions_for
    from goldspec.specgate import check_spec_directory

    spec = _build(tmp_path, case)
    opened.clear()
    check_spec_directory(spec, conventions_for(spec))
    reads = chapters_read(opened)
    assert {n: c for n, c in reads.items() if c != 1} == {}, f"a chapter was opened more than once: {reads}"


def test_the_clean_fixture_has_chapters_so_that_the_run_above_counts_something(tmp_path, opened):
    from goldspec.conventions import conventions_for
    from goldspec.specgate import check_spec_directory

    spec = _build(tmp_path, "clean")
    opened.clear()
    check_spec_directory(spec, conventions_for(spec))
    assert chapters_read(opened)


def test_the_reading_order_the_readme_and_the_tree_open_each_chapter_once_each(tmp_path, opened):
    from goldspec.conventions import conventions_for
    from goldspec.specgate import readme_text, reading_order, render_reading_order

    spec = _build(tmp_path, "clean")
    conv = conventions_for(spec)
    for ask in (reading_order, render_reading_order, readme_text):
        opened.clear()
        ask(spec, conv)
        reads = chapters_read(opened)
        assert reads and {n: c for n, c in reads.items() if c != 1} == {}, (ask.__name__, reads)


def test_the_declared_subjects_of_a_spec_open_each_chapter_once(tmp_path, opened):
    from goldspec.conventions import conventions_for
    from goldspec.specgate import declared_in_spec

    spec = _build(tmp_path, "clean")
    opened.clear()
    declared_in_spec(spec, conventions_for(spec))
    assert {n: c for n, c in chapters_read(opened).items() if c != 1} == {}
