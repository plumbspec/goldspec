"""The words the method's prose checks listen for, held as a value.

Some gates read what a chapter *says* rather than how it is built: a step that reads as a rule, a sentence that
reports whether something is built, a figure attributed to whose run produced it, a table of the tests that prove
each row. Recognising those is a matter of words, and words are a language's — so they are held here, in one
:class:`Vocabulary`, and not written into the checks that use them.

The English the method is written in is :meth:`Vocabulary.english`. A project whose specification is in another
language, or that says these things its own way, hands its conventions a different one; no check changes.

A leaf: this module imports nothing from the package, so a vocabulary is made, held and compared without a corpus.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Vocabulary:
    """What a check listens for. Every field is data: a pattern, or a set of words."""

    #: A prohibition reads as a rule rather than an act. Paired with an empty Out it is the shape of a
    #: constraint filed as a step.
    prohibition: re.Pattern

    #: A spec that reports its own implementation status carries a second copy of what the board derives.
    build_status: re.Pattern

    #: A diagram that colours its nodes by whether they are built is reporting build status structurally
    #: rather than in a phrase, and no list of phrases will catch it.
    build_roles: frozenset

    #: Phrases that name whose run produced a figure.
    owner: re.Pattern

    #: A figure: a measurement, not any digit. Two or more digits, or a decimal or thousands group, or a number
    #: carrying a unit — because a single bare digit is a chapter number, a version, an ordinal, and matching it
    #: made every numbered heading a candidate.
    figure: re.Pattern

    #: What a table of tests is headed by.
    proof_column: re.Pattern

    #: Words carrying no subject, dropped before comparing a row against a node title.
    noise: frozenset

    @classmethod
    def english(cls) -> "Vocabulary":
        return cls(
            prohibition=re.compile(r"\b(never|nothing else|and no|only ever|must not)\b", re.I),
            build_status=re.compile(
                r"\b(unbuilt|specified and unbuilt|nothing implements|does not exist yet|is not built|"
                r"no \w+ exists|not yet built|still to build)\b", re.I),
            build_roles=frozenset({"done", "todo", "built", "unbuilt", "gap", "pending"}),
            owner=re.compile(
                r"\bmeasured on (a|an|the|our|one)\b|\bthe evidence is (a|an|the|one)\b|"
                # POSSESSIVE, AND OF SOMETHING A MEASUREMENT COMES OFF. `a customer` is the business domain
                # of half the specs anybody will write — an ordering flow says it in its title and again in
                # `a customer's intent` — while `a customer's suite` says whose run produced a number. Matching
                # the noun, or the bare possessive, fired on the domain and taught a reader to stop reading it.
                r"\b(a|an|one|another|the) (pilot|customer|client|adopter)'s (?:[\w,.~%-]+\s+){0,3}"
                r"(suite|board|estate|repo|repository|run|project|codebase|corpus|tests?|install|build)\b"
                r"|\bthe reference project\b", re.I),
            figure=re.compile(
                r"\b\d[\d,.]*\s*(%|x|\u00d7|ns|\u00b5s|ms|kB|MB|bytes|tests?|classes)\b"
                r"|\b\d[\d,.]*[\d,.]\b"),
            proof_column=re.compile(r"\b(?:test method|displayname|test name)\b", re.I),
            noise=frozenset("a an the of to in on for and or its it this that each every optionally".split()))

    def content(self, phrase: str) -> tuple[str, set]:
        """The leading word and the content words of a phrase, with ids and noise removed."""
        words = [w for w in re.findall(r"[a-z]+", phrase.lower()) if w not in self.noise]
        return (words[0] if words else ""), set(words)
