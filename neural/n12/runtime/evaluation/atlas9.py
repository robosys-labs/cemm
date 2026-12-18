"""Render the observed diagnostic cases, without replaying the gold labels as inputs."""
from pathlib import Path
import json
from html import escape as h
def load(file):return json.loads(Path('evidence',file).read_text())['cases']
old=load('trace8.json')
new=load('trace9.json')
cases={
'5a7cd28c554299452d57ba80':('Role reversal','The shared modifier pointed to the wrong participant','The forward and the club share the words Swiss and football. The first locked U9 reader selected an analogy for the club. Turning off analogies left the exact score unchanged.',
'Bind the forward to the subject and the club to the marked argument of plays for. Attach the founding date to the club, with an explicit assumption for the pronoun.',
'After inspection, U9 selects the player using records 4, 1 and 2. Chiasso remains a competing pronoun referent. This correction has no independent holdout credit.','Post-lock'),
'5a7140585542994082a3e6fa':('Entity and containment','The first location wins','The two records were linked through Cedartown. The reader stopped at the town and ranked Polk County third. The person’s given name also differs by one letter between question and prose.',
'Keep the person match conditional. Bind the birthplace, then follow the city’s containment relation until reaching the requested geographic level.',
'The chosen span is linked to the other record and carries the county relation. The person-name variant and the birth relation remain assumptions.','Partial chain'),
'5abf92c45542993fe9a41e07':('Measurement and attachment','Right numbers, wrong roles','The two candidates 75 and 8 belong to different bearings and places. The complete quantity ranked third.',
'Keep each number attached to its own unit, direction and endpoint. The question concerns northwest of Victorville. The larger distance concerns northeast of Los Angeles.',
'The qualified measurement keeps the unit and reference. The connection between the airport and a former base remains conditional on the linked passage.','Conditional'),
'5ab8284d5542990e739ec83f':('Role and time','An available birth date lost to a film date','The reader had already represented a director and a 1972 birth date. Its ranking chose 2005 from a separate sentence.',
'Distinguish a person’s birth date from a work’s date. Resolve the exceptional authorship clause separately, without making it a positive credit.',
'The date ranks first. Only the biography supports the returned candidate. The negative authorship condition remains unproved.','Partial chain'),
'5a72c6f65542994cef4bc402':('Restricted description','A missing topic lost its descriptive link','The common noun and parenthetical yielded no session edge. A surface guess selected an adjective from the food description.',
'Retain the full qualified fruit description. Reuse its head through a possible plural mention in the second passage. Keep frequency and modifier scope open.',
'The candidate keeps both premises. Matching stems suggest a connection without establishing lexical identity.','Conditional'),
'5abff0645542994516f45539':('Coordination','The modifier stopped at the first role','One person had separate film writer and director descriptions. The other had film director. Requiring the same complete suffix on both lost the first match.',
'Represent shared modification and narrower attachment as distinct readings. Under the former, both descriptions can satisfy the question.',
'The yes answer depends on the shared-modifier interpretation. A standalone director description does not supply a missing film modifier.','Conditional'),
'5a7da0de5542990b8f5039d7':('Answer generation','Correct comparison, shortened name','U8 already selected the earlier date. It copied a shorter name from the question, losing the attested middle name.',
'Keep both name forms. Return the attested full name where the boundary names align and the comparison is determinate.',
'The receipt retains the short alternative. This is a rendering gain, not a new temporal inference.','Name expansion'),
'M7':('Narrative reference','A personal description never became the controller','The story introduces a family role, then uses a pronoun for the worker. No session edge links the work location to the intended person.',
'Carry the speaker-relative family role, retain competing pronoun antecedents, and attach the location to the work event. The expected location is the attic.',
'The reader still asks for clarification. No ordinary follow-up answer was tested. This is unresolved interaction, not demonstrated recovery.','Still open'),
'role':('Argument restriction','A tie despite an explicit type','Ari and Nell both designed Echo. The reader also knew Nell was a dancer. The event candidates did not consult that description.',
'Use the participant identity to join the type to the event. Keep Ari as an unresolved possibility unless denied.',
'The candidate for Nell requires both records. Withdrawing the description reopens the tie.','Controlled'),
'transfer':('Analogical transfer','A lucky answer without teaching evidence','Jo is a dancer and designed Delta. Nell designed Echo. U8 returned Nell from the event alone. The requested profession was never addressed.',
'Use the example as a conditional role hypothesis. Never conclude that designers are necessarily dancers.',
'The same text now requires the two teaching records and the target event. The hypothesis cannot teach a further inference.','Controlled'),
'chain':('Multi-step composition','The intermediate location was missing','Zera was born in Vale. Vale is a village in Pure County. Only the village description survived.',
'Bind the birth location and then the enclosing place through the shared town identity. Do not skip an omitted edge.',
'Both source records are required for the county answer. Withdrawing the second removes the path.','Controlled')}
out=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CEMM U9 · Comprehension traces</title><style>
*{box-sizing:border-box}body{max-width:1060px;margin:auto;padding:4vw;color:#18313a;background:#f3f4ee;font:16px/1.54 system-ui}h1,h2{font:normal 2.1rem/1.14 Georgia,serif;letter-spacing:-.025em}h1{font-size:clamp(2.5rem,5.5vw,4.6rem);margin:.24em 0}b,summary,small{font-weight:680;color:#006653}article{background:white;border:1px solid #dce2dc;margin:28px 0;padding:clamp(15px,4vw,44px);border-radius:10px}h2{margin:.5em 0}p{max-width:75ch}nav{display:flex;flex-wrap:wrap;gap:8px}a{color:#18554c;text-underline-offset:.22em}nav a{font-size:.9rem;background:#e3ebe5;padding:.4em .8em;border-radius:6px;text-decoration:none}.grid{display:grid;gap:1em;grid-template-columns:1fr 1fr}.v{background:#f5f0ea;padding:1em;border-radius:6px}.v:last-child{background:#e7f3ed}.v strong{display:block;font-size:1.25rem;margin:.4em 0}.id{color:#58686a;font:12px/1.5 monospace;overflow-wrap:anywhere}details{margin:1em 0 0;border-top:1px solid #dde2dc;padding-top:1em}summary{cursor:pointer}td,th{font-size:.88rem;text-align:left;padding:.6em;border-bottom:1px solid #e6eae5}table{width:100%;border-collapse:collapse}article:target{border-color:#006653} @media(max-width:610px){.grid{grid-template-columns:1fr}td,th{font-size:.78rem;padding:.25rem}h2{font-size:1.6rem}}@media print{nav{display:none}article{break-inside:avoid}}
</style><header><b>CEMM / U9 &nbsp; · &nbsp; 17 DEC 2026</b><h1>Where meaning was lost</h1>
<p>Seven development cases, one post-lock correction and three controlled probes. A correct string can still rest on an unresolved identity, attachment or role.</p></header><nav>''']
for j,(uid,t) in enumerate(cases.items(),1):out.append(f'<a href="#c{j}">{j:02} · {h(t[0])}</a>')
out.append('</nav>')
def box(t,k):
    val=t['answer'] if t['status']=='guess' else t['status'].capitalize()
    first=next(iter(t['alternatives']),{})
    ids=', '.join('#'+str(n) for n in first.get('support',[])) or '—'
    return f'<div class="v"><b>{k}</b><strong>{h(val)}</strong>Premises {ids}<br>Reference span rank {t["reference_rank"] or "—"}</div>'
for j,(uid,(stage,title,why,expected,observed,state)) in enumerate(cases.items(),1):
    a,b=[next(t for t in group if t['id']==uid) for group in (old,new)]
    assert a['source']==b['source']
    out.append(f'<article id="c{j}"><small>{j:02} &nbsp; {stage.upper()} &nbsp; / &nbsp; {state}</small><h2>{title}</h2><p>{h(a["question"])}</p><div class="grid">{box(a,"U8")}{box(b,"U9")}</div>')
    for label,val in [('U8 interpretation',why),('Required interpretation',expected),('U9 evidence and limit',observed)]:
        out.append(f'<p><b>{label}</b><br>{h(val)}</p>')
    out.append('<details><summary>Source-owned relations</summary><table><tr><th>Build</th><th>Subject</th><th>Relation</th><th>Value</th><th>Record</th></tr>')
    for label,v in [('U8',a),('U9',b)]:
        for r in v['occurrences']:
            out.append('<tr>'+''.join('<td>'+h(str(cell))+'</td>' for cell in [label,r['subject'],' / '.join(r['relation']),r['value'],r['sites']])+'</tr>')
        if not v['occurrences']:out.append(f'<tr><td>{label}</td><td colspan="4">No retained session relation</td></tr>')
    out.append(f'</table><p class="id">{uid} · SHA-256 {a["source"]}</p></details></article>')
out.append('<p>Span ranks apply to extractive candidates. A composed answer may have no matching span. Source records are local to each passage. All proposed readings remain unverified.</p></html>')
Path('TRACES_SUMMARY.html').write_text(''.join(out),encoding='utf8')
