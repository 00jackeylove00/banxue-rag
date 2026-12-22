<script setup>
import {ref,computed,nextTick,onMounted} from 'vue'
import Icon from './Icon.vue'
import Book from './Book.vue'
import {api,offline} from './portable'
import CheckPanel from './CheckPanel.vue'
import {csvReport,download,responseText,saveEvidence} from './records'
const page=ref(0),state=ref({rows:[],mode:'加载中',cloud:false}),records=ref(null),extraSet=ref(false)
const report=computed(()=>extraSet.value?records.value?.extra:records.value)
const tabs=['智能问答','课程资料','效果评测'],icons=['chat','books','chart']
const q=ref(''),messages=ref([]),busy=ref(false),error=ref(''),reader=ref(null),chat=ref(null)
const course=ref(''),filter=ref(''),needle=ref(''),batch=ref(0),open=ref(false),onlyFails=ref(false)
const pending=ref(''),checking=ref(false),ready=ref(false),copied=ref(null),examSearch=ref('')
const visibleItems=computed(()=>report.value?.items.filter(r=>
  (!onlyFails.value||!r.ok)&&[r.q,r.gold,r.source].join(' ').toLowerCase().includes(examSearch.value.trim().toLowerCase()))||[])
const modeName=computed(()=>!ready.value?'连接中':offline?'浏览器离线':state.value.cloud?'千问已开启':'本地摘录')
const usedReport=computed(()=>[records.value,records.value?.extra].filter(Boolean).reduce((sum,part)=>({
  total:sum.total+part.total,passed:sum.passed+part.passed
}),{total:0,passed:0}))
const courses=computed(()=>[...new Set(state.value.rows.map(x=>x.course))])
const docs=computed(()=>[...new Set(state.value.rows.map(x=>x.doc))].map(id=>{
 const parts=state.value.rows.filter(x=>x.doc===id)
 return {...parts[0],parts}
}))
const filtered=computed(()=>docs.value.filter(d=>(!filter.value||d.course===filter.value)&&d.parts.some(x=>(x.title+x.section+x.body).toLowerCase().includes(needle.value.trim().toLowerCase()))))
const examples=[
 ['P01-2','浅拷贝和深拷贝有什么区别？'],['J02-1','线程池的核心参数有哪些？'],
 ['D01-2','什么是联合索引的最左前缀原则？'],['R01-2','BM25 和向量检索如何互补？'],
 ['P02-1','生成器为什么能节省内存？'],['J02-3','volatile 能保证自增的原子性吗？'],
 ['D02-1','事务的 ACID 四大特性是什么？'],['R01-3','如何用 RRF 融合多路召回结果？']]
const find=id=>state.value.rows.find(x=>x.id===id)
const suggestions=computed(()=>course.value?state.value.rows.filter(x=>x.course===course.value).map(x=>[x.id,x.section]):examples)
const pages=computed(()=>Math.max(1,Math.ceil(suggestions.value.length/4)))
const shown=computed(()=>suggestions.value.slice(batch.value*4,batch.value*4+4))
const badge=x=>({Java:'cup',Python:'code','数据库':'db','RAG 实训':'spark'}[x]||'book')
const go=i=>{page.value=i;open.value=false;error.value='';if(i===0)scroll()}
function fresh(){if(busy.value)return;go(0);course.value='';batch.value=0;q.value='';messages.value=[];copied.value=null}
function inspectCourse(c){go(1);filter.value=c;needle.value=''}
function selectReport(supplement){extraSet.value=supplement;onlyFails.value=false;examSearch.value=''}
async function copyAnswer(m){
 try{
   await navigator.clipboard.writeText(responseText(m))
   copied.value=m
   setTimeout(()=>{if(copied.value===m)copied.value=null},2000)
 }catch{error.value='浏览器没有授予剪贴板权限，请选中回答复制。'}
}
async function saveImage(m){
 try{await saveEvidence([m])}catch(e){error.value=e.message}
}
function exportReport(){
 const title=extraSet.value?'补充题':'基础题'
 download(new Blob([csvReport(report.value)],{type:'text/csv;charset=utf-8'}),'伴学智库-'+report.value.mode+'-'+title+'.csv')
}
function elapsed(ms){return ms<1000?ms+' ms':(ms/1000).toFixed(2)+' 秒'}
function answerParts(a){
 return a.answer.split(/(\[\d+\])/).map(text=>({text,source:/^\[\d+\]$/.test(text)?a.sources[Number(text.slice(1,-1))-1]:null}))
}
function scroll(){nextTick(()=>{if(chat.value)chat.value.scrollTop=chat.value.scrollHeight})}
async function send(text){
 const prompt=(text??q.value).trim()
 if(!prompt||busy.value||!ready.value||checking.value)return
 if(prompt.length>500){error.value='请将提问缩短到 500 字以内。';return}
 busy.value=true;error.value='';q.value='';pending.value=prompt
 const history=messages.value.at(-1)?.a.sources.slice(0,1).map(x=>x.id)||[]
 const request={q:prompt,history,course:course.value}
 scroll()
 try{const a=await api('ask',request);messages.value.push({q:prompt,a})}
 catch(e){error.value=e.message;q.value=prompt}
 finally{busy.value=false;pending.value='';scroll()}
}
async function upload(event){
 const f=event.target.files[0];event.target.value=''
 if(!f||busy.value)return
 busy.value=true;error.value=''
 try{
  if(f.size>120000||!/\.(md|txt)$/i.test(f.name))throw Error('仅支持 UTF-8 编码的 .md、.txt，每份最多 3 万字。')
  const body=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer()).trim()
  if(!body||body.length>30000)throw Error('正文需要 1 到 30000 字。')
  state.value=await api('documents',{title:f.name.slice(0,100),body})
  filter.value='我的资料';needle.value='';batch.value=0
 }catch(e){error.value=e instanceof TypeError&&/encoding|encoded/i.test(e.message)?'文件编码无法识别，请另存为 UTF-8 后重试。':e.message}finally{busy.value=false}
}
async function remove(d){
 if(busy.value||!confirm('移除这份已导入的资料？同时清空当前对话。'))return
 busy.value=true
 try{state.value=await api('documents/'+d.doc,null,'DELETE');filter.value=course.value=needle.value='';messages.value=[];batch.value=0}
 catch(e){error.value=e.message}finally{busy.value=false}
}
function askChapter(x){fresh();course.value=x.course;q.value=x.section.slice(0,500);reader.value=null}
async function loadData(){
 error.value=''
 try{state.value=await api('library');ready.value=true;records.value=await api('report')}
 catch(e){error.value=ready.value?'评测记录读取失败，仍可使用问答功能。':'未能读取讲义，请检查服务是否已启动。'}
}
onMounted(loadData)
</script>
<template>
<div class="shell" @keydown.esc="reader=null;open=false">
<div v-if="open" class="mask" @click="open=false"></div>
<aside :class="{open}">
 <div class="brand"><i><Icon name="book"/></i>伴学智库</div>
 <button class="new" @click="fresh" :disabled="busy"><Icon name="plus"/>新建对话</button>
 <nav><button v-for="(t,i) in tabs" :key="t" :class="{active:page===i}" :aria-current="page===i?'page':undefined" @click="go(i)"><Icon :name="icons[i]"/>{{t}}</button></nav>
 <small>课程目录</small>
 <button class="subject" v-for="c in courses" :class="{chosen:page===1&&filter===c}" :key="c" @click="inspectCourse(c)"><i :class="badge(c)"><Icon :name="badge(c)"/></i>{{c}}<span>{{docs.filter(d=>d.course===c).length}}</span></button>
 <div class="foot"><div class="line"><em></em><b>{{state.mode}}</b></div><span>{{offline?'离线演示 · 无模型调用':'LangGraph · '+modeName}}</span></div>
</aside>
<main>
<header><button class="menu" aria-label="展开菜单" @click="open=true"><Icon name="menu"/></button><b>{{tabs[page]}}</b><span class="push"></span><span class="status">{{docs.length}} 份讲义 · {{state.rows.length}} 个片段</span><span class="mode"><em :class="{offline:!ready}"></em>{{modeName}}</span></header>
<div v-if="error" class="error" role="alert">{{error}} <button v-if="!ready" @click="loadData">重新连接</button><button v-else @click="error=''">关闭</button></div>
<template v-if="page===0">
 <div class="talk" :class="{empty:!messages.length&&!pending}">
 <div class="scroll" ref="chat" v-if="messages.length||pending"><div class="width">
  <article v-for="(m,i) in messages" :key="i">
   <p class="question">{{m.q}}</p>
   <div class="line answer-meta"><i class="mini"><Icon name="book"/></i><b>伴学智库</b><span class="tag" :class="{warn:m.a.refused||m.a.notice}">{{m.a.method}}</span><small>{{elapsed(m.a.elapsed)}}</small></div>
   <p class="answer"><template v-for="(part,k) in answerParts(m.a)" :key="k"><button v-if="part.source" class="ref-link" :aria-label="'核对引用 '+part.source.id" @click="reader=part.source">{{part.text}}</button><template v-else>{{part.text}}</template></template></p>
   <p v-if="m.a.notice" class="notice">{{m.a.notice}}</p>
   <div v-if="m.a.refused" class="hint"><button @click="inspectCourse('')"><Icon name="books"/>查找或导入相关讲义</button></div>
   <div v-if="m.a.sources.length" class="sources">
   <button class="source" v-for="(s,k) in m.a.sources" :key="s.id" @click="reader=s"><Icon name="books"/>[{{k+1}}] {{s.id}} · {{s.section}} <Icon name="go"/></button>
   </div>
   <div class="actions">
    <button @click="copyAnswer(m)"><Icon :name="copied===m?'check':'copy'"/>{{copied===m?'已复制':'复制回答'}}</button>
    <button @click="saveImage(m)"><Icon name="download"/>保存问答图</button>
   </div>
   <details class="trace"><summary>查看检索过程</summary><p>检索问题　{{m.a.query}}</p><p>BM25 召回 {{m.a.routes.lexical.length}} 条，{{m.a.mode}} 召回 {{m.a.routes.vector.length}} 条。下方为融合重排后的候选。</p>
   <button v-for="(r,n) in m.a.ranked" :key="r.id" class="rank" :disabled="!find(r.id)" @click="reader=find(r.id)"><span>{{n+1}}</span><div>{{r.id}} · {{find(r.id)?.section}}<small>BM25 {{r.bm25.toFixed(2)}}　余弦 {{r.cos.toFixed(3)}}　RRF {{r.rrf.toFixed(4)}}　重排 {{r.score.toFixed(3)}}</small></div><span v-if="m.a.sources.some(s=>s.id===r.id)" class="tag">已引用</span><Icon name="right"/></button></details>
  </article>
  <template v-if="pending"><p class="question">{{pending}}</p><p class="waiting" role="status"><i class="mini"><Icon name="book"/></i>{{state.cloud?'正在核对讲义并整理回答':'正在检索课程讲义'}}<span></span></p></template>
 </div></div>
 <div class="width inner">
  <section v-if="!messages.length&&!pending" class="intro"><Book/><h1>今天想学点什么？</h1><p>从课程讲义中找答案，点开引用就能核对原文。</p></section>
  <div class="composer">
  <textarea v-model="q" :disabled="!!pending" maxlength="500" :placeholder="messages.length?'继续追问，或输入新的课程问题…':'输入课程问题，例如：线程池满了怎么办？'" aria-label="课程问题" @keydown.enter.exact="e=>{if(!e.isComposing){e.preventDefault();send()}}"></textarea>
  <div class="line"><label class="pick"><Icon name="books"/><select v-model="course" @change="batch=0" :disabled="busy" aria-label="检索范围"><option value="">全部课程</option><option v-for="c in courses" :key="c">{{c}}</option></select></label>
  <span class="push"></span><small v-if="q.length>380">{{q.length}} / 500</small><small v-else>{{checking?'自测进行中':'Shift + Enter 换行'}}</small><button aria-label="发送" class="send" :disabled="!q.trim()||busy||checking||!ready" @click="send()"><Icon name="arrow"/></button></div>
  </div>
  <div class="suggest" v-if="!messages.length&&!pending&&ready">
   <div class="line"><b>{{course?'从这个章节开始':'试试这些问题'}}</b><span class="push"></span><button v-if="pages>1" @click="batch=(batch+1)%pages"><small>{{batch+1}} / {{pages}}</small><Icon name="loop"/>换一组</button></div>
   <div class="grid"><button v-for="[id,t] in shown" :disabled="checking||busy" :key="id" @click="send(t)"><i :class="badge(find(id)?.course)"><Icon :name="badge(find(id)?.course)"/></i><span><small>{{find(id)?.course}}</small>{{t}}</span><Icon name="go"/></button></div>
  </div>
  <div v-if="state.cloud" class="note">千问开启后，提问与候选片段会发送至模型服务。</div>
 </div></div>
</template>
<div v-if="page===1" class="scroll workspace"><div class="content">
 <div class="line section-line"><h1>{{filter||'全部讲义'}}</h1><span class="tag">{{filtered.length}} 份</span><span class="push"></span><button class="primary" @click="$refs.uploadInput.click()" :disabled="busy||checking||!ready"><Icon name="upload"/>导入讲义</button><input ref="uploadInput" type="file" accept=".txt,.md" hidden @change="upload" :disabled="busy||checking||!ready"/></div>
 <p>{{busy?'正在处理资料…':'支持 UTF-8 的 Markdown 和 TXT。每份最多 3 万字。'}}{{offline?'导入的资料保存在当前浏览器。':'讲义存储在本机。'}}</p>
 <div class="line filters"><label class="search"><Icon name="find"/><input type="search" v-model="needle" placeholder="搜索标题、章节或正文" aria-label="搜索讲义"></label><select v-model="filter" aria-label="筛选课程"><option value="">全部课程</option><option v-for="c in courses" :key="c">{{c}}</option></select></div>
 <div class="docgrid">
 <section class="doc" v-for="d in filtered" :key="d.doc">
  <div class="line"><i :class="badge(d.course)"><Icon :name="badge(d.course)"/></i><small>{{d.course}} · {{d.parts.length}} 节</small><span class="push"></span><button v-if="d.doc.startsWith('U')" aria-label="移除讲义" :disabled="busy||checking" @click="remove(d)"><Icon name="trash"/></button><small v-else>{{d.doc}}</small></div>
  <h3>{{d.title}}</h3><button v-for="(x,k) in d.parts" :key="x.id" @click="reader=x"><small>{{String(k+1).padStart(2,'0')}}</small>{{x.section}}<Icon name="right"/></button>
 </section></div><div v-if="!filtered.length" class="empty-result">没有匹配的讲义。<button class="secondary" @click="filter=needle=''">清除筛选</button></div>
</div></div>
<div class="scroll workspace" :style="{display:page===2?'':'none'}"><div class="content">
 <div class="line section-line"><h1>效果评测</h1><span class="push"></span><button v-if="report" class="secondary" @click="exportReport"><Icon name="download"/>导出本组 CSV</button></div>
 <CheckPanel :cloud="state.cloud" :blocked="busy||!ready" @running="checking=$event" @read="reader=$event"/>
 <template v-if="report">
 <div class="line section-line"><h2>固定题库</h2><span class="tag">共通过 {{usedReport.passed}} / {{usedReport.total}}</span><span class="push"></span>
 <div v-if="records.extra" class="switchset">
  <button :aria-pressed="!extraSet" @click="selectReport(false)">基础题 · {{records.total}}</button>
  <button :aria-pressed="extraSet" @click="selectReport(true)">补充题 · {{records.extra.total}}</button>
 </div></div>
 <p>后端评测记录 · BM25 + {{report.mode}} · 原文摘录。{{extraSet?'补充题用于回归测试，包含已修复的误拒答案例。':'基础题用于调试检索规则。'}}共 {{report.positive}} 道可回答题和 {{report.negative}} 道应拒答题。{{offline?'此处展示打包前的后端记录，离线网页使用独立的轻量检索。':''}}</p>
 <section class="metrics"><div v-for="(value,label) of {'综合通过':report.passed+' / '+report.total,'Hit@3':report.hit+'%','证据与关键词':report.evidence+'%','正确拒答':report.rejection+'%'}" :key="label"><small>{{label}}</small><strong>{{value}}</strong></div></section>
 <p>首个正确证据的平均倒数排名 MRR@3 为 {{report.mrr}}，单题耗时中位数 {{report.median}} ms。结果只反映内置讲义的检索、引用与拒答表现，不含千问生成质量。导入资料不会改变这份记录。</p>
 <div class="line filters"><label class="search"><Icon name="find"/><input type="search" v-model="examSearch" aria-label="搜索评测题" placeholder="搜索问题或引用编号"/></label><label class="failed-only"><input type="checkbox" v-model="onlyFails"/> 只看未通过</label></div>
 <section class="report-items"><details v-for="r in visibleItems" :key="r.q"><summary><span class="tag" :class="{warn:!r.ok}">{{r.ok?'通过':'待改进'}}</span>{{r.q}}</summary><p>预期 {{r.gold||'拒答'}} · 实际 {{r.source||'拒答'}} · {{r.ms}} ms</p><p>{{r.text}}</p><button v-if="r.gold && find(r.gold)" class="source" @click="reader=find(r.gold)">核对 {{r.gold}} 原文 <Icon name="go"/></button></details></section>
 <p v-if="!visibleItems.length" class="empty-result">{{onlyFails && report.passed===report.total?'本组测试全部通过。':'没有匹配的问题。'}}</p>
 </template><p v-else>尚未生成评测记录。请先运行 python evaluate.py，再刷新服务页面。</p>
</div></div>
</main>
<div class="shade" v-if="reader" @click.self="reader=null"><section class="reader" role="dialog" aria-modal="true" aria-label="章节原文">
 <div class="line"><small>{{reader.course}} · {{reader.id}}</small><span class="push"></span><button @click="reader=null" aria-label="关闭原文"><Icon name="close"/></button></div>
 <p>{{reader.title}}</p><h2>{{reader.section}}</h2><p class="answer">{{reader.body}}</p>
 <button class="primary" :disabled="busy" @click="askChapter(reader)">用本节标题提问 <Icon name="go"/></button>
</section></div>
</div>
</template>
