<script setup>
import {ref,computed} from 'vue'
import {api,offline} from './portable'
import {saveEvidence} from './records'
import Icon from './Icon.vue'

const props=defineProps({cloud:Boolean,blocked:Boolean})
const emit=defineEmits(['running','read'])
const steps=[
  {name:'首次提问',q:'线程池的核心参数有哪些？',target:'J02-1'},
  {name:'连续追问',q:'那它有哪些拒绝策略？',target:'J02-2'},
  {name:'无依据拒答',q:'本校期末考试日期是哪天？',target:''}
]
const active=ref(false), rows=ref([]), error=ref('')
const count=computed(()=>rows.value.filter(m=>m.pass).length)
function matches(s,a){
  if(!s.target)return a.refused&&a.sources.length===0
  return (!props.cloud||a.method==='通义千问')&&a.sources.some(src=>src.id===s.target)
}
async function run(){
  if(active.value||props.blocked)return
  if(props.cloud&&!confirm('将发送两道 Java 课程题及内置讲义片段给通义千问，可能消耗额度。另有一道无资料问题用于验证本地拒答。继续吗？'))return
  error.value='';active.value=true;rows.value=[];emit('running',true)
  try{
    let history=[]
    for(const [i,step] of steps.entries()){
      const a=await api('ask',{q:step.q,course:'Java',history:i===1?history:[]})
      const pass=matches(step,a)
      rows.value.push({q:step.q,a,pass,verdict:pass?'通过':'待核对'})
      history=a.sources.slice(0,1).map(s=>s.id)
    }
  }catch(e){error.value=e.message}
  finally{active.value=false;emit('running',false)}
}
async function save(){
  try{await saveEvidence(rows.value,'三问自测')}catch(e){error.value=e.message}
}
</script>
<template>
 <section class="check-panel">
  <div class="line section-line">
   <h2>三问自测</h2><span class="tag">{{offline?'浏览器检索':cloud?'千问模式':'本地检索'}}</span>
   <span class="push"></span>
   <button v-if="rows.length===3" class="secondary" @click="save"><Icon name="download"/>保存自测图</button>
   <button class="primary" :disabled="active||blocked" @click="run"><Icon :name="active?'loop':'play'"/>{{active?'测试中…':rows.length?'重新自测':'开始自测'}}</button>
  </div>
  <p>用 Java 讲义检查回答方式、引用编号和拒答行为。{{cloud?'前两问会调用千问，可能产生费用。':'本次运行不调用云端模型。'}}结果独立于下方固定题库。</p>
  <p v-if="error" class="error" role="alert">{{error}}</p>
  <div class="steps">
    <div v-for="(s,i) in steps" :key="s.name" :class="{working:active&&i===rows.length}">
      <div class="line"><small>0{{i+1}}</small><b>{{s.name}}</b><span class="push"></span>
        <span class="flag" :class="{warn:rows[i]&&!rows[i].pass}">{{rows[i]?.verdict||(active&&i===rows.length?'进行中':'待测试')}}</span>
      </div>
      <p>{{s.q}}</p><small>预期 · {{s.target||'证据不足'}}</small>
      <details v-if="rows[i]"><summary>{{rows[i].a.method}} · {{rows[i].a.elapsed}} ms</summary>
        <p>{{rows[i].a.answer}}</p><small v-if="rows[i].a.notice">{{rows[i].a.notice}}</small>
        <button class="source" v-for="src in rows[i].a.sources" :key="src.id" @click="emit('read',src)">{{src.id}} · {{src.section}}</button>
      </details>
    </div>
  </div>
  <small role="status" v-if="rows.length===3">本轮通过 {{count}} / 3。请展开回答核对内容与原文。</small>
 </section>
</template>
