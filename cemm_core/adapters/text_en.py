"""Incremental English form-to-situation adapter.

The adapter intentionally contains English vocabulary and morphology; the
canonical graph does not.  Its parser is construction-oriented: every content
span becomes a term, proposition role, modifier, or explicit unresolved item.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import re
from typing import Iterable

from ..construction import ConstructionMemory, Slot
from ..model import ContextKind, Epistemic, QueryGoal, SituationGraph, TermKind


TOKEN = re.compile(r"\d+(?:[.,]\d+)*(?:st|nd|rd|th)?|[^\W\d_]+(?:['’][^\W\d_]+)?|['’]s|[^\w\s]", re.UNICODE)
SENTENCE = re.compile(r"[^.!?]+[.!?]?", re.S)


@dataclass(frozen=True, slots=True)
class Token:
    text: str
    norm: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class NounResult:
    term: str
    mention: str
    text: str
    tokens: tuple[Token, ...]


class EnglishAdapter:
    DETERMINERS = {"a", "an", "the", "this", "that", "these", "those", "some", "any"}
    POSSESSIVES = {"my", "your", "his", "her", "its", "our", "their"}
    PRONOUNS = {
        "he": ("person", "singular", "male"), "him": ("person", "singular", "male"),
        "she": ("person", "singular", "female"), "her": ("person", "singular", "female"),
        "they": ("referent", "plural", ""), "them": ("referent", "plural", ""),
        "it": ("thing", "singular", ""), "i": ("person", "singular", ""),
        "we": ("person", "plural", ""), "you": ("person", "", ""),
    }
    AUXILIARIES = {"do", "does", "did", "have", "has", "had", "will", "would",
                   "can", "could", "may", "might", "must", "shall", "should"}
    COPULAS = {"am", "is", "are", "was", "were", "be", "been", "being"}
    NEGATIONS = {"not", "never", "no", "cannot", "can't", "didn't", "doesn't", "isn't", "wasn't"}
    CONJUNCTIONS = {"and", "or", "but"}
    PREPOSITIONS = {"in", "on", "at", "to", "from", "with", "by", "for", "of", "as", "until",
                    "into", "onto", "inside", "under", "over", "near", "before", "after",
                    "during", "through", "without", "around", "between", "among", "within",
                    "aside"}
    WH = {"who", "whom", "whose", "what", "which", "where", "when", "why", "how"}
    TIME_WORDS = {"day", "night", "morning", "evening", "afternoon", "week", "month", "year",
                  "today", "tomorrow", "yesterday", "later", "earlier", "next", "last", "first"}
    PLACE_TYPES = {"city", "town", "village", "country", "nation", "state", "room", "house",
                   "school", "office", "park", "stadium", "river", "lake", "island", "street"}
    PERSON_TYPES = {"person", "man", "woman", "boy", "girl", "child", "teacher", "doctor",
                    "actor", "mother", "father", "son", "daughter", "granddaughter", "friend"}
    ADJECTIVES = {"red", "blue", "green", "yellow", "black", "white", "big", "small", "tall",
                  "short", "happy", "sad", "angry", "proud", "afraid", "young", "old", "open",
                  "closed", "empty", "full", "hot", "cold", "fast", "slow", "best", "last"}
    KNOWN_VERBS = {
        "act", "add", "answer", "arrive", "ask", "award", "become", "begin", "bring", "build", "buy", "call",
        "carry", "change", "choose", "climb", "close", "come", "contain", "create", "cut",
        "decide", "die", "discover", "dream", "drink", "drive", "eat", "enable", "enter",
        "fall", "feel", "find", "finish", "follow", "found", "give", "go", "grow", "happen", "have",
        "hear", "help", "hold", "keep", "know", "learn", "leave", "live", "look", "lose",
        "host", "locate", "love", "make", "meet", "move", "name", "need", "open", "originate", "own", "paint", "pick",
        "include", "kill", "place", "plan", "play", "practice", "prevent", "protect", "put",
        "reach", "read", "receive", "remember", "replace", "reply", "reside", "return", "reveal",
        "run", "say", "see", "sell", "send", "show", "sit", "sleep", "speak", "stand", "start", "state",
        "stay", "stop", "take", "teach", "tell", "theme", "think", "travel", "try", "turn", "use", "visit",
        "walk", "want", "watch", "wear", "win", "work", "write",
    }
    IRREGULAR = {
        "am": "be", "is": "be", "are": "be", "was": "be", "were": "be", "been": "be",
        "won": "win", "went": "go", "gone": "go", "gave": "give", "given": "give",
        "got": "get", "made": "make", "took": "take", "taken": "take", "saw": "see",
        "seen": "see", "felt": "feel", "fell": "fall", "found": "find", "brought": "bring",
        "bought": "buy", "thought": "think", "told": "tell", "said": "say", "wrote": "write",
        "written": "write", "left": "leave", "held": "hold", "built": "build", "ate": "eat",
        "drank": "drink", "ran": "run", "began": "begin", "became": "become", "knew": "know",
        "has": "have", "had": "have", "does": "do", "did": "do", "came": "come",
        "sent": "send", "met": "meet", "stood": "stand",
    }
    MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august",
              "september", "october", "november", "december"}
    CARDINALS = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
        "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
        "nineteen": 19, "twenty": 20, "hundred": 100, "thousand": 1000,
    }

    def __init__(self, graph: SituationGraph, memory: ConstructionMemory):
        self.graph = graph
        self.memory = memory
        self.recent: list[str] = []
        self.unresolved: list[tuple[str, int, int, str]] = []
        self._seed_constructions()

    def _seed_constructions(self) -> None:
        if self.memory.constructions:
            return
        self.memory.add("transitive", ("SUBJECT", "VERB", "OBJECT"), None,
                        (Slot("subject", "actor"), Slot("object", "theme")))
        self.memory.add("intransitive", ("SUBJECT", "VERB"), None,
                        (Slot("subject", "actor"),))
        self.memory.add("copular", ("SUBJECT", "BE", "COMPLEMENT"), "be",
                        (Slot("subject", "subject"), Slot("complement", "value")))
        self.memory.add("wh_actor", ("WHO", "VERB", "OBJECT"), None,
                        (Slot("answer", "actor"), Slot("object", "theme")))
        self.memory.add("wh_object", ("WHAT", "AUX", "SUBJECT", "VERB"), None,
                        (Slot("subject", "actor"), Slot("answer", "theme")))

    @classmethod
    def tokenize(cls, text: str, offset: int = 0) -> tuple[Token, ...]:
        return tuple(Token(match.group(), match.group().casefold().replace("’", "'"),
                           offset + match.start(), offset + match.end())
                     for match in TOKEN.finditer(text))

    @classmethod
    def lemma(cls, value: str) -> str:
        word = str(value).casefold().replace("’", "'")
        if word in cls.IRREGULAR:
            return cls.IRREGULAR[word]
        if word.endswith("ies") and len(word) > 4:
            return word[:-3] + "y"
        if word.endswith("ied") and len(word) > 4:
            return word[:-3] + "y"
        if word.endswith("ing") and len(word) > 5:
            stem = word[:-3]
            if len(stem) > 2 and stem[-1] == stem[-2]:
                stem = stem[:-1]
            if stem + "e" in cls.KNOWN_VERBS:
                return stem + "e"
            return stem
        if word.endswith("ed") and len(word) > 3:
            stem = word[:-2]
            # Check the unmodified stem first: blindly removing a doubled
            # final letter turns ``added`` into ``ad``.  Only de-double when
            # that produces a known operation (``stopped`` -> ``stop``).
            if stem in cls.KNOWN_VERBS:
                return stem
            if stem.endswith(stem[-1:] * 2) and stem[:-1] in cls.KNOWN_VERBS:
                return stem[:-1]
            if stem + "e" in cls.KNOWN_VERBS:
                return stem + "e"
            return stem
        if word.endswith("es") and word[:-2] in cls.KNOWN_VERBS:
            return word[:-2]
        if word.endswith("s") and word[:-1] in cls.KNOWN_VERBS:
            return word[:-1]
        return word

    @classmethod
    def is_time(cls, tokens: Iterable[Token]) -> bool:
        words = [token.norm for token in tokens]
        return bool(set(words) & (cls.TIME_WORDS | cls.MONTHS)) or any(
            re.fullmatch(r"\d{3,4}", word.replace(",", "")) for word in words)

    @classmethod
    def is_verb(cls, token: Token, *, position: int = 0) -> bool:
        lemma = cls.lemma(token.norm)
        return (token.norm in cls.COPULAS or token.norm in cls.AUXILIARIES or
                lemma in cls.KNOWN_VERBS or
                (position > 0 and token.norm.endswith(("ed", "ing"))))

    @staticmethod
    def _content(tokens: Iterable[Token]) -> tuple[Token, ...]:
        # Commas are meaningful inside noun phrases (notably apposition), so
        # they survive until the NP construction decides their role.
        return tuple(token for token in tokens if token.norm not in {";", ":", ".", "?", "!"})

    def _types_for(self, tokens: tuple[Token, ...], label: str) -> tuple[str, ...]:
        words = {token.norm for token in tokens}
        head = tokens[-1].norm if tokens else label.casefold()
        out = set()
        if head in self.PERSON_TYPES or words & self.PERSON_TYPES:
            out.add("person")
        if head in self.PLACE_TYPES or words & self.PLACE_TYPES:
            out.add("place")
        if any(token.text[:1].isupper() for token in tokens) and not out:
            out.add("named")
        if self.is_time(tokens):
            out.add("time")
        if not out:
            out.add("thing")
        return tuple(sorted(out))

    def _recent_candidates(self, wanted: str | None = None) -> dict[str, float]:
        rows = {}
        for index, identity in enumerate(reversed(self.recent[-12:])):
            term = self.graph.terms.get(identity)
            if term is None:
                continue
            if wanted == "person" and "person" not in term.types:
                continue
            if wanted == "thing" and "person" in term.types:
                continue
            rows.setdefault(identity, 1.0 / (1 + index))
        return rows

    def noun(self, tokens: Iterable[Token], source: str, evidence: str, *,
             fresh: bool | None = None) -> NounResult | None:
        tokens = self._content(tokens)
        while tokens and tokens[0].norm in self.DETERMINERS:
            if fresh is None:
                fresh = tokens[0].norm in {"a", "an", "some"}
            tokens = tokens[1:]
        while tokens and tokens[-1].norm in self.CONJUNCTIONS | self.PREPOSITIONS:
            tokens = tokens[:-1]
        if not tokens:
            return None

        # Pronouns keep every compatible active referent as an explicit local
        # alternative rather than greedily erasing ambiguity.
        if len(tokens) == 1 and tokens[0].norm in self.PRONOUNS:
            wanted, number, gender = self.PRONOUNS[tokens[0].norm]
            candidates = self._recent_candidates("person" if wanted == "person" else
                                                 "thing" if wanted == "thing" else None)
            if not candidates:
                term = self.graph.new_term(TermKind.REFERENT, tokens[0].norm,
                                           (wanted, number, gender), (evidence,))
                candidates = {term: 1.0}
            top = max(candidates, key=candidates.get)
            mention = self.graph.add_mention(
                source, tokens[0].start, tokens[-1].end, tokens[0].text, tokens[0].norm,
                candidates, (evidence,), {"pronoun": "true", "number": number,
                                           "gender": gender})
            return NounResult(top, mention, tokens[0].text, tokens)

        # Apposition names one referent: "a granddaughter, Ana Cole".
        commas = [i for i, token in enumerate(tokens) if token.norm == ","]
        if commas:
            split = commas[0]
            next_comma = next((i for i in range(split + 1, len(tokens))
                              if tokens[i].norm == ","), len(tokens))
            right_tokens = tuple(token for token in tokens[split + 1:next_comma]
                                 if token.norm not in self.DETERMINERS)
            left_tokens = tokens[:split]
            left_named = (left_tokens and
                          all(x.text[:1].isupper() for x in left_tokens
                              if x.norm not in self.DETERMINERS) and
                          not any(any(char.isdigit() for char in x.text)
                                  for x in left_tokens))
            right_named = (right_tokens and
                           all(x.text[:1].isupper() for x in right_tokens))
            # Two peer proper names separated by a comma are a list, not two
            # labels for one identity. Apposition remains licensed for a
            # descriptive NP + name and numbered official names.
            apposition_licensed = (len(commas) == 1 and
                                   not any(x.norm in {"(", ")", ";"} for x in tokens) and
                                   not (left_named and right_named))
            left = (self.noun(left_tokens, source, evidence, fresh=fresh)
                    if apposition_licensed else None)
            if left and right_tokens:
                right_label = " ".join(token.text for token in right_tokens)
                self.graph.alias(left.term, right_label, 0.98, (evidence,))
                self.graph.terms[left.term].source_spans.append(
                    (source, right_tokens[0].start, right_tokens[-1].end, right_label))
                mention = self.graph.add_mention(
                    source, tokens[0].start, tokens[-1].end,
                    " ".join(token.text for token in tokens), right_tokens[-1].norm,
                    {left.term: 1.0}, (evidence,), {"apposition": "true"})
                return NounResult(left.term, mention, right_label, tokens)

        label_tokens = [token for token in tokens
                        if token.norm not in self.POSSESSIVES and token.norm not in {"'s"}]
        proper_tail = []
        for token in reversed(label_tokens):
            if token.text[:1].isupper() and token.norm not in self.DETERMINERS:
                proper_tail.append(token)
            else:
                break
        proper_tail.reverse()
        if len(proper_tail) >= 2 and len(proper_tail) < len(label_tokens):
            # Descriptive NPs such as "the show star Alex Lee" point to
            # the final proper-name referent; the prefix remains type evidence.
            label_tokens = proper_tail
        label = " ".join(token.text for token in label_tokens).strip(" ,")
        if not label:
            label = " ".join(token.text for token in tokens)
        types = self._types_for(tokens, label)
        kind = TermKind.PLACE if "place" in types else TermKind.REFERENT
        proper = any(token.text[:1].isupper() for token in tokens)
        if fresh is None:
            fresh = not proper and False
        term = self.graph.resolve_or_create(
            label, kind, types, (evidence,),
            (source, tokens[0].start, tokens[-1].end, label), fresh=bool(fresh))
        mention = self.graph.add_mention(
            source, tokens[0].start, tokens[-1].end,
            " ".join(token.text for token in tokens), tokens[-1].norm,
            {term: 1.0}, (evidence,), {"proper": str(proper).lower()})
        if term not in self.recent:
            self.recent.append(term)
        else:
            self.recent.remove(term)
            self.recent.append(term)

        # Known pre-head modifiers are stored as ordinary property propositions.
        for token in tokens[:-1]:
            if token.norm in self.ADJECTIVES and token.norm not in {"best", "last"}:
                value = self.graph.resolve_or_create(token.norm, TermKind.VALUE,
                                                     ("property",), (evidence,))
                self.graph.add_proposition("property", {"subject": term, "value": value},
                                           epistemic=Epistemic.REPORTED,
                                           evidence=(evidence,),
                                           surface_span=(source, token.start, token.end))
        return NounResult(term, mention, label, tokens)

    @staticmethod
    def _split(tokens: tuple[Token, ...], words: set[str]) -> list[tuple[Token, ...]]:
        out = []
        start = 0
        for index, token in enumerate(tokens):
            if token.norm in words:
                if start < index:
                    out.append(tokens[start:index])
                start = index + 1
        if start < len(tokens):
            out.append(tokens[start:])
        return [row for row in out if row]

    def _time_term(self, tokens: tuple[Token, ...], source: str, evidence: str) -> tuple[str, str]:
        label = " ".join(token.text for token in tokens)
        value = self.graph.resolve_or_create(label, TermKind.VALUE, ("time",), (evidence,),
                                             (source, tokens[0].start, tokens[-1].end, label))
        numeric = next((float(token.norm.replace(",", "")) for token in tokens
                        if re.fullmatch(r"\d{3,4}", token.norm.replace(",", ""))), None)
        interval = self.graph.add_interval(numeric, numeric, "year" if numeric else None,
                                           label, (evidence,))
        return value, interval

    def _role_for_prep(self, prep: str, tokens: tuple[Token, ...], predicate: str) -> str:
        if self.is_time(tokens) or prep in {"before", "after", "during", "until"}:
            return "time"
        if prep in {"from"}:
            return "source"
        if prep in {"to", "into", "onto"}:
            if predicate in {"give", "send", "tell", "show", "bring"}:
                return "recipient"
            return "destination"
        if prep in {"with", "by", "through", "without"}:
            return "instrument" if prep != "without" else "excluded_instrument"
        content_head = next((x.norm for x in tokens
                             if x.norm not in self.DETERMINERS), "")
        if prep == "at" and content_head in {
                "invitation", "request", "suggestion", "command", "order"}:
            return "reason"
        if prep == "for":
            return "beneficiary"
        if prep == "as":
            return "role"
        if prep == "of":
            return "owner"
        return "location"

    def _quantity(self, tokens: tuple[Token, ...], source: str,
                  evidence: str) -> str | None:
        for index, token in enumerate(tokens):
            raw = token.norm.replace(",", "")
            if raw in self.CARDINALS or re.fullmatch(r"\d+(?:\.\d+)?", raw):
                if (re.fullmatch(r"\d{3,4}", raw) or
                        index and tokens[index - 1].norm in {"bowl", "route", "year"}):
                    continue
                start = index
                if index and tokens[index - 1].norm in {"a", "an"}:
                    start -= 1
                if start and tokens[start - 1].norm in {"over", "about", "approximately", "nearly"}:
                    start -= 1
                end = index + 1
                if end < len(tokens) and tokens[end].norm in {"hundred", "thousand", "million"}:
                    end += 1
                label = " ".join(x.text for x in tokens[start:end])
                numeric = float(raw) if re.fullmatch(r"\d+(?:\.\d+)?", raw) else self.CARDINALS[raw]
                return self.graph.resolve_or_create(
                    label, TermKind.QUANTITY, ("quantity",), (evidence,),
                    (source, tokens[start].start, tokens[end - 1].end, label),
                    fresh=True)
        return None

    def _verb_index(self, tokens: tuple[Token, ...]) -> int | None:
        for index, token in enumerate(tokens):
            if index and self.is_verb(token, position=index):
                if token.norm in self.AUXILIARIES and index + 1 < len(tokens):
                    following = tokens[index + 1]
                    # ``has won`` is auxiliary + predicate; ``has a sister``
                    # uses HAVE as the lexical predicate.
                    if (token.norm not in {"have", "has", "had"} or
                            self.is_verb(following, position=index + 1)):
                        continue
                return index
        # General unknown verb: after a proper/simple noun subject and before a
        # determiner/object. This is a constructional hypothesis, not a lexicon rule.
        for index in range(1, len(tokens) - 1):
            if tokens[index].norm in self.DETERMINERS | self.PREPOSITIONS | self.CONJUNCTIONS:
                continue
            if tokens[index + 1].norm in self.DETERMINERS or tokens[index].norm.endswith(("ed", "ing")):
                return index
        return None

    def _clause_chunks(self, tokens: tuple[Token, ...]) -> tuple[tuple[Token, ...], ...]:
        """Split coordinated/relative clauses while preserving apposition.

        A boundary is licensed only when the following region contains an
        operation. Noun-list commas therefore remain inside their NP.
        """
        boundaries = []
        depth = 0
        for index, token in enumerate(tokens):
            if token.norm in {"(", "["}:
                depth += 1
            elif token.norm in {")", "]"}:
                depth = max(0, depth - 1)
            if depth:
                continue
            if token.norm in {"where", "who", "which", "that"} and index > 1:
                if any(self.is_verb(x, position=j) for j, x in enumerate(tokens[index + 1:], index + 1)):
                    boundaries.append(index)
            elif token.norm == ",":
                end = next((j for j in range(index + 1, len(tokens))
                            if tokens[j].norm == ","), len(tokens))
                region = tokens[index + 1:end]
                if region and region[0].norm in self.CONJUNCTIONS:
                    region = region[1:]
                if any(self.is_verb(x, position=j) for j, x in enumerate(region, 1)):
                    boundaries.append(index)
            elif token.norm == "and" and index > 1:
                region = tokens[index + 1:]
                operation = next((j for j, x in enumerate(region)
                                  if self.is_verb(x, position=j + 1)), None)
                if (region and operation is not None and
                        (region[0].norm in self.AUXILIARIES | self.COPULAS or
                         operation > 0 or self.is_verb(region[0], position=1))):
                    boundaries.append(index)
        if not boundaries:
            # Complement clauses do not require punctuation.
            for index, token in enumerate(tokens):
                if token.norm == "that" and index > 1 and any(
                        self.is_verb(x, position=j) for j, x in enumerate(tokens[index + 1:], index + 1)):
                    boundaries.append(index)
                    break
        if not boundaries:
            return (tokens,)
        chunks = []
        start = 0
        for boundary in sorted(set(boundaries)):
            if start < boundary:
                chunks.append(tokens[start:boundary])
            start = boundary + 1
        if start < len(tokens):
            chunks.append(tokens[start:])
        # A leading adjunct fragment has no predicate and belongs to the next
        # clause ("In 1998, the family moved...").
        merged = []
        for chunk in chunks:
            chunk = tuple(x for x in chunk if x.norm not in self.CONJUNCTIONS or len(chunk) == 1)
            previous_is_leading = (merged and self._verb_index(merged[-1]) is None and
                                   not (merged[-1] and self.is_verb(merged[-1][0], position=1)))
            if previous_is_leading:
                merged[-1] = (*merged[-1], *chunk)
            else:
                merged.append(chunk)
        # Coordinate clauses inherit the nearest explicit subject.
        out = []
        carried = ()
        for chunk in merged:
            if carried and chunk and (self.is_verb(chunk[0], position=1) or
                                      chunk[0].norm in self.AUXILIARIES | self.COPULAS):
                chunk = (*carried, *chunk)
            verb = self._verb_index(chunk)
            if verb is None:
                out.append(chunk)
                continue
            before = chunk[:verb]
            explicit = tuple(x for x in before if x.norm not in self.PREPOSITIONS and x.norm != ",")
            if explicit:
                carried = before
            elif carried:
                chunk = (*carried, *chunk)
            out.append(chunk)
        return tuple(tuple(chunk) for chunk in out if chunk)

    @staticmethod
    def _trim(tokens: Iterable[Token]) -> tuple[Token, ...]:
        row = tuple(tokens)
        while row and row[0].norm in {",", ";", ":", "and"}:
            row = row[1:]
        while row and row[-1].norm in {",", ";", ":", ".", "and"}:
            row = row[:-1]
        return row

    def _list_groups(self, tokens: Iterable[Token]) -> tuple[tuple[Token, ...], ...]:
        """Split a licensed list without treating commas globally as clauses."""
        row = tuple(tokens)
        groups, start, depth = [], 0, 0
        for index, token in enumerate(row):
            if token.norm in {"(", "["}:
                depth += 1
            elif token.norm in {")", "]"}:
                depth = max(0, depth - 1)
            if depth == 0 and token.norm in {",", ";", "and"}:
                group = self._trim(row[start:index])
                if group:
                    groups.append(group)
                start = index + 1
        group = self._trim(row[start:])
        if group:
            groups.append(group)
        return tuple(groups)

    def _construction_evidence(self, source: str, sentence_index: int,
                               family: str, tokens: Iterable[Token],
                               confidence: float = 0.94) -> str:
        return self.graph.add_evidence(
            f"{source}/{sentence_index}/construction/{family}", "language",
            confidence, (family, " ".join(x.text for x in tokens)))

    def _locative_inversion(self, tokens: tuple[Token, ...], source: str,
                            sentence_index: int, context: str) -> tuple[str, ...]:
        if not tokens or tokens[0].norm not in {"within", "in", "inside"}:
            return ()
        copula = next((i for i, x in enumerate(tokens) if x.norm in self.COPULAS), None)
        if copula is None or copula < 2:
            return ()
        location_tokens = self._trim(tokens[1:copula])
        body = self._trim(tokens[copula + 1:])
        of_index = next((i for i, x in enumerate(body) if x.norm == "of"), None)
        if not location_tokens or of_index is None:
            return ()
        category_tokens = tuple(x for x in body[:of_index]
                                if x.norm not in self.DETERMINERS | {"major"})
        groups = self._list_groups(body[of_index + 1:])
        if len(groups) < 2:
            return ()
        evidence = self._construction_evidence(
            source, sentence_index, "locative-inversion", tokens)
        location = self.noun(location_tokens, source, evidence)
        category = self.noun(category_tokens, source, evidence) if category_tokens else None
        members = [self.noun(group, source, evidence) for group in groups]
        members = [x for x in members if x]
        if not location or not members:
            return ()
        out = []
        collection_label = ", ".join(x.text for x in members)
        collection = self.graph.new_term(
            TermKind.COLLECTION, collection_label, ("collection",), (evidence,),
            (source, groups[0][0].start, groups[-1][-1].end, collection_label))
        for member in members:
            out.append(self.graph.add_proposition(
                "member", {"collection": collection, "member": member.term},
                context=context, epistemic=Epistemic.REPORTED, evidence=(evidence,)))
            out.append(self.graph.add_proposition(
                "located", {"subject": member.term, "location": location.term},
                context=context, epistemic=Epistemic.REPORTED, confidence=0.94,
                evidence=(evidence,)))
            if category:
                out.append(self.graph.add_proposition(
                    "is_a", {"subject": member.term, "value": category.term,
                              "location": location.term}, context=context,
                    epistemic=Epistemic.REPORTED, confidence=0.9,
                    evidence=(evidence,)))
        out.append(self.graph.add_proposition(
            "located", {"subject": collection, "location": location.term},
            context=context, epistemic=Epistemic.REPORTED, confidence=0.9,
            evidence=(evidence,)))
        return tuple(out)

    def _partitive_classification(self, tokens: tuple[Token, ...], source: str,
                                  sentence_index: int, context: str) -> tuple[str, ...]:
        copula = next((i for i, x in enumerate(tokens) if x.norm in self.COPULAS), None)
        if copula is None:
            return ()
        one = next((i for i in range(copula + 1, len(tokens) - 1)
                    if tokens[i].norm == "one" and tokens[i + 1].norm == "of"), None)
        if one is None:
            return ()
        subject_tokens = tuple(x for x in tokens[:copula]
                               if x.norm not in {"currently", "normally", "often"})
        prep_indices = [i for i in range(one + 2, len(tokens)) if tokens[i].norm == "in"]
        class_end = prep_indices[0] if prep_indices else len(tokens)
        class_tokens = [x for x in tokens[one + 2:class_end]
                        if x.norm not in self.DETERMINERS | {"most"}]
        if class_tokens and class_tokens[-1].norm.endswith("s"):
            last = class_tokens[-1]
            singular = last.text[:-1]
            class_tokens[-1] = Token(singular, singular.casefold(), last.start, last.end)
        if not subject_tokens or not class_tokens:
            return ()
        evidence = self._construction_evidence(
            source, sentence_index, "partitive-class", tokens)
        subject = self.noun(subject_tokens, source, evidence)
        value = self.noun(tuple(class_tokens), source, evidence)
        if not subject or not value:
            return ()
        locations = []
        if prep_indices:
            location_start = prep_indices[-1] + 1
            for group in self._list_groups(tokens[location_start:]):
                group = tuple(x for x in group
                              if x.norm not in {"other", "countries", "schools"})
                if group:
                    place = self.noun(group, source, evidence)
                    if place:
                        locations.append(place.term)
        roles = {"subject": subject.term, "value": value.term}
        if not locations:
            return (self.graph.add_proposition(
                "is_a", roles, context=context, epistemic=Epistemic.REPORTED,
                evidence=(evidence,)),)
        return tuple(self.graph.add_proposition(
            "is_a", {**roles, "location": location}, context=context,
            epistemic=Epistemic.REPORTED, confidence=0.94, evidence=(evidence,))
                     for location in locations)

    def _typed_parenthetical_lists(self, tokens: tuple[Token, ...], source: str,
                                   sentence_index: int, context: str) -> tuple[str, ...]:
        include_index = next((i for i, x in enumerate(tokens)
                              if self.lemma(x.norm) == "include"), None)
        if include_index is None:
            return ()
        location_tokens: tuple[Token, ...] = ()
        before = tokens[:include_index]
        loc_prep = next((i for i, x in enumerate(before) if x.norm in {"in", "within"}), None)
        if loc_prep is not None:
            location_tokens = self._trim(before[loc_prep + 1:])
        evidence = self._construction_evidence(
            source, sentence_index, "typed-lists", tokens)
        location = self.noun(location_tokens, source, evidence) if location_tokens else None
        out = []
        for opening, token in enumerate(tokens):
            if token.norm != "(" or opening == 0:
                continue
            closing = next((i for i in range(opening + 1, len(tokens))
                            if tokens[i].norm == ")"), None)
            if closing is None:
                continue
            category_token = tokens[opening - 1]
            if not (category_token.text[:1].isupper() or category_token.norm.isalpha()):
                continue
            groups = self._list_groups(tokens[opening + 1:closing])
            if not groups:
                continue
            category_label = category_token.text
            category = self.graph.resolve_or_create(
                category_label, TermKind.COLLECTION, ("category",), (evidence,),
                (source, category_token.start, category_token.end, category_label))
            for group in groups:
                member = self.noun(group, source, evidence)
                if not member:
                    continue
                out.append(self.graph.add_proposition(
                    "member", {"collection": category, "member": member.term},
                    context=context, epistemic=Epistemic.REPORTED,
                    evidence=(evidence,)))
                if location:
                    roles = {"subject": member.term, "location": location.term,
                             "category": category}
                    out.append(self.graph.add_proposition(
                        "located", roles, context=context,
                        epistemic=Epistemic.REPORTED, confidence=0.92,
                        evidence=(evidence,)))
                    out.append(self.graph.add_proposition(
                        "reside", roles, context=context,
                        epistemic=Epistemic.INFERRED, confidence=0.82,
                        evidence=(evidence,)))
        return tuple(out)

    def _reduced_clauses(self, tokens: tuple[Token, ...], source: str,
                         sentence_index: int, context: str) -> tuple[str, ...]:
        """Materialize non-finite clauses with their own local arguments.

        These clauses are events, not modifiers to be poured into the matrix
        event.  The extraction therefore emits ordinary graph propositions
        which can be queried and retracted like finite clauses.
        """
        evidence = None
        out = []

        for having in [i for i, x in enumerate(tokens) if x.norm == "having"]:
            if having + 1 >= len(tokens) or tokens[having + 1].norm != "been":
                continue
            boundary = max((i for i in range(having)
                            if tokens[i].norm in {",", ";", "and", "with"}), default=-1)
            actor_tokens = self._trim(tokens[boundary + 1:having])
            role_start = having + 2
            role_end = next((i for i in range(role_start, len(tokens))
                             if tokens[i].norm in {"with", "in", ",", ";"}), len(tokens))
            role_tokens = tuple(x for x in tokens[role_start:role_end]
                                if x.norm not in self.DETERMINERS)
            clause_end = next((i for i in range(role_end, len(tokens))
                               if tokens[i].norm in {",", ";"}), len(tokens))
            in_indices = [i for i in range(role_end, clause_end)
                          if tokens[i].norm == "in"]
            if not actor_tokens or not role_tokens or not in_indices:
                continue
            event_start = in_indices[-1] + 1
            event_end = next((i for i in range(event_start, clause_end)
                              if tokens[i].norm in {",", ";", "and"}), clause_end)
            event_tokens = self._trim(tokens[event_start:event_end])
            if not event_tokens:
                continue
            if evidence is None:
                evidence = self._construction_evidence(
                    source, sentence_index, "reduced-clause", tokens)
            actor = self.noun(actor_tokens, source, evidence)
            role = self.noun(role_tokens, source, evidence)
            event = self.noun(event_tokens, source, evidence)
            if not actor or not role or not event:
                continue
            out.append(self.graph.add_proposition(
                "is_a", {"subject": actor.term, "value": role.term},
                context=context, epistemic=Epistemic.REPORTED,
                confidence=0.94, evidence=(evidence,)))
            out.append(self.graph.add_proposition(
                "play", {"actor": actor.term, "theme": event.term,
                         "role": role.term}, context=context,
                epistemic=Epistemic.INFERRED, confidence=0.9,
                evidence=(evidence,)))

        for replacing in [i for i, x in enumerate(tokens)
                          if self.lemma(x.norm) == "replace"]:
            boundary = max((i for i in range(replacing)
                            if tokens[i].norm in {",", ";", "and"}), default=-1)
            actor_tokens = self._trim(tokens[boundary + 1:replacing])
            theme_end = next((i for i in range(replacing + 1, len(tokens))
                              if tokens[i].norm in self.PREPOSITIONS | {",", ";"}), len(tokens))
            theme_tokens = self._trim(tokens[replacing + 1:theme_end])
            if not actor_tokens or not theme_tokens:
                continue
            if evidence is None:
                evidence = self._construction_evidence(
                    source, sentence_index, "reduced-clause", tokens)
            actor = self.noun(actor_tokens, source, evidence)
            theme = self.noun(theme_tokens, source, evidence)
            if not actor or not theme:
                continue
            bowl = next((i for i in range(theme_end, len(tokens))
                         if tokens[i].norm in {"bowl", "bowls"}), None)
            times: list[str | None] = [None]
            if bowl is not None:
                prefix = tokens[bowl - 1:bowl + 1] if bowl and tokens[bowl - 1].norm == "super" else tokens[bowl:bowl + 1]
                number_tokens = [x for x in tokens[bowl + 1:]
                                 if re.fullmatch(r"[ivxlcdm]+", x.norm)]
                times = []
                for number in number_tokens:
                    phrase = (*prefix, number)
                    time, _ = self._time_term(phrase, source, evidence)
                    times.append(time)
            for time in times or [None]:
                roles = {"actor": actor.term, "theme": theme.term}
                if time:
                    roles["time"] = time
                out.append(self.graph.add_proposition(
                    "replace", roles, context=context,
                    epistemic=Epistemic.REPORTED, confidence=0.94,
                    evidence=(evidence,)))
        return tuple(out)

    def _complement_clauses(self, tokens: tuple[Token, ...], source: str,
                            sentence_index: int, context: str) -> tuple[str, ...]:
        out = []
        ask_index = next((i for i, x in enumerate(tokens)
                          if self.lemma(x.norm) == "ask"), None)
        markers = [i for i, x in enumerate(tokens) if x.norm in {"if", "whether"}]
        if ask_index is not None and markers:
            evidence = self._construction_evidence(
                source, sentence_index, "question-complements", tokens)
            actor_start = max((i + 1 for i in range(ask_index)
                               if tokens[i].norm in {",", ";", "and"}), default=0)
            actor_tokens = self._trim(tokens[actor_start:ask_index])
            if not actor_tokens:
                first_boundary = next((i for i, x in enumerate(tokens[:ask_index])
                                       if x.norm in {",", ";"}), ask_index)
                actor_tokens = self._trim(tokens[:first_boundary])
            actor = self.noun(actor_tokens, source, evidence)
            recipient_tokens = self._trim(tokens[ask_index + 1:markers[0]])
            if recipient_tokens and recipient_tokens[0].norm in self.PRONOUNS:
                proper = [x for x in tokens[:ask_index]
                          if x.text[:1].isupper() and
                          (not actor_tokens or x.norm not in {a.norm for a in actor_tokens})]
                if proper:
                    recipient_tokens = (proper[-1],)
            recipient = self.noun(recipient_tokens, source, evidence)
            for n, marker in enumerate(markers):
                end = markers[n + 1] if n + 1 < len(markers) else len(tokens)
                content = self._trim(tokens[marker + 1:end])
                if not content or not actor:
                    continue
                label_tokens = ((tokens[marker], *content)
                                if tokens[marker].norm == "whether" else content)
                label = " ".join(x.text for x in label_tokens)
                value = self.graph.new_term(
                    TermKind.VALUE, label, ("proposition",), (evidence,),
                    (source, label_tokens[0].start, label_tokens[-1].end, label))
                roles = {"actor": actor.term, "theme": value}
                if recipient:
                    roles["recipient"] = recipient.term
                out.append(self.graph.add_proposition(
                    "ask", roles, context=context, epistemic=Epistemic.REPORTED,
                    confidence=0.96, evidence=(evidence,),
                    surface_span=(source, tokens[ask_index].start, content[-1].end)))

        reveal = next((i for i, x in enumerate(tokens)
                       if self.lemma(x.norm) in {"reveal", "say", "report"}), None)
        thought = next((i for i, x in enumerate(tokens)
                        if self.lemma(x.norm) in {"think", "believe", "state"}), None)
        if reveal is not None and thought is not None and thought > reveal:
            evidence = self._construction_evidence(
                source, sentence_index, "nested-attribution", tokens)
            actor_start = next((i + 1 for i in range(reveal, thought)
                                if tokens[i].norm == "that"), reveal + 1)
            actor = self.noun(self._trim(tokens[actor_start:thought]), source, evidence)
            content_start = thought + 1
            if content_start < len(tokens) and tokens[content_start].norm in self.PRONOUNS:
                content_start += 1
            if content_start < len(tokens) and tokens[content_start].norm in self.COPULAS:
                content_start += 1
            content_end = next((i for i in range(content_start, len(tokens))
                                if tokens[i].norm in {",", ";", "and"}), len(tokens))
            content = self._trim(tokens[content_start:content_end])
            time_tokens = tuple(x for x in tokens[:reveal] if self.is_time((x,)))
            if actor and content:
                label = " ".join(x.text for x in content)
                value = self.graph.new_term(
                    TermKind.VALUE, label, ("proposition",), (evidence,),
                    (source, content[0].start, content[-1].end, label))
                roles = {"actor": actor.term, "theme": value}
                if time_tokens:
                    roles["time"], _ = self._time_term(time_tokens, source, evidence)
                out.append(self.graph.add_proposition(
                    self.lemma(tokens[thought].norm), roles, context=context,
                    epistemic=Epistemic.REPORTED, confidence=0.94,
                    evidence=(evidence,)))
        return tuple(out)

    def _event_scope_relations(self, tokens: tuple[Token, ...], source: str,
                               sentence_index: int, context: str) -> tuple[str, ...]:
        out = []
        visit = next((i for i, x in enumerate(tokens)
                      if self.lemma(x.norm) == "visit"), None)
        if visit is not None:
            at = next((i for i in range(visit + 1, len(tokens))
                       if tokens[i].norm == "at" and
                       next((tokens[j].norm for j in range(i + 1, len(tokens))
                             if tokens[j].norm not in self.DETERMINERS), "")
                       in {"invitation", "request", "command"}), None)
            after = next((i for i in range(visit + 1, len(tokens))
                          if tokens[i].norm == "after"), len(tokens))
            destination_end = min(at if at is not None else len(tokens), after)
            destination_tokens = self._trim(tokens[visit + 1:destination_end])
            boundary = max((i for i in range(visit)
                            if tokens[i].norm in {",", ";"}), default=-1)
            actor_tokens = self._trim(tokens[boundary + 1:visit])
            while actor_tokens and actor_tokens[0].norm in {
                    "later", "then", "currently", "subsequently"}:
                actor_tokens = actor_tokens[1:]
            # A leading temporal PP is not part of the actor.
            if actor_tokens and actor_tokens[0].norm == "in":
                actor_tokens = actor_tokens[2:]
            if actor_tokens and destination_tokens:
                evidence = self._construction_evidence(
                    source, sentence_index, "event-scope", tokens)
                actor = self.noun(actor_tokens, source, evidence)
                destination = self.noun(destination_tokens, source, evidence)
                if actor and destination:
                    roles = {"actor": actor.term, "destination": destination.term}
                    if at is not None:
                        reason_end = after
                        reason_tokens = self._trim(tokens[at + 1:reason_end])
                        reason = self.noun(reason_tokens, source, evidence)
                        if reason:
                            roles["reason"] = reason.term
                    out.append(self.graph.add_proposition(
                        "visit", roles, context=context,
                        epistemic=Epistemic.REPORTED, confidence=0.97,
                        evidence=(evidence,)))

        # Comparative history: ``first in L since E took place ... in T``
        first = next((i for i, x in enumerate(tokens) if x.norm == "first"), None)
        since = next((i for i, x in enumerate(tokens) if x.norm == "since"), None)
        took = next((i for i, x in enumerate(tokens) if self.lemma(x.norm) == "take"), None)
        if first is not None and since is not None and took is not None and first < since < took:
            location_prep = next((i for i in range(first + 1, since)
                                  if tokens[i].norm in {"in", "within"}), None)
            if location_prep is not None:
                location_tokens = self._trim(tokens[location_prep + 1:since])
                event_tokens = self._trim(tokens[since + 1:took])
                time_index = next((i for i in range(took + 1, len(tokens))
                                   if re.fullmatch(r"\d{3,4}", tokens[i].norm)), None)
                if location_tokens and event_tokens and time_index is not None:
                    evidence = self._construction_evidence(
                        source, sentence_index, "comparative-history", tokens)
                    location = self.noun(location_tokens, source, evidence)
                    event = self.noun(event_tokens, source, evidence)
                    time, _ = self._time_term((tokens[time_index],), source, evidence)
                    if location and event:
                        out.append(self.graph.add_proposition(
                            "host", {"actor": location.term, "theme": event.term,
                                     "time": time}, context=context,
                            epistemic=Epistemic.INFERRED, confidence=0.9,
                            evidence=(evidence,)))
        return tuple(out)

    def _serial_event_lists(self, tokens: tuple[Token, ...], source: str,
                            sentence_index: int, context: str) -> tuple[str, ...]:
        out = []
        frequency = next((i for i, x in enumerate(tokens) if x.norm == "times"), None)
        win = next((i for i, x in enumerate(tokens)
                    if self.lemma(x.norm) == "win"), None)
        if frequency is not None and win is not None and frequency > win:
            quantity_tokens = self._trim(tokens[max(win + 1, frequency - 2):frequency])
            quantity = self._quantity(quantity_tokens, source,
                                      self._construction_evidence(
                                          source, sentence_index,
                                          "event-frequency", tokens))
            if quantity:
                evidence = self._construction_evidence(
                    source, sentence_index, "event-frequency-binding", tokens)
                actor_tokens = tuple(x for x in tokens[:win]
                                     if x.norm not in self.AUXILIARIES)
                for_index = next((i for i in range(win + 1, frequency)
                                  if tokens[i].norm == "for"), None)
                first_comma = next((i for i in range(win + 1, frequency)
                                    if tokens[i].norm == ","), frequency)
                theme_end = for_index if for_index is not None else first_comma
                theme_tokens = self._trim(tokens[win + 1:theme_end])
                beneficiary_tokens = (self._trim(tokens[for_index + 1:first_comma])
                                      if for_index is not None else ())
                actor = self.noun(actor_tokens, source, evidence)
                theme = self.noun(theme_tokens, source, evidence)
                beneficiary = self.noun(beneficiary_tokens, source, evidence)
                if actor and theme:
                    roles = {"actor": actor.term, "theme": theme.term,
                             "quantity": quantity}
                    if beneficiary:
                        roles["beneficiary"] = beneficiary.term
                    out.append(self.graph.add_proposition(
                        "win", roles, context=context,
                        epistemic=Epistemic.REPORTED, confidence=0.96,
                        evidence=(evidence,)))
        award = next((i for i, x in enumerate(tokens)
                      if self.lemma(x.norm) == "award"), None)
        if award is not None:
            to = next((i for i in range(award + 1, len(tokens))
                       if tokens[i].norm == "to"), None)
            if to is not None:
                theme_tokens = self._trim(tokens[award + 1:to])
                recipient_tokens = self._trim(tokens[to + 1:])
                if theme_tokens and recipient_tokens:
                    evidence = self._construction_evidence(
                        source, sentence_index, "shared-subject-award", tokens)
                    theme = self.noun(theme_tokens, source, evidence)
                    recipient = self.noun(recipient_tokens, source, evidence)
                    actor_start = 0
                    if (tokens and tokens[0].norm in {"on", "in", "at"} and
                            len(tokens) > 2 and tokens[1].norm in self.MONTHS):
                        year = next((i for i in range(2, award)
                                     if re.fullmatch(r"\d{4}", tokens[i].norm)), None)
                        actor_start = (year + 1) if year is not None else 0
                        while actor_start < award and tokens[actor_start].norm == ",":
                            actor_start += 1
                    elif tokens:
                        actor_start = next((i for i, x in enumerate(tokens[:award])
                                            if x.norm == ","), -1) + 1
                    actor_end = next((i for i in range(actor_start, award)
                                      if self.lemma(tokens[i].norm) in {"vote", "award"}), award)
                    actor = self.noun(self._trim(tokens[actor_start:actor_end]), source, evidence)
                    roles = {"theme": theme.term, "recipient": recipient.term}
                    if actor:
                        roles["actor"] = actor.term
                    time_tokens = tuple(x for x in tokens[:actor_start]
                                        if x.norm in self.MONTHS or
                                        re.fullmatch(r"\d{1,4}", x.norm.replace(",", "")))
                    if time_tokens:
                        roles["time"], _ = self._time_term(time_tokens, source, evidence)
                    out.append(self.graph.add_proposition(
                        "award", roles, context=context,
                        epistemic=Epistemic.REPORTED, confidence=0.96,
                        evidence=(evidence,)))
        # Phrasal event plus an appositional/semicolon list. Preserve the whole
        # answerable span as a collection while also retaining its members.
        pick = next((i for i, x in enumerate(tokens)
                     if self.lemma(x.norm) == "pick"), None)
        if pick is not None and pick + 1 < len(tokens) and tokens[pick + 1].norm == "up":
            list_start = pick + 2
            way = next((i for i in range(list_start, len(tokens))
                        if tokens[i].norm == "way"), None)
            if way is not None:
                list_start = way + 1
            content = self._trim(tokens[list_start:])
            if content:
                evidence = self._construction_evidence(
                    source, sentence_index, "phrasal-list-event", tokens)
                actor_start = max((i + 1 for i in range(pick)
                                   if tokens[i].norm in {",", ";"}), default=0)
                actor_tokens = self._trim(tokens[actor_start:pick])
                if not actor_tokens:
                    finite = next((i for i, x in enumerate(tokens[:pick])
                                   if self.is_verb(x, position=i)), None)
                    if finite is not None:
                        actor_tokens = self._trim(tokens[:finite])
                actor = self.noun(actor_tokens, source, evidence)
                label = " ".join(x.text for x in content)
                collection = self.graph.new_term(
                    TermKind.COLLECTION, label, ("collection",), (evidence,),
                    (source, content[0].start, content[-1].end, label))
                for group in self._split(content, {";"}):
                    member = self.noun(self._trim(group), source, evidence)
                    if member:
                        out.append(self.graph.add_proposition(
                            "member", {"collection": collection,
                                       "member": member.term}, context=context,
                            epistemic=Epistemic.REPORTED, evidence=(evidence,)))
                if actor:
                    path = self.graph.resolve_or_create(
                        "way", TermKind.VALUE, ("path",), (evidence,))
                    out.append(self.graph.add_proposition(
                        "pick", {"actor": actor.term, "theme": collection,
                                 "path": path}, context=context,
                        epistemic=Epistemic.REPORTED, confidence=0.96,
                        evidence=(evidence,)))

        # The final include in a sentence licenses the following coordinated
        # noun list. This recovers items even when the list is nested in a
        # parenthetical rather than making the parenthetical opaque.
        includes = [i for i, x in enumerate(tokens) if self.lemma(x.norm) == "include"]
        if includes:
            include = includes[-1]
            content = self._trim(tokens[include + 1:])
            if content:
                evidence = self._construction_evidence(
                    source, sentence_index, "include-list", tokens, 0.9)
                groups = self._list_groups(content)
                if groups:
                    label = ", ".join(" ".join(x.text for x in group) for group in groups)
                    collection = self.graph.new_term(
                        TermKind.COLLECTION, label, ("collection",), (evidence,),
                        (source, groups[0][0].start, groups[-1][-1].end, label))
                    for group in groups:
                        member = self.noun(group, source, evidence)
                        if member:
                            full_label = " ".join(x.text for x in group).strip(" ,;.)")
                            title_like = (group[0].norm in {"it's", "its"} or
                                          group[0].norm in {'"', "'"})
                            if full_label and title_like:
                                self.graph.alias(member.term, full_label, 0.95, (evidence,))
                                self.graph.terms[member.term].source_spans.append(
                                    (source, group[0].start, group[-1].end, full_label))
                            out.append(self.graph.add_proposition(
                                "member", {"collection": collection,
                                           "member": member.term}, context=context,
                                epistemic=Epistemic.REPORTED,
                                confidence=0.9, evidence=(evidence,)))
        return tuple(out)

    def ingest(self, text: str, *, source: str,
               context: str = "ctx:actual") -> tuple[str, ...]:
        proposition_ids = []
        for sentence_index, match in enumerate(SENTENCE.finditer(text)):
            raw = match.group().strip()
            if not raw:
                continue
            offset = match.start() + (len(match.group()) - len(match.group().lstrip()))
            tokens = self.tokenize(raw, offset)
            if not tokens or tokens[0].norm in self.WH:
                continue
            proposition_ids.extend(self._surface_relations(
                tokens, source, sentence_index, context))
            for piece, chunk in enumerate(self._clause_chunks(tokens)):
                ids = self._ingest_sentence(chunk, source, sentence_index * 100 + piece, context)
                proposition_ids.extend(ids)
            self.graph.tick()
        return tuple(proposition_ids)

    def _surface_relations(self, tokens: tuple[Token, ...], source: str,
                           sentence_index: int, context: str) -> tuple[str, ...]:
        """Recover compact nominal relations inside lists and appositions."""
        out = []
        # These construction families inspect the intact sentence.  They run
        # before clause chunking because punctuation and embedding boundaries
        # are evidence here rather than disposable separators.
        for extractor in (
                self._locative_inversion,
                self._partitive_classification,
                self._typed_parenthetical_lists,
                self._reduced_clauses,
                self._complement_clauses,
                self._event_scope_relations,
                self._serial_event_lists):
            out.extend(extractor(tokens, source, sentence_index, context))
        commas = [i for i, token in enumerate(tokens) if token.norm == ","]
        if len(commas) >= 2 and 0 < commas[0] < commas[1] - 1:
            left = tuple(token for token in tokens[:commas[0]]
                         if token.norm not in self.DETERMINERS)
            right = tuple(token for token in tokens[commas[0] + 1:commas[1]]
                          if token.norm not in self.DETERMINERS)
            if (left and right and self._verb_index(left) is None and
                    any(x.text[:1].isupper() for x in left) and
                    any(x.text[:1].isupper() for x in right)):
                evidence = self.graph.add_evidence(
                    f"{source}/{sentence_index}/apposition", "language", 0.98,
                    ("apposition", " ".join(x.text for x in left),
                     " ".join(x.text for x in right)))
                base = self.noun(left, source, evidence)
                if base:
                    alias = " ".join(x.text for x in right)
                    self.graph.alias(base.term, alias, 0.98, (evidence,))
                    self.graph.terms[base.term].source_spans.append(
                        (source, right[0].start, right[-1].end, alias))

        opens = [i for i, token in enumerate(tokens) if token.norm == "("]
        for opening in opens:
            closing = next((i for i in range(opening + 1, len(tokens))
                            if tokens[i].norm == ")"), None)
            if closing is None:
                continue
            start = opening - 1
            while start > 0 and tokens[start - 1].norm not in {",", ";", ":", "."}:
                start -= 1
            left = tuple(x for x in tokens[start:opening] if x.norm not in self.DETERMINERS)
            inside = tokens[opening + 1:closing]
            if not left or not inside or not any(x.text[:1].isupper() for x in left):
                continue
            evidence = self.graph.add_evidence(
                f"{source}/{sentence_index}/parenthetical-alias/{opening}",
                "language", 0.9, ("parenthetical_alias",))
            base = self.noun(left, source, evidence)
            if not base:
                continue
            groups = self._split(inside, {"/"})
            for group in groups:
                alias = " ".join(x.text for x in group
                                 if x.norm not in self.DETERMINERS).strip()
                if alias:
                    self.graph.alias(base.term, alias, 0.9, (evidence,))
                    self.graph.terms[base.term].source_spans.append(
                        (source, group[0].start, group[-1].end, alias))
        for index, token in enumerate(tokens):
            if token.norm != "in" or index < 1 or index + 1 >= len(tokens):
                continue
            left = []
            cursor = index - 1
            while cursor >= 0:
                item = tokens[cursor]
                if item.norm in {",", ";", ":", "and", "or", "including", "such", "as", "("}:
                    break
                if item.norm in self.PREPOSITIONS | self.COPULAS:
                    break
                if item.text[:1].isupper() or item.norm in {"school", "center", "college", "district"} or "'" in item.text:
                    left.append(item); cursor -= 1; continue
                break
            left.reverse()
            right = []
            cursor = index + 1
            while cursor < len(tokens) and tokens[cursor].norm in self.DETERMINERS:
                cursor += 1
            while cursor < len(tokens):
                item = tokens[cursor]
                if item.norm in {",", ";", ":", "and", "or", ")", "."}:
                    break
                if item.text[:1].isupper() or item.norm in self.PLACE_TYPES:
                    right.append(item); cursor += 1; continue
                break
            if not left or not right:
                continue
            evidence = self.graph.add_evidence(
                f"{source}/{sentence_index}/nominal-location/{index}", "language", 0.92,
                ("nominal_location", " ".join(x.text for x in left),
                 " ".join(x.text for x in right)))
            subject = self.noun(tuple(left), source, evidence)
            location = self.noun(tuple(right), source, evidence)
            if subject and location:
                out.append(self.graph.add_proposition(
                    "located", {"subject": subject.term, "location": location.term},
                    context=context, epistemic=Epistemic.REPORTED, confidence=0.92,
                    evidence=(evidence,),
                    surface_span=(source, left[0].start, right[-1].end)))
        return tuple(out)

    def _ingest_sentence(self, tokens: tuple[Token, ...], source: str,
                         sentence_index: int, context: str) -> tuple[str, ...]:
        evidence = self.graph.add_evidence(
            f"{source}/{sentence_index}", "language", 1.0,
            ("text", " ".join(token.text for token in tokens)))
        clean = tuple(token for token in tokens if token.norm not in {".", "!", "?"})
        negated = any(token.norm in self.NEGATIONS for token in clean)
        # "not ... until T" denies the earlier interval but asserts the event
        # at the boundary T.  The boundary assertion is what the proposition
        # represents; a separate pre-boundary denial can be learned later.
        polarity = 1 if negated and any(token.norm == "until" for token in clean) else -1 if negated else 1
        clean = tuple(token for token in clean if token.norm not in self.NEGATIONS)
        local_context = context
        modal = next((token.norm for token in clean if token.norm in self.AUXILIARIES - {"do", "does", "did", "have", "has", "had"}), None)
        if modal:
            local_context = self.graph.add_context(
                ContextKind.PREDICTED if modal in {"will", "shall"} else ContextKind.COUNTERFACTUAL,
                context)

        # A leading adjunct is typed before predicate search.
        leading_roles: dict[str, str] = {}
        interval = None
        comma = next((i for i, token in enumerate(clean) if token.norm == ","), None)
        # Calendar expressions may contain an internal comma (``May 21,
        # 2013``), while clause segmentation may already have consumed the
        # comma after the complete adjunct. Recognize their full boundary
        # before using punctuation as a generic adjunct boundary.
        compact_end = None
        if clean and clean[0].norm in self.PREPOSITIONS and len(clean) > 2:
            if clean[1].norm in self.MONTHS:
                compact_end = 2
                while compact_end < len(clean) and (
                        clean[compact_end].norm == "," or
                        re.fullmatch(r"\d{1,4}", clean[compact_end].norm.replace(",", ""))):
                    compact_end += 1
            elif re.fullmatch(r"\d{3,4}", clean[1].norm.replace(",", "")):
                compact_end = 2
        if compact_end:
            adjunct = tuple(x for x in clean[1:compact_end] if x.norm != ",")
            leading_roles["time"], interval = self._time_term(adjunct, source, evidence)
            clean = clean[compact_end:]
        elif (comma and clean[0].norm in self.PREPOSITIONS and
              not any(self.is_verb(x, position=i) for i, x in enumerate(clean[:comma]))):
            prep = clean[0].norm
            adjunct = clean[1:comma]
            if adjunct:
                role = self._role_for_prep(prep, adjunct, "")
                if role == "time":
                    leading_roles[role], interval = self._time_term(adjunct, source, evidence)
                else:
                    noun = self.noun(adjunct, source, evidence)
                    if noun:
                        leading_roles[role] = noun.term
            clean = clean[comma + 1:]
        elif clean and clean[0].norm in self.PREPOSITIONS and len(clean) > 2:
            # Clause splitting may have consumed the comma after a leading
            # adjunct. Recover a compact date/time prefix structurally.
            end = 1
            if clean[1].norm in self.MONTHS:
                end = 2
                while end < len(clean) and (re.fullmatch(r"\d{1,4}", clean[end].norm.replace(",", ""))
                                             or clean[end].norm == ","):
                    end += 1
            elif self.is_time(clean[1:2]):
                end = 2
            if end > 1:
                adjunct = clean[1:end]
                leading_roles["time"], interval = self._time_term(adjunct, source, evidence)
                clean = clean[end:]

        # A punctuation-only or adjunct-only fragment has no proposition.
        # Its surface record is retained by the host journal.
        if not clean:
            return ()
        verb_index = self._verb_index(clean)
        if verb_index is None:
            # Retain a first-class unresolved proposition rather than dropping text.
            value = self.graph.new_term(
                TermKind.VALUE, " ".join(token.text for token in clean),
                ("unresolved_surface",), (evidence,),
                (source, clean[0].start, clean[-1].end, " ".join(t.text for t in clean)))
            identity = self.graph.add_proposition(
                "unresolved", {"content": value}, context=local_context,
                polarity=polarity, epistemic=Epistemic.UNRESOLVED,
                confidence=0.35, evidence=(evidence,),
                surface_span=(source, clean[0].start, clean[-1].end))
            self.unresolved.append((source, clean[0].start, clean[-1].end,
                                    " ".join(token.text for token in clean)))
            return (identity,)

        subject_tokens = clean[:verb_index]
        while subject_tokens and subject_tokens[0].norm in {
                "currently", "later", "approximately", "normally", "often"}:
            subject_tokens = subject_tokens[1:]
        verb_token = clean[verb_index]
        # Remove auxiliary immediately before the lexical predicate.
        while subject_tokens and subject_tokens[-1].norm in self.AUXILIARIES:
            subject_tokens = subject_tokens[:-1]
        subject = self.noun(subject_tokens, source, evidence)
        if subject is None:
            return ()
        # In the absence of a competing place/type cue, a proper-name subject
        # is provisionally animate.  This remains a soft type and can be
        # revised; it makes later person pronouns usable without merging names.
        subject_term = self.graph.terms[subject.term]
        if "named" in subject_term.types and "place" not in subject_term.types:
            subject_term.types["person"] = max(0.65, subject_term.types.get("person", 0.0))
        predicate = self.lemma(verb_token.norm)
        tail = clean[verb_index + 1:]
        tail = tuple(token for token in tail if token.norm not in self.AUXILIARIES)

        # Passive constructions use a copular auxiliary plus a participle.
        if predicate == "be":
            passive_index = next((i for i, token in enumerate(tail)
                                  if (token.norm.endswith(("ed", "en")) or
                                      self.lemma(token.norm) in self.KNOWN_VERBS)
                                  and token.norm not in self.COPULAS), None)
            if passive_index is not None:
                passive = tail[passive_index]
                return self._passive(subject, self.lemma(passive.norm),
                                     tail[passive_index + 1:], source, evidence,
                                     local_context, polarity, interval,
                                     leading_roles, clean)

        if predicate == "be":
            return self._copular(subject, tail, source, evidence, local_context,
                                 polarity, interval, leading_roles, clean)

        event = self.graph.new_term(TermKind.EVENT, predicate, ("event",), (evidence,))
        roles = {"event": event, "actor": subject.term, **leading_roles}
        first_prep = next((i for i, token in enumerate(tail) if token.norm in self.PREPOSITIONS), len(tail))
        object_tokens = tail[:first_prep]
        # A trailing temporal NP does not belong to the direct object:
        # "gave his response the next day".
        time_start = next((i for i, token in enumerate(object_tokens)
                           if token.norm in self.TIME_WORDS | self.MONTHS or
                           re.fullmatch(r"\d{3,4}", token.norm.replace(",", ""))), None)
        if time_start is not None and time_start > 0:
            if object_tokens[time_start - 1].norm in self.DETERMINERS:
                time_start -= 1
            time_tokens = object_tokens[time_start:]
            object_tokens = object_tokens[:time_start]
            leading_roles["time"], parsed_interval = self._time_term(
                time_tokens, source, evidence)
            roles["time"] = leading_roles["time"]
            interval = interval or parsed_interval
        # Phrasal particles modify the predicate rather than the object span.
        if object_tokens and object_tokens[0].norm in {"up", "out", "off", "away", "back", "down"}:
            object_tokens = object_tokens[1:]
        pp_tokens = tail[first_prep:]

        if object_tokens:
            comma = next((i for i, token in enumerate(object_tokens) if token.norm == ","), None)
            apposition = (comma is not None and "and" not in {x.norm for x in object_tokens}
                           and any(x.text[:1].isupper() for x in object_tokens[comma + 1:]))
            groups = [object_tokens] if apposition else self._split(object_tokens, {"and", ","})
            group_counts = []
            for group in groups:
                if group and group[0].norm in {"a", "an"}:
                    group_counts.append(1)
                    continue
                number = next((self.CARDINALS[token.norm] for token in group
                               if token.norm in self.CARDINALS), None)
                if number is not None:
                    group_counts.append(number)
            objects = [self.noun(group, source, evidence,
                                 fresh=group[0].norm in {"a", "an", "some"}) for group in groups]
            objects = [row for row in objects if row]
            if len(objects) == 1:
                roles["theme"] = objects[0].term
            elif objects:
                label = ", ".join(row.text for row in objects)
                collection = self.graph.new_term(TermKind.COLLECTION, label,
                                                 ("collection",), (evidence,))
                roles["theme"] = collection
                for row in objects:
                    self.graph.add_proposition(
                        "member", {"collection": collection, "member": row.term},
                        context=local_context, epistemic=Epistemic.REPORTED,
                        evidence=(evidence,))
            if len(group_counts) >= 2:
                amount = sum(group_counts)
                total = next((word for word, value in self.CARDINALS.items()
                              if value == amount and value < 100), str(amount))
                roles["quantity"] = self.graph.resolve_or_create(
                    total, TermKind.QUANTITY, ("quantity",), (evidence,), fresh=True)

        index = 0
        while index < len(pp_tokens):
            if pp_tokens[index].norm not in self.PREPOSITIONS:
                index += 1
                continue
            prep = pp_tokens[index].norm
            end = index + 1
            while end < len(pp_tokens) and pp_tokens[end].norm not in self.PREPOSITIONS:
                end += 1
            content = tuple(token for token in pp_tokens[index + 1:end]
                            if token.norm not in {",", "and"})
            if content:
                role = self._role_for_prep(prep, content, predicate)
                if role == "time":
                    roles[role], parsed_interval = self._time_term(content, source, evidence)
                    interval = interval or parsed_interval
                else:
                    noun = self.noun(content, source, evidence)
                    if noun:
                        roles[role] = noun.term
            index = end

        quantity = self._quantity(tail, source, evidence)
        if quantity is not None and "quantity" not in roles:
            roles["quantity"] = quantity

        identity = self.graph.add_proposition(
            predicate, roles, context=local_context, interval=interval,
            polarity=polarity, epistemic=Epistemic.REPORTED,
            completion="actual" if local_context == "ctx:actual" else "hypothetical",
            evidence=(evidence,), surface_span=(source, clean[0].start, clean[-1].end))
        self.memory.observe_word(verb_token.norm, predicate, "operation", roles, evidence)
        return (identity,)

    def _passive(self, subject: NounResult, predicate: str, tail: tuple[Token, ...],
                 source: str, evidence: str, context: str, polarity: int,
                 interval: str | None, leading_roles: dict[str, str],
                 sentence: tuple[Token, ...]) -> tuple[str, ...]:
        event = self.graph.new_term(TermKind.EVENT, predicate, ("event",), (evidence,))
        roles = {"event": event, "theme": subject.term, **leading_roles}
        index = 0
        while index < len(tail):
            if tail[index].norm not in self.PREPOSITIONS:
                index += 1
                continue
            prep = tail[index].norm
            end = index + 1
            while end < len(tail) and tail[end].norm not in self.PREPOSITIONS:
                end += 1
            content = tuple(token for token in tail[index + 1:end]
                            if token.norm not in {",", "and"})
            if content:
                role = "actor" if prep == "by" else self._role_for_prep(prep, content, predicate)
                if role == "time":
                    roles[role], parsed = self._time_term(content, source, evidence)
                    interval = interval or parsed
                else:
                    noun = self.noun(content, source, evidence)
                    if noun:
                        roles[role] = noun.term
            index = end
        identity = self.graph.add_proposition(
            predicate, roles, context=context, interval=interval, polarity=polarity,
            epistemic=Epistemic.REPORTED, evidence=(evidence,),
            surface_span=(source, sentence[0].start, sentence[-1].end))
        return (identity,)

    def _copular(self, subject: NounResult, tail: tuple[Token, ...], source: str,
                 evidence: str, context: str, polarity: int,
                 interval: str | None, leading_roles: dict[str, str],
                 sentence: tuple[Token, ...]) -> tuple[str, ...]:
        if not tail:
            return ()
        # Location and time complements retain their typed roles.
        if tail[0].norm in self.PREPOSITIONS:
            prep = tail[0].norm
            content = tail[1:]
            role = self._role_for_prep(prep, content, "be")
            if role == "time":
                value, interval = self._time_term(content, source, evidence)
                roles = {"subject": subject.term, "time": value, **leading_roles}
                predicate = "occurs"
            else:
                noun = self.noun(content, source, evidence)
                if noun is None:
                    return ()
                roles = {"subject": subject.term, "location": noun.term, **leading_roles}
                predicate = "located"
        elif len(tail) == 1 and tail[0].norm in self.ADJECTIVES:
            value = self.graph.resolve_or_create(tail[0].norm, TermKind.VALUE,
                                                 ("property",), (evidence,))
            roles = {"subject": subject.term, "value": value, **leading_roles}
            predicate = "property"
        else:
            complement = self.noun(tail, source, evidence)
            if complement is None:
                return ()
            # A proper appositional complement is identification; a common
            # nominal is a defeasible kind relation.
            proper = any(token.text[:1].isupper() for token in tail)
            roles = {"subject": subject.term, "value": complement.term, **leading_roles}
            predicate = "same_as" if proper else "is_a"
            if proper:
                self.graph.alias(subject.term, complement.text, 0.95, (evidence,))
        identity = self.graph.add_proposition(
            predicate, roles, context=context, interval=interval, polarity=polarity,
            epistemic=Epistemic.REPORTED, evidence=(evidence,),
            surface_span=(source, sentence[0].start, sentence[-1].end))
        return (identity,)

    def _question_tail(self, tokens: tuple[Token, ...], start: int) -> tuple[Token, ...]:
        return tuple(token for token in tokens[start:] if token.norm not in {"?", ".", "!"})

    def parse_question(self, text: str, *, source: str = "question") -> QueryGoal:
        tokens = self.tokenize(text)
        tokens = tuple(token for token in tokens if token.norm not in {"?", ".", "!"})
        if not tokens:
            return QueryGoal(None, (), (), answer_type="unknown")
        # Preposed discourse clauses constrain sequencing, not the argument
        # structure of the matrix question: ``After asking ..., what else ...``.
        discourse_exclusions: tuple[str, ...] = ()
        comma = next((i for i, token in enumerate(tokens) if token.norm == ","), None)
        if comma is not None and tokens[0].norm in {"after", "before", "while", "when"}:
            if "if" in {x.norm for x in tokens[:comma]}:
                marker = next(i for i, x in enumerate(tokens[:comma]) if x.norm == "if")
                excluded = " ".join(x.text for x in tokens[marker + 1:comma]
                                    if x.norm not in self.DETERMINERS)
                if excluded:
                    discourse_exclusions = (excluded,)
            tokens = tokens[comma + 1:]
        exclusions: tuple[str, ...] = discourse_exclusions
        words = [token.norm for token in tokens]
        if "aside" in words:
            aside = words.index("aside")
            end = next((i for i in range(aside + 1, len(tokens))
                        if tokens[i].norm == "to"), len(tokens))
            excluded = " ".join(x.text for x in tokens[aside + 1:end]
                                if x.norm not in self.PREPOSITIONS | self.DETERMINERS)
            if excluded:
                exclusions = (excluded,)
            tokens = (*tokens[:aside], *tokens[end:])
        tokens = tuple(x for x in tokens if x.norm not in {"else", "other"})
        words = [token.norm for token in tokens]
        wh_index = next((i for i, word in enumerate(words) if word in self.WH), None)
        wh = words[wh_index] if wh_index is not None else None
        aggregation = "count" if any(words[i:i + 2] == ["how", "many"]
                                     for i in range(max(1, len(words) - 1))) else None
        answer_type = {
            "who": "person", "whom": "person", "where": "place", "when": "time",
            "why": "reason", "how": "manner", "what": "thing", "which": "thing",
        }.get(wh, "truth")
        nearby_wh = set(words[max(0, (wh_index or 0) - 1):min(len(words), (wh_index or 0) + 3)])
        if nearby_wh & {"year", "date", "time", "day", "month"}:
            answer_type = "time"
        if aggregation:
            answer_type = "number"

        # Relational adjective questions are inverse association queries.  The
        # association itself may come from experience/teaching; parsing this
        # form does not presume the missing cultural fact.
        themed = next((i for i, x in enumerate(tokens)
                       if self.lemma(x.norm) == "theme"), None)
        if themed is not None and wh in {"what", "which"}:
            concept_tokens = tuple(x for x in tokens[2:themed]
                                   if x.norm not in {"-"} | self.DETERMINERS)
            if concept_tokens:
                concept = concept_tokens[-1].text
                return QueryGoal("associated", (("concept", concept),
                                                  ("subject", "?answer")),
                                 ("?answer",), "subject", answer_type="thing",
                                 exclude=exclusions)

        # ``X and Y are a part of which area`` asks for the common container;
        # the executor intersects answers for coordinated subjects.
        if wh_index is not None and "part" in words and "of" in words:
            copula = next((i for i, x in enumerate(tokens) if x.norm in self.COPULAS), None)
            if copula is not None and copula > 0:
                subject = " ".join(x.text for x in tokens[:copula]
                                   if x.norm not in self.DETERMINERS)
                return QueryGoal("located", (("subject", subject),
                                              ("location", "?answer")),
                                 ("?answer",), "location", answer_type="place",
                                 exclude=exclusions)

        # Partitive/class questions keep the geographic restriction as a role
        # instead of embedding it in the class label.
        if (wh == "what" and len(tokens) > 3 and tokens[1].norm in self.COPULAS and
                not any(self.is_verb(x, position=i) for i, x in enumerate(tokens[2:], 2)
                        if x.norm not in self.COPULAS)):
            prep = next((i for i in range(2, len(tokens)) if tokens[i].norm == "in"), None)
            if prep is not None:
                value = " ".join(x.text for x in tokens[2:prep]
                                 if x.norm not in self.DETERMINERS)
                location = " ".join(x.text for x in tokens[prep + 1:]
                                    if x.norm not in self.DETERMINERS)
                if value and location:
                    return QueryGoal("is_a", (("value", value),
                                               ("location", location),
                                               ("subject", "?answer")),
                                     ("?answer",), "subject", answer_type="thing",
                                     exclude=exclusions)

        # Lexicalized replacement construction.  Its surface verb is ``take``
        # but its executable predicate is the learned/ordinary ``replace``.
        lower_text = " ".join(words)
        if "take the place of" in lower_text and wh in {"who", "whom"}:
            did = next((i for i, x in enumerate(tokens) if x.norm == "did"), None)
            take = next((i for i, x in enumerate(tokens) if self.lemma(x.norm) == "take"), None)
            if did is not None and take is not None:
                actor = " ".join(x.text for x in tokens[did + 1:take]
                                 if x.norm not in self.DETERMINERS)
                constraints = {"actor": actor}
                after = next((i for i, x in enumerate(tokens) if x.norm == "after"), None)
                if after is not None:
                    constraints["time"] = " ".join(
                        x.text for x in tokens[after + 1:] if x.norm not in self.DETERMINERS)
                rows = tuple((*constraints.items(), ("theme", "?answer")))
                return QueryGoal("replace", rows, ("?answer",), "theme",
                                 answer_type="person", exclude=exclusions)

        if (wh == "where" and len(tokens) > 3 and tokens[1].norm in self.COPULAS and
                self.lemma(tokens[-1].norm) == "locate"):
            subject = " ".join(token.text for token in tokens[2:-1]
                               if token.norm not in self.DETERMINERS)
            return self.memory.query_construction("located", {"subject": subject},
                                                  "location", "place")
        if (len(tokens) > 4 and tokens[0].norm in {"in", "at"} and wh == "what" and
                nearby_wh & {"city", "place", "area"}):
            copula = next((i for i, token in enumerate(tokens) if token.norm in self.COPULAS), None)
            if copula is not None:
                subject = " ".join(token.text for token in tokens[copula + 1:]
                                   if token.norm not in self.DETERMINERS)
                return self.memory.query_construction("located", {"subject": subject},
                                                      "location", "place")

        if wh in {"what", "which"} and ("another name for" in lower_text or
                                         "other name for" in lower_text):
            marker = words.index("for")
            target = " ".join(token.text for token in tokens[marker + 1:]
                              if token.norm not in self.DETERMINERS)
            return QueryGoal("@alias", (("subject", target),), ("?answer",),
                             "alias", answer_type="name")
        if wh == "what" and "job" in words:
            aux = next((i for i, word in enumerate(words) if word in self.AUXILIARIES), None)
            predicate_index = next((i for i in range((aux or 0) + 1, len(tokens))
                                    if self.is_verb(tokens[i], position=i)), None)
            if aux is not None and predicate_index is not None:
                actor = " ".join(token.text for token in tokens[aux + 1:predicate_index]
                                 if token.norm not in self.DETERMINERS)
                constraints = {"actor": actor}
                tail = tokens[predicate_index + 1:]
                if tail and tail[0].norm in {"in", "at"}:
                    constraints["location"] = " ".join(
                        token.text for token in tail[1:] if token.norm not in self.DETERMINERS)
                return self.memory.query_construction("work", constraints, "role", "thing")
        if wh == "what" and "name" in words and "of" in words:
            marker = words.index("of")
            description = [token for token in tokens[marker + 1:]
                           if token.norm not in self.DETERMINERS]
            if description:
                owner = " ".join(token.text for token in description[:-1]) or description[0].text
                return self.memory.query_construction("have", {"actor": owner}, "theme",
                                                      "name")

        # Declarative-shaped embedded WH: "Warner Center is located in which area?"
        embedded_aux = next((i for i, word in enumerate(words)
                             if word in self.COPULAS | self.AUXILIARIES), None)
        if wh_index is not None and wh_index > 0 and embedded_aux is not None and embedded_aux < wh_index:
            subject = " ".join(token.text for token in tokens[:embedded_aux]
                               if token.norm not in self.DETERMINERS)
            between = tokens[embedded_aux + 1:wh_index]
            predicate = "located" if any(self.lemma(x.norm) in {"locate", "located"}
                                           for x in between) else self.lemma(
                                               between[0].norm) if between else "be"
            requested = "location" if words[wh_index - 1] in {"in", "at", "on"} else "value"
            return self.memory.query_construction(predicate, {"subject": subject}, requested,
                                                  "place" if requested == "location" else answer_type)

        # Locate the lexical predicate after auxiliaries or the WH phrase.
        search_start = (wh_index + 1) if wh_index is not None else 0
        aux_index = next((i for i in range(search_start, len(tokens))
                          if tokens[i].norm in self.AUXILIARIES | self.COPULAS), None)
        passive = False
        if aux_index is not None:
            predicate_index = next((i for i in range(aux_index + 1, len(tokens))
                                    if self.is_verb(tokens[i], position=i)
                                    and i != aux_index), None)
            if tokens[aux_index].norm in self.COPULAS and predicate_index is not None:
                passive = True
            if predicate_index is None:
                # Unknown base verbs still occupy the slot after the subject NP.
                predicate_index = len(tokens) - 1 if len(tokens) > aux_index + 1 else None
                for i in range(aux_index + 2, len(tokens)):
                    if (tokens[i - 1].norm not in self.DETERMINERS and
                            tokens[i].norm not in self.PREPOSITIONS):
                        predicate_index = i
                        break
            subject_tokens = tokens[aux_index + 1:predicate_index] if predicate_index else ()
        else:
            predicate_index = next((i for i, token in enumerate(tokens[search_start:], search_start)
                                    if self.is_verb(token, position=i)), None)
            subject_tokens = ()

        # Copular inversion: where/who/what is SUBJECT?
        copula_position = next((i for i, token in enumerate(tokens)
                                if token.norm in self.COPULAS), None)
        if (wh_index == 0 and copula_position == 1 and not passive and len(tokens) > 2):
            subject_tokens = tokens[2:]
            if subject_tokens and self.lemma(subject_tokens[-1].norm) in {"locate", "located"}:
                subject_tokens = subject_tokens[:-1]
            subject = self.noun(subject_tokens, source,
                                self.graph.add_evidence(source, "question", 1.0,
                                                        ("text", text)))
            constraints = (("subject", self.graph.terms[subject.term].label()),) if subject else ()
            if wh == "where":
                return QueryGoal("located", constraints, ("?answer",), "location",
                                 answer_type="place")
            if wh == "what" and subject_tokens and subject_tokens[0].norm in {"a", "an", "the"}:
                label = " ".join(token.text for token in subject_tokens
                                 if token.norm not in self.DETERMINERS)
                return self.memory.query_construction("is_a", {"value": label}, "subject",
                                                      answer_type)
            if wh in {"who", "what"}:
                return QueryGoal(None, constraints, ("?answer",), "value",
                                 answer_type=answer_type)

        if predicate_index is None:
            return QueryGoal(None, (), ("?answer",), answer_type=answer_type)
        predicate = self.lemma(tokens[predicate_index].norm)
        constraints: dict[str, str] = {}
        if subject_tokens:
            label = " ".join(token.text for token in subject_tokens
                             if token.norm not in self.DETERMINERS and
                             token.norm not in {"currently", "approximately", "then"})
            if label:
                constraints["theme" if passive else "actor"] = label

        tail = self._question_tail(tokens, predicate_index + 1)
        first_prep = next((i for i, token in enumerate(tail) if token.norm in self.PREPOSITIONS), len(tail))
        object_tokens = tail[:first_prep]
        if object_tokens:
            label = " ".join(token.text for token in object_tokens
                             if token.norm not in self.DETERMINERS)
            if label:
                # Speech-transfer verbs take a person recipient before their
                # missing/content object (``what did Mara ask Tobi?``).
                constraints["recipient" if predicate in {"ask", "tell"}
                            and wh in {"what", "which"} else "theme"] = label
        index = first_prep
        while index < len(tail):
            prep = tail[index].norm
            end = index + 1
            while end < len(tail) and tail[end].norm not in self.PREPOSITIONS:
                end += 1
            content = tail[index + 1:end]
            if content:
                role = self._role_for_prep(prep, content, predicate)
                # ``at the invitation of President X`` is one causal nominal,
                # not two unrelated event roles (location + owner).
                if (role == "reason" and end < len(tail) and
                        tail[end].norm == "of"):
                    nested_end = end + 1
                    while (nested_end < len(tail) and
                           tail[nested_end].norm not in self.PREPOSITIONS):
                        nested_end += 1
                    content = (*content, *tail[end:nested_end])
                    end = nested_end
                constraints[role] = " ".join(token.text for token in content
                                               if token.norm not in self.DETERMINERS)
            index = end

        requested = {
            "who": "actor", "whom": "recipient", "where": "destination",
            "when": "time", "why": "cause", "how": "manner",
        }.get(wh, "theme")
        if answer_type == "time":
            requested = "time"
        if wh in {"who", "whom"} and aux_index is not None and subject_tokens:
            # In auxiliary inversion the explicit NP is the actor, so the WH
            # variable fills the missing object/recipient rather than actor.
            requested = "theme" if wh == "who" else "recipient"
        elif wh in {"who", "whom"} and passive:
            requested = "theme"
        if aggregation:
            requested = "quantity"
        if wh in {"what", "which"} and not subject_tokens:
            # "What actor won..." and "Which animal opened..." request actor.
            prefix = tokens[1:predicate_index]
            if prefix:
                requested = "actor"
        if predicate in {"reside", "live"} and "team" in words:
            requested = "subject"
            # The WH noun phrase describes the missing subject; it is not a
            # theme argument of ``reside``.
            constraints.pop("theme", None)
            constraints.pop("actor", None)
            category = next((token.text for token in tokens
                             if token.text.isupper() and len(token.text) > 1), None)
            if category:
                constraints["category"] = category
        # A stranded preposition identifies the missing role: "rights to
        # what?" and "take the place of whom?".
        if tail and tail[-1].norm in self.PREPOSITIONS:
            requested = self._role_for_prep(tail[-1].norm, (), predicate)
        if requested in constraints:
            constraints.pop(requested)
        if wh is None:
            # Polar questions are complete proposition patterns. They select a
            # truth status rather than inventing an answer role.
            return QueryGoal(predicate, tuple(constraints.items()), (), None,
                             answer_type="truth")
        goal = self.memory.query_construction(
            predicate, constraints, requested, answer_type,
            None if aggregation else aggregation)
        if exclusions:
            goal = QueryGoal(goal.predicate, goal.constraints, goal.select,
                             goal.requested_role, goal.context_kinds,
                             goal.polarity, goal.aggregation, goal.answer_type,
                             goal.source_span, exclusions)
        return goal

    def predicate_equivalent(self, left: str, right: str) -> bool:
        return self.lemma(left) == self.lemma(right) or self.memory.equivalent(
            self.lemma(left), self.lemma(right))

