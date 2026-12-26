import unittest
from cemm_sapiens import Sapiens

class Recovery(unittest.TestCase):
    def check(self,m,q,val,**cut):
        d=m.decide(q,**cut)
        self.assertEqual(d.value,val,q)
        if val is not None:self.assertTrue(m.verify(q,d,**cut),q)
        return d

    def test_delayed_reference_without_free_hole(self):
        m=Sapiens().read('Erin Bailey carried a basket.')
        d=self.check(m,'What did Erin carry?','basket')
        self.assertEqual(d.route,'deferred')
        self.assertEqual(d.program[0][0][0],'denotes')
        q='What did Erin Green carry?'
        self.check(m,q,None)
        self.assertEqual(m.diagnose(q)['paths']['deferred'][0]['stage'],'missing reference')
        self.check(m,'Who carried the blue basket?',None)
        m.read('Erin Green carried a ball.')
        self.check(m,q,'ball')
        self.check(m,'What did Erin carry?',None)

    def test_constituent_preserves_prefix_and_suffix(self):
        m=Sapiens().read('The ship was renamed after Kris Hale.',source='archive')
        q='Who was the ship renamed after?'
        d=self.check(m,q,'Kris Hale')
        self.assertEqual(d.route,'native')
        self.assertEqual(m.diagnose(q)['paths']['native'][0]['stage'],'binding')
        self.check(m,'Who was the old ship renamed after?',None)
        m.retract('archive')
        self.assertFalse(m.verify(q,d))
        self.check(m,q,None)
        self.check(Sapiens().read('The ship was not renamed after Kris Hale.'),q,None)

    def test_multiple_marked_amounts(self):
        m=Sapiens().read('Tina took two apples from John. Tina took a further eight apples from Dan and one apple from Sue.')
        for person,value in [('John',2),('Dan',8),('Sue',1),('Max',None)]:
            self.check(m,f'How many apples did Tina take from {person}?',value)
        self.check(m,'How many pears did Tina take from Dan?',None)
        self.check(m,'How many apples did Tina take?',None)

    def test_parallel_agents_do_not_collapse(self):
        m=Sapiens().read('Nora carried the kite. Don carried the ball. He went to the park. She went to the school.')
        q='Who went to the park?'
        self.assertEqual(set(self.check(m,q,None).alternatives),{'Don','Nora'})
        m.teach_pronoun('Nora','she',source='person1').teach_pronoun('Don','he',source='person2')
        self.check(m,q,'Don')
        self.check(m,'Where did the one who carried the kite go?','school')
        m.retract('person1').retract('person2')
        self.check(m,q,None)

    def test_attitudes_distinguished_by_parent(self):
        m=Sapiens().read('Mira wanted to paint a boat. Mira planned to paint a ship.')
        self.check(m,'What did Mira want to paint?','boat')
        self.check(m,'What did Mira plan to paint?','ship')
        self.check(m,'What did Mira paint?',None)
        self.check(m,'What did Mira hope to paint?',None)
        m.read('Mira liked to paint a tree.')
        self.check(m,'What did Mira like to paint?','tree')
        self.check(m,'What did Mira paint?',None)

    def test_queue_order_and_temporal_quantity(self):
        m=Sapiens().read('Ana had six pears. Leo had one pear. Ana gave three pears to Leo.')
        self.check(m,'How many pears did Ana have before Ana gave the pears to Leo?',6)
        d=self.check(m,'How many pears did Leo have after Ana gave the pears to Leo?',4)
        self.assertTrue({'r2','r3'}<=set(d.evidence))
        self.check(m,'How many pears did Leo have after Ana gave the pears to Sol?',None)
        m.withdraw(3)
        self.check(m,'How many pears did Leo have after Ana gave the pears to Leo?',None)

    def test_apposition_and_scoped_time(self):
        m=Sapiens().read('There was a green dog named Toby.')
        self.check(m,'What color was Toby?','green')
        self.check(m,'What is the green dog\'s name?','Toby')
        self.check(Sapiens().read('The festival began (2,300 years ago).'),'When did the festival begin?','2,300 years ago')

    def test_nested_indirect_object(self):
        m=Sapiens().read('Rita went to the station. Louis went to the pond. Anne lent the drum to Louis. Anne lent the bell to Rita.')
        q='What did Anne lend to the one who went to the station?'
        self.assertTrue({'r1','r4'}<=set(self.check(m,q,'bell').evidence))
        m.withdraw(1)
        self.check(m,q,None)

    def test_intersection_and_missing_conjunct(self):
        m=Sapiens().read('Toni and Mary went to the park. Mary carried a book. Toni carried a purse.')
        self.check(m,'Who went to the park and carried the book?','Mary')
        self.check(m,'Who went to the park and carried the purse?','Toni')
        self.check(m,'Who went to the park and carried the fan?',None)
        self.check(m,'Who went to the shop and carried the book?',None)

    def test_condition_elsewhere_does_not_block_a_report(self):
        m=Sapiens().read('When the sky darkens, Nora takes a nap. The ship was renamed after Phil Ward.')
        d=self.check(m,'Who was the ship renamed after?','Phil Ward')
        self.assertIn('r2',d.evidence)
        self.check(m,'What did Nora take?',None)

    def test_property_and_bearer_are_distinct(self):
        for verb in ('painted','dyed'):
            m=Sapiens().read(f'Tia {verb} the heavy cloth.')
            self.check(m,'What color did Tia '+('paint' if verb=='painted' else 'dye')+' the cloth?',None)
        m=Sapiens().read('Tia painted the fence blue.')
        self.check(m,'What color did Tia paint the fence?','blue')
        self.check(m,'What color did Sam paint the fence?',None)
        self.check(m,'What color is the fence?','blue')

    def test_ground_and_spatial_relation(self):
        m=Sapiens().read('The toy is under the box.')
        self.check(m,'Is the toy on the box?',None)
        self.check(m,'Is the toy under the box?',True)
        self.check(m,'Where is the toy?','under box')
        self.check(m,'What is on the box?',None)
        self.check(m,'What is under the box?','toy')
        m.read('The toy is on the box.')
        self.check(m,'Is the toy under the box?',None)
        self.check(m,'Is the toy on the box?',True)

    def test_time_preposition(self):
        for prep in ('before','after'):
            m=Sapiens().read(f'Both tasks were finished {prep} dinner.')
            self.check(m,'When were both tasks finished?',prep+' dinner')

    def test_transfer_inverse_and_nominal_cut(self):
        m=Sapiens().read('Grace had ten figs. Grace gave four figs to Juan. Grace ate two figs.')
        self.check(m,'How many figs did Juan get from Grace?',4)
        self.check(m,'How many figs did Grace have left after the gift?',6)
        self.check(m,'How many figs did Grace get from Juan?',None)
        self.check(m,'How many figs did Grace have after the loan?',None)

    def test_partial_order_and_cycle(self):
        reports=['Omar finished ahead of Stan.', 'Zoe finished ahead of Omar.']
        for pair in (reports,list(reversed(reports))):
            m=Sapiens().read(' '.join(pair))
            self.check(m,'Who finished first?','Zoe')
            self.check(m,'Who finished second?','Omar')
            self.check(m,'Who finished last?','Stan')
            m.read('Stan finished ahead of Zoe.')
            self.check(m,'Who finished first?',None)
        m=Sapiens().read('Jade finished ahead of Ezra. Max finished ahead of Ezra.')
        self.check(m,'Who finished first?',None)
        self.check(m,'Who finished last?','Ezra')

    def test_ellipsis_is_not_a_named_actor(self):
        m=Sapiens().read('The other threw a stone.')
        self.check(m,'Who threw a stone?',None)
        m=Sapiens().read('A tag meant the item was ready.')
        self.check(m,'Which item was ready?',None)

    def test_identity_continuity_across_mention_forms(self):
        # One referent under plural, singular, possessive-compound
        # and sequential mention forms stays one entity: the found
        # hen is a kept hen, the coat's owner is the woman who kept
        # the coins, and a later loan recipient follows the earlier.
        m=Sapiens().read(
            "Greta kept six brown hens behind her house. "
            "Every morning she collected their eggs. "
            "One hen ran away to the neighbor's yard. "
            "Greta found the hen beside the well.")
        self.check(m,'Whose yard did the hen run away to?','neighbor')
        self.check(m,"Where did the hen run away to?","neighbor's yard")
        self.check(m,'Where did Greta find the runaway hen?','beside well')
        coat=Sapiens().read(
            "Greta's blue coat had three deep pockets. "
            "In the left pocket lay a brass key. "
            "In the right pocket she kept coins. "
            "The middle pocket held a folded map.")
        self.check(coat,'What did Greta keep in the right pocket?','coins')
        tools=Sapiens().read(
            'Tomas lent his hammer to old Stefan. '
            'Stefan returned the hammer the next day. '
            'Tomas then lent the hammer to his daughter Ilse. '
            'Ilse hung the hammer on the shed wall.')
        d=tools.decide('Who did Tomas lend the hammer to after Stefan?')
        self.assertEqual(d.status,'supported')
        self.assertIn('Ilse',d.value)
        neg=Sapiens().read(
            'Sara did not take the train to the city. '
            'She took the bus instead. '
            'The bus arrived at the station at eight. '
            'Her cousin Dmitri met her at the station.')
        self.check(neg,'Who met Sara at the station?','Dmitri')
        self.check(neg,'Where did Dmitri meet Sara?','station')
        self.check(neg,'Did Sara take the train?',False)

    def test_remainder_paraphrase_partitive_and_purpose(self):
        # Remainder quantities compose the witnessed ledger (initial
        # measured stock minus later measured outflows), grounded in
        # the stay occurrence itself.
        m=Sapiens().read(
            'Marta bought four candles at the market. '
            'She put two candles in the kitchen drawer. '
            'She gave one candle to her brother Tomas. '
            'The last candle stayed in her bag.')
        self.check(m,"How many candles stayed in Marta's bag?",1)
        rolls=Sapiens().read(
            'The baker baked nine rolls in the morning. '
            'He sold three rolls before noon. '
            'His apprentice carried two rolls to the cafe. '
            'The rest stayed on the wooden shelf.')
        self.check(rolls,'How many rolls stayed on the shelf?',4)
        jars=Sapiens().read(
            'Henry packed twelve empty jars into a wooden crate. '
            'He carried the crate to the market stall. '
            'Three jars broke on the road. '
            'Henry sold the unbroken jars to a potter.')
        self.check(jars,'How many unbroken jars were left?',9)
        # A sub-population modifier selects its own stock claim.
        tulips=Sapiens().read(
            'Omar planted six tulip bulbs in the garden. '
            'Three bulbs sprouted in April. '
            'The rabbits ate two of the sprouted tulips. '
            'Omar kept the remaining tulips behind the fence.')
        self.check(tulips,'What ate two of the tulips?','rabbits')
        self.check(tulips,
            'How many of the sprouted tulips remained after the rabbits ate two?',1)
        # Declared-equivalence paraphrase grounds an absent operator.
        travel=Sapiens().read(
            'Sara did not take the train to the city. '
            'She took the bus instead. '
            'The bus arrived at the station at eight. '
            'Her cousin Dmitri met her at the station.')
        self.check(travel,'How did Sara travel?','bus')
        # Purpose control: the taught action's patient survives even
        # when the question mis-heads the embedded predicate.
        dog=Sapiens().read(
            'Felix taught his dog to fetch sticks. '
            'The dog fetched the sticks every morning.')
        self.check(dog,'What did the dog learn to fetch?','sticks')

    def test_fronted_prep_time_question(self):
        # 'In what year was X founded?' must reach the same time
        # request as 'When was X founded?' (fronted prep before wh).
        m=Sapiens().read('The Victoria and Albert Museum was founded in 1852.')
        self.assertEqual(str(m.decide(
            'In what year was the Victoria and Albert Museum founded?').value),'1852')
        self.assertEqual(str(m.decide(
            'When was the Victoria and Albert Museum founded?').value),'1852')

    def test_end_location_through_container_movement(self):
        # 'At the end' location composes through the container's
        # later movement (rabbit in crate, crate carried to barn);
        # the initial placement must not answer an end question.
        m=Sapiens().read(
            'A truck arrived before lunch. Tom put a rabbit in a crate. '
            'The rabbit was white. Tom carried the crate to the barn.')
        self.check(m,'In which building was the rabbit at the end?','barn')
        self.check(m,'Where was the rabbit at the end?','barn')
        self.check(m,'Where is the rabbit?','crate')

    def test_location_inside_description(self):
        m=Sapiens().read('Dan packed a toy in a red box. Dan packed a cup in a blue box. Dan put the red box on a shelf and the blue box on a bench.')
        self.check(m,'What was in the box on the shelf?','toy')
        self.check(m,'What color was the box on the bench?','blue')
        self.check(m,'What color was the box under the bench?',None)
        m.withdraw(3)
        self.check(m,'What was in the box on the shelf?',None)

    def test_final_quantity_and_ownership(self):
        m=Sapiens().read('Ike had eight jars. Ike gave three jars to Hana.')
        self.check(m,'How many jars did Ike have at the end?',5)
        self.check(m,'How many jars did Ike have at the start?',8)
