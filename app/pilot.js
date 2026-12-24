;(()=>{
 document.title='School pilot · Sign in'
 $('welcome').hidden=true
 $('login').elements.school_code.value='sunrise'
 $('login').elements.school_code.defaultValue='sunrise'
 $('login').querySelector('option[value="staff-auth"]').textContent='Teacher or school administrator'
 for(const key of ['file','ocr_language','language']){
  const el=$('upload').elements[key]
  el.disabled=true
  el.parentElement.hidden=true
 }
 $('upload').elements.text.required=true
 $('activate').onsubmit=action(async()=>{
  await request('/api/pilot/activate','POST',fields('activate'))
  $('activate').reset()
  $('activateBox').open=false
  return 'Password saved. Sign in with your school account.'
 })
 const preview=$('applyRoster')
 $('roster').oninput=()=>preview.hidden=true
 let checked=''
 $('roster').onsubmit=action(async()=>{
  const content=fields('roster').content
  preview.hidden=true
  const r=await request('/api/pilot/roster','POST',{content,apply:false})
  if(fields('roster').content!==content)return 'Roster changed. Preview again.'
  checked=content
  preview.hidden=false
  return r.count+' student links ready for review. Confirm to save.'
 })
 preview.onclick=action(async()=>{
  if(checked!==fields('roster').content||!checked)throw Error('Preview this roster first.')
  const r=await request('/api/pilot/roster','POST',{content:checked,apply:true})
  preview.hidden=true
  checked=''
  $('roster').reset()
  return r.count+' student links saved.'
 })
 window.pilotSignedIn=async()=>{
  $('activateBox').hidden=true
  $('activate').reset()
  const info=await request('/api/pilot/session')
  document.title=info.school+' · School pilot'
  document.querySelector('header a').lastChild.textContent=info.school
  const setup=$('schoolSetup'), review=$('schoolReview')
  const paint=profile=>{
   const prefix={Book:'',Sun:'☀ ',Leaf:'🌿 '}[profile.emblem]
   const brand=document.querySelector('header a')
   brand.querySelector('svg').style.display=prefix?'none':''
   brand.lastChild.textContent=prefix+profile.title
   document.title=profile.title+' · School pilot'
   $('knownClasses').replaceChildren()
   const sections=role==='staff'?info.sections:profile.sections
   for(const section of sections)add($('knownClasses'),'option',section).value=section
   for(const field of document.querySelectorAll('input[name=section]'))field.setAttribute('list','knownClasses')
  }
  paint(info.profile)
  if(role==='school_admin'){
   $('setupBox').hidden=false
   setup.elements.title.value=info.profile.title
   setup.elements.emblem.value=info.profile.emblem
   setup.elements.sections.value=info.profile.sections.join(', ')
   let pending
   setup.oninput=()=>{review.hidden=true;pending=null}
   setup.onsubmit=action(async()=>{
    const data=fields('schoolSetup')
    const sections=data.sections.split(',').map(s=>s.trim().toUpperCase())
    if(sections.length>50||sections.some(s=>!/^[A-Z0-9-]{1,20}$/.test(s))||new Set(sections).size!==sections.length)
     throw Error('Enter up to 50 different sections using letters, numbers and hyphens.')
    pending={...data,sections}
    review.querySelector('p').textContent=[data.title,data.emblem,sections.join(', ')].join(' · ')
    review.hidden=false
   })
   $('schoolSave').onclick=action(async()=>{
    if(!pending)throw Error('Review the changes first.')
    const saved=await request('/api/pilot/profile','PUT',pending)
    paint(saved)
    review.hidden=true
    return 'School settings saved.'
   })
  }
  if(role==='school_admin'){
   $('enrolBox').hidden=false
   const form=$('enrolForm'), confirm=$('confirmEnrol'), input=form.elements.content
   let checked=null
   const reset=()=>{checked=null;confirm.hidden=true;$('enrolReview').textContent=''}
   form.oninput=reset
   $('csvFile').onchange=action(async()=>{
    reset()
    const file=$('csvFile').files[0]
    if(!file)return
    input.value=''
    if(file.size>60000)throw Error('Choose a CSV under 60 KB.')
    const data=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())
    if(file===$('csvFile').files[0]){reset();input.value=data}
   })
   const send=(content,apply)=>request('/api/pilot/enrol','POST',{content,apply})
   form.onsubmit=action(async()=>{
    reset()
    const content=input.value
    const result=await send(content,false)
    if(content!==input.value)return 'Review edited rows again.'
    checked=content
    $('enrolReview').textContent=result.count+' students · '+result.families.length+' new families · '+result.families.join(', ')
    confirm.hidden=false
   })
   confirm.onclick=action(async()=>{
    if(!checked||checked!==input.value)throw Error('Review families first.')
    const result=await send(checked,true)
    reset()
    form.reset()
    form.hidden=true
    $('newCodes').value=Object.entries(result.invitations).map(([name,code])=>name+'  '+code).join('\n')
    $('codesBox').hidden=false
    return 'Families created. Save the one-time codes.'
   })
   $('clearCodes').onclick=()=>{$('newCodes').value='';$('codesBox').hidden=true;form.hidden=false}
  }
  $('rosterBox').hidden=role!=='school_admin'
  if(role==='staff'){
   $('teacherBox').hidden=false
   $('teacherBox').textContent='Teacher · '+info.name+' · Assigned classes · '+(info.sections.join(', ')||'None')
   document.querySelector('#welcome h1').textContent='Teacher workspace'
   $('intro').textContent='Prepare a lesson or homework draft for school approval. Send marks only to a verified class member.'
   $('adminHome').hidden=false
   $('insightBox').hidden=true
   $('marksForm').onsubmit=action(sendReport)
   for(const id of ['marksForm','draft'])$(id).elements.section.defaultValue=info.sections[0]||''
  }
  const brand=document.querySelector('header a')
  brand.className='demoBrand'
  brand.removeAttribute('href')
  if(role==='school_admin')document.querySelector('#welcome h1').textContent='School administration'
  const top=add(document.querySelector('header'),'button','Ask AI')
  top.id='askTop'
  top.setAttribute('aria-controls','assistant')
  $('aiHint').textContent='Fictional pilot · Leave out personal details.'
  document.querySelector('.aiTools a').remove()
  if(role==='parent'){
   const preview=add($('reminders'),'button','Preview notifications')
   preview.className='alt'
   const summary=add($('reminders'),'p','')
   preview.onclick=action(async()=>{
    const plan=await request('/api/pilot/notifications')
    summary.textContent='Tomorrow · '+plan.circulars.length+' circulars · '+plan.hour+':00 IST · '+(plan.channels.join(', ')||'No channels selected')+' · Preview only. Nothing sent.'
   })
   const check=add($('reminders'),'button','Test browser notification')
   check.type='button'
   check.className='alt'
   check.onclick=action(async()=>{
    if(!window.Notification||await Notification.requestPermission()!=='granted')return 'Browser notifications unavailable.'
    try{new Notification('School pilot',{body:'This is a test reminder.'})}
    catch{return 'Use a supported desktop browser to test notifications.'}
   })
  }
  window.startPilotAssistant()
 }
})()
