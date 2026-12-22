/** Vue custom-renderer tests, run once with the offline search and once through FastAPI TestClient. */
import {build} from 'vite'
import vue from '@vitejs/plugin-vue'
import {createRenderer,nextTick} from 'vue'
import {spawn} from 'node:child_process'
import {readFile,writeFile,unlink} from 'node:fs/promises'
import {createInterface} from 'node:readline'
import {once} from 'node:events'
import assert from 'node:assert/strict'
import {setTimeout as delay} from 'node:timers/promises'

const live=process.argv[2]
const fallback=process.argv[3]==='--simulate-fallback'
const temp=new URL('./component-'+process.pid+'.mjs',import.meta.url)
let service,serviceClosed,seq=0
if(live){
  service=spawn(live,['-u','tests/service.py'],{stdio:['pipe','pipe','inherit'],env:{...process.env,PYTHONUTF8:'1'}})
  serviceClosed=once(service,'close')
  const waiters=[]
  const input=createInterface({input:service.stdout})
  input.on('line',line=>waiters.shift()(JSON.parse(line)))
  service.on('exit',()=>{for(const fn of waiters.splice(0))fn({status:500,data:{detail:'service terminated'}})})
  globalThis.location={hostname:'127.0.0.1',protocol:'http:'}
  globalThis.fetch=async(path,opts={})=>{
    const request={path,method:opts.method||'GET',body:opts.body?JSON.parse(opts.body):undefined}
    const res=await new Promise(resolve=>{waiters.push(resolve);service.stdin.write(JSON.stringify(request)+'\n')})
    seq++
    // Exercise the cloud UI against local results, without posting anything externally.
    if(fallback && path==='/api/library')res.data.cloud=true
    return {ok:res.status===200,status:res.status,json:async()=>res.data}
  }
}
globalThis.Document=class {}
globalThis.ShadowRoot=class {}
const data=new Map()
globalThis.localStorage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)}
globalThis.confirm=()=>true
let clipboard='',imageData,downloaded
Object.defineProperty(globalThis,'navigator',{value:{clipboard:{async writeText(text){clipboard=text}}},configurable:true})
const writes=[]
const context={measureText:s=>({width:s.length*28}),fillText(s,x,y){writes.push([s,x,y])},fillRect(){}}
globalThis.document={body:{appendChild(){}},createElement(name){
  if(name==='canvas')return {getContext:()=>context,toBlob(done,type){imageData={w:this.width,h:this.height,type};done(new Blob(['mock'],{type}))}}
  if(name==='a')return {click(){downloaded=this.download},remove(){}}
  return {style:{},setAttribute(){}}
}}
const timeout=globalThis.setTimeout
globalThis.setTimeout=(fn,ms,...args)=>{const timer=timeout(fn,ms,...args);if(ms===30000)timer.unref();return timer}

// Host nodes record component output and input bindings without a browser.
const vertex=(tag,text='')=>({tag,tagName:tag.toUpperCase(),text,props:{},children:[],events:{},value:'',
  addEventListener(type,fn){this.events[type]=fn},removeEventListener(type){delete this.events[type]},
  getRootNode(){return root},get options(){return this.children.filter(x=>x.tag==='option')},
  get selectedOptions(){return this.options.filter(x=>x.selected)}, getAttribute(k){return this.props[k]}})
function erase(el){if(el.parent){const kids=el.parent.children;const pos=kids.indexOf(el);if(pos>=0)kids.splice(pos,1);el.parent=null}}
function attach(el,parent,anchor){erase(el);el.parent=parent;const index=parent.children.indexOf(anchor);if(index<0)parent.children.push(el);else parent.children.splice(index,0,el)}
const renderer=createRenderer({
 createElement:t=>vertex(t),createText:s=>vertex('text',s),createComment:()=>vertex('comment'),
 insert:attach,remove:erase,setText:(e,t)=>{e.text=t},setElementText:(e,t)=>{e.text=t;e.children=[];if(e.tag==='option')e.value=t},
 parentNode:e=>e.parent,nextSibling:e=>e.parent?.children[e.parent.children.indexOf(e)+1],
 patchProp:(e,k,old,v)=>{e.props[k]=v;if(k==='value')e.value=v;if(k==='type')e.type=v},
 insertStaticContent(t,p,a){const el=vertex('static',t);attach(el,p,a);return [el,el]}
})
const root=vertex('root')
const walk=x=>[x,...x.children.flatMap(walk)]
const str=x=>x.props.style?.display==='none'?'':x.text+x.children.map(str).join('')
const by=(tag,txt)=>walk(root).find(x=>x.tag===tag&&str(x).includes(txt))
const prop=(k,v)=>walk(root).find(x=>x.props[k]===v)
async function until(txt){
 for(let i=0;i<3200;i++){await nextTick();if(str(root).includes(txt))return;await delay(25)}
 throw Error(txt+' missing from '+str(root).slice(0,350))
}
async function click(x){assert(x&&x.props.onClick,'click handler missing');await x.props.onClick({});await nextTick()}
async function ask(txt){const box=prop('aria-label','课程问题');box.value=txt;box.events.input({target:box});await nextTick();await click(prop('aria-label','发送'))}
async function selectCourse(name){
 const menu=prop('aria-label','检索范围')
 for(const opt of menu.options)opt.selected=str(opt)===name
 assert.equal(menu.selectedOptions.length,1)
 menu.events.change({target:menu})
 if(menu.props.onChange)menu.props.onChange()
 await nextTick()
}

try{
 const r=await build({configFile:false,plugins:[vue()],logLevel:'error',build:{write:false,minify:false,
  lib:{entry:'ui/App.vue',formats:['es']},rollupOptions:{external:['vue']}}})
 const code=[r].flat().flatMap(x=>x.output).find(x=>x.isEntry).code
 await writeFile(temp,code)
 const {default:App}=await import(temp.href)
 if(live){
   const res=await fetch('/')
   assert.equal(res.status,200)
   assert.equal(await res.json(),(await readFile('dist/index.html')).length)
 }
 const instance=renderer.createApp(App)
 instance.config.errorHandler=(e)=>{throw e}
 instance.mount(root)
 await until('36 个片段')
 await selectCourse('Java')
 await click(by('button','换一组'))
 await click(by('button','换一组'))
 assert(str(root).includes('3 / 3'))
 assert(str(root).includes('资源'))
 await click(by('button','换一组'))
 assert(str(root).includes('1 / 3'))
 await click(by('button','新建对话'))
 await click(by('button','线程池的核心参数'))
 await until('工作队列')
 await click(by('button','复制回答'))
 assert(clipboard.includes('J02-1')&&clipboard.includes('工作队列'))
 await click(by('button','保存问答图'))
 assert.equal(imageData.type,'image/png')
 assert(writes.every(([,x,y])=>x<imageData.w&&y<imageData.h))
 assert(writes.some(([txt])=>txt.includes('J02-1')))
 await click(prop('aria-label','核对引用 J02-1'))
 assert(prop('role','dialog'))
 await click(prop('aria-label','关闭原文'))
 await click(by('button','J02-1'))
 assert(prop('role','dialog'))
 await click(prop('aria-label','关闭原文'))
 await ask('那它有哪些拒绝策略？')
 await until('AbortPolicy')
 await ask('本校期末考试日期是哪天？')
 await until('证据不足')
 await click(by('button','新建对话'))
 await click(by('button','换一组'))
 assert(by('button','RRF'))
 await ask('RRF 里某条资料只在第一路出现，第二路贡献多少？')
 await until('贡献为零')
 assert(by('button','R01-3'))
 await ask('RRF 融合的平均延迟是多少毫秒？')
 await until('证据不足')
 await click(by('button','效果评测'))
 await until('基础题')
 assert(str(root).includes('共通过 61 / 61'))
 if(fallback){
   const before=seq
   globalThis.confirm=()=>false
   await click(by('button','开始自测'))
   assert.equal(seq,before)
   globalThis.confirm=()=>true
 }
 await click(by('button','开始自测'))
 const checkResult=fallback?'本轮通过 1 / 3':'本轮通过 3 / 3'
 assert(str(root).includes(checkResult))
 if(fallback)assert(str(root).includes('待核对'))
 await click(by('button','保存自测图'))
 assert(downloaded.includes('三问自测'))
 await click(by('button','补充题'))
 assert(str(root).includes('回归测试'))
 assert(str(root).includes('15 / 15'))
 const search=prop('aria-label','搜索评测题')
 search.value='R01-3'
 search.events.input({target:search})
 await nextTick()
 assert.equal(walk(root).filter(v=>v.props.class==='report-items')[0].children.filter(v=>v.tag==='details').length,1)
 await click(by('button','导出本组 CSV'))
 assert(downloaded.endsWith('补充题.csv'))
 await click(by('button','课程资料'))
 const uploader=prop('type','file')
 await uploader.props.onChange({target:{files:[{name:'练习.md',size:51,arrayBuffer:async()=>new TextEncoder().encode('## 海星计划\n海星计划的作业是提交分组报告。')}]}})
 await until('37 个片段')
 await click(by('button','海星计划'))
 await click(by('button','用本节标题提问'))
 await click(prop('aria-label','发送'))
 await until('提交分组报告')
 await click(by('button','课程资料'))
 await click(prop('aria-label','移除讲义'))
 await until('36 个片段')
 for(const [body,expected] of [
   ['RRF 融合的平均延迟有待测量。最大延迟为 35 毫秒。','证据不足'],
   ['RRF 融合的平均延迟为 35 毫秒。','原文摘录']
 ]){
   const bytes=new TextEncoder().encode(body)
   await prop('type','file').props.onChange({target:{files:[{name:'指标核对.md',size:bytes.length,arrayBuffer:async()=>bytes}]}})
   await until('37 个片段')
   await click(by('button','新建对话'))
   await ask('RRF 融合的平均延迟是多少毫秒？')
   await until(expected)
   if(expected==='证据不足')assert(!str(root).includes('35 毫秒'))
   else assert(str(root).includes('35 毫秒'))
   await click(by('button','课程资料'))
   await click(prop('aria-label','移除讲义'))
   await until('36 个片段')
 }
 await click(by('button','效果评测'))
 assert(str(root).includes(checkResult))
 instance.unmount()
}finally{
 if(service)service.stdin.end()
 await unlink(temp).catch(()=>{})
 if(serviceClosed)assert.equal((await serviceClosed)[0],0,'FastAPI test process failed')
}
console.log('PASS',live?'Vue + FastAPI ASGI':'Vue offline',seq,'HTTP requests. Topics, answer, follow-up, citation, refusal, RRF, self-check, search, upload and deletion. Clipboard, canvas and downloads use test doubles.')
