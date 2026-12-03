"""Reference admissions are native, bounded, persistent and retractable."""
import json
from pathlib import Path
import tempfile
import unittest
from cemm_grounded import Engine, ReferenceLibrary, Gap
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.reference_learning import _project
from cemm_grounded import reference_import

CATALOGUE=Path(__file__).resolve().parents[1]/'evaluation/reference124/catalogue.json'
ROWS=json.loads(CATALOGUE.read_text())

def reader(e,text=None,**options):
    r=ContinuousMeaning(e,situated=True,incremental=True,**options)
    result=r.append(text) if text is not None else None
    return r,result

def admitted(result):
    return {(d['key'],d['projection']) for d in result['reference_learning']['decisions'] if d['status']=='native_admitted'}

class ReferenceLearning(unittest.TestCase):
    def test_default_reference_learning_and_morphology(self):
        with Engine(reference_library=CATALOGUE,diagnostics=False) as e:
            r,a=reader(e,'A child bought a cup.')
            self.assertIn(('bought','past_form'),admitted(a))
            self.assertIn(('buy','partial_end_possession'),admitted(a))
            self.assertEqual(r.converse('What did the child buy?')['status'],'partial_description')
            self.assertEqual(r.ask('Did the child buy a cup?')['status'],'unknown')
            self.assertNotIn(r.converse('Does the child have the cup?')['status'],{'supported','probable'})
            self.assertEqual(e.definitions['bought']['known'],'buy')
            self.assertIn('reference:wiktionary:',e.definitions['bought']['external_source']['document'])
            self.assertNotIn('buy',e.w.forms)
            self.assertEqual(len(e.w.events),0);self.assertEqual(len(e.w.entities),0)

    def test_parse_failure_still_triggers_lookup(self):
        text='It was a little small shop just the right size for Dolls—Lucinda and Jane Doll-cook always bought their groceries at Ginger and Pickles.'
        with Engine(diagnostics=False) as e:
            r,_=reader(e,text);self.assertFalse(r.learning_needs())
        with Engine(reference_library=CATALOGUE,diagnostics=False) as e:
            r,a=reader(e,text);self.assertIn(('bought','past_form'),admitted(a));self.assertEqual(r.text,text)
            d=next(d for d in a['reference_learning']['decisions'] if d.get('projection')=='past_form')
            source=d['needs'][0]['sources'][0];start,end=source['span'];self.assertEqual(source['text'][start:end],'bought')
            self.assertEqual(r.converse('What did Lucinda and Jane Doll-cook buy?')['status'],'unknown')

    def test_taxonomy_all_senses_and_transfer(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'k.sqlite'
            with Engine(db,reference_library=CATALOGUE,diagnostics=False) as e:
                r,a=reader(e,'A plant uses nutrients.',source_id='source')
                self.assertIn(('nutrients','taxonomy'),admitted(a))
                self.assertEqual(r.converse('Are nutrients substances?')['status'],'supported')
                self.assertFalse(e.w.events)
            with Engine(db,diagnostics=False) as e:
                r,_=reader(e,'A person has nutrients.');self.assertEqual(r.converse('Are nutrients substances?')['status'],'supported')
                e.withdraw(1);self.assertEqual(r.converse('Are nutrients substances?')['status'],'unknown')
            with Engine(db,reference_library=CATALOGUE,diagnostics=False) as e:
                r,a=reader(e,'A plant uses nutrients.');self.assertNotIn(('nutrients','taxonomy'),admitted(a))
                self.assertEqual(r.converse('Are nutrients substances?')['status'],'unknown')

    def test_verbnet_native_model_hypothetical_and_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'k.sqlite'
            with Engine(db,reference_library=CATALOGUE,diagnostics=False) as e:
                r,a=reader(e,'A child buys a cup.')
                self.assertIn(('buy','partial_end_possession'),admitted(a))
                self.assertEqual(r.inspect()['consensus']['operation_dependencies'][0]['status'],'partial_operation_reuse')
            with Engine(db,diagnostics=False) as e:
                r,_=reader(e,'A person buys a box.')
                dep=r.inspect()['consensus']['operation_dependencies'][0]
                self.assertEqual(dep['status'],'partial_operation_reuse')
                self.assertTrue(dep['rehearsal']['conditional_relations'])
                self.assertEqual(r.converse('Does the person have the box?')['status'],'unknown')
                r2,_=reader(e,'A person might buy a box.');self.assertNotIn(r2.converse('Does the person have the box?')['status'],{'supported','probable'})
                e.withdraw(1);self.assertNotEqual(r.inspect()['consensus']['operation_dependencies'][0]['status'],'partial_operation_reuse')

    def test_conflicting_forms_rejected(self):
        row=next(r for r in ROWS if r['key']=='bought')
        lib=ReferenceLibrary(records=[row,{**row,'base':'bring','evidence':'Synthetic conflict control'}])
        with Engine(reference_library=lib,diagnostics=False) as e:
            r,a=reader(e,'A child bought a cup.')
            self.assertFalse(e.definitions);self.assertTrue(any(d['status']=='held_form_ambiguity' for d in a['reference_learning']['decisions']))

    def test_incomplete_and_conflicting_taxonomy_not_admitted(self):
        row=next(r for r in ROWS if r['key']=='nutrients')
        for rows in ([{**row,'coverage':'reviewed_single_sense'}],[row,{**row,'parent':'device','parent_plural':'devices','evidence':'Synthetic competing sense'}]):
            with Engine(reference_library=ReferenceLibrary(records=rows),diagnostics=False) as e:
                r,a=reader(e,'A plant uses nutrients.');self.assertFalse(e.records)
                self.assertTrue(any(d['status']=='held_taxonomy_sense' for d in a['reference_learning']['decisions']))

    def test_unaligned_predicate_rejected(self):
        row=next(r for r in ROWS if r['provider']=='verbnet' and r['key']=='buy')
        alias=next(r for r in ROWS if r['key']=='buys' and r.get('lemma'))
        for variant in ({**row,'role_alignment':{}},{**row,'predicates':['contact(during(E),Agent,Theme)']},{**row,'predicates':row['predicates']+['not(has_possession(end(E),Agent,Theme))']}):
            with Engine(reference_library=ReferenceLibrary(records=[alias,variant]),diagnostics=False) as e:
                r,a=reader(e,'A child buys a cup.');self.assertFalse(e.records)
                self.assertTrue(any(d['status']=='held_unaligned_predicate' for d in a['reference_learning']['decisions']))

    def test_withdrawn_form_not_silently_reinstated(self):
        with Engine(reference_library=CATALOGUE,diagnostics=False) as e:
            r,a=reader(e,'A child bought a cup.');e.withdraw_lesson('bought')
            r.append('The cup is blue.');self.assertNotIn('bought',e.definitions)
            self.assertEqual(r.converse('What did the child buy?')['status'],'unknown')
            self.assertTrue(any(d['status']=='already_reviewed_revision' for d in r.last_reference_learning['decisions']))

    def test_opt_out_query_purity_and_budget(self):
        with Engine(reference_library=CATALOGUE,diagnostics=False) as e:
            r,a=reader(e,'A child bought a cup.',reference_learning=False)
            self.assertNotIn('reference_learning',a);self.assertFalse(e.definitions)
            self.assertEqual(r.learn_references(max_lookups=0)['lookups'],0);self.assertFalse(e.definitions)
            r.learn_references();seq=e.seq;records=len(e.records);r.converse('What did the child buy?');r.inspect();r.learning_needs()
            self.assertEqual(e.seq,seq);self.assertEqual(len(e.records),records)

    def test_sqlite_lookup_parity_and_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'index.sqlite';ReferenceLibrary.build(path,ROWS)
            db=ReferenceLibrary(path);memory=ReferenceLibrary(records=ROWS)
            for key in ['bought','buys','nutrients','unknown']:
                self.assertEqual(db.lookup(key),memory.lookup(key))
            self.assertTrue(db.lookup('buys',cap=1)[1])
            with Engine(reference_library=db,diagnostics=False) as e:
                _,a=reader(e,'A child bought a cup.');self.assertIn(('bought','past_form'),admitted(a))

    def test_raw_format_adapters_with_schema_fixtures(self):
        # Synthetic format fixtures are not evidence of full dump coverage.
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);f=p/'dict.jsonl';f.write_text(json.dumps({'word':'bought','lang_code':'en','pos':'verb','senses':[{'tags':['past','form-of'],'form_of':[{'word':'buy'}]},{'tags':['past','participle'],'form_of':[{'word':'buy'}]}]})+'\n')
            rows=list(reference_import.wiktionary(f,release='fixture'));self.assertEqual([r['relation'] for r in rows],['past_form','candidate'])
            self.assertEqual(rows[1]['form'],'past_participle')
            w=p/'wn.xml';w.write_text('<LexicalResource><Lexicon><LexicalEntry><Lemma writtenForm="nutrient" partOfSpeech="n"/><Sense synset="n1"/><Sense synset="n2"/></LexicalEntry><Synset id="n1"><SynsetRelation relType="hypernym" target="n3"/></Synset><Synset id="n2"><SynsetRelation relType="hypernym" target="n3"/></Synset><Synset id="n3"/></Lexicon></LexicalResource>')
            self.assertEqual(list(reference_import.wordnet(w,release='fixture',alignment={'n3':'substance'}))[0]['parent'],'substance')
            self.assertEqual(list(reference_import.wordnet(w,release='fixture',alignment={'n1':'substance'}))[0]['relation'],'candidate')
            v=p/'vn';v.mkdir();(v/'fixture.xml').write_text('<VNCLASS ID="test"><MEMBERS><MEMBER name="buy"/></MEMBERS><FRAMES><FRAME><SYNTAX><NP value="Agent"/><VERB/><NP value="Theme"/></SYNTAX><SEMANTICS><PRED value="has_possession"><ARGS><ARG value="end(E)"/><ARG value="Agent"/><ARG value="Theme"/></ARGS></PRED></SEMANTICS></FRAME></FRAMES></VNCLASS>')
            out=list(reference_import.verbnet(v,release='fixture',alignment={}));self.assertEqual(out[0]['predicates'],['has_possession(end(E),Agent,Theme)']);self.assertNotIn('role_alignment',out[0])
            aligned=list(reference_import.verbnet(v,release='fixture',alignment={out[0]['evidence']:{'Agent':'person','Theme':'physical'}}));self.assertEqual(aligned[0]['role_alignment']['Theme'],'physical')
