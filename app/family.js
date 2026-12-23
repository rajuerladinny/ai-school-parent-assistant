// Family tools consume only the signed-in account's published notices and reports.
let familyNotices=[], familyView='home'
let profiles=[],selectedChild=null,loadingFamily=false
function who(n){return [n.student,n.section].filter(Boolean).join(' · ')}
function profile(){
 return profiles.find(p=>p.id===selectedChild)
}
function drawProfiles(){
 const root=$('profiles')
 root.hidden=!profiles.length
 root.replaceChildren()
 if(!profiles.length)return
 const options=[{id:null,student:'Everyone'},...profiles]
 for(const p of options){
  const button=add(root,'button','')
  button.setAttribute('aria-pressed',String(p.id===selectedChild))
  add(button,'span',p.id===null?String(profiles.length):Array.from(p.student)[0])
  add(button,'strong',p.student)
  add(button,'small',p.section||'Family')
  button.onclick=action(async()=>{
   if(loadingFamily||p.id===selectedChild)return
   stopVoice()
   const previous=selectedChild
   selectedChild=p.id
   try{await refresh()}catch(error){selectedChild=previous;throw error}
   $('question').value=''
   $('reportList').replaceChildren()
   $('meetings').replaceChildren()
   viewFamily(familyView)
  })
 }
}
function drawAlerts(){
 const root=$('childAlerts')
 root.replaceChildren()
 if(!profiles.length)return
 add(root,'h2','Include in family reminders')
 add(root,'small','Changes save immediately. Choose delivery channels below.')
 for(const p of profiles){
  const label=add(root,'label',who(p))
  const check=document.createElement('input')
  check.type='checkbox'
  check.checked=!!p.alerts
  label.prepend(check)
  check.onchange=async()=>{
   check.disabled=true
   try{
    const result=await request(api+'/children/'+p.id+'/alerts','PUT',{enabled:check.checked})
    p.alerts=result.enabled
    $('msg').textContent='Reminder choice saved for '+p.student+'.'
   }catch(error){check.checked=!!p.alerts;$('msg').textContent=error.message}
   finally{check.disabled=false}
  }
 }
}
function drawCalendar(items){
 const root=$('agenda')
 root.replaceChildren()
 if(!profiles.length)return
 const today=schoolDays().today
 const entries=[]
 for(const n of items){
  const dates=new Map()
  function record(date,kind){
   if(!date||date<today)return
   if(!dates.has(date))dates.set(date,[])
   dates.get(date).push(kind)
  }
  record(n.event_date,'Event')
  if(!n.tasks.length||n.done.length<n.tasks.length)record(n.deadline,'Due')
  if(n.bag?.length>n.packed.length)record(n.bring_on,'Pack')
  for(const [date,kinds] of dates)entries.push({date,n,kinds})
 }
 const box=add(root,'details','')
 box.open=true
 add(box,'summary',(profile()?profile().student+'’s calendar':'Family calendar')+' · '+entries.length)
 if(!entries.length)add(box,'p','No upcoming dates from school.')
 for(const {date,n,kinds} of entries.sort((a,b)=>a.date.localeCompare(b.date))){
  const line=add(box,'div','')
  line.className='dateRow'
  const day=add(line,'time',new Date(date+'T00:00:00Z').toLocaleDateString('en-IN',
   {day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}))
  day.dateTime=date
  const detail=add(line,'div','')
  add(detail,'small',who(n)+' · '+kinds.join(' + '))
  add(detail,'strong',n.title)
  add(detail,'small','Circular #'+n.id)
 }
}
function viewFamily(view){
 if(familyView==='voice')stopVoice()
 familyView=view
 for(const button of $('familyTabs').children)button.setAttribute('aria-pressed',button.dataset.view===view)
 for(const key of ['catchup','results','meeting','voice'])$(key).hidden=key!==view
 $('feed').hidden=!['home','inbox'].includes(view)
 for(const key of ['brief','bags','reminders','agenda'])$(key).hidden=view!=='home'
 $('heading').textContent=view==='home'?'School updates':'My circulars'
 if(view==='results'||view==='meeting')refreshReports().catch(e=>$('msg').textContent=e.message)
}
function setupFamily(){
 $('familyHome').hidden=role!=='parent'
 $('adminHome').hidden=role!=='school_admin'
 if(role==='school_admin')$('marksForm').onsubmit=action(sendReport)
 if(role!=='parent')return
 for(const button of $('familyTabs').children)button.onclick=() => viewFamily(button.dataset.view)
 $('preferences').onsubmit=action(async()=>{
  const form=$('preferences')
  const prefs={hour:Number(form.elements.hour.value)}
  for(const input of form.querySelectorAll('input'))prefs[input.name]=input.checked
  await request(api+'/reminders','PUT',prefs)
  return 'Reminder preferences saved.'
 })
 $('absence').onsubmit=action(buildPlan)
 $('listen').onclick=listen
 $('stopVoice').onclick=stopVoice
 $('locale').onchange=languageChanged
 $('question').oninput=()=>{stopVoice();$('answer').replaceChildren()}
 window.addEventListener('pagehide',stopVoice)
 languageChanged()
 $('ask').onclick=action(()=>ask())
 $('question').onkeydown=e=>{if(e.key==='Enter')$('ask').click()}
 viewFamily('home')
}
async function loadFamily(items){
 if(role==='parent'){
  const prefs=await request(api+"/reminders")
  profiles=items.children
  if(!profile())selectedChild=null
  familyNotices=items.items.filter(n=>selectedChild===null||n.child===selectedChild)
  drawProfiles()
  drawAlerts()
  suggestTopics()
  for(const [name,value] of Object.entries(prefs)){
   const field=$('preferences').elements.namedItem(name)
   if(name==='hour')field.value=String(value)
   else field.checked=value
  }
  $('plan').replaceChildren();$('answer').replaceChildren()
 }
 if(role==='school_admin')showInsights(await request(api+'/insights'))
}
function buildPlan(){
 const {start,end}=fields('absence'), root=$('plan')
 root.replaceChildren()
 if(start>end)throw Error('Check the order of the dates.')
 const days=new Map()
 for(const n of familyNotices){
  const date=n.lesson_date||new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Kolkata'}).format(new Date(n.published.replace(' ','T')+'Z'))
  if(date<start||date>end)continue
  if(!days.has(date))days.set(date,[])
  days.get(date).push(n)
 }
 if(!days.size)add(root,'article','No lessons or notices for these dates. Ask the teacher for missing work.')
 let i=0
 for(const date of [...days.keys()].sort()){
  const card=add(root,'article','')
  add(card,'small','CATCH-UP DAY '+(++i)+' · '+date)
  for(const n of days.get(date)){
   add(card,'h2',n.title+' · '+who(n))
   add(card,'pre',n.lesson||n.source)
   if(n.deadline)add(card,'small','Deadline · '+n.deadline)
   n.tasks.forEach((task,j)=>add(card,'p',(n.done.includes(j)?'✓ ':'• ')+task))
   add(card,'small','Source · Circular #'+n.id)
  }
 }
}
async function sendReport(){
 const v=fields('marksForm')
 v.marks=v.marks.trim().split(/\n/).filter(l=>l.trim()).map(line=>{
  const [subject,score,...topic]=line.split(',').map(t=>t.trim())
  if(!subject||!/^\d{1,3}$/.test(score)||Number(score)>100)throw Error('Enter a subject and a whole percentage on each line.')
  return {subject,score:Number(score),topic:topic.join(', ')}
 })
 if(!confirm('Send '+v.student+' · '+v.section+' · '+v.term+' to '+v.username+'?\n'+v.marks.map(m=>m.subject+' '+m.score+'%').join('\n')))return
 await request(api+'/reports','POST',v)
 $('marksForm').reset()
 return 'Report card sent.'
}
async function refreshReports(){
 const target=profile()
 const reports=await request(api+'/reports')
 if(target!==profile())return
 const data=reports.filter(r=>!target||(r.section===target.section&&r.student===target.student))
 for(const key of ['reportList','meetings']){
  $(key).replaceChildren()
  if(!data.length)add($(key),'article','No report cards yet. Your school can publish one for your family.')
 }
 for(const r of data){
  const name=[r.student,r.section,r.term,r.assessed].join(' · ')
  const card=add($('reportList'),'article','')
  add(card,'small',name)
  const hero=add(card,'div','');hero.className='hero'
  hero.append(illustration('star'))
  add(hero,'div',r.average+'% overall').className='metric'
  add(hero,'small','Equal weight per subject')
  if(r.change!==null)add(hero,'p',(r.change>0?'+':'')+r.change+' points vs previous term')
  for(const m of r.marks){
   add(card,'p',m.subject+' · '+m.score+'%')
   const bar=add(card,'progress','');bar.max=100;bar.value=m.score;bar.setAttribute('aria-label',m.subject)
  }
  add(card,'p','Highest mark · '+r.strongest)
  add(card,'h2','Practice suggestion');add(card,'p',r.practice)
  const form=add($('meetings'),'form','')
  add(form,'h2',name)
  const field=(title,tag,value)=>{const f=add(add(form,'label',title),tag,'');f.value=value;return f}
  const date=field('Meeting date','input','');date.type='date';date.value=r.meeting.meeting_date||''
  const q=field('Questions · one per line','textarea',r.meeting.questions.join('\n'));q.rows=7
  const notes=field('Private notes and next steps','textarea',r.meeting.notes);notes.rows=4
  add(form,'button','Save meeting plan')
  form.onsubmit=action(async()=>{
   await request(api+'/reports/'+r.id+'/meeting','PUT',{questions:q.value.split('\n').filter(v=>v.trim()),meeting_date:date.value||null,notes:notes.value})
   return 'Meeting plan saved.'
  })
 }
}
function showInsights(data){
 const root=$('metrics');root.replaceChildren()
 const card=add(root,'article','')
 const total=add(card,'h2',data.questions+' parent escalations')
 total.className='hero'
 total.append(illustration('books'))
 add(card,'p',data.opened+' opened · '+data.acknowledged+' acknowledged · '+data.deliveries+' current deliveries')
 const topics=Object.entries(data.topics)
 for(const [name,count] of topics){
  add(card,'p',name+' · '+count)
  const p=add(card,'progress','');p.max=data.questions;p.value=count;p.setAttribute('aria-label',name)
 }
 if(topics.length){
  const topic=topics[0][0]
  add(card,'h2','Suggested follow-up')
  add(card,'p',topic==='Other'?'Review uncategorised questions with staff.':'Clarify '+topic.toLowerCase()+' in the next school update.')
  add(card,'button','Prepare FAQ outline').onclick=()=>{
   $('upload').elements.text.value=topic+' · Frequently asked questions\nWhat should parents know?\n[Insert verified guidance and a school contact before review.]'
   $('upload').scrollIntoView()
  }
 }
}

const questionExamples={
 'en-IN':'Ask about a school notice', 'kn-IN':'ಶಾಲೆಯ ಪ್ರಕಟಣೆ ಬಗ್ಗೆ ಕೇಳಿ',
 'te-IN':'పాఠశాల ప్రకటన గురించి అడగండి', 'hi-IN':'स्कूल की सूचना के बारे में पूछें',
 'ta-IN':'பள்ளி அறிவிப்பைப் பற்றிக் கேளுங்கள்'
}
function suggestTopics(){
 const root=$('topics')
 root.replaceChildren()
 if(!familyNotices.length){
  add(root,'p','No published circulars to search yet.')
  return
 }
 add(root,'small','From your school')
 const today=schoolDays().today
 const current=familyNotices.filter(n=>!n.event_date||n.event_date>=today)
 for(const n of (current.length?current:familyNotices).slice(0,3)){
  const prompt=$('locale').value==='en-IN'&&n.event_date?'When is '+n.title+'?':n.title
  const button=add(root,'button',prompt+' · '+who(n))
  button.className='alt'
  button.onclick=()=>{
   $('question').value=prompt
   ask(n.id,n.child)
  }
 }
}
let recording=null,reading=null
function stopVoice(){
 const engine=recording
 recording=null
 if(engine)engine.abort()
 if(reading){
  reading=null
  window.speechSynthesis?.cancel()
 }
 $('listen').disabled=false
 $('stopVoice').hidden=true
 $('voiceStatus').textContent=''
}
function languageChanged(){
 stopVoice()
 $('answer').replaceChildren()
 const lang=$('locale').value
 $('question').lang=lang
 $('question').placeholder=questionExamples[lang]
 suggestTopics()
}
function listen(){
 stopVoice()
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition
 const status=$('voiceStatus')
 const fallback='On-device speech unavailable. Type your question or check the local language pack and microphone permission.'
 try{
  if(!Recognition||!('processLocally' in Recognition.prototype))throw Error()
  const engine=new Recognition()
  engine.lang=$('locale').value
  engine.processLocally=true
  if(engine.processLocally!==true)throw Error()
  recording=engine
  $('listen').disabled=true
  $('stopVoice').hidden=false
  status.textContent='Listening…'
  const finish=(message,transcript)=>{
   if(recording!==engine)return
   recording=null
   $('listen').disabled=false
   $('stopVoice').hidden=true
   if(transcript){
    $('question').value=transcript
    $('answer').replaceChildren()
   }
   status.textContent=message
  }
  engine.onresult=e=>{
   const text=e.results[0]?.[0]?.transcript?.trim()
   if(!text||text.length>300)return finish('Try a shorter question or type it below.')
   finish('Review your question, then search.',text)
  }
  engine.onerror=()=>finish(fallback)
  engine.onend=()=>finish('No speech detected. Try again or type your question.')
  engine.start()
 }catch{
  recording=null
  $('listen').disabled=false
  $('stopVoice').hidden=true
  status.textContent=fallback
 }
}
function readAnswer(code,text){
 stopVoice()
 const status=$('voiceStatus')
 const synth=window.speechSynthesis
 const voice=synth?.getVoices().find(v=>v.localService&&v.lang.split(/[-_]/)[0].toLowerCase()===code.slice(0,2))
 if(!voice||!window.SpeechSynthesisUtterance){
  status.textContent='No local voice available for this language. You can still read the answer.'
  return
 }
 const utterance=new SpeechSynthesisUtterance(text)
 utterance.lang=code
 utterance.voice=voice
 reading=utterance
 $('stopVoice').hidden=false
 status.textContent='Reading aloud…'
 const finish=message=>{
  if(reading!==utterance)return
  reading=null
  $('stopVoice').hidden=true
  status.textContent=message
 }
 utterance.onend=()=>finish('')
 utterance.onerror=()=>finish('Unable to read aloud. Check the local voice pack.')
 try{synth.speak(utterance)}catch{utterance.onerror()}
}
function originalLanguage(text){
 const scripts=[['kn-IN',/\p{Script=Kannada}/gu],['te-IN',/\p{Script=Telugu}/gu],
  ['hi-IN',/\p{Script=Devanagari}/gu],['ta-IN',/\p{Script=Tamil}/gu],['en-IN',/\p{Script=Latin}/gu]]
 return scripts.map(([locale,re])=>[locale,(text.match(re)||[]).length]).sort((a,b)=>b[1]-a[1])[0][0]
}
const voiceTerms={
 'en-IN':['English','when','deadline','bag','What','is','the','for','my','on','are','to','do','i','a','of','please','school'],
 'te-IN':['Telugu','ఎప్పుడు','గడువు','బ్యాగ్','ఏమిటి','ఏమి'],
 'kn-IN':['Kannada','ಯಾವಾಗ','ಗಡುವು','ಚೀಲ','ಏನು','ಯಾವುದು'],
 'hi-IN':['Hindi','कब','अंतिम','बैग','है','की','का','तारीख','में','क्या'],
 'ta-IN':['Tamil','எப்போது','கெடு','பை']
}
function ask(selectedId,child){
 stopVoice()
 const root=$('answer');root.replaceChildren()
 const lang=$('locale').value
 const [language,when,due,bag,...stop]=voiceTerms[lang]
 const tokens=s=>s.normalize().toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu)||[]
 const text=$('question').value.trim().toLowerCase()
 if(!text)throw Error('Enter a question or speak first.')
 const terms=new Set(tokens(text).filter(t=>![when,due,bag,...stop].map(x=>x.toLowerCase()).includes(t)))
 const matches=[]
 for(const n of familyNotices){
  if(selectedId!==undefined&&(n.id!==selectedId||n.child!==child))continue
  const [label,...lines]=(n.translation||'').split(/\r?\n/)
  const translation=label.trim()===language?lines.join('\n').trim():''
  const content=translation||n.source
  const words=new Set(tokens(n.title+' '+n.source+' '+content+' '+n.tasks.join(' ')))
  const score=[...terms].filter(t=>words.has(t)).length
  const query=new Set(tokens(text))
  const fact=query.has(bag)?n.bag?.join(', '):query.has(due)?n.deadline:query.has(when)?n.event_date:null
  if(selectedId!==undefined||(terms.size?score===terms.size:fact))matches.push({n,score,content,fact,translation})
 }
 matches.sort((a,b)=>b.score-a.score)
 if(!matches.length)add(root,'p','I couldn’t find a matching announcement in your school circulars. Try a notice title or check with your teacher.')
 for(const m of matches.slice(0,3)){
  const card=add(root,'article','')
  add(card,'small','Circular #'+m.n.id+' · '+who(m.n))
  add(card,'h2',m.n.title)
  if(m.fact)add(card,'p',m.fact)
  const code=m.translation?lang:originalLanguage(m.content)
  add(card,'pre',m.content).lang=code
  if(!m.translation&&lang!==code)add(card,'small','Showing the original notice. No approved translation in this language.')
  add(card,'button','Read aloud').onclick=()=>readAnswer(code,[m.fact,m.content].filter(Boolean).join('. '))
 }
}
