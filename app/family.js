// Family tools consume only the signed-in account's published notices and reports.
let familyNotices=[], familyView='home'
function viewFamily(view){
 familyView=view
 for(const button of $('familyTabs').children)button.setAttribute('aria-pressed',button.dataset.view===view)
 for(const key of ['catchup','results','meeting','voice'])$(key).hidden=key!==view
 $('feed').hidden=!['home','inbox'].includes(view)
 for(const key of ['brief','bags'])$(key).hidden=view!=='home'
 $('heading').textContent=view==='home'?'School updates':'My circulars'
 if(view==='results'||view==='meeting')refreshReports().catch(e=>$('msg').textContent=e.message)
}
function setupFamily(){
 $('familyHome').hidden=role!=='parent'
 $('adminHome').hidden=role!=='school_admin'
 if(role==='school_admin')$('marksForm').onsubmit=action(sendReport)
 if(role!=='parent')return
 for(const button of $('familyTabs').children)button.onclick=() => viewFamily(button.dataset.view)
 $('absence').onsubmit=action(buildPlan)
 $('listen').onclick=action(listen)
 $('ask').onclick=action(ask)
 $('question').onkeydown=e=>{if(e.key==='Enter')$('ask').click()}
 viewFamily('home')
}
async function loadFamily(items){
 if(role==='parent'){
  familyNotices=items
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
   add(card,'h2',n.title+' · '+n.section)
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
 const data=await request(api+'/reports')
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

async function listen(){
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition
 if(!Recognition||!('processLocally' in Recognition.prototype)){
  throw Error('On-device speech is unavailable. Type the question instead.')
 }
 const engine=new Recognition()
 engine.lang=$('locale').value;engine.processLocally=true
 if(engine.processLocally!==true)throw Error('Use the keyboard on this device.')
 $('msg').textContent='Listening…'
 await new Promise((resolve,reject)=>{
  engine.onresult=e=>{$('question').value=e.results[0][0].transcript;resolve()}
  engine.onerror=()=>reject(Error('Check the microphone permission and local language pack, or type your question.'))
  engine.onend=()=>resolve()
  engine.start()
 })
 return 'Review your question, then search.'
}
const voiceTerms={
 'en-IN':['English','when','deadline','bag','What','is','the','for','my','on','are','to','do','i','a','of','please','school'],
 'te-IN':['Telugu','ఎప్పుడు','గడువు','బ్యాగ్'],
 'kn-IN':['Kannada','ಯಾವಾಗ','ಗಡುವು','ಚೀಲ'],
 'hi-IN':['Hindi','कब','अंतिम','बैग'],
 'ta-IN':['Tamil','எப்போது','கெடு','பை']
}
function ask(){
 const root=$('answer');root.replaceChildren()
 const lang=$('locale').value
 const [language,when,due,bag,...stop]=voiceTerms[lang]
 const tokens=s=>s.normalize().toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu)||[]
 const text=$('question').value.trim().toLowerCase()
 if(!text)throw Error('Enter a question or speak first.')
 const terms=new Set(tokens(text).filter(t=>![when,due,bag,...stop].map(x=>x.toLowerCase()).includes(t)))
 const matches=[]
 for(const n of familyNotices){
  const translation=n.translation?.startsWith(language+'\n')?n.translation.slice(language.length+1):''
  const content=translation||n.source
  const words=new Set(tokens(n.title+' '+content+' '+n.tasks.join(' ')))
  const score=[...terms].filter(t=>words.has(t)).length
  const fact=text.includes(bag)?n.bag?.join(', '):text.includes(due)?n.deadline:text.includes(when)?n.event_date:null
  if(score||(!terms.size&&fact))matches.push({n,score,content,fact,translation})
 }
 matches.sort((a,b)=>b.score-a.score)
 if(!matches.length)add(root,'p','No matching school notice. Try a topic from the circular or ask staff.')
 for(const m of matches.slice(0,3)){
  const card=add(root,'article','')
  add(card,'small','Circular #'+m.n.id+' · '+m.n.section)
  add(card,'h2',m.n.title)
  if(m.fact)add(card,'p',m.fact)
  add(card,'pre',m.content)
  if(!m.translation&&lang!=='en-IN')add(card,'small','Showing the original notice. No approved translation in this language.')
  add(card,'button','Read aloud').onclick=action(()=>{
   const code=m.translation?lang:'en-IN'
   const voice=window.speechSynthesis?.getVoices().find(v=>v.localService&&v.lang.startsWith(code.slice(0,2)))
   if(!voice)throw Error('No local voice is installed for this language.')
   speechSynthesis.cancel()
   const utterance=new SpeechSynthesisUtterance([m.fact,m.content].filter(Boolean).join('. '))
   utterance.lang=code;utterance.voice=voice;speechSynthesis.speak(utterance)
  })
 }
}
