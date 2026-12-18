from pathlib import Path
import json,html
F=Path('trial11')
def file(n):return json.loads((F/(n+'.json')).read_bytes())
q=json.loads(Path('final10/book-questions.json').read_bytes())+file('supplement')
n=file('novel-n11')
def esc(s):return html.escape(s or '—')
def table(names,answers):
 data=[file(x)['qa']if x.startswith(('novel','pilot'))else file(x)for x in names]
 rows=''
 for i,(a,b,c)in enumerate(zip(*data,strict=True)):
  details=('<small>Chapters '+(', '.join(str(t)for t in sorted({z[0] for z in b['retrieved']}))or '—')+'</small>') if answers else '<small>'+esc(' '.join(b['chapters']))+'</small>'
  ref=q[i][1][0]if answers else b['reference']
  rows+='<tr><th scope="row">'+esc(b['question'])+details+'</th><td>'+esc(ref)+'</td>'
  for x in (a,b,c):
   rows+='<td class="'+('yes'if x['exact']else 'no')+'">'+('✓ 'if x['exact']else '× ')+esc(x['answer'])+'</td>'
  rows+='</tr>'
 return '<div class="wrap"><table><thead><tr><th>Question and evidence</th><th>Reference example</th>'+''.join('<th>'+label+' · '+str(sum(x['exact']for x in data[i]))+'</th>'for i,label in enumerate(('N10','N11','MiniLM')))+'</tr></thead><tbody>'+rows+'</tbody></table></div>'
page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>N11 · Reading a novel</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1140px;padding:34px 4%;color:#192c37;background:#faf9f5;font:16px/1.5 system-ui,sans-serif}h1,h2{font-family:Georgia,serif;line-height:1.06;letter-spacing:-.03em;font-weight:500}h1{font-size:clamp(38px,6vw,65px);margin:.3em 0}h2{font-size:30px;margin:1.2em 0 .45em}p{max-width:76ch}header{border-top:5px solid #225648;padding-top:20px}b{font-size:12px;letter-spacing:.14em;color:#236457}small{font-weight:400;display:block;color:#536773;margin-top:4px}section{display:flex;gap:8px;flex-wrap:wrap;margin:20px 0}a{color:#135c53}label{display:inline-block;padding:8px 15px;border:1px solid #c3d4d2;cursor:pointer;border-radius:6px}label:has(:checked){background:#164d46;color:white}input{accent-color:#158779}.wrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;text-align:left;min-width:760px}thead{background:#203c46;color:white}th,td{vertical-align:top;padding:12px;width:16%;overflow-wrap:anywhere;border-bottom:1px solid #d8dfdd}th:first-child{width:36%}.yes{background:#def0e8;color:#12533e;font-weight:600}.no{color:#883f30}article{display:none}body:has(#a:checked) #one,body:has(#b:checked) #two,body:has(#c:checked) #three{display:block}.track{padding:14px 16px;border-left:3px solid #206f65;line-height:1.9;background:#edf2ed}.track span{display:inline-block;min-width:88px;font-variant-numeric:tabular-nums;color:#35695d}strong{font-weight:650}
</style><header><b>CEMM NEURAL &nbsp; / &nbsp; N11 &nbsp; · &nbsp; DEC 2026</b><h1>Pride and Prejudice</h1><p>All three readers scored <strong>2 of 24</strong> with N10 retrieval and <strong>5 of 24</strong> with N11 retrieval. Accepted answer text appeared in 9 and 13 excerpts respectively. Every final N11 answer came from reading an excerpt.</p></header>
<h2>Paired answers</h2><section><label><input type="radio" name="panel" id="a" checked> N11 excerpts</label><label><input type="radio" name="panel" id="b"> N10 excerpts</label><label><input type="radio" name="panel" id="c"> Temporal controls</label></section>"""
for i,keys,caption in [('one',['novel-n10x','novel-n11','novel-minix'],'N11 retrieval followed inspection of the first run. Exact match accepts multiple reference forms. Chapters indicate retrieved evidence, which may be insufficient.'),('two',['novel-n10','pilot/novel-n11','novel-mini'],'The first 12 questions repeat the N10 assessment. The other 12 were written before N11 scoring. The book was already familiar.'),('three',['temporal-n10','temporal-n11','temporal-mini'],'Nine authored pairs test order, possession and prior state. The last pair reverses the narration while the dates remain fixed. Both CEMM readers used their chapter indexes. MiniLM received both sentences together.')]:
 page+='<article id="'+i+'"><p>'+caption+'</p>'+table(keys,i!='three')+'</article>'
page+='<h2>Location observations</h2><p>61 chapters · 6,278 records · 16,383 event representations · 30,312 argument spans. Seven location statements survived validation. No entity acquired two distinct values. These observations cannot establish a character’s complete journey.</p><div class="track">'
for x in n['changes']:page+='<div><span>§ '+str(x['tick'])+'.'+str(x['seq'])+'</span>'+esc(x['a'].title())+' → '+esc(x['b'].title())+'</div>'
page+='</div><p><small>Chapter and sequence numbers refer to the indexed <a href="https://www.gutenberg.org/ebooks/1342">Project Gutenberg edition</a>. Mention labels may denote groups or repeated events.</small></p></html>'
Path('../outputs/CEMM-Neural-N11-novel.html').write_text(page,encoding='utf8')
