<template>
 <section class="parts">
  <strong>连接公共组件</strong>
  <p>拖到画布接口，或选择目标后点击组件。实线控制采集范围，虚线关联排查工具。</p>
  <el-select placeholder="选择目标节点" :model-value="node?.id" @change="select">
    <el-option v-for="n in nodes" :key="n.id" :value="n.id" :label="n.alias"/>
  </el-select>
  <div class="choices">
   <button v-for="(label,k) in parts" :key="k" :disabled="!editable" :draggable="editable"
    @dragstart="$event.dataTransfer?.setData('application/x-v3-part',String(k))"
    :class="{bound:node?.components?.includes(String(k))}" @click="toggle(String(k))">
    {{node?.components?.includes(String(k))?'✓':'＋'}} {{label}}
   </button>
  </div>
  <template v-if="node">
   <p v-if="!store.logCaptureEnabled">总开关已关闭，本次运行不会采集日志。</p>
   <strong>请求方式</strong>
   <el-select :model-value="node.mock_id||'real'" :disabled="!editable" @change="bind">
    <el-option label="真实请求" value="real"/>
    <el-option v-for="m in mocks" :key="m.id" :value="m.id" :label="'Mock · '+m.name+' v'+m.version"/>
   </el-select>
   <p v-if="node.mock_id">仅该接口使用模拟响应，其他真实请求仍会发送。</p>
   <MockScenes :key="node.interface_id" :interface-id="node.interface_id"/>
   <template v-if="node.components?.length">
    <h4>{{node.alias}} · {{run?'运行 #'+run.id:'未运行'}}</h4>
    <el-select v-if="run" :model-value="store.activeRunRowIndex" @change="(v:number)=>store.activeRunRowIndex=v">
     <el-option v-for="(r,i) in run.results" :key="i" :value="Number(i)" :label="'第 '+r.row_index+' 行 · '+r.row_label"/>
    </el-select>
    <p v-if="!result">该节点尚无结果，历史日志无法补采。</p>
    <template v-else>
     <div v-if="has('analysis')"><b>失败分析</b><p>{{failure?.reason||'当前行没有该节点的失败分析'}}</p></div>
     <div v-if="has('extract')"><b>本行已提取变量</b><pre>{{JSON.stringify(maskSensitiveValue(result.extracted_vars||{}),null,2)}}</pre></div>
     <div v-if="has('query')">
      <el-button size="small" :disabled="!app.canWriteAsset||!orderId" @click="query">查询当前订单状态</el-button>
      <p>{{orderId||'该请求没有可用的订单号，不执行查询'}}</p>
      <pre v-if="answer">{{answer}}</pre>
     </div>
     <div v-if="has('logs')">
      <b>节点日志 · {{logs.length}}</b><p v-if="!logs.length">未采集或旧记录没有行号。</p>
      <p v-for="(e,i) in logs" :key="i">+{{e.offset_ms}} ms · {{e.message}}</p>
     </div>
    </template>
   </template>
  </template>
 </section>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ElMessage} from 'element-plus'
import {useV3WorkspaceStore} from '@/stores/v3Workspace'
import {useAppStore} from '@/stores/app'
import {maskSensitiveValue} from '@/utils/v3Evidence'
import {parts} from '@/utils/nodeParts'
import {api} from '@/api/client'
import MockScenes from './MockScenes.vue'
const store=useV3WorkspaceStore(),app=useAppStore()
const editable=computed(()=>app.canWriteAsset&&!store.running)
const node=computed(()=>store.activeNode)
const nodes=computed(()=>store.activeCase?.orchestration.nodes||[])
const mocks=computed(()=>store.workspace?.mocks?.filter(m=>m.interface_id===node.value?.interface_id))
function select(id:string){
 store.selectedNodeIds=[id]
 store.selectedEdgeId=null
}
function has(k:string){return node.value?.components?.includes(k)}
function toggle(k:string,id?:string){
 if(!editable.value||!Object.prototype.hasOwnProperty.call(parts,k))return
 if(id)select(id)
 if(!node.value)return ElMessage.info('请先选择目标节点，或直接拖到接口上')
 const items=node.value.components||[]
 if(id&&has(k))return
 store.updateNode(node.value.id,{components:has(k)?items.filter(i=>i!==k):[...items,k]})
}
function bind(id:string){
 if(node.value&&editable.value)store.updateNode(node.value.id,{mock_id:id==='real'?null:id})
}
defineExpose({toggle})
const run=computed(()=>store.realLatestRun)
const row=computed(()=>run.value?.results?.[store.activeRunRowIndex])
const result=computed(()=>row.value?.node_results?.find((r:any)=>r.node_id===node.value?.id))
const failure=computed(()=>run.value?.failure_analysis?.failures?.find((f:any)=>f.node_id===node.value?.id&&f.row_index===row.value?.row_index))
const logs=computed(()=>(run.value?.execution_logs||[]).filter((e:any)=>e.row_index===row.value?.row_index&&e.node_id===node.value?.id))
const orderId=computed(()=>{
 const r=result.value
 const id=r?.request?.body?.orderId||r?.response?.json?.data?.orderId||r?.request?.url?.match(/query-order\/([\w-]+)/)?.[1]
 return typeof id==='string'&&/^[a-zA-Z0-9_-]{1,64}$/.test(id)?id:''
})
const answer=ref('')
watch(result,()=>answer.value='')
async function query(){
 const current=result.value
 if(!orderId.value||!app.canWriteAsset||!store.projectId)return
 try{
  const res=await api.previewV3Db(store.projectId,{sql:"SELECT order_id, status FROM v3_demo_orders WHERE order_id = '"+orderId.value+"'",limit:1})
  if(current===result.value)answer.value=new Date().toLocaleString()+' · 当前查询，非历史快照\n'+JSON.stringify(res.data.rows,null,2)
 }catch{if(current===result.value)answer.value='查询失败，原始断言结果保留'}
}
</script>
<style scoped>
.parts{padding:14px;overflow:auto;min-height:0;font-size:13px;line-height:1.6}
.parts p,.parts pre{font-size:12px;color:var(--qa-muted);overflow-wrap:anywhere;white-space:pre-wrap}
.choices{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:12px 0 20px}
.choices button{cursor:grab;border:1px solid var(--qa-border);color:var(--qa-text);background:var(--qa-surface);border-radius:7px;padding:9px 2px}
.choices .bound{color:var(--el-color-primary);border-color:currentColor;background:#6366f111}
.parts h4{border-top:1px solid var(--qa-border);padding-top:14px}
</style>
