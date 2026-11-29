"""An evidence journal of possible worlds. Words point into those worlds."""
from dataclasses import replace
import json
from pathlib import Path
import re

from .model import Advice, Answer, Clarification, Definition, Effect, Entry, Frame, Goal, Learning, Mention, Naming, Observation, Reading, Selection, Unparsed


# A small sensorimotor and social starting vocabulary. A learned word refers
# to these same relations and takes the roles furnished by the observation.
SEED = {
    "travel":"motion", "move":"motion", "flow":"flow", "help":"help",
    "own":"owns", "have":"owns", "state":"state", "class":"isa",
    "count":"count", "transfer":"transfer", "share":"share", "need":"need",
    "observe":"observe", "guard":"guard", "say":"say", "want":"want",
}
PRIMITIVES = frozenset(SEED.values())
CONCEPTS = frozenset(("heat", "space", "water", "light", "energy"))
DIMENSIONS = {"online":"connection", "offline":"connection", "open":"aperture", "closed":"aperture",
              "available":"availability", "unavailable":"availability"}


def unique(items):
    return tuple(dict.fromkeys(items))


def units(text):
    if text.lstrip().startswith("def "):
        return (text.strip(),)
    return tuple(p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text) if p.strip())


class Context:
    def __init__(self, nucleus, entries, source, speaker, addressee):
        self.entries = entries
        self.nucleus = nucleus
        self.speaker = speaker
        self.addressee = addressee
        self.dependencies = set()
        self.dialogue = [e for e in entries if e.source == source and
                         {e.speaker, e.addressee} == {speaker, addressee}]

    def anchor(self, word):
        word = word.casefold()
        vocabulary = set(SEED) | PRIMITIVES | {d.word for e in self.entries for d in e.pieces if isinstance(d, Definition)}
        if word in vocabulary:
            return word
        for suffix, ending in (("ies","y"), ("es",""), ("s",""), ("ed",""), ("ed","e"), ("ing",""), ("ing","e")):
            base = word[:-len(suffix)] + ending
            if word.endswith(suffix) and base in vocabulary:
                return base
        return None

    def known(self, word):
        return self.anchor(word) is not None

    def readings(self, label):
        if label in CONCEPTS:
            return ("kind",)
        return ("entity","kind")

    def previous(self):
        return next((e for e in reversed(self.dialogue) if any(isinstance(p, Observation) for p in e.pieces)), None)

    def locate(self, clarification):
        for e in reversed(self.dialogue):
            options = {}
            for obs in (p for p in e.pieces if isinstance(p,Observation)):
                for f in obs.alternatives:
                    for role,v in f.roles:
                        if v.label==clarification.label:
                            options.setdefault(role,set()).update(v.readings)
            if options:
                if len(options)==1:
                    role, readings = next(iter(options.items()))
                    if len(readings)>1 and clarification.reading in readings:
                        self.dependencies.add(e.id)
                        return Selection(e.id,role,clarification.label,clarification.reading)
                break
        return Unparsed("Missing ambiguous referent: "+clarification.label)

    def referents(self, pronoun):
        pronoun = pronoun.casefold()
        if pronoun in {"i","me","my","mine"}:
            return (Mention(self.speaker),)
        if pronoun in {"you","your","yours"}:
            return (Mention(self.addressee),)
        previous = self.previous()
        if previous is None:
            return ()
        latest = next(p for p in reversed(previous.pieces) if isinstance(p, Observation))
        participants = unique(v for f in latest.alternatives for role,v in f.roles
                              if role in {"subject","object","owner","recipient"} and v.label not in {self.speaker,self.addressee})
        if participants:
            self.dependencies.add(previous.id)
        return participants


class Nucleus:
    def __init__(self):
        self._entries = []
        self._withdrawn = set()
        self._imports = {}

    @property
    def journal(self):
        return tuple(self._entries)

    def _active(self, at=None):
        if at is not None and (type(at) is not int or not 0 <= at <= len(self._entries)):
            raise ValueError("Invalid evidence cutoff")
        live = set()
        result = []
        for e in self._entries[:at]:
            if e.id not in self._withdrawn and all(ref in live for ref in e.depends):
                live.add(e.id)
                result.append(e)
        return result

    def withdraw(self, entry_id):
        if type(entry_id) is not int or not 1 <= entry_id <= len(self._entries):
            raise KeyError(entry_id)
        self._withdrawn.add(entry_id)

    @staticmethod
    def _decode(text, context):
        from .english import decode
        from .quantities_en import decode_quantity
        if text.lstrip().startswith("def "):
            from .programs import compile_program
            try:
                return (compile_program(text),)
            except ValueError:
                return (Unparsed(text),)
        quantity = decode_quantity(text)
        return quantity or decode(text, context) or (Unparsed(text),)

    def read(self, text, *, source="conversation", speaker="user", addressee="baby"):
        if not all(isinstance(x,str) and x.strip() for x in (text,source,speaker,addressee)):
            raise ValueError("Text, source and conversation participants are required")
        if len(text) > 100_000:
            raise ValueError("Input exceeds 100000 characters")
        accepted = []
        for sentence in units(text):
            context = Context(self,self._active(),source,speaker.casefold(),addressee.casefold())
            entry_id = len(self._entries)+1
            pieces = []
            for piece in self._decode(sentence,context):
                if isinstance(piece,Observation):
                    # An indefinite's individual reading belongs to this source.
                    piece = Observation(tuple(replace(f,roles=tuple(
                        (role,replace(v,identity=f"witness:{entry_id}:{role}") if v.identity=="fresh" else v)
                        for role,v in f.roles)) for f in piece.alternatives))
                elif isinstance(piece,Clarification):
                    piece = context.locate(piece)
                pieces.append(piece)
            names = []
            for piece in pieces:
                if isinstance(piece,Naming):
                    preceding = context.previous()
                    if preceding is not None:
                        names.append((piece.word,preceding.id))
                        context.dependencies.add(preceding.id)
            entry = Entry(len(self._entries)+1,source,sentence,context.speaker,context.addressee,
                          tuple(pieces),tuple(sorted(context.dependencies)),tuple(names))
            self._entries.append(entry)
            accepted.append(entry.id)
        return tuple(accepted)

    @staticmethod
    def _lexicon(entries):
        lexicon = {}
        for entry in entries:
            for piece in entry.pieces:
                if isinstance(piece,Definition):
                    lexicon.setdefault(piece.word,[]).append((piece.target,entry.id))
                elif isinstance(piece,Advice):
                    lexicon.setdefault(("value",piece.kind,piece.state),[]).append(entry.id)
        return lexicon

    @staticmethod
    def _senses(word, lexicon):
        """Return every supported expansion and its path, including open leaves."""
        paths, pending = [], [(word,(),())]
        for _ in range(1024):
            if not pending:
                return unique(paths)
            term, receipts, trail = pending.pop()
            if term in trail or len(trail)>=24:
                paths.append((term,receipts,(term,)))
                continue
            edges = lexicon.get(term,())
            if term in SEED or term in PRIMITIVES:
                paths.append((SEED.get(term,term),receipts,()))
            elif not edges:
                paths.append((term,receipts,(term,)))
            if len(edges)+len(pending)>1024:
                break
            pending.extend((target,(*receipts,i),(*trail,term)) for target,i in reversed(edges))
        return ((word,(),("definition search budget",)),)

    @staticmethod
    def _selections(entries):
        index = {}
        for entry in entries:
            for p in entry.pieces:
                if isinstance(p,Selection):
                    index.setdefault(p.observation,[]).append((p,entry.id))
        return index

    def _alternatives(self, entry, observation, lexicon, selections):
        constraints = {}
        receipts = []
        for p,i in selections.get(entry.id,()):
            constraints.setdefault((p.role,p.label),set()).add(p.reading)
            receipts.append(i)
        frames = []
        for f in observation.alternatives:
            roles = []
            for role, v in f.roles:
                choices = constraints.get((role,v.label))
                viable = tuple(r for r in v.readings if not choices or r in choices)
                if not viable:
                    break
                roles.append((role,replace(v,readings=viable)))
            else:
                frames.append(replace(f,roles=tuple(roles)))
        result = []
        for frame in frames:
            value, subject = frame.get("value"), frame.get("subject")
            grounding, unresolved = (), ()
            if frame.predicate=="state" and value and value.readings==("open_value",):
                grounding = lexicon.get(("value",subject.kind if subject else None,value.label),())
                if grounding:
                    frame = replace(frame,roles=tuple((k,replace(v,readings=("value",)) if k=="value" else v)
                                                       for k,v in frame.roles))
                else:
                    unresolved = (value.label,)
            for native,proof,gaps in self._senses(frame.predicate,lexicon):
                result.append(Reading(replace(frame,predicate=native),unique((entry.id,*entry.depends,*proof,*receipts,*grounding)),
                                      unique((*gaps,*unresolved))))
        return unique(result)

    def interpretations(self, entry_id, *, at=None):
        entries = self._active(at)
        lexicon = self._lexicon(entries)
        return tuple(r for e in entries if e.id == entry_id for p in e.pieces if isinstance(p,Observation)
                     for r in self._alternatives(e,p,lexicon,self._selections(entries)))

    def meaning(self, word, *, at=None):
        entries = self._active(at)
        return unique(replace(r,evidence=unique((*r.evidence,e.id))) for e in entries for name,target in e.names
                      if name == word.casefold() for r in self.interpretations(target,at=at))

    def _groups(self, entries):
        lexicon = self._lexicon(entries)
        selections = self._selections(entries)
        for e in entries:
            for p in e.pieces:
                if isinstance(p,Observation):
                    yield self._alternatives(e,p,lexicon,selections)

    def join(self, patterns, *, at=None, max_work=4096):
        from .relations import join
        return join(self._groups(self._active(at)),patterns,max_work=max_work)

    def ask(self, question, *, source="conversation", speaker="user", addressee="baby", at=None):
        from .english import question as parse
        entries = self._active(at)
        goal = parse(question,Context(self,entries,source,speaker.casefold(),addressee.casefold()))
        return self.answer(goal,at=at) if isinstance(goal,Goal) else Answer("open",missing=(question,))

    def answer(self, goal, *, at=None):
        if not isinstance(goal,Goal):
            raise TypeError("Expected a Goal")
        entries = self._active(at)
        if goal.predicate == "call":
            return self._call(goal,entries)
        slots = dict(goal.roles)
        if goal.predicate == "advice":
            return self._advice(slots.get("subject"),entries,at)
        if goal.predicate == "meaning":
            readings = self.meaning(slots.get("word",""),at=at)
            if not readings:
                return Answer("open",missing=(slots.get("word","meaning"),))
            return Answer("candidate",unique(r.frame.predicate for r in readings),
                          unique(i for r in readings for i in r.evidence),
                          unique(g for r in readings for g in r.open_terms),readings)
        if goal.predicate in {"balance","share_each"}:
            return self._quantity(goal, entries)
        if goal.predicate == "predict":
            return self.predict(slots.get("action",""),slots.get("subject",""),at=at)
        alternatives = self._senses(goal.predicate,self._lexicon(entries))
        targets = {native for native,_,_ in alternatives}
        query_evidence = unique(i for _,receipts,_ in alternatives for i in receipts)
        values, evidence, missing = [], [], []
        supported = candidate = opposing = False
        # A later unambiguous actual observation supersedes a state in the
        # same dimension for the same individual, even across different words.
        newer_states = set()
        for readings in reversed(tuple(self._groups(entries))):
            same = []
            opposite = []
            observed_states = set()
            for r in readings:
                f = r.frame
                participant, value = f.get("subject"), f.get("value")
                address = (participant,DIMENSIONS.get(value.label)) if f.predicate == "state" and participant and value and value.label in DIMENSIONS else None
                if address and f.scope == "asserted":
                    observed_states.add(address)
                if address in newer_states or not all(f.get(k) and (f.get(k)==v if isinstance(v,Mention)
                                                      else f.get(k).label==v) for k,v in goal.roles):
                    continue
                if goal.project and not f.get(goal.project):
                    continue
                if f.scope == goal.scope and (goal.roles or f.predicate in targets):
                    missing.extend(r.open_terms)
                if f.predicate not in targets:
                    continue
                if f.scope == goal.scope:
                    same.append(r)
                elif {f.scope,goal.scope} == {"asserted","negated"}:
                    opposite.append(r)
            if len(observed_states) == 1 and all(r.frame.predicate=="state" and r.frame.scope=="asserted"
                                                  and r.frame.get("subject") and r.frame.get("value")
                                                  and (r.frame.get("subject"),DIMENSIONS.get(r.frame.get("value").label)) in observed_states
                                                  for r in readings):
                newer_states.update(observed_states)
            if same:
                evidence.extend(i for r in same for i in r.evidence)
                if goal.project:
                    values.extend(r.frame.get(goal.project).label for r in same)
                shared = (len({r.frame.get(goal.project) for r in same}) == 1 if goal.project
                          else len({r.frame.roles for r in same})==1)
                certain = len(same) == len(readings) and shared and not any(r.open_terms for r in same)
                if len(same)<len(readings):
                    evidence.extend(i for r in readings for i in r.evidence)
                    missing.append("which reading of source "+str(readings[0].evidence[0]))
                supported |= certain
                candidate |= not certain
            if opposite and len(opposite) == len(readings) and not any(r.open_terms for r in opposite):
                opposing = True
                evidence.extend(i for r in opposite for i in r.evidence)
        if len(targets)>1 or any(gaps for _,_,gaps in alternatives):
            candidate |= supported
            supported = False
            opposing = False
            if len(targets)>1:
                missing.append("which meaning of "+goal.predicate)
            missing.extend(g for _,_,gaps in alternatives for g in gaps)
        status = ("disputed" if opposing and (supported or candidate) else "supported" if supported
                  else "candidate" if candidate else "refuted" if opposing else "open")
        return Answer(status,unique(values),unique((*evidence,*query_evidence)),unique(missing))

    @staticmethod
    def _call(goal, entries):
        from .programs import Program, ProgramError, evaluate
        slots = dict(goal.roles)
        name = slots.get("function")
        arguments = {k:v for k,v in goal.roles if k!="function"}
        positions = tuple(f"arg{i}" for i in range(len(arguments)))
        if not name or set(positions)!=set(arguments):
            return Answer("open",missing=("contiguous argument positions",))
        args = tuple(arguments[k] for k in positions)
        results, evidence, gaps = [], [], []
        for e in entries:
            for p in e.pieces:
                if isinstance(p,Program) and any(f.name == name for f in p.functions):
                    evidence.append(e.id)
                    try:
                        results.append(str(evaluate(p,name,args)))
                    except ProgramError as exc:
                        gaps.append(str(exc))
        values = unique(results)
        status = "disputed" if len(values)>1 else "supported" if values and not gaps else "open"
        return Answer(status,values,tuple(evidence),unique(gaps) or (() if values else (name or "function",)))

    def _advice(self, subject, entries, at):
        actions, evidence, missing = [], [], []
        if not subject:
            return Answer("open",missing=("subject",))
        kinds = {v.kind for readings in self._groups(entries) for r in readings for _,v in r.frame.roles
                 if r.frame.scope=="asserted" and v.label==subject and v.kind}
        for e in entries:
            for rule in e.pieces:
                if isinstance(rule,Advice) and rule.kind in kinds:
                    required = self.answer(Goal("state",(("subject",subject),("value",rule.state))),at=at)
                    if required.status=="supported":
                        actions.append(rule.action)
                        evidence.extend((*required.evidence,e.id))
                    elif required.status=="open":
                        missing.append(rule.state)
        return Answer("suggested" if actions else "open",unique(actions),unique(evidence),
                      unique(missing) if actions or missing else unique(kinds) or (subject,))

    def _quantity(self, goal, entries):
        from .dynamics import simulate
        slots = dict(goal.roles)
        owner, item = slots.get("owner"), slots.get("item")
        if not owner or not item:
            return Answer("open",missing=("owner and item",))
        frames, evidence = [], []
        for readings in self._groups(entries):
            relevant = [r for r in readings if r.frame.predicate in {"count","transfer","share"}
                        and r.frame.get("item") and r.frame.get("item").label == item and r.frame.scope == "asserted"]
            if not relevant:
                continue
            frame = relevant[0].frame
            if len(relevant)!=len(readings) or any(r.frame!=frame for r in relevant):
                return Answer("open",evidence=unique(i for r in readings for i in r.evidence),missing=("quantity interpretation",))
            holder = frame.get("owner") or frame.get("subject")
            if frame.predicate == "share" and (goal.predicate != "share_each" or not holder or holder.label != owner):
                continue
            frames.append(frame)
            evidence.extend(i for r in relevant for i in r.evidence)
        result = simulate(frames)
        if goal.predicate == "balance":
            value = result.balances.get((owner,item))
        else:
            # An unresolved later sharing question cannot inherit an older quotient.
            last = next((i for i in range(len(frames)-1,-1,-1) if frames[i].predicate=="share"),None)
            current = simulate(frames[:last+1]) if last is not None else None
            value = current.shares[-1] if current and current.shares and len(current.shares)>len(simulate(frames[:last]).shares) else None
        if value is None:
            return Answer("open",evidence=unique(evidence),missing=result.gaps or (f"{owner}/{item}",))
        return Answer("supported",(str(value),),unique(evidence))

    def effects(self, word, *, at=None):
        """Induce source-local before/action/after patterns with a bound actor."""
        observations = self._active(at)
        lexicon = self._lexicon(observations)
        selections = self._selections(observations)
        targets = {name for name,_,_ in self._senses(word,lexicon)}
        patterns = {}
        for left, act, right in zip(observations,observations[1:],observations[2:]):
            if not (left.id+1 == act.id == right.id-1 and
                    (left.source,left.speaker,left.addressee)==(act.source,act.speaker,act.addressee)==(right.source,right.speaker,right.addressee)):
                continue
            frames = []
            for entry in (left,act,right):
                parts = [self._alternatives(entry,p,lexicon,selections) for p in entry.pieces if isinstance(p,Observation)]
                if len(parts)!=1 or len(parts[0])!=1 or parts[0][0].frame.scope!="asserted":
                    break
                frames.append(parts[0][0])
            if len(frames)!=3:
                continue
            start, action, end = (r.frame for r in frames)
            actor = action.get("subject")
            if (start.predicate!="state" or end.predicate!="state" or action.predicate not in targets
                    or len(action.roles)!=1 or not actor or actor.readings!=("entity",)
                    or actor!=start.get("subject") or actor!=end.get("subject")):
                continue
            before, after = start.get("value"), end.get("value")
            if not before or not after or not DIMENSIONS.get(before.label) or DIMENSIONS[before.label]!=DIMENSIONS.get(after.label):
                continue
            people, receipts = patterns.setdefault((before.label,after.label),([],[]))
            people.append(actor.label)
            receipts.extend(i for r in frames for i in r.evidence)
        return tuple(Effect(word,a,b,unique(people),unique(receipts))
                     for (a,b),(people,receipts) in patterns.items())

    def predict(self, action, subject, *, at=None):
        predictions, evidence = [], []
        for effect in self.effects(action,at=at):
            before = self.answer(Goal("state",(("subject",subject),("value",effect.before))),at=at)
            if before.status=="supported":
                predictions.append(effect.after)
                evidence.extend((*effect.evidence,*before.evidence))
        values = unique(predictions)
        return Answer("candidate" if len(values)==1 else "disputed" if values else "open",values,
                      unique(evidence),() if values else (action,))

    def pursue(self, goal, documents, *, budget=32):
        from .acquisition import pursue
        return pursue(self,goal,documents,budget)

    def seek(self, goal, retrieve, *, max_queries=8, budget=32):
        from .acquisition import seek
        return seek(self,goal,retrieve,max_queries=max_queries,budget=budget)

    def save(self, path):
        from tempfile import NamedTemporaryFile
        path = Path(path)
        from .storage import encode
        data = json.dumps({"format":2,"entries":encode(self.journal),"withdrawn":sorted(self._withdrawn),
                           "imports":[[*k,v] for k,v in self._imports.items()]},ensure_ascii=False)
        with NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
            temporary = Path(f.name)
            try:
                f.write(data)
            except BaseException:
                f.close()
                temporary.unlink(missing_ok=True)
                raise
        try:
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        from .storage import decode
        if data.get("format") != 2:
            raise ValueError("Unknown baby nucleus journal format")
        nucleus = cls()
        for index,e in enumerate(decode(data["entries"]),1):
            if not isinstance(e,Entry) or e.id!=index or any(not 0<d<index for d in e.depends):
                raise ValueError("Invalid evidence order in journal")
            nucleus._entries.append(e)
        for i in data["withdrawn"]:
            nucleus.withdraw(i)
        nucleus._imports = {(source,digest,index):i for source,digest,index,i in data.get("imports",())}
        return nucleus
