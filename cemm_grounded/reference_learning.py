"""Approved, local reference retrieval, not a second semantic authority.

Records describe external evidence; only the existing acquisition validators
may admit their projections. Ambiguous and unaligned records remain requests.
No source text, question, identity or other user data leaves the process.
"""
from collections import defaultdict
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
import json
import re
import sqlite3
from .model import Ref, encode
from .world import Gap

PROVIDERS = {'wiktionary', 'wordnet', 'verbnet'}
WORD = re.compile(r"[^\W\d_]+(?:[ -][^\W\d_]+)*\Z")
PREFIX = 'reference:'


def _word(value):
    return isinstance(value, str) and 0 < len(value) <= 128 and bool(WORD.fullmatch(value)) and value == value.casefold()


def _canonical(record):
    return json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def _validate(row):
    if not isinstance(row, dict) or row.get('provider') not in PROVIDERS or not _word(row.get('key')):
        raise Gap('invalid_reference_record')
    if row.get('relation') not in {'past_form', 'taxonomy', 'verb_frame', 'candidate'}:
        raise Gap('invalid_reference_relation')
    url = row.get('url')
    if not isinstance(url, str) or len(url)>1024 or any(ord(c)<32 for c in url):
        raise Gap('invalid_reference_provenance')
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
        raise Gap('invalid_reference_provenance')
    if not isinstance(row.get('evidence'), str) or not row['evidence'] or len(_canonical(row))>16384:
        raise Gap('invalid_reference_evidence')
    # Provider data is not executable code, a native fact, or a free-form lesson.
    if row['relation']=='past_form' and (row['provider']!='wiktionary' or not _word(row.get('base'))):
        raise Gap('invalid_reference_form')
    if row['relation']=='taxonomy' and (row['provider']!='wordnet' or not _word(row.get('parent')) or ('parent_plural' in row and not _word(row['parent_plural']))):
        raise Gap('invalid_reference_taxonomy')
    if 'lemma' in row and (row['provider']!='wiktionary' or not _word(row['lemma'])):
        raise Gap('invalid_reference_lemma')
    if row['relation']=='verb_frame' and row['provider']!='verbnet':
        raise Gap('invalid_reference_frame')
    return row


class ReferenceLibrary:
    """An explicitly installed immutable-by-contract catalogue of raw projections.

    JSON is convenient for reviewed pilots. SQLite gives indexed lookups for
    larger catalogues. Both use the same compiler and native acquisition path.
    Installing a catalogue is approval to *consider* its records, not certify
    the publisher or trust any meaning that fails native validation.
    """
    def __init__(self, path=None, *, records=None):
        if (path is None)==(records is None):raise Gap('reference_catalogue_required')
        self._rows=defaultdict(list);self._path=None
        if path is not None and Path(path).suffix.lower() in {'.sqlite','.db'}:
            self._path=Path(path).resolve()
            with closing(self._connect()) as db:
                if db.execute('PRAGMA user_version').fetchone()[0]!=1:raise Gap('reference_catalogue_version')
            return
        if path is not None:
            records=json.loads(Path(path).read_text(encoding='utf-8'))
        if not isinstance(records,list):raise Gap('invalid_reference_catalogue')
        for row in records:
            row=_validate(row);self._rows[row['key']].append(_canonical(row))

    def _connect(self):
        return sqlite3.connect(self._path.as_uri()+'?mode=ro',uri=True)

    @staticmethod
    def build(path, records):
        """Build a reference-only index; no native claims or journal writes."""
        path=Path(path)
        if path.exists():raise FileExistsError(path)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('CREATE TABLE reference (key TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(key,body)) WITHOUT ROWID')
            db.execute('PRAGMA user_version=1')
            for row in records:
                row=_validate(row)
                db.execute('INSERT OR IGNORE INTO reference VALUES (?,?)',(row['key'],_canonical(row)))

    def lookup(self, key, *, cap=32):
        if not _word(key):return [],False
        if self._path is not None:
            with closing(self._connect()) as db:
                rows=[r[0] for r in db.execute('SELECT body FROM reference WHERE key=? ORDER BY body LIMIT ?', (key,cap+1))]
        else:rows=sorted(set(self._rows.get(key,())))[:cap+1]
        return [_validate(json.loads(r)) for r in rows[:cap]],len(rows)>cap


def _document(row, text, projection):
    digest=sha256(_canonical(row).encode()).hexdigest()
    return {'id':f"{PREFIX}{row['provider']}:{row['key']}:{projection}:{digest}:{row['url']}", 'text':text}


def _prior_sources(engine):
    """Use the journal, including withdrawn/replaced records, to prevent a
    background lookup from silently reinstating an already reviewed revision.
    """
    prior=set()
    def take(record):
        source=record.get('external_source',{}).get('document','')
        if source.startswith(PREFIX):prior.add(source)
    for op,payload in engine.db.execute("SELECT op,payload FROM episode_log WHERE op IN ('append','source_knowledge','replace')"):
        value=json.loads(payload)
        for row in value if op=='append' else value['definitions']+value['records'] if op=='source_knowledge' else [value['record']]:take(row)
    return prior


def _unknown_spans(reader, report):
    """Exact, source-addressed fallback requests only, including failed clauses.

    This does not infer a POS, type, sense, or existence from spelling.
    Known forms and language markers are excluded; no stemming guesses.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    from .external_learning import grounded
    w=reader.base
    known=set(w.forms)|ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|{'not','never'}
    for table in ('kinds','properties','modifiers','modal_forms','numbers','plurals','gerunds','discourse_adverbs','surface_paradigms','predicate_modifiers','contractions','nominal_modifiers','relative_temporal_adverbs','discourse_prefixes'):
        known.update(w.seed.get(table,{}))
    for unit in report['units']:
        if not unit['gaps'] and any(a.get('provider')=='native_graph' and not a.get('scope_open') for a in unit['alternatives']):continue
        for match in re.finditer(r"[^\W\d_]+(?:[-'][^\W\d_]+)*",unit['text']):
            text=match.group();key=text.casefold()
            if key in known or not _word(key) or len(key)<2 or grounded(w,Ref(key,'kind')):continue
            yield {'kind':'unknown_span','surface':key,'sources':[{'unit':unit['index'],'text':unit['text'],'span':[match.start(),match.end()],'surface':text,'meaning':None,'asserted':False}], 'question':f'What does {key} mean here?'}


def _project(key, rows, needs, world):
    """Small, explicitly typed compiler. Unknown external predicates stay open.

    No fallback to string similarity or a guessed sense. Category admission
    requires coverage of all reported noun senses AND a native category need.
    End possession is a *partial*, sense-specific hypothesis, never a lexical
    equivalence or an executable action contract.
    """
    if not rows:
        yield 'lookup_miss',None,None
        return
    forms=[r for r in rows if r['provider']=='wiktionary']
    candidates=[r for r in forms if r['relation']=='past_form']
    actions=any(n['kind']=='action' for n in needs)
    if candidates:
        if (len({r['base'] for r in candidates})!=1 or any(r.get('coverage')!='all_verb_analyses' for r in candidates) or
            any(r['relation']!='past_form' and not (r.get('form')=='past_participle' and r.get('lemma') in {c['base'] for c in candidates}) and (r.get('pos') in {'verb','unresolved'} or not actions) for r in forms)):
            yield 'held_form_ambiguity',None,None
        else:
            r=min(candidates,key=_canonical)
            if key==r['base'] or ' ' in key or ' ' in r['base']:
                yield 'held_form_shape',None,None
            else:yield 'past_form',r,_document(r,f"{key} is the past tense of {r['base']}.",'past_form')
    nouns=[r for r in rows if r['provider']=='wordnet']
    if nouns:
        edges=[r for r in nouns if r['relation']=='taxonomy']
        parents={r['parent'] for r in edges}
        if (len(edges)!=len(nouns) or len(parents)!=1 or any(r.get('coverage')!='all_noun_senses' for r in edges)):
            yield 'held_taxonomy_sense',None,None
        elif not any(n['kind']=='category' for n in needs):yield 'held_category_role',None,None
        elif not next(iter(parents)) in world.seed['kinds']:yield 'held_unaligned_native_type',None,None
        else:
            r=min(edges,key=_canonical);parent=r['parent']
            # Use explicit universal construction; validator independently
            # checks source subject, role requirements, contradiction and cycles.
            text=f"{key} are {r['parent_plural']}." if 'parent_plural' in r else f'{key} is {"an" if parent[0] in "aeiou" else "a"} {parent}.'
            yield 'taxonomy',r,_document(r,text,'taxonomy')
    for r in rows:
        if r['provider']!='verbnet':continue
        predicates=set(r.get('predicates',())) if isinstance(r.get('predicates'),list) and all(isinstance(p,str) for p in r['predicates']) else set()
        end=('has_possession(end(E),Agent,Theme)' in predicates or
             {'path_rel(end(E),Goal,Theme,ch_of_poss,prep)','equals(Agent,Goal)'}<=predicates)
        if (r['relation']!='verb_frame' or r.get('syntax')!=['Agent','V','Theme'] or r.get('role_alignment')!={'Agent':'person','Theme':'physical'} or not end or any(p.startswith(('not(', 'neg(')) for p in predicates) or
            not key.isalpha()):
            yield 'held_unaligned_predicate',None,None;continue
        if not actions:yield 'held_action_role',None,None;continue
        # Person and physical are deliberately narrower native types than the
        # external roles. Do not add Object as a universal ancestor of containers.
        # Use the existing regular form helper, never hard-code verb endings.
        from .acquisition import regular_forms
        finite=regular_forms(key)[1][0]
        yield 'partial_end_possession',r,_document(r,f'If a person {finite} a physical, the person has the physical.','partial_end_possession')
    if not candidates and not nouns and not any(r['provider']=='verbnet' for r in rows):
        yield 'held_uncompiled_gloss',None,None


def learn(reader, library, *, max_lookups=32, max_candidates=64, max_rounds=6):
    """Bounded autonomous reference cycle; native admissions and replay only.

    Query methods remain read-only. No private reading becomes a general fact.
    Retain unresolved records and explicit reasons in the cycle receipt.
    """
    from .external_learning import acquire_support
    from .grounding import digest
    e=reader._engine
    if e is None:raise Gap('continuous_learning_requires_engine')
    if any(type(v) is not int or not 0<=v<=bound for v,bound in ((max_lookups,128),(max_candidates,256),(max_rounds,32))):raise Gap('invalid_reference_budget')
    if not isinstance(library,ReferenceLibrary):raise Gap('invalid_reference_library')
    prior=_prior_sources(e);attempted=set();cache={};receipts=[];decisions=[];remaining=max_candidates;rounds=max_rounds
    def collect():
        report=reader.inspect();needs=reader._learning_targets(report)
        by=defaultdict(list)
        for n in needs:by[n['surface'].casefold()].append(n)
        for n in _unknown_spans(reader,report):
            if n['surface'] not in by or all(x['kind']=='unknown_span' for x in by[n['surface']]):by[n['surface']].append(n)
        # Prior learned forms can expose the underlying interaction without
        # equating it with any particular sense.
        paradigms=e.w.seed.get('surface_paradigms',{})
        for key,ns in list(by.items()):
            if key in paradigms and any(n['kind'] in {'action','unknown_span'} for n in ns):
                base=paradigms[key]['base']
                by[base].extend({**n,'surface':base,'kind':'action','form_dependency':key} for n in ns)
        # A form admitted earlier can disappear from lexical gaps although its
        # base action is still unresolved. Address exact occurrences too.
        for u in report['units']:
            for m in re.finditer(r'[^\W\d_]+',u['text']):
                key=m.group().casefold();row=paradigms.get(key)
                if row and row['base'] not in e.w.forms:
                    by[row['base']].append({'kind':'action','surface':row['base'],'sources':[{'unit':u['index'],'span':[m.start(),m.end()],'text':u['text'],'meaning':None,'asserted':False}],'form_dependency':key})
        return by
    def lookup(key):
        if key not in cache:
            if len(cache)>=max_lookups:return None
            try:cache[key]=library.lookup(key)
            except (Gap,OSError,sqlite3.Error,ValueError) as exc:
                cache[key]=([],True);decisions.append({'key':key,'status':'reference_unavailable','reason':str(exc)})
        return cache[key]
    # Morphology first; subsequent stages use the re-decoded native context.
    # Reserve lookup capacity for bases exposed by newly learned forms.
    for stage in ('past_form','taxonomy','partial_end_possession'):
        if not rounds or not remaining:break
        by=collect();docs=[];targets=[];hints=set();topics=set()
        # Explicit dictionary form metadata can retrieve a base interaction;
        # it is not an asserted alias. Never derive a base from edit distance.
        for key,needs in list(by.items()):
            if not any(n['kind']=='action' for n in needs):continue
            hit=lookup(key)
            if hit is None:continue
            rows,truncated=hit
            lemmas={r['lemma'] for r in rows if r.get('pos')=='verb' and 'lemma' in r}
            if not truncated and len(lemmas)==1 and not any(r['provider']=='wiktionary' and r.get('pos')=='verb' and r.get('lemma') not in lemmas for r in rows):
                base=next(iter(lemmas));by[base].extend({**n,'surface':base,'form_dependency':key} for n in needs if n['kind']=='action')
        for key,needs in by.items():
            if stage=='past_form' and all(n['kind']=='unknown_span' for n in needs) and key not in cache and len(cache)>=max(0,max_lookups-4):continue
            hit=lookup(key)
            if hit is None:continue
            rows,truncated=hit
            if truncated:
                if stage=='past_form':decisions.append({'key':key,'status':'held_lookup_truncated'})
                continue
            for status,row,doc in _project(key,rows,needs,e.w):
                if doc is None:
                    tag=(key,status)
                    if tag not in attempted:decisions.append({'key':key,'status':status,'records':rows});attempted.add(tag)
                    continue
                if status!=stage or doc['id'] in attempted:continue
                attempted.add(doc['id']);decision={'key':key,'status':'candidate','projection':status,'record':row,'document':doc,'needs':needs}
                decisions.append(decision)
                if doc['id'] in prior:decision['status']='already_reviewed_revision';continue
                if len(docs)>=min(32,remaining):decision['status']='held_candidate_budget';continue
                if status=='past_form':hints.add(key)
                elif status=='taxonomy':
                    actual=[n for n in needs if n['kind']=='category'];topics.add(key)
                    for n in actual:
                        targets.append({'kind':'category','id':digest(['reference_category',key]),'subject':n['subject'],'requirements':n['requirements'],'targets':n['sources'],'question':n['question']})
                else:
                    hints.add(key);hints.update(n['form_dependency'] for n in needs if 'form_dependency' in n)
                docs.append(doc)
        if not docs:continue
        try:
            receipt=acquire_support(e,docs,topics=sorted(topics)[:32],max_rounds=min(rounds,2),max_candidates=remaining,document_targets=targets,action_hints=hints)
        except Gap as exc:
            if str(exc) in {'stale_session_reopen','replay_pending'}:raise
            receipts.append({'stage':stage,'error':str(exc),'detail':exc.detail});break
        remaining=receipt['remaining_candidates'];rounds-=receipt['rounds_used'];receipts.append({'stage':stage,'acquisition':receipt})
        admitted=_prior_sources(e)-prior;prior.update(admitted)
        for decision in decisions:
            if decision['status']=='candidate' and decision['projection']==stage:decision['status']='native_admitted' if decision['document']['id'] in admitted else 'native_not_admitted'
    historical=_prior_sources(e)
    for decision in decisions:
        if decision['status']=='candidate':decision['status']='native_admitted' if decision['document']['id'] in historical else 'native_not_admitted'
    from collections import Counter
    assessments={provider:dict(Counter(d['status'] for d in decisions if d.get('record',{}).get('provider')==provider or any(r.get('provider')==provider for r in d.get('records',[])))) for provider in sorted(PROVIDERS)}
    open_requests=collect()
    return {'provider_assessments':assessments,'lookups':len(cache),'lookup_limit':max_lookups,'unqueried_needs':sorted(set(open_requests)-set(cache)),
            'open_requests':[{'key':key,'needs':needs} for key,needs in open_requests.items()],
            'remaining_candidates':remaining,'remaining_rounds':rounds,'decisions':decisions,'stages':receipts,
            'certifies_truth':False,'authorizes_action':False,'source_policy':'approved_local_reference_only'}
