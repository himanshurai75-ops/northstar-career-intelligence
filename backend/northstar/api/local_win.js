// Browser-only export for an older running server. Use the same blank template.
async function localWin(slides,links){
  const packed=Uint8Array.from(atob(winTemplate),c=>c.charCodeAt(0))
  const files=JSON.parse(await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))).text())
  const encode=s=>new TextEncoder().encode(s)
  const xml=s=>s.replace(/[\u0000-\u001f]/g,' ').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
  const rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
  const chunks=[],central=[]
  let offset=0
  for(const [name,value] of Object.entries(files)){
    const n=encode(name)
    let content=value
    const slide=name.match(/^ppt\/slides\/slide(\d+)\.xml$/)
    if(slide){
      const rows=slides[Number(slide[1])-1]
      if(slide[1]==='2')content=content.replace('<a:r><a:t>FOOT</a:t></a:r>',links.map((_,i)=>'<a:r><a:rPr sz="1200"><a:hlinkClick r:id="src'+i+'"/></a:rPr><a:t>Source '+(i+1)+'     </a:t></a:r>').join(''))
      const keys=['KICKER','HEADING','ROW0','ROW1','ROW2','FOOT']
      content=content.replace(/<a:t>(KICKER|HEADING|ROW[012]|FOOT)<\/a:t>/g,(_,k)=>'<a:t>'+xml(rows[keys.indexOf(k)])+'</a:t>')
    }
    if(name==='ppt/slides/_rels/slide2.xml.rels')content=content.replace('</Relationships>',()=>links.map((u,i)=>'<Relationship Id="src'+i+'" Type="'+rel+'/hyperlink" Target="'+xml(u)+'" TargetMode="External"/>').join('')+'</Relationships>')
    const bytes=typeof content==='string'?encode(content):Uint8Array.from(atob(content.data),c=>c.charCodeAt(0))
    let crc=-1
    for(const b of bytes){
      crc^=b
      for(let j=0;j<8;j++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)
    }
    const local=new Uint8Array(30),v=new DataView(local.buffer)
    v.setUint32(0,0x04034b50,true);v.setUint16(4,20,true);v.setUint16(12,33,true)
    v.setUint32(14,~crc,true);v.setUint32(18,bytes.length,true);v.setUint32(22,bytes.length,true);v.setUint16(26,n.length,true)
    const header=new Uint8Array(46),h=new DataView(header.buffer)
    h.setUint32(0,0x02014b50,true);h.setUint16(4,20,true);header.set(local.slice(4),6);h.setUint32(42,offset,true)
    chunks.push(local,n,bytes);central.push(header,n);offset+=30+n.length+bytes.length
  }
  const end=new Uint8Array(22),e=new DataView(end.buffer)
  e.setUint32(0,0x06054b50,true);e.setUint16(8,central.length/2,true);e.setUint16(10,central.length/2,true)
  e.setUint32(12,central.reduce((a,b)=>a+b.length,0),true);e.setUint32(16,offset,true)
  return new Blob([...chunks,...central,end],{type:'application/vnd.openxmlformats-officedocument.presentationml.presentation'})
}
