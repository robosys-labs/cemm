'use strict';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const x=document.createElement(tag); if(cls)x.className=cls; if(text!==undefined)x.textContent=text; return x; };
let state=null, mode='auto', selected=null, busy=false, editSource=null, detailValue=null;
let savedScope; try { savedScope=localStorage.getItem('cemm.scope'); } catch (_) {}
async function request(path, data) {
  const response=await fetch(path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json();
  if(!response.ok) {const error=new Error(result.error||'Request failed'); error.status=response.status; throw error;}
  return result;
}
function setBusy(value){busy=value; $('connection').textContent=value?'Native work…':'Local nucleus'; updateControls();}
function updateControls(){
  $('message-input').readOnly=busy;
  for(const id of ['new-chat','send','refresh','resume','grounding','recheck','save-edit']) $(id).disabled=busy||(!state&&id!=='new-chat');
  $('recheck').disabled=busy||!state?.goal;
  $('new-chat').disabled=busy||(state?.sessions.length>=state?.scope_limit);
  for(const btn of document.querySelectorAll('.session,.question button,.source button,.mode-switch button,.example,.inline-reply'))btn.disabled=busy||(selected&&btn.closest('.mode-switch')!==null);
}
async function operation(task,{scroll=true}={}){
  if(busy)return false;
  setBusy(true); $('error').hidden=true;
  try{const result=await task(); if(result?.scope){state=result;try{localStorage.setItem('cemm.scope',state.scope);}catch(_){} render(scroll);} return true;}
  catch(err){$('error').textContent=err.message; $('error').hidden=false; if(err.status===409&&state){selected=null;try{state=await request('/api/state',{scope:state.scope});render(false);}catch(_){} $('error').textContent='That clarification is no longer current. Choose a refreshed question.'; $('error').hidden=false;} return false;}
  finally{setBusy(false);}
}
function button(text,cls,handler){const b=el('button',cls,text);b.type='button';b.addEventListener('click',handler);return b;}
function render(scroll=true){
  $('chat-title').textContent=state.title; $('revision').textContent=state.revision; $('source-count').textContent=`${state.sources.length}/${state.source_limit}`;
  $('session-count').textContent=`${state.sessions.length}/${state.scope_limit}`; $('question-count').textContent=state.questions.length; $('active-count').textContent=state.sources.length;
  $('budget-note').textContent=`${state.unit_budget} source units per native call · 64 source documents per conversation · 8 scopes per journal.`;
  $('sessions').replaceChildren(...state.sessions.map(s=>button(s.title,'session'+(s.id===state.scope?' active':''),()=>switchChat(s.id))));
  if(selected){const current=state.questions.find(q=>q.id===selected.id&&q.revision===selected.revision);if(!current)selected=null;else selected=current;}
  renderReply();renderMessages(scroll);renderQuestions();renderSources();updateControls();
  if(state.warning){$('error').textContent='Native inquiry: '+state.warning;$('error').hidden=false;}
}
function switchChat(scope){if(state?.scope===scope)return; selected=null;operation(()=>request('/api/state',{scope}));}
function renderMessages(scroll){
  const container=$('messages');const oldScroll=container.scrollTop;container.replaceChildren();
  if(!state.history.length){const empty=el('div','empty');empty.append(el('span','mark','C'),el('h2',null,'Explore meaning, not mimicry.'),el('p',null,'Speak to the native CEMM nucleus. Teach through ordinary statements, ask questions, or respond to its requests for clarification. Every result remains inspectable.'));
    const examples=el('div','examples');for(const [label,text] of [['Start a conversation','How are you?'],['Get to know CEMM','What can you do?'],['Share how you feel',"I'm hungry."],['Ask and teach','What is the colour of the sky?']]){const b=button('','example',()=>{$('message-input').value=text;$('message-input').focus();});b.append(el('small',null,label),el('span',null,text));examples.append(b);} empty.append(examples);container.append(empty);}
  else{const list=el('div','message-list');for(const m of state.history){const row=el('article','message '+m.role);if(m.role==='cemm')row.append(el('span','avatar','C'));const wrap=el('div','bubble-wrap');wrap.append(el('div','bubble',m.text));const meta=el('div','meta');meta.append(el('span',null,m.role==='user'?'You · '+m.operation:'CEMM · '+(m.status||m.operation)));
      if(m.source_text)meta.append(el('span',null,'Native source: '+m.source_text));
      if(m.source_state&&m.source_state!=='active')meta.append(el('span',null,'Source '+m.source_state));
      if(m.elapsed_ms!=null)meta.append(el('span',null,`${m.elapsed_ms.toLocaleString()} ms · r${m.revision}`));else if(m.role==='cemm')meta.append(el('span',null,`r${m.revision}`));
      if(m.role==='cemm'){if(m.revision!==state.revision)meta.append(el('span',null,'Historical receipt'));meta.append(button(m.operation==='social'?'Inspect skill receipt':'Inspect receipt','tiny',()=>openReceipt(m)));}wrap.append(meta);row.append(wrap);list.append(row);}
    const liveQuestions=state.questions.filter(x=>x.kind!=='reading_question'||x.id===selected?.id);if(liveQuestions.length){const q=liveQuestions.find(x=>x.id===selected?.id)||liveQuestions[0];const row=el('article','message cemm live-question');row.append(el('span','avatar','C'));const wrap=el('div','bubble-wrap');const bubble=el('div','bubble');bubble.append(el('small','question-label','CEMM ASKS'),el('div',null,q.question),button('Reply to this question','inline-reply',()=>{selectQuestion(q);}));wrap.append(bubble,el('div','meta',`Current native inquiry · r${q.revision}${state.questions.length>1?' · More in inspector':''}`));row.append(wrap);list.append(row);}container.append(list);}
  if(scroll)container.scrollTop=container.scrollHeight;else container.scrollTop=oldScroll;
}
function selectQuestion(q){selected=q;renderReply();renderQuestions();renderMessages(false);$('message-input').focus();}
function renderQuestions(){const box=$('questions');box.replaceChildren();if(!state.questions.length){box.append(el('p','nothing','No current questions returned.'));return;}
  for(const q of state.questions){const card=el('div','question'+(selected?.id===q.id?' selected':''));card.append(el('p',null,q.question));const info=[q.kind.replace('reading_','').replaceAll('_',' ')];if(q.grounding?.coverage_known&&typeof q.grounding.fraction==='number')info.push(`${q.grounding.grounded}/${q.grounding.total} grounded`);card.append(el('div','qmeta',info.join(' · ')));card.append(button(selected?.id===q.id?'Selected for reply':'Reply to this question','',()=>selectQuestion(q)));card.append(button('  ·  Receipt','tiny',()=>showDetail('Clarification receipt',q,'Exact native question, source owner and semantic dependency.')));box.append(card);}}
function renderReply(){const banner=$('reply-banner');banner.hidden=!selected;$('reply-text').textContent=selected?.question||'';$('message-input').placeholder=selected?'Answer the selected native question…':'Ask a question or teach CEMM something…';$('mode-note').textContent=selected?'Reply is bound to this native question receipt.':mode==='auto'?'Auto: chat, ask and teach naturally. Short replies can complete a pending question.':mode==='ask'?'Ask: query the current working interpretation.':'Teach: read this as conversational source evidence.';for(const b of document.querySelectorAll('[data-mode]')){b.setAttribute('aria-pressed',String(!selected&&b.dataset.mode===mode));b.disabled=busy||!!selected;}}
function renderSources(){const box=$('sources');box.replaceChildren();if(!state.sources.length){box.append(el('p','nothing','No conversational source evidence yet.'));return;}
  for(const s of state.sources){const card=el('div','source');card.append(el('p',null,s.text),el('div','qmeta',`${s.speaker||'Unattributed'} → ${s.addressee||'Unattributed'}`));card.append(button('Revise','tiny',()=>{editSource=s;$('edit-text').value=s.text;$('edit').showModal();}),button('Withdraw','tiny withdraw',()=>{if(confirm('Withdraw this source from the native conversation? Its dependent meanings will be reconsidered.'))operation(()=>request('/api/revise',{scope:state.scope,source_id:s.id,text:null}));}));box.append(card);}}
function showDetail(title,value,summary){detailValue=JSON.stringify(value,null,2);$('detail-title').textContent=title;$('detail-summary').textContent=summary||'Native receipt. Working interpretations are not certified truth.';$('detail-json').textContent=detailValue;$('detail').showModal();}
function openReceipt(m){operation(async()=>{const value=await request('/api/receipt',{scope:state.scope,id:m.id});showDetail((m.operation==='social'?'Conversation skill':'Native '+m.operation)+' receipt',value,`Journal revision ${m.revision}${m.elapsed_ms!=null?' · '+m.elapsed_ms+' ms native operation':''}${m.revision!==state.revision?' · historical snapshot':''}.`);return null;},{scroll:false});}
$('composer').addEventListener('submit',async event=>{event.preventDefault();const text=$('message-input').value.trim();if(!text||!state||busy)return;const q=selected;const success=await operation(()=>request('/api/message',{scope:state.scope,text,mode:q?'reply':mode,...(q?{question_id:q.id,question_revision:q.revision}:{})}));if(success){$('message-input').value='';selected=null;renderReply();renderQuestions();renderMessages(false);updateControls();$('message-input').focus();}});
$('message-input').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('composer').requestSubmit();}});
for(const b of document.querySelectorAll('[data-mode]'))b.addEventListener('click',()=>{mode=b.dataset.mode;renderReply();$('message-input').focus();});
$('cancel-reply').addEventListener('click',()=>{selected=null;renderReply();renderQuestions();renderMessages(false);updateControls();});
$('new-chat').addEventListener('click',()=>{const title=prompt('Conversation name',`Conversation ${(state?.sessions.length||0)+1}`);if(title?.trim()){selected=null;operation(()=>request('/api/new',{title:title.trim()}));}});
$('refresh').addEventListener('click',()=>operation(()=>request('/api/state',{scope:state.scope}),{scroll:false}));
$('recheck').addEventListener('click',()=>{selected=null;operation(()=>request('/api/message',{scope:state.scope,text:state.goal,mode:'ask'}));});
$('resume').addEventListener('click',()=>operation(()=>request('/api/resume',{scope:state.scope})));
$('grounding').addEventListener('click',()=>operation(async()=>{const v=await request('/api/inspect',{scope:state.scope});const s=v.semantic;const fraction=s.whole_input_obligation_coverage_fraction;showDetail('Grounding report',v,`Native source report: ${s.source_count} source units · ${s.coverage_known_sources} known coverage · ${s.coverage_unknown_sources} unknown coverage${typeof fraction==='number'?' · '+Math.round(fraction*100)+'% obligation coverage':''}. Not a comprehension accuracy score.`);return null;},{scroll:false}));
$('close-detail').addEventListener('click',()=>$('detail').close());$('close-edit').addEventListener('click',()=>$('edit').close());$('cancel-edit').addEventListener('click',()=>$('edit').close());
$('save-edit').addEventListener('click',async()=>{const text=$('edit-text').value.trim();if(!text||!editSource)return;const ok=await operation(()=>request('/api/revise',{scope:state.scope,source_id:editSource.id,text}));if(ok)$('edit').close();});
$('copy').addEventListener('click',async()=>{try{await navigator.clipboard.writeText(detailValue);$('copy').textContent='Copied';setTimeout(()=>$('copy').textContent='Copy JSON',1200);}catch(_){$('copy').textContent='Clipboard unavailable';}});
$('download').addEventListener('click',()=>{const url=URL.createObjectURL(new Blob([detailValue],{type:'application/json'}));const a=el('a');a.href=url;a.download='cemm-native-receipt.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
operation(async()=>{const {sessions}=await request('/api/sessions');const id=sessions.find(s=>s.id===savedScope)?.id||sessions[0]?.id;if(!id)return request('/api/new',{title:'Conversation 1'});return request('/api/state',{scope:id});});
