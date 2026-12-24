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
    for(const item of plan.previews)add(summary,'span',' · '+item.channel+' · '+(item.status==='preview'?item.message:item.status))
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
  const classroom=$('classBox'), picker=$('classStudent'), isParent=role==='parent'
  const baseUrl='/api/pilot/'
  async function loadClass(){
   const data=await request(baseUrl+'classroom')
   const selected=picker.value
   picker.replaceChildren()
   for(const s of data.students)add(picker,'option',s.name+' · '+s.section+' · #'+s.id).value=s.id
   if(data.students.some(s=>String(s.id)===selected))picker.value=selected
   $('register').hidden=!picker.value
   const absent=data.attendance.filter(a=>a.day===data.today&&a.status==='Absent')
   classroom.querySelector('summary').textContent='Attendance and homework'+(absent.length?' · '+absent.length+' absent today':'')
   $('classInfo').textContent=picker.value?'School date · '+data.today+' · India':'No linked students.'
   classroom.hidden=false
   for(const id of ['attendance','assignment']){
    $(id).hidden=isParent
    $(id).elements.day.value=data.today
   }
   $('attendance').elements.day.max=data.today
   $('assignment').elements.day.min=data.today
   function renderClass(){
    const match=r=>String(r.child)===picker.value
    const days=data.attendance.filter(match), work=data.homework.filter(match)
    $('history').replaceChildren()
    $('workList').replaceChildren()
    if(!days.length)add($('history'),'p','No attendance recorded in the last 31 days.')
    for(const record of days)add($('history'),'p',record.day+' · '+record.status)
    if(!work.length)add($('workList'),'p','No homework assigned.')
    for(const t of work){
     const card=add($('workList'),'article','')
     add(card,'strong','Due '+t.due)
     add(card,'p',t.assignment)
     if(t.submission)add(card,'p','Submitted · '+t.submission)
     if(t.feedback)add(card,'p','Reviewed · '+t.feedback)
     if(t.feedback||isParent===Boolean(t.submission))continue
     const form=add(card,'form','')
     const input=add(add(form,'label',isParent?'Answer':'Feedback'),'textarea','')
     input.required=true
     input.maxLength=1000
     add(form,'button',isParent?'Submit homework':'Send feedback')
     form.onsubmit=action(async()=>{
      await request(baseUrl+'homework/'+t.id,'POST',{text:input.value})
      await loadClass()
      return 'Saved.'
     })
    }
   }
   picker.onchange=()=>{$('assignment').reset();$('assignment').elements.day.value=data.today;$('attendance').reset();$('attendance').elements.day.value=data.today;renderClass()}
   renderClass()
   classroom.dispatchEvent(new Event('refresh'))
  }
  for(const [form,route] of [['attendance','attendance'],['assignment','homework']]){
   $(form).onsubmit=action(async()=>{
    await request(baseUrl+route,'POST',{...fields(form),child:Number(picker.value)})
    $(form).reset()
    await loadClass()
    return 'Saved.'
   })
  }
  if(isParent){
   const panel=add($('classBox'),'details','')
   panel.id='weekly'
   add(panel,'summary','Weekly learning review')
   const report=add(panel,'div','')
   const load=async()=>{
    report.replaceChildren()
    if(!panel.open||!picker.value)return
    const id=picker.value, path=baseUrl+'learning/'+id
    const data=await request(path)
    if(id!==picker.value||!panel.open)return
    report.replaceChildren()
    add(report,'h2','Week of '+data.week)
    if(!data.subjects.length)add(report,'p','No assessments available yet.')
    for(const m of data.subjects){
     add(report,'strong',m.subject+' · '+m.score+'%')
     add(report,'p',m.assessed+(m.topic?' · '+m.topic:'')+(m.change===null?' · First result':' · '+(m.change>0?'+':'')+m.change+' points since previous result'))
     if(m.points_per_week!==null)add(report,'p','Estimated trend across '+m.observations+' assessment dates · '+m.points_per_week+' points per week')
    }
    for(const task of data.due)add(report,'p','Due '+task.due+' · '+task.assignment)
    const falling=data.subjects.filter(s=>s.observations>=3&&s.points_per_week<0&&s.change<0)
    for(const subject of falling){
     const warning=add(report,'article','')
     add(warning,'strong','Check in about '+subject.subject)
     add(warning,'p','The latest result and the overall trend are down. Ask the teacher whether the assessments covered similar material.')
    }
    const practice=add(report,'details','')
    practice.id='practice'
    add(practice,'summary','Maths practice and guided hints')
    const choice=add(add(practice,'label','Topic'),'select','')
    for(const topic of ['Fractions','Multiplication','Subtraction'])add(choice,'option',topic).value=topic
    if(/multipli/i.test(data.suggestion))choice.value='Multiplication'
    if(/subtract/i.test(data.suggestion))choice.value='Subtraction'
    const sheet=add(practice,'div','')
    function generate(){
     sheet.replaceChildren()
     const variants=Array.from({length:9},(_,i)=>i+2)
     const random=n=>Math.floor(Math.random()*n)
     for(let i=1;i<=5;i++){
      const a=variants.splice(random(variants.length),1)[0], b=2+random(8)
      let question,answer,hints
      if(choice.value==='Fractions'){
       question='What is 1/'+a+' of '+a*b+'?'
       answer=b
       hints=['Split the total into '+a+' equal groups.','Which number times '+a+' gives '+a*b+'?']
      }else if(choice.value==='Multiplication'){
       question=a+' × '+b
       answer=a*b
       hints=['Think of '+a+' equal groups of '+b+'.','Add '+b+' to '+(a-1)+' × '+b+'.']
      }else{
       question=(a*10+b)+' − '+(b+1)
       answer=a*10-1
       hints=['Subtract '+b+' first.','You now have '+a*10+'. Take one more away.']
      }
      const card=add(sheet,'article','')
      const form=add(card,'form','')
      const field=add(add(form,'label',i+'. '+question),'input','')
      field.type='number';field.required=true
      add(form,'button','Check answer')
      const explain=add(form,'button','Hint')
      explain.type='button'
      const feedback=add(card,'p','')
      feedback.setAttribute('aria-live','polite')
      let level=0
      explain.onclick=()=>{feedback.textContent=hints[Math.min(level++,1)]}
      form.onsubmit=e=>{
       e.preventDefault()
       feedback.textContent=Number(field.value)===answer?'Correct. Explain how you found it.':'Try again. '+hints[Math.min(level++,1)]
      }
     }
    }
    choice.onchange=generate
    generate()
    add(practice,'button','New worksheet').onclick=generate
    const print=add(practice,'button','Print worksheet')
    print.onclick=()=>{
     const paper=add(document.body,'div','')
     paper.id='worksheetPaper'
     add(paper,'h1',choice.value)
     for(const label of sheet.querySelectorAll('label'))add(paper,'p',label.textContent+'   __________')
     try{window.print()}finally{paper.remove()}
    }
    add(report,'h2',data.plan?'Your study plan':'Suggested study plan')
    add(report,'p','Start with the next deadline, then the lowest recent subject score. Edit the focus before saving.')
    const form=add(report,'form','')
    const focus=add(add(form,'label','Study focus'),'input','')
    focus.id='studyFocus';focus.value=data.plan?.focus||data.suggestion
    focus.maxLength=120
    focus.required=true
    const minutes=add(add(form,'label','Minutes per session'),'input','')
    minutes.type='number';minutes.min=5;minutes.max=60;minutes.required=true
    minutes.value=data.plan?.minutes||15
    const steps=add(form,'ol','')
    function preview(){
     steps.replaceChildren()
     for(const verb of ['Review an example','Try it independently','Explain it from memory']){
      add(steps,'li',verb+' · '+focus.value+' · '+minutes.value+' min')
     }
    }
    form.oninput=preview
    preview()
    add(form,'button','Save study plan').id='savePlan'
    form.onsubmit=action(async()=>{
     await request(path,'PUT',{focus:focus.value,minutes:Number(minutes.value)})
     await load()
     return 'Study plan saved.'
    })
   }
   const update=()=>load().catch(()=>{report.textContent='Reopen to retry.'})
   panel.ontoggle=update
   picker.addEventListener('change',update)
   classroom.addEventListener('refresh',update)
  }
  if(role==='staff'||isParent){
   const panel=add(classroom,'details','')
   panel.id='team'
   add(panel,'summary','Class messages and meetings')
   const thread=add(panel,'div','')
   let generation=0
   const load=async()=>{
    const version=++generation
    thread.replaceChildren()
    if(!panel.open||!picker.value)return
    const path=baseUrl+'team/'+picker.value
    const data=await request(path)
    if(version!==generation)return
    add(thread,'p','Shared with this family and all teachers assigned to this class. Use fictional details only.')
    for(const m of data.messages){
     add(thread,'strong',m.from_family?'Family':'Class teacher')
     add(thread,'p',m.body)
    }
    const form=add(thread,'form','')
    const body=add(add(form,'label','Message'),'textarea','')
    body.required=true;body.maxLength=600
    add(form,'button','Send message')
    form.onsubmit=action(async()=>{
     await request(path,'POST',{body:body.value})
     await load()
     return 'Message saved.'
    })
    add(thread,'h2','Meetings · India time')
    if(!data.slots.length)add(thread,'p','No upcoming appointments.')
    for(const slot of data.slots){
     const when=new Date(slot.starts).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'})
     add(thread,'p',slot.display_name+' · '+when+' · '+(slot.booked?'Booked':'Available'))
     if(!slot.booked&&isParent){
      const button=add(thread,'button','Book '+when)
      button.onclick=action(async()=>{
       await request(path+'/slots/'+slot.id,'POST',{})
       await load()
       return 'Appointment booked.'
      })
     }
    }
    if(!isParent){
     const offer=add(thread,'form','')
     const slot=add(add(offer,'label','Start time · 15-minute appointment'),'input','')
     slot.type='datetime-local';slot.step=900;slot.required=true
     add(offer,'button','Offer appointment')
     offer.onsubmit=action(async()=>{
      await request(path+'/slots','POST',{starts:slot.value})
      await load()
      return 'Appointment offered.'
     })
    }
    add(thread,'button','Refresh conversation').onclick=action(load)
   }
   const update=()=>load().catch(()=>{thread.textContent='Reopen to retry.'})
   panel.ontoggle=update
   picker.addEventListener('change',update)
   classroom.addEventListener('refresh',update)
  }
  if(role==='school_admin'||isParent){
   const panel=add(classroom,'details','')
   panel.id='services'
   add(panel,'summary','Bus updates and fees')
   const area=add(panel,'div','')
   let version=0
   const show=async()=>{
    const seq=++version
    area.replaceChildren()
    if(!panel.open||!picker.value)return
    const id=picker.value
    const data=await request(baseUrl+'services')
    if(seq!==version)return
    const record=data.items.find(x=>String(x.child)===id)||{}
    add(area,'h2','Bus updates')
    add(area,'p','School office updates · Refresh for the latest stop.')
    if(record.route){
     add(area,'strong',record.route+' · '+record.stage+' · '+record.stop)
     add(area,'p','Updated '+new Date(record.updated).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST')
    }else add(area,'p','No route information yet.')
    function editor(labels,button){
     const form=add(area,'form','')
     for(const [key,label,type] of labels){
      const control=add(add(form,'label',label),type==='select'?'select':'input','')
      control.name=key
      control.required=true
      if(type==='select'){
       for(const stage of ['Departed','Approaching','Arrived','Delayed','Cancelled'])add(control,'option',stage).value=stage
      }else{
       control.type=type
       if(type==='number'){control.min=0;control.max=1000000}
       control.maxLength=key==='route'?36:60
      }
      if(record[key]!=null)control.value=record[key]
     }
     add(form,'button',button)
     form.onsubmit=action(async()=>{
      const body=Object.fromEntries(new FormData(form))
      if('amount' in body)body.amount=Number(body.amount)
      await request(baseUrl+'services/'+id,'PUT',body)
      await show()
      return 'Saved.'
     })
    }
    if(!isParent)editor([['route','Route','text'],['stop','Stop','text'],['stage','Status','select']],'Update bus')
    add(area,'h2','Current school balance')
    if(record.amount!=null){
     add(area,'strong',record.reference+' · ₹'+record.amount)
     add(area,'p',!record.amount?'No balance due':(record.due<data.today?'Overdue since ':record.due===data.today?'Due today · ':'Due by ')+record.due)
    }else add(area,'p','No fee statement yet.')
    if(!isParent)editor([['reference','Statement label','text'],['amount','Outstanding rupees','number'],['due','Due date','date']],'Update balance')
    add(area,'button','Refresh updates').onclick=action(show)
   }
   const update=()=>show().catch(()=>{area.textContent='Reopen to retry.'})
   panel.ontoggle=update
   picker.addEventListener('change',update)
   classroom.addEventListener('refresh',update)
  }
  if(role==='staff'){
   const panel=add($('teacherBox'),'details','')
   panel.id='lesson'
   add(panel,'summary','Plan a lesson')
   const form=add(panel,'form','')
   const topic=add(add(form,'label','Learning goal'),'input','')
   topic.maxLength=100;topic.required=true
   const duration=add(add(form,'label','Length in minutes'),'select','')
   for(const n of [30,40,50])add(duration,'option',n).value=n
   add(form,'button','Create draft')
   const result=add(panel,'div','')
   form.oninput=()=>result.replaceChildren()
   form.onsubmit=e=>{
    e.preventDefault()
    result.replaceChildren()
    const label=topic.value.trim()
    if(!label)return
    const steps=['5 min · Ask what students already know about '+label,
      '10 min · Model one example and explain each step.',
      (Number(duration.value)-20)+' min · In pairs, try another example and compare methods.',
      '5 min · Exit ticket. Explain '+label+' in your own words.']
    for(const step of steps)add(result,'p',step)
    add(result,'button','Copy to review form').onclick=()=>{
     $('upload').elements.text.value=[label,...steps].join('\n')
     $('upload').elements.text.focus()
    }
   }
  }
  if(role==='school_admin'){
   const panel=add(document.body,'details','')
   $('setupBox').before(panel)
   panel.id='overview'
   add(panel,'summary','School overview')
   const summary=add(panel,'div','')
   const refresh=async()=>{
    const d=await request(baseUrl+'overview')
    summary.replaceChildren()
    add(summary,'h2','Family engagement · last 7 days')
    for(const [label,value,total] of [['Opened',d.opened,d.delivered],['Acknowledged',d.acknowledged,d.delivered],['Homework submitted · all time',d.submitted,d.assigned]]){
     add(summary,'p',label+' · '+value+' of '+total)
     if(total){
      const bar=add(summary,'progress','')
      bar.max=total;bar.value=value;bar.setAttribute('aria-label',label)
     }
    }
    add(summary,'h2','School operations')
    add(summary,'p',d.families+' linked families · '+d.links+' student links')
    add(summary,'p','Attendance today · '+d.marked+' recorded · '+d.absent+' absent')
    add(summary,'p',d.appointments+' upcoming booked meetings')
   }
   panel.ontoggle=()=>{if(panel.open)refresh().catch(()=>{summary.textContent='Reopen to retry.'})}
   add(panel,'button','Refresh overview').onclick=action(refresh)
  }
  await loadClass()
  window.startPilotAssistant()
 }
})()
