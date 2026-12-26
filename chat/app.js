'use strict'
const el = id => document.getElementById(id)
function node(tag, text, cls) {
  const n = document.createElement(tag)
  if (text !== undefined) n.textContent = text
  if (cls) n.className = cls
  return n
}
function button(label, action) {
  const b = node('button', label)
  b.type = 'button'
  b.addEventListener('click', action)
  return b
}

let state, token, busy = false
function problem(message) {
  el('error').hidden = !message
  el('error').textContent = message || ''
}
async function refresh() {
  const response = await fetch('/api/state')
  const data = await response.json()
  if (!response.ok) throw Error(data.error)
  token = data.token
  render(data)
}
async function submit(body) {
  if (busy || !state) return false
  busy = true
  problem('')
  el('save').textContent = 'Working…'
  el('composer').querySelector('.primary').disabled = true
  try {
    const response = await fetch('/api/turn', {
      method:'POST', headers:{'Content-Type':'application/json', 'X-CEMM':token},
      body: JSON.stringify({...body,stamp:state.stamp})
    })
    const data = await response.json()
    if (!response.ok) {
      if (response.status === 409 || response.status === 403) await refresh()
      throw Error(data.error || 'Please refresh.')
    }
    render(data)
    return true
  } catch (e) {
    el('save').textContent = 'Check turn'
    el('doc').value = state.document
    problem(e.message)
    return false
  } finally {
    busy = false
    el('composer').querySelector('.primary').disabled = false
  }
}

function panel(visible, source) {
  el('panel').hidden = !visible
  el('sources').setAttribute('aria-expanded', String(visible))
  if (source) {
    const record = state.sources.find(r => r.source === source)
    if (record) {
      const n = el('source-'+record.id)
      n.focus()
      n.scrollIntoView({block:'center'})
    }
  }
}

function editor(title, hint, fields, label, command) {
  el('title').textContent = title
  el('hint').textContent = hint
  el('fields').replaceChildren()
  el('apply').textContent = label
  for (const [name,caption,value] of fields) {
    const field = node('label',caption)
    const input = node(name === 'text' ? 'textarea' : 'input')
    input.required = true
    input.value = value || ''
    input.name = name
    field.append(input)
    el('fields').append(field)
  }
  el('editor').onsubmit = async e => {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.currentTarget))
    el('dialog').close()
    if (await submit({...command, ...values})) panel(false)
  }
  el('dialog').showModal()
}
function sourceCard(s) {
  const card = node('div',undefined,'record'+(s.active ? '' : ' inactive'))
  card.id = 'source-'+s.id
  card.tabIndex = -1
  card.append(node('small',[s.source,s.shared?'All stories':'This story',s.active?'Active':'Withdrawn'].join(' · ')))
  const info = s.data.text || (s.data.type ? s.data.type+' · '+s.data.key+' → '+s.data.value : JSON.stringify(s.data))
  card.append(node('div',info,'statement'))
  if (s.active) {
    const buttons = node('div',undefined,'row')
    if (s.kind === 'text') {
      buttons.append(button('Correct',()=>editor('Correct '+s.source,'Keep the original event time and replace this statement.',
        [['text','Replacement sentence',info]],'Correct',{action:'correct',id:s.id})))
    }
    buttons.append(button('Retract',()=>editor('Retract '+s.source+'?',
      (s.shared?'This affects all stories. ':'')+'Any earlier statement replaced by this source will become active again.',
      [],'Retract',{action:'retract',id:s.id})))
    card.append(buttons)
  }
  return card
}
function eventCard(t,index) {
  const article = node('article')
  article.append(node('div',t.user,'speech'))
  if (t.note) article.append(node('div',t.note,'note'))
  if (t.skill && !t.question) article.append(node('div',t.skill,'answer'))
  if (t.question) {
    article.append(node('span',t.status,'badge'),node('small','Revision '+t.revision+(t.replay === true?' · Sources replayed':'')))
    const unknown = {
      disputed:'The sources disagree. Review the statements before deciding.',
      unresolved:'Several interpretations may fit. Can you clarify?',
      unknown:'I cannot establish that from the available evidence.',
      incomplete:'I reached the reasoning limit. Narrow the question.'
    }
    const value = typeof t.value === 'boolean' ? (t.value?'Yes':'No') : t.value
    article.append(node('div',value ?? t.skill ?? unknown[t.status] ?? 'No answer available.','answer'))
    if (t.status === 'unresolved' && t.alternatives.length) {
      const choices = node('div',undefined,'row')
      for (const choice of t.alternatives) {
        if (typeof choice === 'string' && index === state.turns.length-1 && t.revision===state.revision) {
          choices.append(button('I mean '+choice,()=>submit({action:'clarify',choice})))
        } else choices.append(node('span',choice,'badge'))
      }
      article.append(choices)
    }
  }
  const tools = node('div',undefined,'row')
  for (const source of new Set([...(t.records||[]),...(t.evidence||[])])) {
    tools.append(button(source,()=>panel(true,source)))
  }
  if (t.question) tools.append(button('Ask again',()=>submit({action:'ask',text:t.question})))
  article.append(tools)
  if (t.trace) {
    const trace = node('details')
    trace.append(node('summary','Inspect reasoning'),node('pre',JSON.stringify(t.trace,null,2)))
    article.append(trace)
  }
  return article
}
function render(data) {
  state = data
  el('doc').replaceChildren(...data.documents.map((id,i)=>new Option('Story '+(i+1),id)))
  el('doc').value = data.document
  el('save').textContent = state.stamp === 'empty' ? 'Local session' : 'Saved locally'
  const count = data.sources.filter(r=>r.active).length
  el('sources').textContent = 'Sources · '+count
  el('stats').textContent = count+' active · Revision '+data.revision
  el('records').replaceChildren(...data.sources.slice().reverse().map(sourceCard))
  if (!data.sources.length) el('records').append(node('p','Read a sentence or teach a verb to add your first source.'))
  el('welcome').hidden = data.turns.length>0
  el('log').replaceChildren(...data.turns.map(eventCard))
  el('meta').textContent = 'v'+data.engine+' · Enter to send · Shift + Enter for a new line'
  el('stream').scrollTop = el('stream').scrollHeight
}

for (const [label,story,q] of [
  ['Trace a transfer','Lina owns a toy. She gave it to Amos. Amos moved to Ketu.','Where did the recipient of the toy move?'],
  ['Clarify a reference','Either Ada or John hit the ball.','Who hit the ball?'],
  ['Track a quantity','Mia had five coins. She gave two of them to Ada.','How many coins does Mia have?']
]) {
  const b = button('',()=>{
    el('mode').value='talk'
    el('text').value=story+'\n'+q
    el('text').focus()
  })
  b.append(node('span',label),node('div',q))
  el('examples').append(b)
}
el('sources').onclick = ()=>panel(el('panel').hidden)
el('hide').onclick = ()=>panel(false)
el('new').onclick = ()=>submit({action:'new'})
el('doc').onchange = ()=>submit({action:'switch',document:el('doc').value})
el('teach').onclick = ()=>editor('Teach a verb','Use base forms. The lesson applies across stories until you retract it.',
  [['word','New verb, e.g. mip'],['meaning','Known verb, e.g. kick']],'Teach',{action:'teach'})
el('cancel').onclick = ()=>el('dialog').close()
el('composer').onsubmit = async e=>{
  e.preventDefault()
  const input=el('text')
  const text=input.value
  if (await submit({action:el('mode').value,text}) && input.value===text) {
    input.value=''
    el('mode').value='talk'
    input.focus()
  }
}
el('text').onkeydown = e=>{
  if (e.key==='Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    el('composer').requestSubmit()
  }
}
refresh().catch(e=>{problem(e.message);el('save').textContent='Offline'})
