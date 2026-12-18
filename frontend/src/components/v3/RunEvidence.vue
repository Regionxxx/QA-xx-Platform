<template>
 <section class="trace">
  <div class="headline"><b>{{evidence.v3NodeAlias}} · HTTP {{evidence.responseStatus||'—'}}</b>
   <el-tag v-if="meta.mock_scenes?.length" type="warning">Mock · {{meta.mock_scenes.map((m:any)=>m.name+' v'+m.version).join(' / ')}}</el-tag>
   <el-tag>原运行 #{{meta.run_id}}</el-tag>
  </div>
  <p>{{meta.env_name}} · {{meta.started_at}} · 第 {{meta.row_index||'—'}} 行 · 第 {{meta.attempt||'—'}} 次尝试</p>
  <p>{{evidence.assertionDiff}}</p>
  <code>Trace ID {{meta.trace_id}}</code>
  <div class="tools">
   <el-button size="small" type="primary" :loading="busy" @click="load(false)">定位执行日志</el-button>
   <el-button size="small" @click="load(true)">查看当时编排</el-button>
   <el-button size="small" @click="copy">复制脱敏摘要</el-button>
  </div>
  <p v-if="error">{{error}}</p>
  <template v-if="run">
   <Journal :key="run.id" :run="run" :initial-row="meta.row_index"/>
   <div v-if="graph">
    <p v-if="!topology">此运行未保存历史编排，请参照原始证据。</p>
    <template v-else>
     <p v-for="e in topology.edges" :key="e.source+e.target">{{alias(e.source)}} → {{alias(e.target)}}</p>
     <p v-if="!topology.edges.length">{{topology.nodes.map((n:any)=>n.alias).join('、')}}</p>
    </template>
   </div>
   <template v-else>
    <el-switch v-model="all" active-text="展开原行上下游及全部重试"/>
    <p v-if="!meta.row_index||!indexed">旧记录没有行级索引，仅显示原运行的节点日志。</p>
    <p v-if="!entries.length">{{meta.capture_logs===false?'当时未采集执行日志':'没有匹配的日志，请查看下方证据。'}}</p>
    <div class="events">
     <div v-for="(e,i) in entries" :key="i" :class="{bad:e.level==='error'}">
      +{{e.offset_ms}} ms · {{e.alias}} · {{e.phase}} {{e.message}}
      <details v-if="e.detail"><summary>详情</summary><pre>{{JSON.stringify(e.detail,null,2)}}</pre></details>
     </div>
    </div>
   </template>
  </template>
 </section>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ElMessage} from 'element-plus'
import Journal from './Journal.vue'
import {api} from '@/api/client'
import {useAppStore} from '@/stores/app'
import type {EvidenceSnapshot} from '@/stores/v2Workspace'
const props=defineProps<{evidence:EvidenceSnapshot}>()
const app=useAppStore(),meta=computed(()=>props.evidence.runMeta!)
const run=ref<any>(),busy=ref(false),error=ref(''),all=ref(false),graph=ref(false)
const topology=computed(()=>run.value?.run_meta?.topology)
function alias(id:string){return topology.value.nodes.find((n:any)=>n.id===id)?.alias||id}
const indexed=computed(()=>run.value?.execution_logs?.some((e:any)=>e.row_index))
const entries=computed(()=>(run.value?.execution_logs||[]).filter((e:any)=>{
 if(indexed.value&&meta.value.row_index&&e.row_index!==meta.value.row_index)return false
 if(all.value&&indexed.value&&meta.value.row_index)return true
 return e.node_id===props.evidence.v3NodeId&&(!meta.value.attempt||!e.attempt||e.attempt===meta.value.attempt)
}))
watch(()=>app.currentProjectId,()=>{run.value=null})
async function load(showGraph:boolean){
 graph.value=showGraph
 const pid=app.currentProjectId
 if(!pid||busy.value||run.value)return
 busy.value=true
 error.value=''
 try{
  const r=(await api.getV3Run(pid,meta.value.run_id)).data.run
  if(pid!==app.currentProjectId||!meta.value.trace_id||r.run_meta?.trace_id!==meta.value.trace_id||r.case_id!==props.evidence.v3CaseId){
   error.value='原运行标识不匹配，已停止加载。'
   return
  }
  run.value=r
 }catch(e:any){error.value=e.response?.status===403?'没有查看日志的权限':'原运行不可用，请查看保留的快照。'}
 finally{busy.value=false}
}
async function copy(){
 try{
  await navigator.clipboard.writeText([meta.value.mock_scenes?.length?'Mock':'联调',props.evidence.v3NodeAlias,'#'+meta.value.run_id,meta.value.trace_id,props.evidence.assertionDiff].join(' · '))
  ElMessage.success('已复制脱敏摘要')
 }catch{ElMessage.warning('剪贴板不可用，请手动复制')}
}
</script>
<style scoped>
.trace{border:1px solid var(--qa-border);border-radius:12px;padding:16px;font-size:13px;overflow-wrap:anywhere}
.headline,.tools{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.tools{margin:12px 0}
.events{max-height:320px;overflow:auto;line-height:1.7}
.events>div{padding:6px;border-bottom:1px solid var(--qa-border)}
.events pre{white-space:pre-wrap}
.bad{color:var(--el-color-danger)}
</style>
