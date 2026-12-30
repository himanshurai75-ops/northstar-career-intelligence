export async function readResume(file){
 if(!file.size||file.size>5*1024*1024)throw Error('Select a non-empty file up to 5 MB.')
 const ext=file.name.toLowerCase().split('.').pop()
 const bytes=new Uint8Array(await file.arrayBuffer())
 let text=''
 if(ext==='txt')text=new TextDecoder('utf-8',{fatal:true}).decode(bytes)
 else if(ext==='docx'){
  const {unzipSync,strFromU8}=await import('./vendor/fflate.mjs')
  const entries=unzipSync(bytes,{filter:e=>e.name==='word/document.xml'&&e.originalSize<4000000})
  if(!entries['word/document.xml'])throw Error('Choose a standard Word document or export it as text.')
  const xml=strFromU8(entries['word/document.xml'])
  if(/<!DOCTYPE/i.test(xml))throw Error('Unsupported Word document.')
  const doc=new DOMParser().parseFromString(xml,'application/xml')
  text=Array.from(doc.getElementsByTagNameNS('*','p'),p=>Array.from(p.getElementsByTagNameNS('*','t'),t=>t.textContent).join('')).join('\n')
 }else if(ext==='pdf'){
  const pdf=await import('./vendor/pdf.min.mjs')
  pdf.GlobalWorkerOptions.workerSrc=new URL('./vendor/pdf.worker.min.mjs',import.meta.url).href
  const task=pdf.getDocument({data:bytes,isEvalSupported:false,useWasm:false,disableFontFace:true,stopAtErrors:true})
  try{
   const doc=await task.promise
   if(doc.numPages>25)throw Error('Please use a résumé of up to 25 pages.')
   for(let p=1;p<=doc.numPages;p++){
    const page=await doc.getPage(p),content=await page.getTextContent()
    let y
    for(const t of content.items){
     if(typeof t.str!=='string')continue
     const pos=t.transform[5]
     if(y!=null&&Math.abs(pos-y)>3)text+='\n'
     text+=t.str+(t.hasEOL?'\n':' ')
     y=pos
    }
    text+='\n'
   }
  }finally{await task.destroy()}
 }else throw Error('Choose a PDF, DOCX or TXT file.')
 text=text.replace(/\r\n?/g,'\n').replace(/[ \t]+/g,' ').replace(/ *\n */g,'\n').replace(/\n{3,}/g,'\n\n').trim()
 if(text.length<30||text.includes('\0'))throw Error('No readable text. Export a text-based document or paste the résumé below.')
 return text
}
export function parseResume(text){
 const lines=text.split(/\n/).map(l=>l.trim()).filter(Boolean)
 const fields={}
 const first=lines.slice(0,8)
 const name=first.find(l=>/^(?:name *: *)?[\p{L}.'’-]+(?: +[\p{L}.'’-]+){1,4}$/iu.test(l)&&!/\b(resume|curriculum|vitae|profile|summary|experience|director|operations|manager|leadership|executive|professional|head|senior|skills|education|contact|leader)\b/i.test(l))
 if(name)fields.name=name.replace(/^name *: */i,'')
 const headline=first.find(l=>l!==name&&l.length<160&&!/[@\d]/.test(l)&&/\b(lead|leader|manager|director|head|specialist|president|officer|consultant|analyst|executive|engineer|strategist|founder)\b/i.test(l)&&!/summary|profile|skills/i.test(l))
 if(headline)fields.headline=headline
 const email=text.match(/[\w.+-]+@[\w.-]+\.[a-z]{2,}/i)?.[0]
 if(email)fields.email=email
 const phone=text.match(/(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b/)?.[0]
 if(phone)fields.phone=phone
 const city=first.join(' | ').match(/\b(Lucknow|Delhi NCR|New Delhi|Delhi|Noida|Gurugram|Gurgaon|Mumbai|Pune|Hyderabad|Bengaluru|Bangalore|Ahmedabad|Chandigarh|Mohali|Kolkata|Chennai|Jaipur|Indore|Kochi)\b/i)?.[0]
 if(city)fields.city=city
 const years=[...text.matchAll(/\b(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b/gi)].map(m=>Number(m[1])).filter(y=>y>0&&y<=80)
 if(years.length)fields.experience=Math.max(...years)
 const lead=text.match(/\b(\d{1,2})\s*\+?\s*(?:years?|yrs?)\s+(?:(?:of|in|a|people|team|senior)\s+){0,3}leadership/i)
 if(lead)fields.leadership=Number(lead[1])
 const skills=lines.findIndex(l=>/^(?:key |core |technical |professional )?(?:skills|competencies|expertise|areas of expertise)\b/i.test(l))
 if(skills>=0){
  const parts=[lines[skills].replace(/^[^:]*:?\s*/,'')]
  for(const l of lines.slice(skills+1,skills+7)){
   if(/^(professional |career |work |employment )?(experience|history|education|achievements|certifications|summary|awards)\b/i.test(l))break
   parts.push(l)
  }
  const v=parts.join(', ').replace(/\s*[•|·]+\s*/g,', ').replace(/(?:,\s*)+/g,', ').replace(/^, |, $/g,'').trim()
  if(v)fields.skills=v.slice(0,600)
 }
 return fields
}
