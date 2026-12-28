"""The words a gate listens for, held as a value and not written into the check.

`review.py` held the English the method's prose checks listen for — which words make a node read as a rule, which
phrases report a build status, whose run a figure is attributed to, what a table of tests is headed by — as
seven module-level patterns, so a project written in another language, or one that words these things its own way,
could not change one without editing the gate. They are now a :class:`goldspec.vocabulary.Vocabulary`, held by a
project's conventions as its dialect is, and read through the corpus. The gates ask it; none contains a phrase.

**Technical, so in tests and not in the spec:** an author is told which kinds of sentence the gates refuse
(`spe3`). Where the words that recognise them are kept is not something they are told.
"""

from __future__ import annotations

import ast
import re
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cli import CLEAN  # noqa: E402  (the chapter the whole suite agrees is clean)

from goldspec import review
from goldspec.conventions import ConfigError, Conventions
from goldspec.corpus import Corpus
from goldspec.vocabulary import Vocabulary

SRC = Path(review.__file__).parent
ENGLISH = Vocabulary.english()


# ---- the English the method ships with ----------------------------------------------------------


@pytest.mark.parametrize("title", ["Never retry", "do nothing else", "rate and no more", "act only ever once", "It MUST NOT exceed"])
def test_a_title_that_reads_as_a_rule_is_a_prohibition(title):
    assert ENGLISH.prohibition.search(title)


@pytest.mark.parametrize("title", ["Nevertheless charge", "mustn't", "Anode check", "charge once", "handle android"])
def test_a_title_that_is_an_act_is_not(title):
    assert not ENGLISH.prohibition.search(title)


@pytest.mark.parametrize("phrase", ["unbuilt", "specified and unbuilt", "nothing implements this", "does not exist yet",
                                    "is not built", "no parser exists", "not yet built", "still to build"])
def test_a_phrase_that_reports_an_implementation_status_is_one(phrase):
    assert ENGLISH.build_status.search(phrase)


@pytest.mark.parametrize("phrase", ["the parser is built in three steps", "a parser exists to read it", "no one asked", "building blocks"])
def test_a_phrase_that_does_not_report_one_is_not(phrase):
    assert not ENGLISH.build_status.search(phrase)


def test_the_classes_a_diagram_colours_by_build_status_are_named():
    assert ENGLISH.build_roles == {"done", "todo", "built", "unbuilt", "gap", "pending"}


@pytest.mark.parametrize("phrase", ["measured on a laptop", "the evidence is the run", "a customer's suite", "another pilot's repository",
                                    "the adopter's own build", "the reference project"])
def test_a_phrase_that_says_whose_run_produced_a_figure_is_an_owner(phrase):
    assert ENGLISH.owner.search(phrase)


@pytest.mark.parametrize("phrase", ["a customer's intent", "the customer pays", "measured once", "a client wants this"])
def test_a_phrase_that_names_a_domain_and_not_a_run_is_not(phrase):
    """`a customer` is the business domain of half the specs anybody will write; matching it taught a reader to stop reading."""
    assert not ENGLISH.owner.search(phrase)


@pytest.mark.parametrize("phrase", ["12 tests", "3.5 ms", "1,000", "40%", "2 MB", "10x", "7 classes", "308"])
def test_a_measurement_is_a_figure(phrase):
    assert ENGLISH.figure.search(phrase)


@pytest.mark.parametrize("phrase", ["step 3", "chapter 4", "v2", "the 3rd one"])
def test_a_chapter_number_or_an_ordinal_is_not(phrase):
    assert not ENGLISH.figure.search(phrase)


@pytest.mark.parametrize("header", ["test method", "DisplayName", "Test Name"])
def test_a_table_headed_by_the_test_that_proves_each_row_is_one(header):
    assert ENGLISH.proof_column.search(header)


def test_a_table_headed_by_anything_else_is_not():
    assert not ENGLISH.proof_column.search("test") and not ENGLISH.proof_column.search("method")


def test_the_words_that_carry_no_subject_are_dropped_before_a_row_is_compared_to_a_title():
    assert ENGLISH.content("Take the order, optionally") == ("take", {"take", "order"})
    assert ENGLISH.content("the of a") == ("", set())


def test_a_vocabulary_is_a_value_and_the_english_one_is_the_same_each_time():
    assert Vocabulary.english() == Vocabulary.english()
    with pytest.raises(Exception):
        ENGLISH.prohibition = re.compile("x")


# ---- how it travels -----------------------------------------------------------------------------


GERMAN = replace(
    ENGLISH, prohibition=re.compile(r"\b(niemals|nichts sonst|darf nicht)\b", re.I),
    build_status=re.compile(r"\b(noch nicht gebaut|nichts setzt dies um)\b", re.I),
    build_roles=frozenset({"fertig", "offen"}),
    owner=re.compile(r"\bgemessen auf (einem|der)\b", re.I),
    figure=re.compile(r"\b\d[\d.]*\s*(Tests|ms)\b"),
    proof_column=re.compile(r"\b(?:prüfmethode|testname)\b", re.I),
    noise=frozenset("ein eine der die das und".split()))


def test_a_projects_conventions_carry_english_unless_told_otherwise():
    assert Conventions().vocabulary == ENGLISH
    assert Conventions(vocabulary=GERMAN).vocabulary == GERMAN


def test_a_vocabulary_is_not_something_a_config_file_can_set(tmp_path):
    from goldspec.conventions import CONFIG_TABLE, conventions_for
    (tmp_path / "goldspec.toml").write_text(f'[{CONFIG_TABLE}]\nvocabulary = "german"\n')
    with pytest.raises(ConfigError, match="has no key 'vocabulary'"):
        conventions_for(tmp_path)
    (tmp_path / "goldspec.toml").write_text(f'[{CONFIG_TABLE}]\ndialect = "x"\n')
    with pytest.raises(ConfigError, match="has no key 'dialect'"):
        conventions_for(tmp_path)


def test_a_corpus_hands_out_the_vocabulary_its_conventions_hold(tmp_path):
    assert Corpus.loose().vocabulary == ENGLISH
    assert Corpus.loose(vocabulary=GERMAN).vocabulary == GERMAN
    assert Corpus(tmp_path, Conventions(vocabulary=GERMAN)).vocabulary == GERMAN


def test_a_sibling_corpus_is_read_in_the_words_of_the_one_that_asked(tmp_path):
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "goldspec.toml").write_text("")
    assert Corpus(tmp_path, Conventions(vocabulary=GERMAN)).sibling(tmp_path / "other").vocabulary == GERMAN


# ---- the gates ask it ---------------------------------------------------------------------------


def _chapter(tmp_path, text=CLEAN):
    path = tmp_path / "chapter-1-example.md"
    path.write_text(text, encoding="utf-8")
    return Corpus.loose().chapter(path)


def _never(text):
    return text.replace("### ch1-2 · charge once", "### ch1-2 · never charge twice").replace(
        "CHARGE[ch1-2 charge once]", "CHARGE[ch1-2 never charge twice]").replace(
        "| ch1-2-inf2 | Out | `charge` | yes | observed |\n", "")


def test_a_node_that_reads_as_a_rule_is_found_in_the_words_it_is_handed(tmp_path):
    chapter = _chapter(tmp_path, _never(CLEAN))
    assert len(review.prohibitions(chapter)) == 1 and len(review.prohibitions(chapter, ENGLISH)) == 1
    assert review.prohibitions(chapter, GERMAN) == [], "'never' means nothing in German, and the gate does not know it"
    german = _chapter(tmp_path, _never(CLEAN).replace("never charge twice", "niemals zweimal belasten"))
    assert len(review.prohibitions(german, GERMAN)) == 1 and review.prohibitions(german) == []


def test_a_sentence_that_reports_a_build_status_is_found_in_the_words_it_is_handed(tmp_path):
    said = CLEAN.replace("is recorded as the customer chose it", "is recorded as the customer chose it, and nothing implements one")
    assert len(review.build_status(_chapter(tmp_path, said))) == 1
    assert review.build_status(_chapter(tmp_path, said), GERMAN) == []
    said_de = CLEAN.replace("is recorded as the customer chose it", "is recorded as chosen; noch nicht gebaut")
    assert len(review.build_status(_chapter(tmp_path, said_de), GERMAN)) == 1 and review.build_status(_chapter(tmp_path, said_de)) == []


def test_a_diagram_coloured_by_build_status_is_found_in_the_words_it_is_handed(tmp_path):
    coloured = CLEAN.replace("DONE([END]):::good", "DONE([END]):::done").replace(
        "classDef good fill", "classDef done fill")
    assert [f for f in review.build_status(_chapter(tmp_path, coloured)) if "colours the diagram" in str(f)]
    assert not [f for f in review.build_status(_chapter(tmp_path, coloured), GERMAN) if "colours the diagram" in str(f)]
    fertig = coloured.replace(":::done", ":::fertig").replace("classDef done", "classDef fertig")
    assert [f for f in review.build_status(_chapter(tmp_path, fertig), GERMAN) if "colours the diagram" in str(f)]


def test_a_table_of_tests_is_found_in_the_words_it_is_handed(tmp_path):
    proof = CLEAN.replace("## Glossary", "| test method | subject |\n|---|---|\n| takesTheOrder | ch1-1 |\n\n## Glossary", 1)
    assert len(review.carries_proof(_chapter(tmp_path, proof))) >= 1
    assert review.carries_proof(_chapter(tmp_path, proof), GERMAN) == []
    proof_de = proof.replace("test method", "Prüfmethode")
    assert len(review.carries_proof(_chapter(tmp_path, proof_de), GERMAN)) >= 1


def test_a_figure_with_an_owner_is_found_in_the_words_it_is_handed(tmp_path):
    figured = CLEAN.replace("> charged for something that is actually coming.**",
                            "> charged for something that is actually coming.**\n\nMeasured on a customer's suite: 308 orders a second.")
    assert len(review.attribution(_chapter(tmp_path, figured))) == 1
    assert review.attribution(_chapter(tmp_path, figured), GERMAN) == []
    figured_de = figured.replace("Measured on a customer's suite: 308 orders a second.", "Gemessen auf der Anlage: 308 ms.")
    assert len(review.attribution(_chapter(tmp_path, figured_de), GERMAN)) == 1


def test_what_counts_as_a_figure_is_the_vocabularys_and_not_only_what_has_an_owner(tmp_path):
    figured = CLEAN.replace("> charged for something that is actually coming.**",
                            "> charged for something that is actually coming.**\n\nMeasured on a customer's suite: 308 orders a second.")
    nothing_is_a_figure = replace(ENGLISH, figure=re.compile(r"(?!x)x"))
    assert len(review.attribution(_chapter(tmp_path, figured), ENGLISH)) == 1
    assert review.attribution(_chapter(tmp_path, figured), nothing_is_a_figure) == []


def test_a_row_that_restates_a_step_is_compared_without_the_words_it_is_told_carry_no_subject(tmp_path):
    english = _chapter(tmp_path)
    for node in english.nodes:
        assert review.restates_a_step(english, ENGLISH) == review.restates_a_step(english)
    assert ENGLISH.content("charge the order")[1] == {"charge", "order"}
    assert GERMAN.content("charge the order")[1] == {"charge", "the", "order"}, "German noise has no `the`"


def test_the_whole_review_reads_the_vocabulary_the_corpus_holds(tmp_path):
    path = tmp_path / "chapter-1-example.md"
    path.write_text(_never(CLEAN), encoding="utf-8")
    english = review.review(path, corpus=Corpus.loose())
    german = review.review(path, corpus=Corpus.loose(vocabulary=GERMAN))
    assert [f for f in english if "prohibition" in str(f)] and not [f for f in german if "prohibition" in str(f)]


# ---- where the words are and are not ------------------------------------------------------------


def test_review_holds_no_phrase_of_its_own_for_the_gates_that_listen_for_words():
    tree = ast.parse((SRC / "review.py").read_text(encoding="utf-8"))
    assigned = {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    gone = {"_PROHIBITION", "_BUILD_STATUS", "_BUILD_ROLES", "_OWNER", "_FIGURE", "_PROOF_COLUMN", "_NOISE"}
    assert assigned & gone == set(), f"{sorted(assigned & gone)} are the vocabulary's"
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_content"]


def test_the_vocabulary_imports_nothing_from_the_package():
    tree = ast.parse((SRC / "vocabulary.py").read_text(encoding="utf-8"))
    names = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)] + \
            [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert not [n for n in names if n.split(".")[0] == "goldspec"], names
