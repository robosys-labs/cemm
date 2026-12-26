"""Post-run isolation probes. Vary the story or the question separately."""
from run import Sapiens,Path,save,snapshot,asdict
stories=Path(__file__).resolve().parents[1].joinpath('prose_15_panel.txt').read_text().splitlines()[::5]
pairs=[
 (1,'Nina went to the beach.','Where did Nina go?'),
 (2,'Theo filled a bowl.','What did Theo fill with water?','What did Theo fill?'),
 (3,'Dad looked under the sofa and found the shoes there.','Who found the shoes?'),
 (4,'Jude was hungry. He made a sandwich.','What did Jude make?'),
 (5,'Finn lent a pencil to Grace.','What did Finn lend Grace?','What did Finn lend to Grace?'),
 (6,'A little mouse lived in a hole.','Where did the mouse live?'),
 (7,'Jo left a yellow hat on a bench.','Where did Jo leave the hat?'),
 (8,'Malik waited at the station with his mother.','Where did Malik wait?')]
rows=[]
for i,control,*questions in pairs:
    for version,s in [('full',stories[i-1].split('|')[1]),('simplified',control)]:
        c=Sapiens().read(s,source='story')
        row=dict(id=i,version=version,story=s,answers=[],**snapshot(c))
        for q in questions:
            d=c.decide(q)
            row['answers'].append(dict(q=q,d=asdict(d)))
            print(i,version,q,d.status,d.value)
        rows.append(row)
save('isolate.json',rows)
