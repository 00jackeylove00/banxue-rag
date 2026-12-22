// An independent browser demo. No LangGraph or model calls in file:// mode.
import seed from './seed.json'
import rules from '../search_rules.json'
const queryFillers=new RegExp(rules.queryFillers,'g')
const routeContext=new RegExp(rules.routeContext)
const routeAliases=rules.routeAliases.map(([pattern,term])=>[new RegExp(pattern,'g'),term])
const delay=rules.averageDelay
const avgMetric=new RegExp(delay.metric),avgQuantity=new RegExp(delay.quantity)
const avgValue=new RegExp('(?:'+delay.metric+')'+delay.value)
function missingAttribute(question,row){
 const evidence=(row.section+' '+row.body).toLowerCase()
 const text=question.toLowerCase()
 if(avgMetric.test(text)&&avgQuantity.test(text)&&!avgValue.test(evidence))return true
 return rules.evidenceGroups.some(group=>group.some(w=>text.includes(w))&&!group.some(w=>evidence.includes(w)))
}
export const offline=typeof location==='undefined'||!['localhost','127.0.0.1'].includes(location.hostname)||location.protocol!=='http:'
const dataKey='banxue.local.docs.v1'
export const read=(k,def)=>{try{return JSON.parse(localStorage.getItem(k))??def}catch{return def}}
export function save(k,v){localStorage.setItem(k,JSON.stringify(v))}
let extra=read(dataKey,[])
const fields=()=>({rows:seed.rows.concat(extra),mode:'浏览器轻量检索',cloud:false})
export const snapshot=seed.report
function tokens(str,query=false){
 let s=str.toLowerCase().replaceAll('++','plusplus').replaceAll('缺少','缺失')
 if(query){
   s=s.replace(queryFillers,' ')
   if(s.includes('路')&&routeContext.test(s)){
     for(const [pattern,term] of routeAliases)s=s.replace(pattern,term)
   }
 }
 if(query)s=s.replace(/请问|什么|如何|怎么|为什么|有哪|哪些|详细|吗|呢|一个|讲讲|例子|举例|的|与|是|和|有什么|它们|它|请|介绍|一下|区别|不同/g,' ')
 return (s.match(/[a-z][a-z0-9_]*\+?|\d+|[\u4e00-\u9fff]+/g)||[]).flatMap(w=>/^[\u4e00-\u9fff]/.test(w)?Array.from({length:w.length-1},(_,i)=>w.slice(i,i+2)):[w])
}
function count(arr){const m=new Map(); for(const w of arr)m.set(w,(m.get(w)||0)+1);return m}
export function search({q,course,history}){
 const start=performance.now()
 const docs=fields().rows.filter(r=>!course||r.course===course)
 let query=q.toLowerCase().replace(/复合索引/g,'联合索引').replace(/左连接/g,'left join').replace(/副本/g,'拷贝').replace(/哈希碰撞/g,'哈希冲突').replace(/线程池满了/g,'线程池拒绝策略')
 if(/副本|拷贝/.test(q)&&/原列表|原始数据|原件|也变|也跟/.test(q))query='浅拷贝 嵌套对象 共享 '+query
 if(/连接/.test(query)&&/没选|未选|未匹配|无匹配|不匹配|保留所有/.test(query))query='left join '+query
 if(/内存|大文件/.test(query)&&/边读|逐个|逐行返回|一次全部|懒加载/.test(query))query='生成器 yield '+query
 if(/去重|重复|相同数据/.test(query)&&/保持|保留|维持|首次|第一次/.test(query))query='去重 保留顺序 '+query
 const prev=docs.find(r=>r.id===history.at(-1))
 if(prev&&/^(那|它|再|来个|给个|举|能举|这个|还有|继续)/.test(query))query=(query.includes('策略')&&prev.section.includes('线程池')?'线程池':prev.section)+' '+query
 const Q=[...new Set(tokens(query,true))]
 const df=new Map()
 const scores=docs.map(r=>{
   const arr=tokens(r.section+' '+r.section+' '+r.body),freq=count(arr)
   for(const k of freq.keys())df.set(k,(df.get(k)||0)+1)
   return {r,len:arr.length,freq,head:new Set(tokens(r.section))}
 })
 const n=docs.length,avg=scores.reduce((s,x)=>s+x.len,0)/(n||1)||1
 const idf=k=>Math.log((n+1)/((df.get(k)||0)+.5))
 const weight=(k,v)=>(1+Math.log(v))*idf(k)
 const qnorm=Math.hypot(...Q.filter(k=>df.has(k)).map(idf))||1
 const terms=Q.filter(k=>/^[a-z]/.test(k)&&!['python','java','rag','sql'].includes(k))
 for(const d of scores){
   const overlap=Q.filter(k=>d.freq.has(k)),K=1.4*(.25+.75*d.len/avg)
   d.bm25=overlap.reduce((s,k)=>s+idf(k)*2.4*d.freq.get(k)/(d.freq.get(k)+K),0)
   const norm=Math.hypot(...Array.from(d.freq,([k,v])=>weight(k,v)))||1
   d.cos=overlap.reduce((s,k)=>s+idf(k)*weight(k,d.freq.get(k)),0)/norm/qnorm
   d.coverage=overlap.length/(Q.length||1)
   d.title=Q.filter(k=>d.head.has(k)).length/(Q.length||1)
   d.rrf=0
 }
 const route=key=>scores.filter(x=>x[key]>0).sort((a,b)=>b[key]-a[key]).slice(0,10).map((x,i)=>{x.rrf+=1/(61+i);return x.r.id})
 const routes={lexical:route('bm25'),vector:route('cos')}
 const ranked=scores.filter(x=>x.rrf).map(x=>({id:x.r.id,score:7*x.rrf+.31*x.coverage+.26*x.title+.2*x.cos+(terms.length&&terms.every(k=>x.head.has(k)) ? 0.16 : 0),coverage:x.coverage,bm25:x.bm25,cos:x.cos,rrf:x.rrf})).sort((a,b)=>b.score-a.score).slice(0,5)
 const best=ranked[0],r=docs.find(x=>x.id===best?.id)
 const guard=/学费|考试日期|天气|校历|上课时间|几号|哪天|哪年|授课老师|截止|今年|校长|工资|分数线|谁发明|多少钱|哪个版本|首次加入|首次发布|多少并发|每秒多少/.test(q)&&r?.course!=='我的资料'
 const ok=r&&!guard&&!missingAttribute(q,r)&&!Q.some(k=>/^[a-z]/.test(k)&&!df.has(k))&&(best.coverage>=.48||best.coverage>=.30&&scores.find(x=>x.r.id===r.id).title>0||best.cos>=.18&&best.bm25>=9)
 let answer=ok?r.body:'当前讲义中没有找到足够的依据。可以换个问题，或在资料库补充讲义。'
 if(ok&&/例子|举例|举个例/.test(q)&&answer.includes('\n'))answer=answer.split('\n').slice(1).join('\n')
 return {query,ranked,routes,answer:answer+(ok?' [1]':''),sources:ok?[r]:[],refused:!ok,elapsed:Math.round(performance.now()-start),mode:'TF-IDF',method:ok?'原文摘录':'证据不足'}
}
export async function api(path,body,method=body?'POST':'GET'){
 if(!offline){
  const res=await fetch('/api/'+path,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
  if(!res.ok){const data=await res.json().catch(()=>({}));throw Error(typeof data.detail==='string'?data.detail:'操作失败，请确认服务已启动并检查输入。')}
  return res.json()
 }
 if(path==='ask')return search(body)
 if(path==='report')return seed.report
 if(path==='documents'){
  const id='U'+Date.now(),parts=[]
  const sections=body.body.split(/(?=^#{1,4}\s+)/m)
  for(const section of sections){
   let lines=section.trim().split('\n'),name='正文'
   if(/^#{1,4}\s/.test(lines[0])) name=lines.shift().replace(/^#+\s+/,'').slice(0,150)
   const t=lines.join('\n').trim()
   for(let i=0;i<t.length;i+=472){
    parts.push({doc:id,id:id+'-'+(parts.length+1),title:body.title,course:'我的资料',section:name,body:t.slice(i,i+520)})
    if(i+520>=t.length)break
   }
  }
  if(!parts.length||parts.length>80)throw Error('请上传有正文且不超过 80 个片段的资料。')
  const updated=extra.concat(parts)
  save(dataKey,updated);extra=updated
 }
 if(method==='DELETE'){const updated=extra.filter(r=>r.doc!==path.split('/').pop());save(dataKey,updated);extra=updated}
 return fields()
}
