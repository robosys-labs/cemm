"""Synthetic scenario. No strings in the engine or question compiler depend on this fixture."""
from engine import Machine
from questions import ask,inspect,describe,label
from language import read
from pathlib import Path
import json

def scene():
    m=Machine()
    for k,kind in [('obi','person'),('ada','person'),('car','vehicle'),('ball','object'),
                   ('house','building'),('lagos','place'),('enugu','place')]:
        m.entity(k,k.title(),kind)
    for text in ['Obi owns the car','Obi owns the house','Obi owns the ball',
                 "Obi's height is 182 cm","Obi's complexion is dark",'Obi is in Lagos']:
        read(m,text,0,source='record',verified=True)
    m.fact('house','location','Enugu',at=0,until=720)
    m.fact('car','location','Lagos',at=0)
    m.fact('ball','location','Lagos',at=0)
    m.fact('car','driver','obi',at=0)
    # Distinct labelled comparisons from earlier episodes, unrelated to the current case.
    for i,same in enumerate([True,False,False,True,False,False]):
        t=-200+30*i
        for hour,city in [(t,'Lagos'),(t+14,'Lagos' if same else 'Enugu')]:
            m.fact('obi','location',city,at=hour,origin='visit-'+str(hour),source='archive',verified=True,meta={'purpose':'training'})
    return m

def story():
    m=scene()
    frames=[]
    def snapshot(at,name,caption,branch=None):
        v=m.view(at,branch=branch)
        nodes=[]
        for k,axes in [('obi',['location','height','complexion']),('car',['owner','location','driver']),
                       ('ball',['owner','custodian','location']),('house',['owner','location'])]:
            facts=[]
            for a in axes:
                ans=v.ask(k,a)
                r=inspect(v,k,a)
                val=r.a.split(' · ')[0] if ans.value else r.a
                facts.append(dict(axis=a.title(),value=val,status=r.status,proof=' '.join(r.trace)))
            nodes.append(dict(id=k,name=label(v,k),facts=facts))
        qs=[]
        for q in ['Did Obi move?', 'Where is Obi?', 'What does Obi own?', 'Who owns the ball?', 'Who holds the ball?',
                  'Where is the car?', 'What is unresolved?']:
            r=ask(m,q,at,branch=branch)
            qs.append(dict(q=q,a=r.a,trace=r.trace,status=r.status))
        if at==14:
            for q in ['Where was Obi 14 hours ago?','According to X, where is Obi?']:
                r=ask(m,q,at,branch=branch)
                if r.a!='Source unresolved':qs.append(dict(q=q,a=r.a,trace=r.trace,status=r.status))
        focus=[('ball','owner'),('ball','custodian'),('ball','owner'),('obi','location'),
               ('obi','location'),('obi','location'),('ball','owner'),('ball','owner'),
               ('obi','location'),('obi','location')][len(frames)]
        s,a=focus
        x=v.ask(s,a)
        if len(frames) in (2,6,7):d=v.match('give')[0]
        elif len(frames)>7:d=v.match('drive')[0]
        else:d=(x.evidence or x.reports or x.last)[0].decision
        event=d.event
        form=event['raw'] or event['op'].title()+' · '+', '.join(map(str,d.roles.values()))
        inputs=' · '.join('#'+str(i) for i in sorted(d.deps))
        tests=', '.join(d.reasons) or inputs
        if any(r.startswith('unsatisfied') for r in d.reasons):tests='Missing payment evidence at h4'
        if d.phase=='reported':tests=str(len({w.e['origin'] for w in x.reports}))+' recorded origins' if len({w.e['origin'] for w in x.reports})>1 else 'One recorded origin'
        if x.status=='stale':tests='Expired by h'+str(x.last[0].end)
        flow=[['Source #'+str(d.id),form],['Proposed operation',event['op']+' · h'+str(event['at'])+' · '+d.phase],
              ['Evidence and checks',tests], [s.title()+' · '+a,inspect(v,s,a).a]]
        if len(frames) in (3,4,5,9):
            transitions=v.change('obi','location')
            roots=transitions.origins
            flow=[['Earlier observation','Obi in Lagos · h0'],
                  ['Later evidence','Enugu · '+str(roots)+' report origin'+('s' if roots>1 else '') if roots else 'No current location'],
                  ['Question','Did Obi move?'],[transitions.status.title(),qs[0]['a']]]
        frames.append(dict(flow=flow,label=name,caption=caption,at=at,asof=m.clock,nodes=nodes,questions=qs))
    snapshot(0,'Initial facts','Three ownership edges point to Obi. The house has a recorded location interval. The other locations are point observations.')
    read(m,'Obi lent the ball to Ada',2,source='record',verified=True)
    snapshot(2,'Loan','Ada has custody. Obi still owns the ball. Neither custody nor ownership establishes anyone’s location.')
    m.give('obi','ball','ada',at=4,guard=['ball','paid','yes'])
    snapshot(4,'Missing receipt','Ownership can change only if the payment premise holds at the transfer hour. The attempted transfer remains open.')
    snapshot(14,'Fourteen hours','The last confirmed location of Obi is historical. The example episode counts provide an estimate only.')
    read(m,'X says Obi is in Enugu',14,origin='note-1')
    read(m,'Y says Obi is in Enugu',14,origin='note-1')
    snapshot(14,'Copied report','Two speakers repeat one report. Obi’s last supported location is the historical sample.')
    read(m,'Z says Obi is in Enugu',14,origin='note-2')
    snapshot(14,'Second origin','A second origin agrees. Corroboration stays separate from verified observation and cannot execute a transfer.')
    pay=m.fact('ball','paid','yes',at=3,until=5,source='audit',verified=True)
    snapshot(14,'Late evidence','The receipt arrived later and was valid at hour 4. Ada now owns the ball. Its ownership survives the receipt’s expiry.')
    m.withdraw(pay,'audit')
    snapshot(14,'Withdrawal','The receipt was withdrawn. Replay restores the prior owner, preserves the loan and leaves the car and house unchanged.')
    m.propose('drive',dict(actor='obi',item='car',to='Enugu'),at=14,branch={'trip':'yes'})
    snapshot(14,'Assume a trip','In this branch, one driving event moves both driver and car. The house and ball do not move. This is a simulation.',{'trip':'yes'})
    snapshot(14,'Base history','Back in the base history the trip is unselected. The reports remain visible and Obi’s current position is unverified.')
    return m,dict(frames=frames)

if __name__=='__main__':
    m,payload=story()
    out=Path('CEMM_U3_Reasoning.html')
    out.write_text(Path('view.html').read_text().replace('__DATA__',json.dumps(payload,ensure_ascii=True).replace('<',r'\u003c')))
    Path('example.json').write_text(m.dump())
    for f in payload['frames']:print(f['label'],*(q['a'] for q in f['questions'][:3]))
