from pathlib import Path
import json,html
F=Path('trial12')
def file(n):return json.loads((F/(n+'.json')).read_bytes())
q=json.loads(Path('final10/book-questions.json').read_bytes())+file('../trial11/supplement')
n=file('novel-n12')
def esc(s):return html.escape(s or '—')
def table(names,answers):
 data=[file(x)['qa']if 'novel-'in x else file(x)for x in names]
 rows=''
 for i,(a,b,c)in enumerate(zip(*data,strict=True)):
  details=('<small>Chapters '+(', '.join(str(t)for t in sorted({z[0] for z in b['retrieved']}))or '—')+'</small>') if answers else '<small>'+esc(' '.join(b['chapters']))+'</small>'
  ref=q[i][1][0]if answers else b['reference']
  rows+='<tr><th scope="row">'+esc(b['question'])+details+'</th><td>'+esc(ref)+'</td>'
  for x in (a,b,c):
   rows+='<td class="'+('yes'if x['exact']else 'no')+'">'+('✓ 'if x['exact']else '× ')+esc(x['answer'])+'</td>'
  rows+='</tr>'
 return '<div class="wrap"><table><thead><tr><th>Question and evidence</th><th>Reference example</th>'+''.join('<th>'+label+' · '+str(sum(x['exact']for x in data[i]))+'</th>'for i,label in enumerate(('N11','N12','MiniLM')))+'</tr></thead><tbody>'+rows+'</tbody></table></div>'
page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>N12 · Reading a novel</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1140px;padding:34px 4%;color:#192c37;background:#faf9f5;font:16px/1.5 system-ui,sans-serif}h1,h2{font-family:Georgia,serif;line-height:1.06;letter-spacing:-.03em;font-weight:500}h1{font-size:clamp(38px,6vw,65px);margin:.3em 0}h2{font-size:30px;margin:1.2em 0 .45em}p{max-width:76ch}header{border-top:5px solid #225648;padding-top:20px}b{font-size:12px;letter-spacing:.14em;color:#236457}small{font-weight:400;display:block;color:#536773;margin-top:4px}section{display:flex;gap:8px;flex-wrap:wrap;margin:20px 0}a{color:#135c53}label{display:inline-block;padding:8px 15px;border:1px solid #c3d4d2;cursor:pointer;border-radius:6px}label:has(:checked){background:#164d46;color:white}input{accent-color:#158779}.wrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;text-align:left;min-width:760px}thead{background:#203c46;color:white}th,td{vertical-align:top;padding:12px;width:16%;overflow-wrap:anywhere;border-bottom:1px solid #d8dfdd}th:first-child{width:36%}.yes{background:#def0e8;color:#12533e;font-weight:600}.no{color:#883f30}article{display:none}body:has(#a:checked) #one,body:has(#b:checked) #two,body:has(#c:checked) #three,body:has(#d:checked) #four{display:block}.track{padding:14px 16px;border-left:3px solid #206f65;line-height:1.9;background:#edf2ed}.track span{display:inline-block;min-width:88px;font-variant-numeric:tabular-nums;color:#35695d}strong{font-weight:650}
</style><header><b>CEMM NEURAL &nbsp; / &nbsp; N12 &nbsp; · &nbsp; DEC 2026</b><h1>Context and learning</h1><p>On <em>Pride and Prejudice</em>, earlier chapters raised next-role accuracy from <strong>53.2% to 59.7%</strong>. All three readers answered <strong>5 of 24</strong> book questions correctly.</p></header>
<section><label><input type="radio" name="panel" id="a" checked> Novel</label><label><input type="radio" name="panel" id="b"> Temporal order</label><label><input type="radio" name="panel" id="c"> Context</label><label><input type="radio" name="panel" id="d"> Learning</label></section>"""
page+='<article id="one"><h2>Novel comprehension</h2><p>Only 13 of 24 excerpts contained an accepted answer. Chapter numbers refer to retrieved records. Several names have accepted variants.</p>'+table(['../trial11/novel-n11','novel-n12','../trial11/novel-minix'],True)+'</article>'
page+='<article id="two"><h2>Temporal order</h2><p>Each pair reverses the sentences. Explicit dates determine the last pair. CEMM used chapter histories. MiniLM received both excerpts together.</p>'+table(['../trial11/temporal-n11','temporal-n12','temporal-mini'],False)+'</article>'
page+='<article id="three"><h2>Context selection</h2><p>Authored development checks. Four questions require abstention. MiniLM always extracts a span. A dash indicates no answer.</p>'
data=[file(x)for x in ('N11-short','N12-short','N12-mini')]
page+='<div class="wrap"><table><thead><tr><th>Question and story</th><th>Reference</th><th>N11 · 19</th><th>N12 · 40</th><th>MiniLM · 36</th></tr></thead><tbody>'
for row in zip(*data,strict=True):
 b=row[1]
 page+='<tr><th>'+esc(b['q'])+'<small>'+esc(b['text'])+'</small></th><td>'+esc(b['y'])+'</td>'
 for x in row:page+='<td class="'+('yes'if x['correct']else 'no')+'">'+('✓ 'if x['correct']else '× ')+esc(x['answer'])+'</td>'
 page+='</tr>'
page+='</tbody></table></div></article><article id="four"><h2>Autonomous learning</h2><p>385 transitions across 61 chapters. Each target is a later grammatical role for a repeated identity. The adaptive model learned only from previous chapters. The targets are parser outputs.</p>'
events=file('sequence')['items']
page+='<div class="wrap"><table><thead><tr><th>Chapters</th><th>Transitions</th><th>Frozen hits</th><th>Adaptive hits</th><th>Net gain</th></tr></thead><tbody>'
for lo,hi in [(1,10),(11,20),(21,30),(31,40),(41,50),(51,61),(1,61)]:
 g=[r for r in events if lo<=r['chapter']<=hi]
 a,b=[sum(t[k][1]for t in g)for k in ('base','adaptive')]
 page+=f'<tr><th>{lo}–{hi}</th><td>{len(g)}</td><td>{a}</td><td>{b}</td><td>{b-a:+d}</td></tr>'
page+='</tbody></table></div><h2>Transfer across documents</h2><p>Six motion verbs and six new actor–destination pairs. Three independent examples activated the rule. Three is a configured minimum. Predictions remain separate from observed state.</p><div class="track">'
for k,v in file('learning')['summary'].items():
 page+='<div>'+esc(k.replace('natural','Consistent').replace('-',' · ').capitalize())+' examples &nbsp; <strong>'+str(v['predicted'])+' / 36 predictions</strong></div>'
page+='</div></article><p><small>Development checks and the familiar novel are separate from the 5,611-question assessment. <a href="https://www.gutenberg.org/ebooks/1342">Project Gutenberg edition</a></small></p></html>'
Path('../outputs/CEMM-Neural-N12-assessment.html').write_text(page,encoding='utf8')
