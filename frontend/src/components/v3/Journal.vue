<template>
 <div v-if="items.length" class="journal">
  <div class="tools">
   <strong>来源日志</strong>
   <select v-model="id" aria-label="选择采集回执"><option v-for="i in items" :value="i.receipt">{{i.label}} · 已关闭 · {{i.collection}} · {{i.count}} 条候选</option></select>
   <el-button size="small" type="primary" plain @click="open=true">搜索与核验</el-button>
  </div>
  <el-dialog v-model="open" append-to-body width="min(920px,94vw)" top="5vh" title="来源日志 · 人工核验" @closed="reset">
   <div class="evidence">
   <div class="tools">
    <select v-model="id" aria-label="切换数据行"><option v-for="i in items" :value="i.receipt">{{i.label}}</option></select>
    <el-input style="flex:1;min-width:200px" v-model="q" maxlength="180" clearable placeholder="手机号、订单号、Trace ID · 空格组合" @keyup.enter="load(false)"/>
    <el-checkbox v-model="exact">完整字段</el-checkbox>
    <el-button type="primary" :loading="busy" @click="load(false)">搜索</el-button>
   </div>
   <template v-if="info">
    <p>{{info.env}} · 运行 #{{info.run}} · {{info.reason}} · 已关闭 · {{info.state}} · {{info.start}} — {{info.end}}</p>
    <div class="tools"><el-tag v-for="s in info.sources">{{s.name}} · {{s.state}} · 读取 {{s.read??'—'}} · 候选 {{s.count}}</el-tag></div>
    <div class="tools">
    <select v-model="source" aria-label="按来源筛选"><option value="">全部来源</option><option v-for="s in info.sources">{{s.name}}</option></select>
    <strong>检索命中 {{hits.length}} / {{shown.length}}</strong>
    <el-button size="small" :disabled="!hits.length" @click="jump(-1)">上一处</el-button>
    <el-button size="small" :disabled="!hits.length" @click="jump(1)">下一处</el-button>
    <el-checkbox v-model="context">显示上下文</el-checkbox>
    <el-button size="small" @click="copy">复制脱敏证据</el-button></div>
    <div class="tools">
     <el-input v-model="trace" placeholder="可选 · 业务 Trace ID（与候选行交叉核对）" maxlength="120" clearable style="max-width:360px"/>
     <el-tag :type="checkTrace.type">{{checkTrace.label}}</el-tag>
    </div>
    <div class="events" ref="events">
     <label v-for="e in shown" :key="e.index" v-show="context||e.match" :data-line="e.index" :class="{focus:e.index===focus,matched:e.match&&searched}">
      <input type="checkbox" v-model="selected" :value="e.index"/>
      <b>{{e.index+1}} · {{e.source}} {{e.hit?'候选':''}}</b> {{e.text}}
     </label>
     <p v-if="!hits.length">未命中，请检查来源、条件和采集时间。</p>
    </div>
    <div class="tools">
     <select v-model="decision" aria-label="人工意见"><option>确认相符</option><option>不相符</option><option>证据不足</option></select>
     <el-input style="flex:1;min-width:190px" v-model="note" maxlength="300" placeholder="核验备注，请勿录入敏感信息"/>
     <el-button type="primary" :disabled="busy||(!selected.length&&decision!=='证据不足')" @click="load(true)">保存意见（{{selected.length}}）</el-button>
    </div>
    <p v-for="r in info.reviews">{{r.at}} · {{r.actor}} · {{r.decision}} · 行 {{r.selected.map((i:number)=>i+1).join('、')}} {{r.note}}</p>
    <small>回执 {{id}} · SHA-256 {{info.hash}}</small>
   </template>
   </div>
  </el-dialog>
 </div>
</template>
<script setup lang="ts">
import {computed,ref,watch,nextTick} from 'vue'
import {ElMessage} from 'element-plus'
import {http} from '@/api/client'
import {useAppStore} from '@/stores/app'
const props=defineProps<{run:any;initialRow?:number}>(),app=useAppStore()
const trace=ref('')
const checkTrace=computed(()=>{
 const rows=shown.value.filter((e:any)=>e.hit&&e.match)
 const id=trace.value.trim()
 if(!rows.length)return {type:'info' as const,label:'无匹配候选'}
 if(!id)return {type:'warning' as const,label:'候选 · 待人工核对'}
 const matched=rows.filter((e:any)=>e.text.split(/[^a-zA-Z0-9_-]+/).includes(id))
 if(matched.length!==rows.length)return {type:'danger' as const,label:'标识存在差异 · '+matched.length+'/'+rows.length+' 行匹配'}
 return {type:'success' as const,label:'候选行均含该标识 · 请复核时间和来源'}
})
const source=ref(''),searched=ref(false)
const shown=computed(()=>info.value?.events.filter((e:any)=>!source.value||source.value===e.source)||[])
const items=computed(()=>(props.run.results||[]).flatMap((r:any,i:number)=>(r.node_results||[]).filter((n:any)=>n.extracted_vars?.receipt&&n.extracted_vars?.closed).map((n:any)=>({...n.extracted_vars,row:i+1,label:'第 '+(i+1)+' 行 · '+n.alias}))))
const id=ref((items.value.find((x:any)=>x.row===props.initialRow)||items.value[0])?.receipt),open=ref(false),q=ref(''),exact=ref(true),context=ref(true),info=ref<any>(),busy=ref(false)
const focus=ref(-1),events=ref<HTMLElement>(),selected=ref<number[]>([]),decision=ref('证据不足'),note=ref('')
const hits=computed(()=>shown.value.filter((e:any)=>e.match).map((e:any)=>e.index)||[])
let seq=0
function reset(){trace.value='';source.value='';searched.value=false;seq++;busy.value=false;info.value=null;q.value='';note.value='';selected.value=[];decision.value='证据不足'}
watch(()=>app.currentProjectId,()=>{open.value=false;reset()})
watch([id,open],()=>{reset();if(open.value)load(false)})
function jump(by:number){
 const list=hits.value
 focus.value=list[(list.indexOf(focus.value)+by+list.length)%list.length]
 events.value?.querySelector('[data-line="'+focus.value+'"]')?.scrollIntoView({block:'center'})
}
async function load(save:boolean){
 const key=++seq
 busy.value=true
 try{
 const res=await http.post('/projects/'+app.currentProjectId+'/v34/journal/'+id.value,{q:q.value,exact:exact.value,...(save?{selected:selected.value,decision:decision.value,note:note.value}:{})})
 if(key!==seq)return
 searched.value=!!q.value.trim()
 info.value=res.data
 focus.value=-1
 if(save){ElMessage.success('已保存核验记录');note.value=''}
 await nextTick()
 if(hits.value.length)jump(1)
 }catch{if(key===seq)info.value=null}
 finally{if(key===seq)busy.value=false}
}
async function copy(){
 const data=info.value
 await navigator.clipboard.writeText(['运行 #'+data.run+' · 行 '+data.row+' · '+data.env+' · '+data.state+' · 回执 '+id.value,...data.events.filter((e:any)=>selected.value.includes(e.index)).map((e:any)=>e.source+' '+e.text)].join('\n'))
 ElMessage.success('可粘贴到缺陷或测试证据')
}
</script>
<style scoped>
.journal{padding:6px 14px;background:var(--el-fill-color-light);flex:none}
.tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:13px}
.evidence{max-height:72vh;overflow:auto;overflow-wrap:anywhere;display:grid;gap:12px}
select{padding:5px 8px;border:1px solid var(--qa-border);background:var(--qa-surface);color:inherit;border-radius:6px;max-width:100%}
.events{max-height:32vh;overflow:auto;border:1px solid var(--qa-border);border-radius:8px}
.events label{display:block;font:13px/1.8 monospace;padding:7px;cursor:pointer}
.events b{color:var(--el-color-primary)}
.matched{border-left:3px solid var(--el-color-primary)}
.focus{background:var(--el-color-primary-light-9)}
</style>
