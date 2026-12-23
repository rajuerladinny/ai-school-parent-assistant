// The hosted demo runs the real family views against disposable in-tab state.
// Never submit these forms to a school service or persist visitor input.
;(()=>{
 const {today,tomorrow}=schoolDays()
 const day=offset=>new Date(Date.parse(today)+offset*86400000).toISOString().slice(0,10)
 const copy=value=>JSON.parse(JSON.stringify(value))
 const students=[{id:1,student:'Aanya',section:'5A',code:'S1',alerts:true},
                 {id:2,student:'Arun',section:'2B',code:'S2',alerts:true}]
 const preferences={tasks:true,events:true,packing:true,hour:18,email:false,whatsapp:false}
 let serial=10
 const stamp=()=>new Date().toISOString().slice(0,19).replace('T',' ')
 const notices=[
  {id:1,section:'5A',title:'Science exhibition',source:'The science exhibition starts at 9 AM tomorrow in the assembly hall. Bring your model and a project label.',
   translation:'Telugu\nసైన్స్ ప్రదర్శన రేపు ఉదయం 9 గంటలకు పాఠశాల సభాభవనంలో ప్రారంభమవుతుంది. మీ నమూనా, ప్రాజెక్టు లేబుల్ తీసుకురండి.',
   event_date:tomorrow,deadline:tomorrow,bring_on:tomorrow,bag:['Science model','Project label','Water bottle','Homework · Lab journal'],
   tasks:['Finish the model','Write a project label'],lesson_date:day(-1),lesson:'Draw the water cycle. Label evaporation, condensation and rainfall.'},
  {id:2,section:'2B',title:'Maths quiz',source:'Practise addition on page 12. Bring a pencil and eraser for the quiz tomorrow.',
   translation:'Kannada\nನಾಳೆ ಗಣಿತ ರಸಪ್ರಶ್ನೆ ಇದೆ. ಪುಟ 12 ರಲ್ಲಿರುವ ಕೂಡುವ ಲೆಕ್ಕಗಳನ್ನು ಅಭ್ಯಾಸ ಮಾಡಿ.',
   event_date:tomorrow,deadline:today,bring_on:tomorrow,bag:['Pencil case','Maths workbook'],tasks:['Complete page 12'],
   lesson_date:day(-1),lesson:'Practise adding two-digit numbers. Complete the first five sums on page 12.'},
  {id:3,section:'5A',title:'Library visit',source:'Our class will visit the library at 10 AM. Bring your library card.',
   translation:'Hindi\nपुस्तकालय की यात्रा सुबह 10 बजे होगी। अपना पुस्तकालय कार्ड लाएँ।',
   event_date:day(3),bring_on:day(3),bag:['Library card'],tasks:[]}
 ].map(n=>({...n,published:stamp(),digest:1}))
 const progress=new Map()
 function receipt(n,p){
  const key=n.id+'-'+p.id
  if(!progress.has(key))progress.set(key,{done:[],packed:[]})
  return progress.get(key)
 }
 receipt(notices[0],students[0]).done=[0]
 receipt(notices[0],students[0]).packed=[0]
 notices[1].opened=notices[1].acknowledged=true
 const reports=[]
 function addReport(v){
  const sorted=[...v.marks].sort((a,b)=>a.score-b.score)
  const low=sorted[0],best=sorted.at(-1)
  const average=Math.round(sorted.reduce((sum,m)=>sum+m.score,0)/sorted.length)
  const prev=reports.find(r=>r.student===v.student&&r.section===v.section)
  reports.unshift({...v,id:serial++,average,change:prev?average-prev.average:null,strongest:best.subject,
   practice:'Practise '+(low.topic||low.subject)+' for ten minutes. Try three questions and note what felt difficult.',
   meeting:{notes:'',meeting_date:null,questions:['How can we practise '+(low.topic||low.subject)+' at home?',
    'What worked well in '+best.subject+'?','What should we review next time?']}})
 }
 addReport({student:'Arun',section:'2B',term:'Term 1',assessed:day(-6),marks:[
  {subject:'Maths',score:90},{subject:'English',score:82,topic:'reading aloud'},{subject:'EVS',score:92}]})
 addReport({student:'Aanya',section:'5A',term:'Term 1',assessed:day(-5),marks:[
  {subject:'Maths',score:76,topic:'fractions'},{subject:'English',score:92},{subject:'Science',score:84}]})
 const sample='Art workshop\nJoin us tomorrow in the art room at 10 AM.\nBring coloured pencils\nComplete the sketch on page 8'
 const audience=n=>students.filter(p=>p.section===n.section)
 const published=()=>notices.filter(n=>n.published)
 function dashboard(){
  return {children:students,items:published().flatMap(n=>audience(n).map(p=>({
   ...n,...receipt(n,p),student:p.student,child:p.id,alerts:p.alerts
  })))}
 }
 function handle(path,method,body,digest){
  const [resource,id,op]=path.slice(api.length+1).split('/')
  if(resource==='dashboard')return dashboard()
  if(resource==='reminders'){
   if(method==='PUT')Object.assign(preferences,body)
   return preferences
  }
  if(resource==='children'){
   const p=students.find(s=>s.id===Number(id))
   p.alerts=body.enabled
   return body
  }
  if(resource==='reports'){
   if(method==='GET')return reports
   if(op==='meeting')reports.find(r=>r.id===Number(id)).meeting=body
   else{
    if(body.username!=='family'||!students.some(p=>p.code===body.student_code&&p.student===body.student&&p.section===body.section))throw Error('Use a student from the example roster.')
    if(reports.some(r=>r.student===body.student&&r.section===body.section&&r.term===body.term))throw Error('Choose a new term for this student.')
    addReport(body)
   }
   return {}
  }
  if(resource==='insights')return {questions:18,topics:{Transport:8,Assessments:6,Fees:4},
   deliveries:published().reduce((sum,n)=>sum+audience(n).length,0),opened:published().filter(n=>n.opened).length,
   acknowledged:published().filter(n=>n.acknowledged).length}
  if(resource==='staff')return notices.map(n=>({...n,total:audience(n).length,audience:audience(n).length,
   opened:Number(!!n.opened),acknowledged:Number(!!n.acknowledged)}))
  if(resource==='groups'){
   const {username,section,student,student_code,remove}=body
   if(username!=='family'||!section.trim())throw Error('Use the sample parent username family and a class.')
   if(remove){
    for(const list of [students,reports,notices])for(let i=list.length-1;i>=0;i--)if(list[i].section===section)list.splice(i,1)
   }else{
    if(!student.trim()||!student_code||students.some(s=>s.code===student_code||s.student===student&&s.section===section))throw Error('Use a new fictional student name and code.')
    students.push({id:serial++,student,code:student_code,section,alerts:true})
   }
   return {}
  }
  if(resource==='preview'){
   const source=body.get('text').trim()
   if(!source)throw Error('Paste a fictional announcement or use the example.')
   const lines=source.split(/\n/).map(line=>line.trim()).filter(Boolean)
   return {source,title:lines[0],method:'Browser preview',amounts:source.match(/(?:₹|INR)\s*[\d,]+/g)||[],
    dates:source.match(/\d{4}-\d{2}-\d{2}/g)||[],translation:'',
    tasks:lines.filter(line=>/\b(bring|pay|submit|return|complete|wear|sign|pack)\b/i.test(line)),
    defaults:{section:students[0]?.section||'5A',...(source===sample?{event_date:tomorrow,deadline:tomorrow,bring_on:tomorrow,bag:'Coloured pencils'}:{})}}
  }
  const n=notices.find(x=>x.id===Number(resource==='drafts'?id:resource))
  if(resource==='drafts'&&method==='POST'){
   notices.unshift({...body,id:serial++,published:null,digest:1})
   return {}
  }
  if(!n)throw Error('This demo notice is no longer available.')
  if(!n.published){
   if(n.digest!==digest)throw Error('Refresh before reviewing this notice.')
   if(method==='DELETE')notices.splice(notices.indexOf(n),1)
   else if(method==='PUT')Object.assign(n,body,{digest:n.digest+1})
   else if(id==='publish'){
    if(!audience(n).length)throw Error('Choose a class from the sample roster.')
    if(n.replaces){
     const old=notices.find(x=>x.published&&x.section===n.section&&x.id===n.replaces)
     if(!old)throw Error('Check the original circular number and section.')
     notices.splice(notices.indexOf(old),1)
    }
    n.published=stamp()
    return {recipients:audience(n).length}
   }
   return {}
  }
  if(id==='opened')n.opened=true
  else{
   const r=receipt(n,audience(n).find(p=>p.id===body.child))
   if(id==='bag')r.packed=body.packed
   if(id==='progress'){r.done=body.done;if(body.acknowledge)n.acknowledged=true}
  }
  return {}
 }
 demoRequest=(...args)=>copy(handle(...args))
 document.title='Sunrise Valley School · Family demo'
 const fill=(form,values)=>{for(const [k,v] of Object.entries(values))$(form).elements[k].value=v}
 fill('absence',{start:day(-1),end:today})
 fill('marksForm',{student:'Aanya',student_code:'S1',section:'5A',username:'family',term:'Term 2',assessed:today,
  marks:'Maths, 82, Fractions\nEnglish, 94, Poetry\nScience, 88, Water cycle'})
 fill('assign',{username:'family',section:'3C',student:'Riya',student_code:'S3'})
 fill('upload',{text:sample})
 for(const key of ['file','ocr_language','language'])$('upload').elements[key].parentElement.hidden=true
 $('upload').elements.text.parentElement.firstChild.textContent='Fictional announcement'
 $('upload').elements.file.disabled=true
 $('upload').querySelector('h2').after(Object.assign(document.createElement('p'),{textContent:'Edit this sample or paste fictional text. File scanning and AI translation are off in this demo.'}))
 $('marksForm').querySelector('small').textContent='Sample parent: family. Aanya · 5A · S1 or Arun · 2B · S2. Enter one subject per line.'
 $('preferences').querySelector('small').textContent='Practice only. No messages are sent. Reloading clears your choices.'
 $('meeting').querySelector('p').textContent='Use fictional notes. Changes last only until you reload this tab.'
 $('resetDemo').onclick=()=>location.reload()
 const shortcuts=add($('welcome'),'div','')
 shortcuts.id='shortcut'
 add(shortcuts,'button','New circular').onclick=()=>{
  if(!$('upload').elements.text.value)fill('upload',{text:sample})
  $('upload').scrollIntoView()
 }
 const report=add(shortcuts,'button','Add report card')
 report.className='alt'
 report.onclick=()=>{$('reportBox').open=true;$('reportBox').scrollIntoView()}
 async function switchTo(parent){
  stopVoice()
  role=parent?'parent':'school_admin'
  $('msg').textContent=''
  $('tryParent').setAttribute('aria-pressed',String(parent))
  $('tryAdmin').setAttribute('aria-pressed',String(!parent))
  $('staff').hidden=$('groups').hidden=$('welcome').hidden=parent
  $('feed').hidden=false
  $('heading').textContent='Drafts and publications'
  document.querySelector('#welcome h1').textContent='School office'
  $('intro').textContent='Publish a sample notice, then try the parent view. Nothing is sent to families.'
  $('insightBox').open=true
  for(const key of ['brief','agenda','bags','reminders'])$(key).hidden=true
  selectedChild=null
  setupFamily()
  await refresh()
  window.scrollTo(0,0)
 }
 $('tryParent').onclick=()=>switchTo(true)
 $('tryAdmin').onclick=()=>switchTo(false)
 switchTo(true)
})()
