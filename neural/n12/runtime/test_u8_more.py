import unittest
from test_u8 import Reading as Base
del Base
import test_u8
class Composition(unittest.TestCase):
    def test_choice_requires_name(self):
        self.read('Anna Lee was born in 1950. Kira Reed was born in 1980.')
        self.check('Is Anna Lee or Kira Reed older?','Anna Lee',[1,2])
        self.check('Was Anna Lee or Kira Reed born later?','Kira Reed',[1,2])
    def test_source_subsequence(self):
        self.read('Nicola Jane Hart Shaw (born 1966) is a teacher.','Tom Ash (born 1998) is an artist.')
        d=self.check('Who was born first, Nicola Hart or Tom Ash?','Nicola Hart',[1,2])
        self.assertIn('Nicola Jane Hart Shaw',str(d['candidates'][0]['inputs']))
        self.assertIn('name',d['candidates'][0]['assumption'])
    def test_competing_full_names(self):
        self.read('Ren D West (born 1948) is a singer. Ren B West (born 1954) is a writer. Tom Mayne (born 1950) is a pilot.')
        self.assertNotEqual(self.query('Who was born first, Ren West or Tom Mayne?').status,'guess')
    def test_lifetime(self):
        self.read('Tess White (May 3, 1900 – March 2, 1969) was a teacher. Ben Ash (July 1, 1910 – May 1, 1995) was a banker.')
        self.check('Who was older when they died, Tess White or Ben Ash?','Ben Ash',[1,2])
    def test_nominal_year(self):
        self.read('Blue is a 1981 play. Green is a 1992 play.')
        self.check('Which play is older, Blue or Green?','Blue',[1,2])
        self.assertNotEqual(self.query('Who was born earlier, Blue or Green?').status,'guess')
    def test_missing_frame_leaves_candidate(self):
        self.read('Ava Tate was born in 1970. She won the dance competition.')
        a=self.query('When was the winner of the dance competition born?')
        self.assertNotEqual((a.details or {}).get('operation'),'participant date')
    def test_explicit_named_denial(self):
        self.read('Amy Bell directed Tide. Amy Bell did not direct Tide. Amy Bell was born in 1960.')
        self.assertNotEqual(self.query('In what year was the director of Tide born?').status,'guess')
    def test_dependent_actor(self):
        self.read('Maya Stone starred in The Harbour.','The Harbour is a play written by Bai Wen.')
        self.check('Maya Stone starred in The Harbour, written by whom?','Bai Wen',[1,2])
        self.m.withdraw(1,'document')
        a=self.query('Maya Stone starred in The Harbour, written by whom?')
        self.assertNotEqual((a.details or {}).get('operation'),'linked participant')
    def test_name_ambiguity(self):
        self.read('Owen Lee designed Crest. Owen Lee designed Vista. Crest was painted by Lan Lee. Vista was painted by Kat Joon.')
        a=self.query('Who painted the work designed by Owen Lee?')
        self.assertEqual(a.status,'clarify')
        self.assertEqual({c['text'] for c in a.details['candidates']},{'Lan Lee','Kat Joon'})
    def test_two_events(self):
        self.read('Jade wrote Mist. Iris revised Mist.')
        self.check('Who revised the manuscript written by Jade?','Iris',[1,2])
        self.m.retain('Jade did not write Mist.')
        self.assertNotEqual(self.query('Who revised the manuscript written by Jade?').status,'guess')
    def test_conflicting_or(self):
        self.read('Tia printed a pamphlet. Vera printed Core or Dale.')
        self.assertNotEqual(self.query('What kind of thing is Core?').status,'guess')
    setUp=test_u8.Reading.setUp
    read=test_u8.Reading.read
    query=test_u8.Reading.query
    check=test_u8.Reading.check
    def test_shared_head(self):
        self.read('Gaya is an artist and a dancer. Lia is a dancer.')
        self.check('What profession do Gaya and Lia have in common?','dancer',[1,2])
    def test_shared_verb(self):
        self.read('Piper was painted by Lan Sun. Ken was painted by Lan Sun.')
        self.check('Who painted both Piper and Ken?','Lan Sun',[1,2])
        self.read('Lan Sun did not paint Ken.')
        self.assertNotEqual(self.query('Who painted both Piper and Ken?').status,'guess')
    def test_no_collapse(self):
        self.read('Ari was written by Lan Sun. Lan Sun is a pilot. Lan Sun is a poet.')
        a=self.query('What is the profession of the writer of Ari?')
        self.assertEqual(a.status,'clarify')
        self.assertEqual({c['text'] for c in a.details['candidates']},{'pilot','poet'})
    def test_list_ellipsis(self):
        self.read('Del is a dancer, artist and writer. Jay is a writer and producer.')
        self.check('Are Del and Jay both writers?','yes',[1,2])
        self.assertNotEqual(self.query('Are Del and Jay both artists?').status,'guess')
    def test_disjunction(self):
        self.read('Vera is a painter or a writer. Vera designed Luma. Lina designed Taro.')
        self.assertNotEqual(self.query('What kind of thing is Lina?').status,'guess')
    def test_negated_passive(self):
        self.read('Rio is a play written by Sue. Rio was not written by Sue. Sue wrote Alma.')
        self.assertNotEqual(self.query('What kind of thing is Alma?').status,'guess')
    def test_restrict_date(self):
        self.read('Echo is a tower that was completed in 1981. Dove was completed in 1980.')
        self.check('Which was completed earlier, Echo or Dove?','Dove',[1,2])
    def test_no_comparison_from_bare_range(self):
        self.read('Signal (1800–1810) was a journal. Flow (1900–1910) was a journal.')
        self.assertNotEqual(self.query('Who was born first, Signal or Flow?').status,'guess')
    def test_direct_and_hypothetical(self):
        self.read('Aria designed a tunnel. Nila designed Gray. Gray is a fortress.')
        a=self.check('What kind of thing is Gray?','fortress',[3])
        self.assertIn('tunnel',str(a['alternatives']))
    def test_safety(self):
        for text in ['Ari is a supposed painter.', 'Ari is a former painter.', 'Ari is a fake painter.']:
            self.m=test_u8.Machine()
            self.read(text,'Sun is a painter.')
            self.assertNotEqual(self.query('Are Sun and Ari both painters?').status,'guess')
    def test_yes_no_event(self):
        self.read('Tara is a poem written by Kai. Ria is a song written by Kai.')
        self.check('Were Tara and Ria written by the same person?','yes',[1,2])
    def test_scope(self):
        self.read('Milo was born in 1976.',scope='private')
        self.read('Lane was born in 1999.')
        self.assertNotEqual(self.query('Who was born earlier, Milo or Lane?').status,'guess')
    def test_order_denied(self):
        self.read('Jill was born in 1981. Robin was born in 1985. Jill was not born in 1981.')
        self.assertNotEqual(self.query('Who was born first, Jill or Robin?').status,'guess')

