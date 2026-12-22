// Export the displayed responses only. Never include API credentials or hidden passages.
export function responseText(m) {
  const refs = m.a.sources.map((s,i)=>`[${i+1}] ${s.id} · ${s.section}`)
  return [m.a.answer, ...refs].join('\n')
}

export function download(blob, name) {
  const link=document.createElement('a')
  link.href=URL.createObjectURL(blob)
  link.download=name
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(()=>URL.revokeObjectURL(link.href), 30000)
}

export function csvReport(report) {
  const escape=v=>'"'+String(v??'').replace(/"/g,'""')+'"'
  const rows=[['问题','预期引用','实际引用','状态','耗时（毫秒）','回答'],
    ...report.items.map(r=>[r.q,r.gold||'拒答',r.source||'拒答',r.ok?'通过':'待改进',r.ms,r.text])]
  return '\uFEFF'+rows.map(r=>r.map(escape).join(',')).join('\r\n')
}

export function wrapLines(text, measure, maxWidth) {
  const lines=[]
  for(const block of text.split('\n')){
    let line=''
    for(const c of block){
      if(line && measure(line+c)>maxWidth){lines.push(line);line=''}
      line+=c
    }
    lines.push(line)
  }
  return lines
}

// Draw a printable record of the actual answers, rather than capturing other browser tabs.
export async function saveEvidence(entries, title='问答记录') {
  const card=document.createElement('canvas')
  card.width=1200
  const ctx=card.getContext('2d')
  const lines=[]
  const family='"Microsoft YaHei","PingFang SC",sans-serif'
  let y=160
  function block(str, size, weight, color, after=18) {
    const font=weight+' '+size+'px '+family
    ctx.font=font
    for(const line of wrapLines(str,s=>ctx.measureText(s).width,1072)){
      lines.push({line,top:y,color,font})
      y+=Math.round(size*1.58)
    }
    y+=after
  }
  for(const [i,m] of entries.entries()) {
    block(String(i+1).padStart(2,'0')+'   '+m.q, 32, 700, '#103a38')
    block([m.a.method,m.a.mode,m.a.elapsed+' ms',m.verdict].filter(Boolean).join('   /   '),23,500,'#156953')
    block(m.a.answer,27,400,'#263e43')
    if(m.a.notice)block(m.a.notice,22,400,'#935623')
    for(const [n,s] of m.a.sources.entries())block('['+(n+1)+']  '+s.id+'  ·  '+s.section,23,500,'#146e5e',8)
    y+=28
  }
  if(y>15000) throw new Error('记录较长，请逐条保存。')
  card.height=y+80
  ctx.textBaseline='top'
  ctx.fillStyle='#ffffff';ctx.fillRect(0,0,card.width,card.height)
  ctx.fillStyle='#10594f';ctx.fillRect(0,0,card.width,111)
  ctx.fillStyle='white';ctx.font='700 34px '+family;ctx.fillText('伴学智库   /   '+title,64,34)
  ctx.font='400 23px '+family;ctx.textAlign='right'
  ctx.fillText(new Date().toLocaleString('zh-CN',{hour12:false}),1136,42)
  ctx.textAlign='left'
  for(const item of lines) {
    ctx.fillStyle=item.color;ctx.font=item.font;ctx.fillText(item.line,64,item.top)
  }
  ctx.fillStyle='#e1eee9';ctx.fillRect(64,y,1072,2)
  ctx.fillStyle='#536d6a';ctx.font='400 21px '+family
  ctx.fillText('计算机课程问答    ·    根据本次回答与引用导出',64,y+22)
  const blob=await new Promise(resolve=>card.toBlob(resolve,'image/png'))
  if(!blob)throw new Error('图片生成失败，请使用复制回答。')
  download(blob,'伴学智库-'+title+'-'+Date.now()+'.png')
}
