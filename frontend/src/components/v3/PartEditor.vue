<template>
 <aside :class="['editor',{side:node,compact}]">
  <div class="head"><strong>{{node?'组件属性':'项目组件库'}}</strong>
   <el-button v-if="node" link @click="emit('close')">关闭</el-button>
   <el-button v-else-if="write" link type="primary" @click="edit()">＋ 新建组件</el-button>
  </div>
  <template v-if="!node">
   <el-input v-model="search" clearable placeholder="查找名称、类型或来源"/>
   <div v-for="t in filtered" :key="t.id" class="head">
    <button class="entry" :draggable="write&&compact&&!t.archived" @dragstart="$event.dataTransfer?.setData('application/x-v3-part',t.id)" @click="edit(t)">{{t.name}} · v{{t.version}} {{t.archived?'已停用':''}}</button>
    <el-button v-if="compact&&write&&!t.archived" link type="primary" @click="emit('add',t.id)">＋</el-button>
   </div>
  </template>
  <component :is="node?'section':ElDialog" v-model="visible" title="组件模板" width="min(520px,94vw)" append-to-body>
   <div v-if="form" class="cfg">
    <p v-if="node">仅当前节点自动保存 · {{parts[form.kind]}} · {{linked?.alias||'尚未连线'}} · {{form.id?'引用 v'+form.version:'独立配置'}}</p>
    <el-form label-position="top" :disabled="!write" @submit.prevent>
     <el-form-item label="名称"><el-input maxlength="60" v-model="form.name"/></el-form-item>
     <el-form-item v-if="!node" label="组件类型"><el-select v-model="form.kind" :disabled="!!node||!!form.id"><el-option v-for="(label,key) in parts" :label="label" :value="key"/></el-select></el-form-item>
     <el-form-item v-if="!node||form.note" label="用途"><el-input v-model="form.note" type="textarea" maxlength="300"/></el-form-item>
     <fieldset :disabled="!write" style="border:none;margin:0;padding:0;min-width:0">
      <template v-if="/^log[A-Z]/.test(form.kind)">
       <el-form-item v-if="form.kind!=='logClose'" :label="'日志来源 · '+env">
        <el-select multiple clearable v-model="form.names" placeholder="选择已授权来源" @change="form.env=env">
         <el-option v-for="s in sources" :label="s.name+(s.sample?' · 样例':'')" :value="s.name"/>
        </el-select>
       </el-form-item>
       <p v-else>沿连线自动配对开始节点。结束时读取选定来源，关闭采集并保存回执。</p>
       <el-form-item label="本次运行 · 匹配字段">
        <el-select v-model="form.logRef" clearable filterable allow-create placeholder="上游别名.输出名 或 data.字段">
         <el-option label="每次运行时手动输入" value="$input"/>
         <el-option v-for="key in upstream" :key="key" :label="key" :value="key"/>
        </el-select>
       </el-form-item>
       <p>只使用当前行。留空时可在执行日志内人工检索。单次查询回看最近 60 秒。</p>
       <template v-if="form.kind!=='logOpen'">
        <el-checkbox v-model="form.requireHit">要求成功读取且至少命中一条</el-checkbox>
        <p>下游可用 {{node?.alias}}.count / closed / collection / receipt</p>
       </template>
      </template>
      <LookupEditor @pick="(values:any)=>node&&emit('pick',node.id,values)" :key="env" :env="env" v-if="['start','query','extract'].includes(form.kind)" :form="form" :node="node"/>
      <template v-if="form.kind==='stop'">
       <p>连接区间末端，汇总同一数据行的节点与结论。中止或失败时自动停止。</p>
       <el-checkbox v-model="form.onlyFailures">仅展示异常</el-checkbox>
       <el-form-item label="对比各节点响应字段（可选）"><el-input v-model="form.scopeField" placeholder="data.state"/></el-form-item>
       <pre>{{summary}}</pre>
       <el-button v-if="summary!=='暂无范围记录'" size="small" @click="copySnippet(summary)">复制范围摘要留证</el-button>
      </template>
      <template v-if="form.kind==='analysis'">
       <el-form-item label="比对字段（响应 JSON 路径）"><el-input v-model="form.comparePath" placeholder="data.state"/></el-form-item>
       <el-form-item label="期望值"><el-input v-model="form.expected"/></el-form-item>
       <el-form-item label="不一致时的归因建议"><el-select v-model="form.category"><el-option v-for="cause in ['待研判','产品失败','环境故障','数据问题']" :value="cause"/></el-select></el-form-item>
       <pre>{{analysis}}</pre>
       <el-button size="small" @click="copySnippet(analysis)">复制比对摘要留证</el-button>
      </template>
      </fieldset>
      <template v-if="form.kind==='logs'||(form.kind==='query'&&!form.lookup)">
      <el-button v-if="node?.part==='logs'" @click="upgrade">预览转换为可执行查询</el-button>
      <el-form-item :label="'日志来源 · '+env">
       <el-select multiple clearable v-model="form.names" placeholder="选择要读取的来源" @change="form.env=env;result=''">
        <el-option v-for="s in sources" :label="s.name+(s.sample?' · 隔离样例':' · '+s.kind)" :value="s.name"/>
       </el-select>
      </el-form-item>
      <el-form-item label="使用本行输出作为查询关键词"><el-select v-model="form.logRef" clearable placeholder="手动填写或选择上游输出"><el-option v-for="key in Object.keys(logVars)" :value="key" :label="key"/></el-select></el-form-item>
      <el-form-item v-if="!form.logRef" label="日志关键词（可选）"><el-input v-model="form.keyword" maxlength="120"/></el-form-item>
      <el-form-item label="关联 Trace ID"><el-input v-model="form.trace" maxlength="120" placeholder="未提供时仅为候选匹配"/></el-form-item>
      <el-form-item label="请求时间（含时区）"><el-input v-model="form.point" placeholder="ISO 8601，例如 2026-12-18T09:30:00+08:00"/><el-button link @click="form.point=new Date().toISOString()">使用当前时间</el-button></el-form-item>
      <el-form-item label="容器最近秒数 / 每来源尾行上限"><el-input-number style="width:48%" v-model="form.seconds" :min="1" :max="3600"/><el-input-number style="width:48%" v-model="form.limit" :min="1" :max="500"/></el-form-item>
      <p>只读取选定来源。数据库日志按文件尾部读取。请勿输入密码。</p>
      <el-button @click="preview" :disabled="!form.names.length||form.env!==env">试查所选来源</el-button>
      <p v-if="form.names.length&&form.env!==env">环境已变更，请重新选择来源</p>
     </template>
    </el-form>
    <pre v-if="result">{{result}}</pre>
    <el-button v-if="result&&write" size="small" @click="copyResult">复制片段用于留证</el-button>
    <details v-if="node&&linked"><summary>上次运行 · {{linked.alias}} 的脱敏结果</summary><pre>{{evidence}}</pre></details>
    <details v-if="form.id"><summary>引用用例 {{refs.length}} 条 · 模板版本历史</summary><p v-for="c in refs">{{c.title}}</p><p v-for="v in current?.history">v{{v.version}} · {{v.name}} · {{v.author}} · {{v.at}}</p></details>
    <div v-if="write" class="actions">
     <el-button v-if="node" type="primary" @click="saveNode">保存当前节点</el-button>
     <el-button v-if="node&&current&&current.version>form.version" @click="form=clone(current)">载入新版</el-button>
     <el-button v-if="!node" type="primary" @click="publish(false)">{{form.id?'发布新版本':'保存模板'}}</el-button>
     <el-button v-if="node||form.id" @click="publish(true)">另存为新组件</el-button>
     <template v-if="!node&&form.id"><el-button @click="archive">{{current?.archived?'启用':'停用'}}</el-button>
      <el-button type="danger" plain @click="remove">删除</el-button></template>
    </div>
   </div>
  </component>
 </aside>
</template>
<script setup lang="ts">
import LookupEditor from './LookupEditor.vue'
import {capturePlan} from '@/utils/capture'
import {computed,ref,watch} from 'vue'
import {ElMessage,ElMessageBox,ElDialog} from 'element-plus'
import {useV3WorkspaceStore,type V3Node} from '@/stores/v3Workspace'
import {useAppStore} from '@/stores/app'
import {parts} from '@/utils/nodeParts'
import {http} from '@/api/client'
import {maskSensitiveValue} from '@/utils/v3Evidence'
const props=defineProps<{node?:V3Node;compact?:boolean}>(),emit=defineEmits(['close','add','pick'])
const store=useV3WorkspaceStore(),app=useAppStore(),search=ref(''),form=ref<any>(),visible=ref(false),sources=ref<any[]>([]),result=ref('')
const write=computed(()=>app.canWriteAsset&&!store.running)
const env=computed(()=>store.envs.find(e=>e.id===store.envId)?.name||'')
const base=computed(()=>'/projects/'+store.projectId+'/v34/sources')
const templates=computed(()=>store.workspace?.templates||[])
const filtered=computed(()=>templates.value.filter(t=>[t.name,parts[t.kind],...t.names].join(' ').includes(search.value)))
const current=computed(()=>templates.value.find(t=>t.id===form.value?.id))
const refs=computed(()=>store.cases.filter(c=>c.orchestration.nodes.some(n=>n.config?.id===form.value?.id)))
const linked=computed(()=>store.activeCase?.orchestration.nodes.find(n=>store.activeCase?.orchestration.edges.some(e=>e.source===props.node?.id&&e.target===n.id||e.target===props.node?.id&&e.source===n.id)))
const runNodes=computed(()=>store.realLatestRun?.results?.[store.activeRunRowIndex]?.node_results||[])
const summary=computed(()=>{
 const group=capturePlan(store.activeCase?.orchestration).groups.get(props.node?.id||'')
 return runNodes.value.filter((n:any)=>group?.has(n.node_id)&&(!form.value.onlyFailures||n.status!=='passed')).map((n:any)=>{
  const field=form.value.scopeField
  const val=field?field.split('.').reduce((a:any,k:string)=>a?.[k],maskSensitiveValue(n.response?.json)):undefined
  return n.alias+' · '+n.status+(field?' · '+field+' = '+(JSON.stringify(val)??'缺失'):'')
 }).join('\n')||'暂无范围记录'
})
async function copySnippet(value:string){await navigator.clipboard.writeText(value);ElMessage.success('已复制，可粘贴到当前批次证据')}
const analysis=computed(()=>{
 const item=runNodes.value.find((n:any)=>n.node_id===linked.value?.id)
 if(!item)return '连接目标接口并运行后比对'
 const actual=(form.value.comparePath||'').split('.').reduce((a:any,k:string)=>a?.[k],maskSensitiveValue(item.response?.json))
 return actual===undefined?'未找到字段 · '+(item.error||item.status):'实际值 '+JSON.stringify(actual)+(String(actual)===form.value.expected?' · 符合预期':' · 不一致，建议归因 '+(form.value.category||'待研判')+'，请人工确认')
})
const evidence=computed(()=>JSON.stringify(maskSensitiveValue(store.realLatestRun?.results?.[store.activeRunRowIndex]?.node_results?.find((n:any)=>n.node_id===linked.value?.id)||'暂无记录'),null,2))
watch(()=>JSON.stringify(form.value),()=>result.value='')

const clone=(v:any)=>JSON.parse(JSON.stringify(v))
function edit(t?:any){
 const kind=props.node?.part||'logs'
 form.value=t?clone(t):{kind,name:parts[kind],names:[],seconds:300,limit:100,keyword:'',env:env.value}
 result.value='';visible.value=true
}
if(props.node)edit(props.node.config)
watch(form,()=>{
 if(!props.node||!write.value||!form.value?.name.trim()||store.activeNode?.id!==props.node.id)return
 const cfg=clone(form.value);delete cfg.history
 if(JSON.stringify(cfg)!==JSON.stringify(props.node.config))store.updateNode(props.node.id,{config:cfg})
},{deep:true})
watch([env,base],async()=>{
 result.value='';sources.value=[]
 const key=base.value,name=env.value
 if(write.value&&name){const response=await http.get(key,{params:{env:name}})
 if(name===env.value&&key===base.value)sources.value=response.data}
},{immediate:true})
const upstream=computed(()=>{
 const graph=store.activeCase?.orchestration, ids=new Set([props.node?.id])
 for(const _ of graph?.nodes||[])for(const edge of graph?.edges||[])if(ids.has(edge.target))ids.add(edge.source)
 return [...store.dataFields.map(k=>'data.'+k),...(graph?.nodes||[]).filter(n=>ids.has(n.id)&&n.id!==props.node?.id&&!n.disabled).flatMap(n=>{
 const fields=n.config?.lookup?.maps||n.overrides?.extractors||store.interfacesById[n.interface_id]?.extractors||[]
 return fields.map((x:any)=>n.alias+'.'+x.name)
 })]
})
const logVars=computed(()=>Object.fromEntries(runNodes.value.flatMap((n:any)=>Object.entries(n.extracted_vars||{}).map(([k,val])=>[n.alias+'.'+k,val]))))
watch(()=>store.activeRunRowIndex,()=>result.value='')
async function upgrade(){
 const n=props.node,g=store.activeCase?.orchestration
 if(!n||!g||!write.value)return
 const edge=g.edges.find(e=>e.source===n.id)
 const parent=g.nodes.find(v=>v.id===edge?.target)
 try{
 await ElMessageBox.confirm((parent?parent.alias+' → ':'')+'查询日志 · 将历史关联转换为执行依赖。请重新选取授权来源和匹配字段，旧试查参数不带入。','转换预览')
 }catch{return}
 if(n.id!==store.activeNode?.id||!write.value)return
 if(edge&&parent){edge.source=parent.id;edge.target=n.id}
 const config={name:'查询日志',kind:'logRead',env:env.value,names:[]}
 store.updateNode(n.id,{part:'logRead',config})
 edit(config)
}
async function preview(){
 const snapshot=JSON.stringify(form.value)
 result.value=''
 const keyword=form.value.logRef?logVars.value[form.value.logRef]:form.value.keyword
 if(form.value.logRef&&(keyword==null||!String(keyword).trim()))return ElMessage.warning('当前数据行缺少该字段')
 const data=(await http.post(base.value+'/query',{...form.value,keyword})).data
 if(snapshot===JSON.stringify(form.value)&&env.value===form.value.env)result.value=JSON.stringify(data,null,2)
}
async function copyResult(){await navigator.clipboard.writeText(result.value);ElMessage.success('可粘贴到测试记录')}
async function saveNode(){
 if(!props.node||!form.value.name.trim())return
 const cfg=clone(form.value);delete cfg.history
 store.updateNode(props.node.id,{config:cfg});await store.saveNow();ElMessage.success('当前节点已保存')
}
async function persist(){store.touch();await store.saveNow();visible.value=false;ElMessage.success('组件库已更新')}
async function publish(copy:boolean){
 if(!store.workspace||!form.value.name.trim())return
 const t=clone(form.value),old=copy?null:current.value
 if(old)await ElMessageBox.confirm('已引用的 '+refs.value.length+' 条用例保留原版本，手动升级后生效。','发布新版本')
 delete t.history
 t.id=old?.id||crypto.randomUUID();t.version=(old?.version||0)+1;t.author=app.user?.username;t.at=new Date().toLocaleString()
 t.history=[...(old?.history||[]),clone(t)]
 store.workspace.templates=[t,...templates.value.filter(x=>x.id!==t.id)]
 await persist()
}
async function archive(){current.value.archived=!current.value.archived;await persist()}
async function remove(){
 if(refs.value.length)return ElMessage.warning('已有用例引用，请先解除引用或停用')
 await ElMessageBox.confirm('确认删除该组件？')
 store.workspace!.templates=templates.value.filter(t=>t.id!==form.value.id);await persist()
}
</script>
<style scoped>
.editor{background:var(--el-bg-color);padding:16px;border:1px solid var(--el-border-color);border-radius:12px;margin-bottom:12px}
.compact{padding:6px;border:0}.side{position:relative;flex:0 0 clamp(340px,26vw,420px);min-width:0;z-index:12;overflow:auto;box-shadow:-6px 0 25px #2341;margin:0}
.head,.actions{display:flex;gap:6px;align-items:center;justify-content:space-between;margin:6px 0;flex-wrap:wrap}
.entry{cursor:pointer;background:none;border:none;color:var(--el-color-primary);text-align:left}
.cfg{font-size:13px}.cfg pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:220px;overflow:auto;background:var(--el-fill-color-light);padding:10px}.actions{margin-top:18px;justify-content:flex-start}
@media(max-width:1200px){.side{position:absolute;top:110px;bottom:0;right:0;width:min(380px,92vw)}}.side .head{position:sticky;top:-16px;z-index:3;background:var(--el-bg-color);padding:10px 0}
</style>