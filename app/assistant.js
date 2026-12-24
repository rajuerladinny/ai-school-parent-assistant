// Shared panel. General policy questions carry no automatically appended child details.
;function mountAssistant(){
 const pilot=Boolean(window.pilotSignedIn)
 let data={},sequence=0
 const read=path=>pilot?structuredClone(data[path]):demoRequest(api+path,'GET')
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
  window.speechSynthesis?.cancel()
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
 // Localised questions use structured fields and school-provided translations.
 // Never present the English original as a verified translation.
 const languages={
  'te-IN':['తెలుగు','నేను ఎలా సహాయపడగలను?','రేపు ఏం తీసుకెళ్లాలి?', 'గడువులు ఏమిటి?', 'కార్యక్రమాలు ఎప్పుడు?', 'సర్క్యులర్లు చూపించు','అనువాదం లేదు · అసలు పాఠం','సంబంధిత సమాచారం లేదు.','చదవండి','ప్రశ్న అడగండి','తేదీలు, బ్యాగ్ లేదా సర్క్యులర్ల గురించి అడగండి.','తల్లిదండ్రుల ప్రశ్నలు','అందినట్లు నిర్ధారణలు'],
  'kn-IN':['ಕನ್ನಡ','ನಾನು ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?', 'ನಾಳೆ ಏನು ತರಬೇಕು?', 'ಗಡುವು ಯಾವಾಗ?', 'ಕಾರ್ಯಕ್ರಮಗಳು ಯಾವಾಗ?', 'ಸುತ್ತೋಲೆಗಳನ್ನು ತೋರಿಸಿ','ಅನುವಾದ ಲಭ್ಯವಿಲ್ಲ · ಮೂಲ ಪಠ್ಯ','ಸಂಬಂಧಿತ ಮಾಹಿತಿ ಇಲ್ಲ.','ಓದಿ','ಪ್ರಶ್ನೆ ಕೇಳಿ','ದಿನಾಂಕ, ಚೀಲ ಅಥವಾ ಸುತ್ತೋಲೆಗಳ ಬಗ್ಗೆ ಕೇಳಿ.','ಪೋಷಕರ ಪ್ರಶ್ನೆಗಳು','ಸ್ವೀಕೃತಿ ದೃಢೀಕರಣಗಳು'],
  'hi-IN':['हिन्दी','मैं कैसे मदद करूँ?', 'कल बैग में क्या रखें?', 'अंतिम तिथि क्या है?', 'कार्यक्रम कब हैं?', 'परिपत्र दिखाएँ','अनुवाद उपलब्ध नहीं · मूल पाठ','संबंधित जानकारी नहीं मिली।','सुनें','सवाल पूछें','तारीख, बैग या परिपत्र के बारे में पूछें।','अभिभावकों के सवाल','प्राप्ति की पुष्टि'],
  'ta-IN':['தமிழ்','எப்படி உதவலாம்?', 'நாளை என்ன கொண்டு வர வேண்டும்?', 'கெடு எப்போது?', 'நிகழ்ச்சிகள் எப்போது?', 'சுற்றறிக்கைகளைக் காட்டு','மொழிபெயர்ப்பு இல்லை · மூல உரை','தொடர்புடைய தகவல் இல்லை.','படித்துக் காட்டு','கேள்வி கேளுங்கள்','தேதி, பை அல்லது சுற்றறிக்கை பற்றிக் கேளுங்கள்.','பெற்றோர் கேள்விகள்','பெறப்பட்டதற்கான உறுதிகள்']
 }
 const lang=$('aiLang')
 for(const [code,words] of Object.entries(languages))lang.add(new Option(words[0],code))
 lang.onchange=()=>{
  stopMic()
  input.placeholder=languages[lang.value]?.[9]||'Ask about school…'
  syncContext()
  thread.scrollTop=0
 }
 function translated(q){
  const code=lang.value,w=languages[code]
  if(!w||!/[\u0900-\u0cff]/u.test(q))return null
  if(role==='staff')return w[7]
  if(role==='school_admin'){
   const data=read('/insights')
   if(q===w[11])return w[11]+'\n'+Object.entries(data.topics).map(([k,v])=>k+' · '+v).join('\n')
   return q===w[12]?w[12]+' · '+data.acknowledged+' / '+data.deliveries:w[7]
  }
  const {today,tomorrow}=schoolDays()
  const kind=q===w[2]||/బ్యాగ్|తీసుకెళ్లాలి|ಚೀಲ|ತರಬೇಕು|बैग|பை|கொண்டு வர/.test(q)?2:
   q===w[3]||/గడువు|ಗಡುವು|अंतिम|கெடு/.test(q)?3:
   q===w[4]||/ఎప్పుడు|ಯಾವಾಗ|कब|எப்போது/.test(q)?4:
   q===w[5]||/సర్క్యులర్|ಸುತ್ತೋಲೆ|परिपत्र|सर्कुलर|சுற்றறிக்கை/.test(q)?5:0
  if(!kind)return w[7]+' '+w[10]
  const lines=[]
  for(const n of familyNotices){
   let detail=''
   if(kind===2&&n.bring_on===tomorrow)detail=(n.bag||[]).filter((_,i)=>!n.packed.includes(i)).join(', ')
   if(kind===3&&n.deadline>=today)detail=n.deadline
   if(kind===4&&n.event_date>=today)detail=n.event_date
   if(kind===5){
    const [label,...rest]=(n.translation||'').split('\n')
    detail=label===voiceTerms[code][0]&&rest.join('').trim()?rest.join('\n'):w[6]+'\n'+n.source
   }
   if(detail)lines.push(who(n)+' · '+n.title+' (#'+n.id+')\n'+detail)
  }
  return lines.length?w[kind]+'\n'+lines.join('\n\n'):w[7]
 }
 function speakable(row){
  const code=lang.value,text=row.textContent,synth=window.speechSynthesis
  if(!synth||!window.SpeechSynthesisUtterance)return
  const button=add(row,'button',languages[code]?.[8]||'Read aloud')
  thread.scrollTop=thread.scrollHeight
  button.onclick=()=>{
   if(synth.speaking){synth.cancel();return}
   stopMic()
   stopVoice()
   const utterance=new SpeechSynthesisUtterance(text)
   utterance.lang=code
   utterance.onerror=()=>{hint.textContent='Read aloud unavailable for this voice.'}
   synth.speak(utterance)
  }
 }
 // Recalculate after a saved checklist, acknowledgement or bag change.
 const hiddenTips=new Set()
 const tip=document.createElement('section')
 tip.id='aiTip'
 tip.setAttribute('aria-label','Suggested next step')
 $('brief').before(tip)
 function suggest(){
  tip.hidden=true
  tip.replaceChildren()
  if(role!=='parent'||familyView!=='home')return
  const {today,tomorrow}=schoolDays()
  const choices=[]
  for(const n of familyNotices){
   if(n.alerts===false)continue
   const task=n.tasks.findIndex((_,i)=>!n.done.includes(i))
   const pack=(n.bag||[]).filter((_,i)=>!n.packed.includes(i))
   if(n.deadline&&n.deadline<=tomorrow&&task>=0){
    const when=n.deadline<today?'Overdue':n.deadline===today?'Due today':'Due tomorrow'
    choices.push({n,key:'task'+task,priority:n.deadline<=today?0:2,date:n.deadline,
     title:when+' · '+n.tasks[task],target:'cards',label:'Review task'})
   }
   if(n.bring_on>=today&&n.bring_on<=tomorrow&&pack.length){
    choices.push({n,key:'bag',priority:n.bring_on===today?1:3,date:n.bring_on,
     title:(n.bring_on===today?'Pack today':'Pack for tomorrow')+' · '+pack[0]+(pack.length>1?' + '+(pack.length-1)+' more':''),
     target:'bags',label:'Open packing list'})
   }
   if(!n.acknowledged)choices.push({n,key:'read',priority:4,date:n.published,
    title:'Awaiting acknowledgement · '+n.title,target:'cards',label:'Review notice'})
  }
  const id=c=>[c.n.child,c.n.id,c.key].join('/')
  const c=choices.sort((a,b)=>a.priority-b.priority||a.date.localeCompare(b.date)).find(c=>!hiddenTips.has(id(c)))
  if(!c)return
  tip.hidden=false
  const info=add(tip,'div','')
  add(info,'small','Suggested next step · '+who(c.n))
  add(info,'strong',c.title)
  add(info,'small','Circular #'+c.n.id+' · '+c.n.title)
  add(tip,'button',c.label).onclick=()=>{
   const target=$(c.target).querySelector('[data-receipt="'+c.n.id+'-'+c.n.child+'"]')
   if(target){
    target.tabIndex=-1
    target.focus({preventScroll:true})
    target.scrollIntoView({block:'center'})
   }
  }
  const dismiss=add(tip,'button','Dismiss')
  dismiss.className='alt'
  dismiss.onclick=()=>{hiddenTips.add(id(c));suggest()}
 }
 const classWords={
  'hi-IN':['आज की उपस्थिति','आज का होमवर्क','उपस्थित','अनुपस्थित','देर से','कोई रिकॉर्ड नहीं'],
  'kn-IN':['ಇಂದಿನ ಹಾಜರಾತಿ','ಇಂದಿನ ಮನೆಕೆಲಸ','ಹಾಜರು','ಗೈರು','ತಡವಾಗಿ','ದಾಖಲೆ ಇಲ್ಲ'],
  'te-IN':['నేటి హాజరు','ఈ రోజు ఇంటి పని','హాజరు','గైర్హాజరు','ఆలస్యం','వివరాలు లేవు'],
  'en-IN':["Today's attendance","Homework due today","Present","Absent","Late","No records"]
 }
 function classLabels(){
  return classWords[lang.value]||(!languages[lang.value]?classWords['en-IN']:null)
 }
 async function answerClass(q,labels){
  const seq=++sequence
  const selected=profile()?.id
  try{
   const data=await request('/api/pilot/classroom')
   if(seq!==sequence)return
   const names=new Map(data.students.filter(s=>!selected||selected===s.id).map(s=>[s.id,s.name+' · '+s.section]))
   const lines=q===labels[0]?data.attendance.filter(a=>a.day===data.today&&names.has(a.child)).map(a=>names.get(a.child)+' · '+labels[{Present:2,Absent:3,Late:4}[a.status]]):
    data.homework.filter(t=>names.has(t.child)&&!t.submission&&t.due===data.today).map(t=>names.get(t.child)+' · '+t.assignment)
   speakable(bubble([data.today,...(lines.length?lines:[labels[5]])].join('\n')))
  }catch{if(seq===sequence)bubble('Could not load classroom records.')}
 }
 function syncContext(){
  suggest()
  if(activeScope!==scope()){activeScope=scope();reset();return}
  const parent=role==='parent'
  $('aiScope').textContent=parent?[(profile()?who(profile()):'Everyone'),views[familyView]].join(' · '):'School office'
  const root=$('aiPrompts')
  root.replaceChildren()
  const w=languages[lang.value]
  thread.querySelector('h2').textContent=w?.[1]||'How can I help today?'
  thread.querySelector('p').textContent=w?(parent?w[10]:w[11]):'Use the current selection or ask about school policies. Changing child or role clears this chat.'
  if(pilot&&parent&&classLabels()){
   for(const label of classLabels().slice(0,2))add(root,'button',label).onclick=()=>send(label)
  }
  if(role==='staff'){
   for(const q of ['Which classes can I teach?','How do I publish homework?','What are school timings?'])add(root,'button',q).onclick=()=>send(q)
   return
  }
  if(w){
   for(const q of (parent?w.slice(2,6):w.slice(11)))add(root,'button',q).onclick=()=>send(q)
   return
  }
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
 for(const id of ['profiles','familyTabs','tryParent','tryAdmin','cards','brief'])
  if($(id))observer.observe($(id),{childList:true,attributes:true,attributeFilter:['aria-pressed'],subtree:true})
 function reportData(){
  const child=profile()
  return read('/reports').filter(r=>!child||(r.student===child.student&&r.section===child.section))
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
     if(pilot&&familyView!=='meeting'){row.textContent='Open Meeting prep to review the latest draft first.';return}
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
   const row=bubble(pilot?'Family reminder time · India. Saves your preference only.':'Family reminder time · India\nThis only changes the demo preference. No messages are sent.')
   const select=$('preferences').elements.hour.cloneNode(true)
   select.setAttribute('aria-label','Reminder hour')
   select.value=String(read('/reminders').hour)
   row.append(select)
   add(row,'button',pilot?'Save reminder time':'Save demo time').onclick=async()=>{
    if(pilot){
     try{
      const prefs=await request(api+'/reminders')
      await request(api+'/reminders','PUT',{...prefs,hour:Number(select.value)})
      $('preferences').elements.hour.value=select.value
      row.textContent='Saved · '+select.selectedOptions[0].text+' IST. No external message scheduled.'
     }catch{row.textContent='Could not save reminder settings.'}
     return
    }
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
  if(role==='staff'){
   if(q.includes('classes can i teach'))return $('teacherBox').textContent
   if(q.includes('publish homework'))return 'Prepare a draft for your class and save it for administrator review.'
   return null
  }
  if(role==='school_admin'){
   const d=read('/insights')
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
  const category=/pack|tomorrow.s bag|prepare for tomorrow|bring tomorrow/.test(q)?'pack':/miss.*yesterday|yesterday.*lesson/.test(q)?'lesson':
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
   if(category==='summary')result=[n.source.slice(0,160),n.deadline?'Due '+n.deadline:'',n.tasks.filter(task=>!n.source.includes(task)).join(' · ')].filter(Boolean).join('\n')
   if(result)lines.push(who(n)+' · '+n.title+' (#'+n.id+')\n'+result)
  }
  return lines.join('\n\n')||'No matching details in the selected circulars.'
 }

 function reset(){
  sequence++
  data={}
  window.speechSynthesis?.cancel()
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
  if(pilot&&role==='parent'&&classLabels()?.slice(0,2).includes(q))return answerClass(q,classLabels())
  if(pilot){
   const seq=++sequence
   const paths=role==='parent'?['/reports','/reminders']:role==='school_admin'?['/insights']:[]
   try{
    const entries=await Promise.all(paths.map(async path=>[path,await request(api+path)]))
    if(seq!==sequence)return
    data=Object.fromEntries(entries)
   }catch{if(seq===sequence)bubble('Could not load your school records. Please sign in again.');return}
  }
  const answer=translated(q)
  if(answer!==null){speakable(bubble(answer));return}
  if(actions(q))return
  const local=localAnswer(q)
  if(local!==null){speakable(bubble(local));return}
  if(profiles.some(p=>q.toLowerCase().includes(p.student.toLowerCase()))||/report|my child.s (marks|grades)|my (marks|grades)/i.test(q)){
   bubble('Choose a child and use the report or circular suggestions. Please leave names and personal details out of school policy questions.')
   return
  }
  const row=bubble('Checking school information…')
  const controller=pending=new AbortController()
  $('aiSend').disabled=true
  const timeout=setTimeout(()=>controller.abort(),30000)
  try{
   const response=await fetch('/api/chat',{method:'POST',signal:controller.signal,
    headers:{'Content-Type':'application/json',...(pilot?{Authorization:'Bearer '+token}:{})},body:JSON.stringify({question:q})})
   if(!response.ok)throw Error()
   const data=await response.json()
   row.textContent=data.answer
   if(data.needs_staff)add(row,'small','Staff review needed · No message was sent.')
   else{
    const sources=data.sources?.length?data.sources.map(s=>[s.source,s.topic].filter(Boolean).join(' · ')):[data.source]
    for(const source of new Set(sources.filter(Boolean)))add(row,'small','Source · '+source)
   }
   if(controller===pending)speakable(row)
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
 layout()
}
if(window.pilotSignedIn)window.startPilotAssistant=mountAssistant
else mountAssistant()
