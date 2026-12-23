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
 function promptButton(q){add(thread,'button',q).onclick=()=>send(q)}
 function reset(){
  stopMic()
  pending?.abort()
  pending=null
  $('aiSend').disabled=false
  input.value=''
  thread.replaceChildren()
  add(thread,'h2','How can I help today?')
  add(thread,'p','Ask about school policies. I’ll show the source when I find an answer.')
  for(const q of ['Is the school nut-free?','When do after-school clubs run?','What should my child wear to school?'])promptButton(q)
 }
 $('aiClear').onclick=reset
 async function send(q){
  q=q.trim()
  if(pending)return
  stopMic()
  if(q.length<3){hint.textContent='Please enter at least three characters.';return}
  input.value=''
  bubble(q,'sent')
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
