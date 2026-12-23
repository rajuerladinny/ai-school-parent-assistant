// Public demo only. No student context is added to API requests.
;(()=>{
 const panel=$('assistant'),thread=$('aiThread'),input=$('aiInput'),hint=$('aiHint')
 const mobile=matchMedia('(max-width:850px)'),main=document.querySelector('main')
 const privacy=hint.textContent
 let expanded=false,opener,recognition,pending
 panel.querySelector('.aiHead').prepend(document.querySelector('.demoBrand svg').cloneNode(true))
 function layout(){
  const full=!panel.hidden&&(expanded||mobile.matches)
  main.inert=full
  document.body.classList.toggle('aiFull',full)
  document.body.classList.toggle('aiDock',!panel.hidden&&!full)
  $('aiExpand').textContent=expanded?'Restore':'Expand'
  $('askFloat').hidden=!panel.hidden
  $('askTop').setAttribute('aria-expanded',String(!panel.hidden))
 }
 function openChat(from){
  stopVoice()
  opener=from
  panel.hidden=false
  layout()
  $('aiClose').focus({preventScroll:true})
 }
 function closeChat(){
  stopMic()
  panel.hidden=true
  expanded=false
  layout()
  if(location.pathname==='/chat')history.replaceState(null,'','/')
  opener?.focus({preventScroll:true})
 }
 mobile.onchange=layout
 $('askTop').onclick=e=>{e.preventDefault();openChat(e.currentTarget)}
 $('askFloat').onclick=e=>openChat(e.currentTarget)
 $('aiClose').onclick=closeChat
 $('aiExpand').onclick=()=>{expanded=!expanded;layout()}
 document.addEventListener('keydown',e=>{if(!panel.hidden&&e.key==='Escape')closeChat()})
 function stopMic(){
  const rec=recognition
  recognition=null
  rec?.abort()
  $('aiMic').setAttribute('aria-pressed','false')
  hint.textContent=privacy
 }
 window.addEventListener('pagehide',stopMic)
 $('aiMic').onclick=()=>{
  if(recognition)return stopMic()
  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
  if(!Speech){hint.textContent='Dictation unavailable. Type your question instead.';return}
  stopVoice()
  const rec=recognition=new Speech()
  rec.lang=$('aiLang').value
  rec.onresult=e=>{
   if(recognition!==rec)return
   input.value=e.results[0][0].transcript.slice(0,500)
   stopMic()
   input.focus()
  }
  rec.onerror=()=>{if(recognition===rec){stopMic();hint.textContent='Could not hear you. Try typing instead.'}}
  rec.onend=()=>{if(recognition===rec)stopMic()}
  try{
   rec.start()
   $('aiMic').setAttribute('aria-pressed','true')
   hint.textContent='Listening… Tap the microphone to cancel. Review before sending.'
  }catch{rec.onerror()}
 }
 function bubble(text,style='reply'){
  const el=add(thread,'div',text)
  el.className=style
  thread.scrollTop=thread.scrollHeight
  return el
 }
 // Keep role and child boundaries explicit. General policy searches use the API.
 const scope=()=>role==='parent'?'parent-'+selectedChild:role
 let activeScope=scope()
 const views={home:'My day',results:'Report card',meeting:'Meeting prep',catchup:'Catch-up',inbox:'Circulars',voice:'Ask by voice'}
 const prompts={home:'What should we pack for tomorrow?',results:'Which subject needs practice?',
  meeting:'What should I ask the teacher?',catchup:'What did we miss yesterday?',inbox:'Summarise my circulars',voice:'What are the upcoming events?'}
 function syncContext(){
  if(activeScope!==scope()){activeScope=scope();reset();return}
  const parent=role==='parent'
  $('aiScope').textContent=parent?[(profile()?who(profile()):'Everyone'),views[familyView]].join(' · '):'School office'
  const root=$('aiPrompts')
  root.replaceChildren()
  const suggestions=parent?[prompts[familyView],prompts.inbox,'What tasks are due?']:['What are parents asking about?','How many notices were acknowledged?']
  if(parent){
   if(familyView==='results')suggestions.splice(1,0,'Create a 7-day revision plan')
   if(familyView==='meeting')suggestions.splice(1,0,'Prepare meeting questions')
   if(['home','inbox'].includes(familyView))suggestions.push('Add to calendar','Change evening reminder')
  }
  for(const q of new Set([...suggestions,'Is the school nut-free?']))add(root,'button',q).onclick=()=>send(q)
 }
 // Profile changes rebuild the selector, and tabs update aria-pressed.
 const observer=new MutationObserver(syncContext)
 for(const id of ['profiles','familyTabs','tryParent','tryAdmin','cards'])
  observer.observe($(id),{childList:true,attributes:true,attributeFilter:['aria-pressed'],subtree:true})
 function reportData(){
  const child=profile()
  return demoRequest(api+'/reports','GET').filter(r=>!child||(r.student===child.student&&r.section===child.section))
   .sort((a,b)=>b.assessed.localeCompare(a.assessed)||b.id-a.id)
 }
 function actions(q){
  if(role!=='parent')return false
  const {today}=schoolDays()
  if(/calendar|remind me|set a reminder/i.test(q)){
   const options=familyNotices.flatMap(n=>{
    const dates=new Set([n.event_date,n.deadline].filter(d=>d&&d>=today))
    return [...dates].map(date=>({n,date}))
   }).sort((a,b)=>a.date.localeCompare(b.date))
   const row=bubble(options.length?'Choose a date to download a calendar file. Import it in your calendar to enable a reminder one day before.':'No upcoming dates in these circulars.')
   for(const {n,date} of options){
    const label=n.deadline===date?'Deadline':'Event'
    add(row,'button','Download · '+who(n)+' · '+n.title+' · '+label+' · '+date).onclick=()=>calendar({...n,deadline:date})
   }
  }else if(/revision plan|study plan|meeting questions|prepare.*meeting/i.test(q)){
   if(!profile()){bubble('Choose a child on the dashboard first.');return true}
   const r=reportData()[0]
   if(!r){bubble('No report is available for this child.');return true}
   const low=[...r.marks].sort((a,b)=>a.score-b.score)[0],topic=low.topic||low.subject
   if(/meeting/i.test(q)){
    const question='What would progress in '+topic+' look like over the next two weeks?'
    const row=bubble('Suggested question for '+r.student+' · '+r.term+'\n'+question)
    add(row,'button','Add to meeting prep').onclick=()=>{
     const current=reportData().find(item=>item.id===r.id)
     if(!current)return
     const meeting=current.meeting
     if(familyView==='meeting'){
      const form=[...$('meetings').querySelectorAll('form')].find(f=>f.querySelector('h2').textContent===[r.student,r.section,r.term,r.assessed].join(' · '))
      if(!form){row.textContent='Open meeting prep again to review your draft.';return}
      const draft=form.querySelector('textarea')
      if(!draft.value.includes(question))draft.value+=(draft.value?'\n':'')+question
      row.textContent='Added to the open draft. Review and save in Meeting prep.'
     }else{
      if(!meeting.questions.includes(question))meeting.questions.push(question)
      demoRequest(api+'/reports/'+r.id+'/meeting','PUT',meeting)
      row.textContent='Added to '+r.student+'’s meeting prep for this demo.'
     }
    }
   }else{
    const days=['Review a worked example','Explain the idea in your own words','Try three practice questions',
     'Review yesterday’s mistakes','Create a question for a friend','Try a short quiz without notes','Review progress and note one question for the teacher']
    bubble('7-day revision plan · '+r.student+' · '+topic+'\n10 minutes a day · Based on '+r.term+'\n\n'+days.map((d,i)=>'Day '+(i+1)+' · '+d).join('\n'))
   }
  }else if(/evening reminder/i.test(q)){
   const row=bubble('Family reminder time · India\nThis only changes the demo preference. No messages are sent.')
   const select=$('preferences').elements.hour.cloneNode(true)
   select.setAttribute('aria-label','Reminder hour')
   select.value=String(demoRequest(api+'/reminders').hour)
   row.append(select)
   add(row,'button','Save demo time').onclick=()=>{
    demoRequest(api+'/reminders','PUT',{hour:Number(select.value)})
    $('preferences').elements.hour.value=select.value
    row.textContent='Demo reminder time saved · '+select.selectedOptions[0].text+' IST. No message scheduled.'
   }
  }else return false
  thread.scrollTop=thread.scrollHeight
  return true
 }
 function localAnswer(question){
  const q=question.toLowerCase(),{today,tomorrow}=schoolDays()
  const yesterday=new Date(Date.parse(today)-86400000).toISOString().slice(0,10)
  if(role==='school_admin'){
   const d=demoRequest(api+'/insights')
   if(/parents asking|common questions|parent quer/.test(q))return Object.entries(d.topics).map(([k,v])=>k+' · '+v).join('\n')+'\nSource · School inbox, last 7 days'
   if(/acknowledg|deliveries|opened/.test(q))return d.acknowledged+' acknowledged · '+d.opened+' opened · '+d.deliveries+' deliveries'
   return null
  }
  if(/report card|practice|practise|improve|weakest|strongest|ask the teacher|meeting prep/.test(q)){
   if(!profile())return 'Select one child on the dashboard to review their report.'
   const r=reportData()[0]
   if(!r)return 'No report card is available for this child.'
   const low=[...r.marks].sort((a,b)=>a.score-b.score)[0]
   return (/teacher|meeting/.test(q)?r.meeting.questions.join('\n')||'No saved questions.':
    'Strongest subject · '+r.strongest+'\nLowest score · '+low.subject+' ('+low.score+'%)\n'+r.practice)+'\nSource · '+r.student+' · '+r.term+' · '+r.assessed
  }
  const category=/pack|tomorrow.s bag/.test(q)?'pack':/miss.*yesterday|yesterday.*lesson/.test(q)?'lesson':
   /tasks? (are )?due|pending tasks/.test(q)?'tasks':/upcoming events|events tomorrow/.test(q)?'events':
   /summari[sz]e.*circular|my circulars/.test(q)?'summary':null
  if(!category)return null
  const lines=[]
  for(const n of familyNotices){
   let result=''
   if(category==='pack'&&n.bring_on===tomorrow)result=(n.bag||[]).filter((_,i)=>!n.packed.includes(i)).join(', ')||'All packed'
   if(category==='lesson'&&n.lesson_date===yesterday)result=n.lesson
   if(category==='events'&&n.event_date>=today&&(!q.includes('tomorrow')||n.event_date===tomorrow))result=n.event_date
   if(category==='tasks'&&n.deadline){
    const tasks=n.tasks.filter((_,i)=>!n.done.includes(i))
    if(tasks.length)result=n.deadline+' · '+tasks.join(', ')
   }
   if(category==='summary')result=n.source.split('\n')[0].slice(0,220)
   if(result)lines.push(who(n)+' · '+n.title+' (#'+n.id+')\n'+result)
  }
  return lines.join('\n\n')||'No matching details in the selected circulars.'
 }

 function reset(){
  stopMic()
  pending?.abort()
  pending=null
  $('aiSend').disabled=false
  input.value=''
  thread.replaceChildren()
  add(thread,'h2','How can I help today?')
  add(thread,'p','Use the current selection or ask about school policies. Changing child or role clears this chat.')
  add(thread,'div','').id='aiPrompts'
  syncContext()
 }
 $('aiClear').onclick=reset
 async function send(q){
  q=q.trim()
  if(pending)return
  stopMic()
  if(q.length<3){hint.textContent='Please enter at least three characters.';return}
  input.value=''
  bubble(q,'sent')
  if(actions(q))return
  const local=localAnswer(q)
  if(local!==null){bubble(local);return}
  const row=bubble('Checking school information…')
  const controller=pending=new AbortController()
  $('aiSend').disabled=true
  const timeout=setTimeout(()=>controller.abort(),30000)
  try{
   const response=await fetch('/api/chat',{method:'POST',signal:controller.signal,
    headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q})})
   if(!response.ok)throw Error()
   const data=await response.json()
   row.textContent=data.answer
   if(data.needs_staff)add(row,'small','Staff review needed · No message was sent in this demo.')
   else{
    const sources=data.sources?.length?data.sources.map(s=>[s.source,s.topic].filter(Boolean).join(' · ')):[data.source]
    for(const source of new Set(sources.filter(Boolean)))add(row,'small','Source · '+source)
   }
  }catch{
   row.textContent='I couldn’t reach the school assistant.'
   add(row,'button','Try again').onclick=()=>send(q)
  }finally{
   clearTimeout(timeout)
   if(controller===pending){
    pending=null
    $('aiSend').disabled=false
    thread.scrollTop=thread.scrollHeight
   }
  }
 }
 $('chatForm').onsubmit=e=>{e.preventDefault();send(input.value)}
 input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('chatForm').requestSubmit()}}
 reset()
 if(location.pathname==='/chat'){
  if(location.hash.startsWith('#/'))location.replace('/chat?portal=1'+location.hash)
  else{expanded=true;openChat($('askTop'))}
 }
})()
