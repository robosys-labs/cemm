from run10 import *
import sqlite3,collections,re,hashlib
check()
d=sqlite3.connect('file:data10/novel.db?mode=ro',uri=True)
z=read(F/'novel.json')
for q in z['digest']+z['central']:
 if 'raw'in q:q['sha256']=hashlib.sha256(q.pop('raw').encode()).hexdigest()
(F/'novel-measurements.json').write_text(json.dumps(z,indent=1))
names=[x['name']for x in z['names']]
a=[]
for name in names:
 counts=dict(d.execute("select tick,count(*) from records r join names f on r.id=f.rec where f.name=? group by tick",(name,)))
 key=' '.join(re.findall('[a-z]+',name.lower()))
 states=d.execute("select tick,seq,p,b,sign from facts f join records r on r.id=f.rec where kind='state' and a=? order by tick,seq",(key,)).fetchall()
 events=d.execute("select tick,seq,p,b,sign from facts f join records r on r.id=f.rec where kind='event' and a=? order by tick,seq",(key,)).fetchall()
 a.append(dict(name=name,count=[counts.get(i+1,0)for i in range(61)],states=states,events=events))
with open(F/'atlas.json','w')as f:json.dump(a,f)
t="""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>N10 · Pride and Prejudice</title>
<style>
*{box-sizing:border-box}body{background:#f5f3ea;color:#192e2e;font:16px/1.5 system-ui;margin:auto;max-width:1160px;padding:3vw}
header,b{font:650 13px system-ui;letter-spacing:.06em;color:#08645d}h1,h2{font:normal clamp(28px,4vw,56px)/1.04 Georgia;margin:18px 0}h2{font-size:28px}a{color:#10625a}
section{background:#fffefa;border:1px solid #d9ded4;border-radius:12px;padding:18px;margin:18px 0}
header,footer{display:flex;justify-content:space-between;gap:1em;flex-wrap:wrap}p{margin:.6rem 0;color:#41504e}
#rows{overflow:auto}.strip{display:grid;grid-template-columns:135px repeat(61,1fr) 45px;align-items:center;gap:2px;min-width:815px;margin:3px 0}
button{border:0;background:#edf3ec;color:#103f3b;font:inherit;font-size:13px;cursor:pointer;text-align:left;padding:4px 9px}
button[aria-pressed=true]{background:#154440;color:white}i{height:20px;background:#e7ebe6;cursor:pointer}i.now{outline:2px solid #e57535}em{text-align:right;font:13px system-ui}
input{width:100%;accent-color:#10625a}table{border-collapse:collapse;font-size:14px;width:100%}td,th{border-bottom:1px solid #e0e6dd;text-align:left;padding:7px;vertical-align:top}small{display:block;color:#66746d}th{color:#17574f}.bad{color:#943b19}#stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:10px}strong{display:block;font:32px Georgia}#detail{max-height:400px;overflow:auto}label{font-weight:600}#trail{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:8px}#trail div{background:#f4f5f0;padding:12px}
</style>
<header><span>CEMM NEURAL N10 &nbsp; / &nbsp; LONG DOCUMENT STUDY</span><span>18 DEC 2026</span></header>
<h1>Pride and Prejudice</h1><p>Jane Austen · 61 chapters · <a href="https://www.gutenberg.org/ebooks/1342">Project Gutenberg edition</a></p>
<section id=stats><div><strong>122,290</strong>Whitespace tokens</div><div><strong>6,278</strong>Passage records</div><div><strong>47,470</strong>Participant mentions</div><div><strong>2 / 12</strong>Exact answers</div></section>
<section><h2>Names over time</h2>
<p>Darker cells indicate more records in a chapter. An exact name may refer to different people. Titles, places and aliases remain separate.</p>
<label for=chapter id=label>Through chapter 61</label><input id=chapter type=range min=1 max=61 value=61>
<div id=rows></div><h2 id=person></h2><p id=caption></p><div id=detail></div>
<small>Provisional claims in narrative order. A parsed adjective can describe a passing impression. Incomplete references, metaphor and speaker attribution can distort the history.</small></section>
<section><h2>Extractive digest by chapter</h2><p>Name groups in the 12 selected passages. Co-occurrence alone does not establish a relationship.</p><div id=trail></div></section>
<section><h2>Comprehension checks</h2><p>Exploratory questions written before the first novel run. The adapter was revised after that run. Both runs scored 2 out of 12.</p><div id=questions></div></section>
<footer><span>Evidence addresses use chapter and record numbers.</span><span>Source-linked observations · CPU inference</span></footer>
<script>
const data=DATA,qa=ITEMS,trail=DIGEST;const e=id=>document.getElementById(id);
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');let who=0;
function table(head,body){return '<table><tr>'+head.map(s=>'<th>'+esc(s)+'</th>').join('')+'</tr>'+body.map(r=>'<tr>'+r.map(a=>'<td>'+esc(a)+'</td>').join('')+'</tr>').join('')+'</table>'}
function update(){let cut=Number(e('chapter').value);e('label').textContent='Through chapter '+cut;
e('rows').innerHTML=data.map((a,j)=>'<div class="strip"><button aria-pressed="'+(j===who)+'" onclick="who='+j+';update()">'+esc(a.name)+'</button>'+a.count.map((v,i)=>'<i class="'+(i+1===cut?'now':'')+'" title="Chapter '+(i+1)+' · '+v+' records" onclick="who='+j+';e(\\'chapter\\').value='+(i+1)+';update()" style="opacity:'+(i>=cut?.15:1)+';background:'+(v?'rgba(12,99,92,'+Math.min(1,.2+Math.log(v+1)/4)+')':'#e8ece7')+'"></i>').join('')+'<em>'+a.count.slice(0,cut).reduce((x,y)=>x+y,0)+'</em></div>').join('');
let p=data[who];e('person').textContent=p.name;let r=[...p.states.map(x=>[...x,'State']),...p.events.map(x=>[...x,'Event'])].filter(x=>x[0]<=cut).sort((x,y)=>x[0]-y[0]||x[1]-y[1]);e('caption').textContent=r.length+' parsed claims through chapter '+cut;e('detail').innerHTML=r.length?table(['Source','Kind','Predicate','Value'],r.map(x=>[x[0]+'.'+x[1],x[5],x[2],(x[4]?'':'Denied · ')+x[3]])):'No matching claim.'}
e('chapter').oninput=update;update();
e('questions').innerHTML=table(['Question','Answer','Exact','Sources'],qa.map(x=>[x.question,x.answer||'Unresolved',x.exact?'Yes':'No',x.sites.map(y=>y.join('.')).join(', ')]));
e('trail').innerHTML=trail.map(x=>'<div><b>Ch. '+x.tick+' · '+x.seq+'</b><br>'+esc((x.people||'').split('|').join(' · '))+'</div>').join('')
</script></html>"""
for name,obj in [('DATA',a),('ITEMS',z['qa']),('DIGEST',z['digest'])]:t=t.replace(name,json.dumps(obj,ensure_ascii=True).replace('</','<\\/'))
Path('../outputs/CEMM-Neural-N10-novel.html').write_text(t,encoding='utf8')
