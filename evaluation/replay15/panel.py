# Pre-execution answer keys. True/False require positive/negative warrant.
# None = insufficient evidence. Lists contain acceptable renderings.
cases=[]
def add(group, story, *items):
    assert len(items)==8
    cases.append(dict(group=group, story=story, items=list(zip(items[::2],items[1::2]))))
add('literal','Ada carried a drum. Kofi carried a basket.',
    'Who carried the drum?', 'Ada','What did Kofi carry?', 'basket','Did Ada carry a drum?',True,'Who carried the basket?','Kofi')
add('literal','Ben put a shell in a box. Eva put a coin in a cup.',
    'Where is the shell?', ['box','in box'],'What did Eva put in the cup?', 'coin','Who put the coin in the cup?','Eva','Did Ben put a shell in a box?',True)
add('identity','Mia put a red ball in a bag. Leo put a blue ball in a box.',
    'Where is the red ball?', ['bag','in bag'],'Where is the blue ball?', ['box','in box'],'Who put the blue ball in the box?', 'Leo','Where is the ball?',None)
add('identity','Ada had a green cup. Obi had a red cup. Obi put his cup on the table.',
    'Who had a red cup?','Obi','What color was Ada’s cup?','green','Where is the red cup now?',['table','on table'],'Who put the red cup on the table?','Obi')
add('reference','Bola was a girl. Musa was a boy. Bola found a key. She gave it to Musa. He put it in a drawer.',
    'Who found the key?','Bola','What did Bola give to Musa?','key','Who put the key in the drawer?','Musa','Where is the key now?',['drawer','in drawer'])
add('reference','Nia was a girl. Eli was a boy. Nia gave Eli a book. He read it.',
    'Who received the book?','Eli','Who read the book?','Eli','What did Eli read?','book','Who gave Eli the book?','Nia')
add('time','Lila put the kite in the box. Lila moved the kite to the shelf. Lila moved the kite to the bed.',
    'Where is the kite now?',['bed','on bed'],'Where was the kite at first?',['box','in box'],'Where was the kite just before Lila moved it to the bed?',['shelf','on shelf'],'Is the kite still in the box?',False)
add('time','In the morning the ball was red. At lunch Ada painted the ball blue. In the evening Ada painted the ball green.',
    'What color was the ball before lunch?','red','What color was the ball at the end?','green','What color was the ball just before the evening?','blue','Is the ball red now?',False)
add('containment','Eva put a shell in a bag. Eva put the bag in a box. Eva carried the box to the garden.',
    'What did Eva put in the bag?','shell','Where is the box now?',['garden','in garden'],'Is the shell inside the box?',True,'Is the shell in the garden?',True)
add('containment','Obi put a key in a cup. Obi moved the cup to the table. Obi took the key out of the cup and put it in a drawer.',
    'Where is the key now?',['drawer','in drawer'],'Is the key still in the cup?',False,'Where is the cup now?',['table','on table'],'What did Obi put in the drawer?','key')
add('quantity','Ada had five apples. Ada gave two apples to Ben.',
    'How many apples did Ada have at first?',5,'How many apples did Ada give to Ben?',2,'How many apples does Ada have left?',3,'How many apples did Ben receive?',2)
add('quantity','Mia had four shells. She gave one of them to Leo.',
    'How many shells did Mia have at first?',4,'How many shells did Mia give to Leo?',1,'How many shells does Mia have now?',3,'Who received a shell?','Leo')
add('polarity','Mia did not open the door. Leo opened the window.',
    'Did Mia open the door?',False,'Did Leo open the window?',True,'Did Leo open the door?',None,'Who opened the window?','Leo')
add('polarity','Kofi wanted to eat the cake. Kofi did not eat the cake. Ada ate the cake.',
    'Did Kofi eat the cake?',False,'Did Ada eat the cake?',True,'Who ate the cake?','Ada','Did Kofi want to eat the cake?',True)
add('belief','Ben thought the coin was in the cup. The coin was in the box.',
    'Where did Ben think the coin was?',['cup','in cup'],'Where is the coin really?',['box','in box'],'Is the coin in the cup?',False,'Did Ben think the coin was in the cup?',True)
add('belief','Mia put a shell in a basket. Mia went into the garden. Leo moved the shell to a drawer. Mia did not see Leo move it.',
    'Who moved the shell?','Leo','Where is the shell now?',['drawer','in drawer'],'Did Mia see Leo move the shell?',False,'Where did Mia put the shell?',['basket','in basket'])
add('cause','Ada opened the umbrella because it was raining. The rain stopped. Ada closed the umbrella.',
    'Who opened the umbrella?','Ada','Why did Ada open the umbrella?',['rain','it was raining','raining','because it was raining','because of rain'],'Who closed the umbrella?','Ada','Is the umbrella open now?',False)
add('cause','Leo wanted a book. Leo climbed onto a chair to reach the book. Leo took the book.',
    'What did Leo want?','book','Why did Leo climb onto the chair?',['to reach book','reach book','to get book','get book','he wanted book','Leo wanted book'],'What did Leo climb onto?','chair','What did Leo take?','book')
add('learning','A mip was a small bag for carrying shells. Sola carried shells with the mip. Sola put the mip in a box.',
    'What kind of thing was a mip?',['small bag','bag'],'What was the mip used for?',['carry shells','carrying shells'],'Who used the mip?','Sola','What could Ben use to carry shells?','mip')
add('learning','Ada nalled a cup to Ben. After that Ben had the cup and Ada did not. Mia nalled a ball to Leo. After that Leo had the ball and Mia did not. Today Kofi nalled a shell to Eva.',
    'Who had the shell after Kofi nalled it?','Eva','Did Kofi still have the shell after he nalled it?',False,'Who received the ball?','Leo','What did Kofi no longer have?','shell')
