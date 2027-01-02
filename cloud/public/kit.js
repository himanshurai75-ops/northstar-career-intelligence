'use strict'
const NorthstarKit=(()=>{
 const phrases=['healthcare operations','clinical operations','business operations','operational excellence','customer experience','patient experience','customer success','customer support','customer service','workforce management','workforce planning','capacity planning','resource allocation','stakeholder management','service delivery','team leadership','team management','people management','project management','program management','process improvement','process optimization','quality assurance','quality management','performance management','digital health','telehealth','telemedicine','clinic operations','hospital operations','multi site','p&l','budgeting','revenue growth','cost management','retention','training','coaching','hiring','forecasting','analytics','reporting','compliance','audits','automation','crm','ehr','emr','sql','tableau','excel','power bi','mixpanel','metabase','csat','nps','sla','kpi','sop','six sigma','lean','bpo','saas','salesforce','operations','leadership','strategy','diagnostics','healthcare','healthtech','pharmaceuticals','insurance','retail','wellness','logistics','supply chain']
 const clean=s=>' '+String(s||'').toLowerCase().replace(/p\s*&\s*l/g,'p&l').replace(/[^a-z0-9&]+/g,' ').replace(/\b(kpi|sla|sop|clinic|hospital|audit)s\b/g,'$1').trim()+' '
 const has=(s,p)=>s.includes(' '+p+' ')
 function compare(text,cv){
  const jd=clean(text),resume=clean(cv)
  const terms=phrases.filter(t=>has(jd,t)).filter((t,i,all)=>!all.some(q=>q!==t&&has(' '+q+' ',t)))
  const matched=terms.filter(t=>has(resume,t)),missing=terms.filter(t=>!has(resume,t))
  const lines=[...new Set(cv.split(/\n/).map(l=>l.trim()).filter(l=>l.length>=35&&l.length<=340&&!/@|https?:|^\+?\d[\d ()-]{8,}/i.test(l)))]
  const evidence=lines.map(line=>({line,score:matched.filter(t=>has(clean(line),t)).length})).filter(x=>x.score).sort((a,b)=>b.score-a.score||Number(/\d/.test(b.line))-Number(/\d/.test(a.line))).slice(0,3).map(x=>x.line)
  return {matched,missing,evidence,total:terms.length}
 }
 function compose(role,org,cv,name,analysis,status,template='Executive',contact=''){
  const {matched,evidence}=analysis
  const target=role+(org?' at '+org:'')
  const lines=cv.trim().split('\n')
  const section=lines.findIndex((l,i)=>i>0&&/^(summary|profile|professional|experience|skills|executive|career|key results)/i.test(l.trim()))
  const pos=section<0?Math.min(3,lines.length):Math.min(5,section)
  const selected=template==='Executive'?evidence.filter(l=>/\d/.test(l)).slice(0,2):[]
  const focus=['Target role · '+role,selected.length?'Selected results\n'+selected.join('\n'):'',matched.length?'Relevant skills and experience\n'+matched.slice(0,template==='Compact'?5:10).join(template==='ATS'?', ':'  •  '):''].filter(Boolean).join('\n\n')
  let bullets=0
  const rest=lines.slice(pos).filter(l=>{
   if(!/^\s*[•●*-]\s*/.test(l)){if(l.trim())bullets=0;return true}
   if(selected.includes(l.trim()))return false
   return template!=='Compact'||++bullets<=2
  })
  const resume=[lines.slice(0,pos).join('\n'),focus,rest.join('\n')].filter(Boolean).join('\n\n')
  const example=evidence[0]?.replace(/^[•\s–-]+/,'')
  const proof=example?'A relevant example from my work is the following.\n'+example:matched.length?'My experience includes '+matched.slice(0,3).join(', ')+'.':'[Add a specific, verifiable result relevant to this role.]'
  const goal=matched[0]?'how I could support your priorities in '+matched[0]:'the priorities for the first 90 days'
  const letter=['Dear Hiring Team,','I am applying for the '+role+' position'+(org?' at '+org:'')+'.',proof,'I would welcome a conversation about '+goal+'. Thank you for considering my application.','Regards,\n'+(name||'[Your name]')].join('\n\n')
  const message=/expired|dismiss/i.test(status)?'I saw that the '+target+' opening has closed. Are there similar opportunities on your team?':/applied|screening|interview/i.test(status)?'I applied for '+target+'. Could I share a short plan for the first 30 days?':'I’m interested in '+target+'. Is the role still open, and could you point me to the right person to contact?'
  return {Resume:resume,'Cover letter':letter,Outreach:[contact?'Hello '+contact+',':'Hello,',message,matched.length?'My background includes '+matched.slice(0,3).join(', ')+'.':'','Thank you'+(name?',\n'+name:'.')].filter(Boolean).join('\n\n')}
 }
 const xml=s=>s.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g,'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
 function docx(text,zip,template='Executive'){
  const enc=zip.strToU8,ns='http://schemas.openxmlformats.org/'
  const body=text.split(/\r?\n/).map((l,i)=>{
   const heading=/^(summary|education|skills|experience|work history|certifications|professional experience|relevant skills and experience|key achievements|target role · .+)$/i.test(l.trim())
   const bold=heading||(!i&&l.length<55&&!/^Dear /i.test(l))
   return '<w:p><w:pPr>'+(bold?'<w:keepNext/>':'')+'<w:spacing w:after="80"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'+(bold?'<w:b/><w:color w:val="105B5A"/>':'')+'<w:sz w:val="'+(bold?26:22)+'"/></w:rPr><w:t xml:space="preserve">'+xml(l)+'</w:t></w:r></w:p>'
  }).join('')
  return zip.zipSync({
   '[Content_Types].xml':enc('<Types xmlns="'+ns+'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'),
   '_rels/.rels':enc('<Relationships xmlns="'+ns+'package/2006/relationships"><Relationship Id="rId1" Type="'+ns+'officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'),
   'word/document.xml':enc('<w:document xmlns:w="'+ns+'wordprocessingml/2006/main"><w:body>'+(template==='ATS'?body.replaceAll('105B5A','111111'):template==='Compact'?body.replaceAll('w:after="80"','w:after="40"'):body)+'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="900" w:bottom="900" w:left="1000" w:right="1000"/></w:sectPr></w:body></w:document>')
  })
 }
 function email(to,subject,body,files){
  if(/[\r\n]/.test(to+subject))throw Error('Invalid header')
  const boundary='ns-'+crypto.randomUUID()
  function b64(bytes){let out='';for(let i=0;i<bytes.length;i+=8192)out+=String.fromCharCode(...bytes.subarray(i,i+8192));return btoa(out)}
  const enc=s=>b64(new TextEncoder().encode(s))
  const wrap=s=>s.match(/.{1,76}/g).join('\r\n')
  const parts=['X-Unsent: 1','To: '+to,'Subject: =?UTF-8?B?'+enc(subject.slice(0,120))+'?=','MIME-Version: 1.0','Content-Type: multipart/mixed; boundary="'+boundary+'"','','--'+boundary,'Content-Type: text/plain; charset=UTF-8','Content-Transfer-Encoding: base64','',wrap(enc(body))]
  for(const [file,data] of Object.entries(files))parts.push('--'+boundary,'Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document','Content-Disposition: attachment; filename="'+file.replace(/[^a-z0-9_. -]/gi,'_')+'"','Content-Transfer-Encoding: base64','',wrap(b64(data)))
  return parts.concat('--'+boundary+'--','').join('\r\n')
 }
 function prioritize(jobs,profile){
  const chunks=s=>String(s||'').split(/[,;\n]+/).map(v=>clean(v).trim()).filter(Boolean)
  const roles=chunks(profile.roles),domains=chunks(profile.industries),places=chunks(profile.locations)
  const excluded=chunks(profile.exclude).map(x=>x.replace(/^unrelated /,''))
  const terms=[...new Set(roles.flatMap(t=>t.split(' ')).filter(t=>t.length>2&&!['head','manager','senior','general','associate','director','lead','chief','business','vice','president','the'].includes(t)))]
  return jobs.map(job=>{
   if(job.needsReview)return {...job,priority:0,why:''}
   const title=clean(job.title),context=clean([job.company,job.title,job.jd?.slice(0,350)].join(' '))
   const functional=terms.find(t=>has(title,t))||(/\b(operations|ops|service delivery|customer experience|customer support|cx|telehealth|patient experience|clinic management|operational excellence)\b/.exec(title)?.[0])
   const salesOnly=excluded.includes('pure sales')&&has(title,'sales')&&!functional
   const digest=/\b\d+\s+(?:more|new|other)\b.{0,140}\b(?:jobs?|openings?|opportunities)\b/i.test(job.title)
   const blocked=digest||salesOnly||excluded.some(x=>has(title,x)||x==='engineering'&&/\b(engineer|developer|devops|architect|programmer)\b/.test(title))
   const exact=roles.filter(x=>has(title,x)).sort((a,b)=>b.length-a.length)[0],term=functional
   const seniorOnly=['senior manager','director','associate director','gm'].includes(exact)
   const health=domains.some(x=>/telehealth|clinic|healthcare|digital health/.test(x))&&/\b(healthcare|health|hospital|clinic|telehealth|diagnostics|patient|wellness)\b/.test(context)
   const sector=domains.find(x=>has(context,x)),place=places.find(x=>has(clean(job.place),x))
   const score=Number.parseFloat(job.score)||0
   const reason=[...new Set([exact,term,sector||(health?'healthcare':''),place].filter(Boolean))]
   const priority=blocked?0:((exact&&(!seniorOnly||sector||health))||term||score>=80)?(exact?3:0)+(term?5:0)+(health?4:sector?1:0)+(place?1:0)+(score>=80?3:0):0
   return {...job,priority,why:priority?(reason.join(' · ')||'High workbook score'):''}
  }).sort((a,b)=>b.priority-a.priority)
 }
 // Keep the entire capture history under LinkedIn posts. A hiring signal needs
 // dated evidence, a profile match, a hiring invitation and no tracked duplicate.
 function hiringSignals(posts,profile,tracked,now=Date.now()){
  const key=r=>/\/(?:posts\/[^/?#]*?[-_]|feed\/update\/urn:li:activity:)(\d{10,})(?:[/?#-]|$)/i.exec(r.url||'')?.[1]
  const seen=new Set(tracked.map(key).filter(Boolean)),copies=new Set()
  const roles=tracked.filter(r=>r.company&&r.title).map(r=>[clean(r.company),clean(r.title)])
  return posts.filter(r=>{
   const id=key(r)
   if(!id||seen.has(id)||r.needsReview)return false
   const body=[r.title,r.detail,r.jd].filter(Boolean).join(' ')
   const text=clean(body)
   const headline=String(r.title||'').trim().split(/\n\s*\n/)[0].slice(0,155)
   const opening=clean(headline+' '+String(r.detail||'').slice(0,155))
   if(!/\b(hiring|we re looking for|we are looking for|join (my|our) team|vacancy|open position|recruiting|applications invited)\b/.test(opening)||
      /\b(opentowork|open to work|exploring my next|seeking opportunities|excited to join|looking for a job|position filled|applications closed|no longer hiring)\b/.test(text))return false
   if(roles.some(([co,title])=>text.includes(co)&&text.includes(title)))return false
   const published=String(r.published||'').trim()
   const age=/^LI feed\s*\|\s*([^|]+)\|/i.exec(r.detail||'')?.[1].trim()
   const relative=/^(\d+)([mhd])$/i.exec(age||'')
   const iso=v=>/^\d{4}-\d\d-\d\dT[\d:.]+(Z|[+-]\d\d:\d\d)$/i.test(v)?Date.parse(v):NaN
   let at=iso(published)
   if(!Number.isFinite(at))at=iso(age)
   if(!Number.isFinite(at)&&relative){
    const observed=String(r.date||'').replace(/ IST$/,'')
    const start=/^\d{4}-\d\d-\d\d \d\d:\d\d(:\d\d)?$/.test(observed)?Date.parse(observed.replace(' ','T')+'+05:30'):iso(observed)
    if(start>now)return false
    at=start-Number(relative[1])*({m:60000,h:3600000,d:86400000})[relative[2].toLowerCase()]
   }
   if(!(at<=now&&now-at<72*3600000))return false
   if(!prioritize([{...r,score:'',title:headline}],profile)[0].priority)return false
   const fingerprint=clean(r.jd||r.title).trim().slice(0,160)
   if(fingerprint.length>=65&&copies.has(fingerprint))return false
   copies.add(fingerprint)
   seen.add(id)
   return true
  })
 }
 return {compare,compose,docx,email,prioritize,hiringSignals}
})()
if(typeof module!=='undefined')module.exports=NorthstarKit
