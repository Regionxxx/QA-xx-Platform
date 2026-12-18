<template>
 <section class="parts">
  <strong>公共组件</strong>
  <el-button v-if="editable" class="demo-new" type="primary" plain @click="createSample(false)">新建「线索查订单」示例用例</el-button>
  <el-button v-if="editable" class="demo-new" style="margin-left:0" plain @click="createSample(true)">新建「订单日志核对」示例</el-button>
  <PartEditor compact @add="(id:string)=>emit('add',id)"/>
  <p>拖到画布自由摆放，再从右侧端口连线。点击 ＋ 也可添加。</p>
  <div class="palette">
   <button v-for="(label,k) in parts" :key="k" :disabled="!editable" :draggable="editable"
    @dragstart="$event.dataTransfer?.setData('application/x-v3-part',String(k))" @click="emit('add',String(k))">
    <span>{{/^log[A-Z]/.test(String(k))?'日志':['start','stop'].includes(String(k))?'范围':'排查'}}</span>{{label}}<b>＋</b>
   </button>
  </div>
  <p>日志起止自动成对创建。从开始端拖向接口，结束端自动接在末尾。查询日志可独立运行。</p>
  <el-button v-if="legacy.length&&editable" @click="convert" size="small">预览旧挂接转换</el-button>
  <p v-if="problem" class="problem">{{problem}}</p>
  <el-button v-if="editable&&node&&problem?.includes('分支缺少')" size="small" @click="emit('add','stop',node.id)">补充结束采集</el-button>
  <p v-if="!node">点击接口，在右侧配置 Mock 或查看排查信息。</p>
  <template v-if="node">
   <p v-if="!store.logCaptureEnabled">总开关已关闭，本次运行不会采集日志。</p>
   <template v-if="linked.length">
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
import {ElMessage,ElMessageBox} from 'element-plus'
import {useV3WorkspaceStore} from '@/stores/v3Workspace'
import {useAppStore} from '@/stores/app'
import {maskSensitiveValue} from '@/utils/v3Evidence'
import {parts} from '@/utils/nodeParts'
import {api,http} from '@/api/client'
import PartEditor from './PartEditor.vue'

const store=useV3WorkspaceStore(),app=useAppStore()
const editable=computed(()=>app.canWriteAsset&&!store.running)
defineProps<{problem?:string}>()
const emit=defineEmits<{(e:'add',kind:string,target?:string):void}>()
const nodes=computed(()=>store.activeCase?.orchestration.nodes||[])
const edges=computed(()=>store.activeCase?.orchestration.edges||[])
async function createSample(journal=false){
 if(journal){
 const env=store.envs.find(e=>e.id===store.envId)?.name
 if(env!=='LOCAL')return ElMessage.warning('演示请切换到 LOCAL')
 const {data}=await http.get('/projects/'+store.projectId+'/v34/sources',{params:{env}})
 if(!data.some((x:any)=>x.name==='Docker-A'&&x.sample))return ElMessage.warning('此环境未配置隔离样例')
 }
 try{await ElMessageBox.confirm('在当前项目新增一条独立用例，使用合成用户和订单，不调用外部接口。','新建示例用例')}catch{return}
 const c=store.createCase({
  title:journal?'订单日志核对 · 两行隔离':'线索查订单 · 会员与支付状态',
  description:'用手机尾号和昵称片段识别用户，再用用户编号查订单。两组数据均为合成样例。',
  precondition:'仅使用本地合成数据，无需外部服务。',
  steps:journal?'批量运行后，在执行日志中按订单号核验来源日志。':'打开查找会员节点，试查尾号 1234 和昵称片段。框选两节点后运行选中。',
  expected:'青禾对应订单 O501，小青对应 O502。'
 })
 const id=crypto.randomUUID(),target=crypto.randomUUID()
 const base={x:32,y:95,interface_id:''}
 c.orchestration={
  nodes:[
   {...base,id,alias:'findMember',part:'start',config:{kind:'start',name:'查找会员',names:[],lookup:{
    source:'users',rules:[{field:'tail',via:'row',key:'suffix',op:'eq'},{field:'nickname',via:'row',key:'nickname',op:'has'}],
    maps:[{field:'id',name:'memberId'}]
   }}},
   {...base,x:290,id:target,alias:'findOrder',part:'query',config:{kind:'query',name:'按会员查订单',names:[],lookup:{
    source:'orders',rules:[{field:'userId',op:'eq',via:'node',key:'findMember.memberId'}],
    maps:[{field:'id',name:'orderId'},{field:'state',name:'payment'}]
   }}}
  ],edges:[{id:crypto.randomUUID(),source:id,target}]
 }
 c.dataset.rows=['青禾','小青'].map(nickname=>({id:crypto.randomUUID(),enabled:true,label:nickname,values:{nickname,suffix:'1234'}}))
 if(journal){
 const g=c.orchestration
 g.nodes[1].x=500
 g.nodes.push({...base,id:'begin',pairId:'begin',alias:'begin',x:260,part:'logOpen',config:{name:'开始日志采集',kind:'logOpen',names:['Docker-A'],env:'LOCAL',sampleOnly:true}},
 {...base,id:'finish',pairId:'begin',alias:'finish',x:740,part:'logClose',config:{name:'结束日志采集',kind:'logClose',names:[],logRef:'findOrder.orderId',requireHit:true}})
 g.edges=[id,'begin',target].map((source,i)=>({id:crypto.randomUUID(),source,target:['begin',target,'finish'][i]}))
 }
 store.resetRowSelection()
 store.selectedNodeIds=journal?[]:[id,target]
 store.setInspectorOpen(false)
 store.touch()
 await store.saveNow()
 ElMessage.success(journal?'请批量运行，在执行日志内核对两行订单':'已选中两个数据节点，点击「运行选中」查看结果')
}
const legacy=computed(()=>nodes.value.filter(n=>n.components?.length))
const node=computed(()=>{
 const n=store.activeNode
 if(!n?.part)return n
 const edge=edges.value.find(e=>e.source===n.id||e.target===n.id)
 return nodes.value.find(i=>!i.part&&(i.id===edge?.source||i.id===edge?.target))
})
const linked=computed(()=>[...(node.value?.components||[]),...nodes.value.filter(n=>n.part&&edges.value.some(e=>e.source===n.id&&e.target===node.value?.id)).map(n=>n.part!)])
async function convert(){
 const preview=legacy.value.map(n=>n.alias+' → '+n.components!.map(k=>parts[k]).join('、')).join('；')
 try{await ElMessageBox.confirm(preview+'。转换后请检查边界，未配对时禁止运行。','转换为独立组件')}catch{return}
 for(const n of legacy.value){
  for(const k of n.components!)emit('add',k,n.id)
  store.updateNode(n.id,{components:[]})
 }
}
function has(k:string){return linked.value.includes(k)}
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
.demo-new{width:100%;margin:10px 0}.palette{display:grid;gap:6px}.palette button{display:flex;align-items:center;gap:10px;background:var(--el-bg-color);color:var(--el-text-color-primary);border:1px solid var(--el-border-color-light);border-radius:8px;padding:10px;cursor:grab;font-weight:600}.palette button:hover{border-color:var(--el-color-primary)}.palette span{background:var(--el-color-primary-light-9);color:var(--el-color-primary);font-size:11px;padding:3px 6px;border-radius:4px}.palette b{margin-left:auto;color:var(--el-color-primary)}.parts p.problem{color:var(--el-color-danger)}
</style>
