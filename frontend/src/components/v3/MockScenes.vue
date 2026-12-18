<template>
  <div class="mock-library">
    <template v-if="node">
      <div class="current" :class="{simulated:node.mock_id}">
        <strong>{{current ? current.name+' · v'+current.version : node.mock_id?'场景失效，请重新选择':'当前使用真实请求'}}</strong>
        <p>{{current?'仅此节点模拟，其他接口仍可能发送真实请求。':'保存并应用后，此节点才会使用模拟响应。'}}</p>
      </div>
      <div class="picker">
        <el-select filterable placeholder="查找当前接口的场景" :model-value="draft.id||undefined" @change="selectScene">
          <el-option v-for="m in scenes" :key="m.id" :value="m.id" :label="m.name+' · v'+m.version+' · '+(m.timeout?'超时':m.status)"/>
        </el-select>
        <el-button :disabled="!editable" @click="edit()">新建</el-button>
        <el-button :disabled="!editable||!draft.id" @click="duplicate">复制</el-button>
      </div>
    </template>
    <template v-else>
      <el-button size="small" plain type="primary" :disabled="!editable||!store.interfaces.length" @click="edit()">新建 Mock 场景</el-button>
      <div v-for="m in scenes" :key="m.id" class="scene">
        <span>{{store.interfacesById[m.interface_id]?.op_name}} · {{m.name}} v{{m.version}}</span>
        <el-tag type="warning" size="small">{{m.timeout?'超时':m.status}}</el-tag>
        <el-button v-if="editable" link type="primary" @click="edit(m)">编辑</el-button>
        <el-button v-if="editable" link @click="edit(m);duplicate()">复制</el-button>
        <el-button v-if="editable" link type="danger" @click="remove(m)">删除</el-button>
      </div>
    </template>
    <component :is="node?'section':ElDialog" v-model="open" title="Mock 场景" width="min(560px,94vw)" append-to-body>
      <div v-if="open" class="mock-editor">
        <el-form label-position="top" :disabled="!editable" @submit.prevent>
          <el-form-item v-if="!interfaceId" label="关联接口">
            <el-select v-model="draft.interface_id" filterable :disabled="!!draft.id" @change="preset('正常')">
              <el-option v-for="i in store.interfaces" :key="i.id" :label="i.op_name" :value="i.id"/>
            </el-select>
          </el-form-item>
          <el-form-item label="场景名称"><el-input v-model="draft.name" maxlength="60" placeholder="例如：证件信息不一致"/></el-form-item>
          <div v-if="!draft.id" class="presets">
            <el-button v-for="kind in ['正常','业务拒绝','服务异常','超时']" :key="kind" size="small" plain @click="preset(kind)">{{kind}}</el-button>
          </div>
          <div class="settings">
            <el-form-item label="HTTP 状态码"><el-input-number v-model="draft.status" :disabled="draft.timeout" controls-position="right" :min="200" :max="599" :precision="0"/></el-form-item>
            <el-form-item label="延迟 (ms)"><el-input-number v-model="draft.delay" controls-position="right" :min="0" :max="10000" :precision="0"/></el-form-item>
          </div>
          <el-checkbox v-model="draft.timeout">模拟超时</el-checkbox>
        </el-form>
        <el-tabs v-model="tab">
          <el-tab-pane label="响应体" name="body" :disabled="draft.timeout"/>
          <el-tab-pane label="响应头" name="headers" :disabled="draft.timeout"/>
          <el-tab-pane label="预览" name="preview"/>
        </el-tabs>
        <pre v-if="draft.timeout||tab==='preview'" class="preview">{{preview}}</pre>
        <template v-else>
          <el-input type="textarea" v-model="source" :rows="7" :readonly="!editable" spellcheck="false"/>
          <el-button link type="primary" :disabled="!editable" @click="format">格式化 JSON</el-button>
          <el-button link @click="large=true">放大编辑</el-button>
        </template>
        <p v-if="problem" class="problem">{{problem}}</p>
        <p v-if="references.length">使用此场景的节点共 {{references.length}} 个。{{node?'直接保存修改将创建独立副本。':'更新后所有引用将在下次运行生效。'}}</p>
        <p v-else>仅填写脱敏测试数据。预览不会发送业务请求。</p>
        <div class="actions" v-if="editable||busy">
          <el-button :disabled="busy" @click="cancel">取消</el-button>
          <el-button v-if="node&&draft.id&&changed" :disabled="!!problem||busy" @click="save(true)">更新共享场景</el-button>
          <el-button type="primary" :loading="busy" :disabled="!!problem||!draft.name.trim()" @click="save(!node)">
            {{node?(draft.id&&!changed?'应用到当前节点':'保存并应用到当前节点'):'保存场景'}}
          </el-button>
        </div>
        <el-dialog v-model="large" :title="tab==='headers'?'响应头 JSON':'响应体 JSON'" append-to-body width="min(860px,92vw)">
          <el-input type="textarea" :rows="18" v-model="source" :readonly="!editable"/>
          <p class="problem">{{problem}}</p>
          <template #footer><el-button type="primary" @click="large=false">返回场景</el-button></template>
        </el-dialog>
      </div>
    </component>
  </div>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ElDialog,ElMessage,ElMessageBox} from 'element-plus'
import {useV3WorkspaceStore,type V3Mock,type V3Node} from '@/stores/v3Workspace'
import {useAppStore} from '@/stores/app'
import {maskSensitiveValue} from '@/utils/v3Evidence'

const props=defineProps<{interfaceId?:string|null;node?:V3Node}>()
const store=useV3WorkspaceStore(),app=useAppStore()
const busy=ref(false),large=ref(false),open=ref(false),tab=ref('body')
const editable=computed(()=>app.canWriteAsset&&!store.running&&!busy.value)
const scenes=computed(()=>(store.workspace?.mocks||[]).filter(m=>!props.interfaceId||m.interface_id===props.interfaceId))
const current=computed(()=>scenes.value.find(m=>m.id===props.node?.mock_id))
const draft=ref({} as V3Mock),headers=ref(''),body=ref(''),initial=ref('')
const source=computed({get:()=>tab.value==='headers'?headers.value:body.value,set:v=>{if(tab.value==='headers')headers.value=v;else body.value=v}})
const fingerprint=computed(()=>JSON.stringify([draft.value,headers.value,body.value]))
const changed=computed(()=>initial.value!==fingerprint.value)
const references=computed(()=>store.cases.flatMap(c=>c.orchestration.nodes.filter(n=>draft.value.id&&n.mock_id===draft.value.id).map(n=>c.title+' / '+n.alias)))
function edit(m?:V3Mock){
  const id=props.interfaceId||store.interfaces[0]?.id||''
  const sample=store.interfacesById[id]?.response_example
  draft.value=m?{...m}:{id:'',name:'',interface_id:id,status:200,delay:0,timeout:false,headers:{},body:sample?maskSensitiveValue(sample):{},version:0}
  headers.value=JSON.stringify(draft.value.headers,null,2)
  body.value=JSON.stringify(draft.value.body,null,2)
  initial.value=fingerprint.value
  tab.value=m?.timeout?'preview':'body'
  open.value=true
}
watch([()=>store.projectId,()=>props.node?.id,()=>props.interfaceId,()=>props.node?.mock_id,()=>current.value?.version],()=>{
  if(props.node)edit(current.value)
  else open.value=false
},{immediate:true})
function selectScene(id:string){edit(scenes.value.find(m=>m.id===id))}
function cancel(){if(props.node)edit(current.value);else open.value=false}
function duplicate(){
  draft.value={...draft.value,id:'',version:0,name:draft.value.name.slice(0,54)+' · 副本'}
}
function preset(kind:string){
  const m=draft.value
  m.name=kind
  m.status=kind==='服务异常'?503:200
  m.timeout=kind==='超时'
  m.delay=m.timeout?1000:0
  body.value=JSON.stringify(kind==='业务拒绝'?{success:false,message:'业务拒绝'}:kind==='服务异常'?{message:'服务不可用'}:{},null,2)
  headers.value='{}'
  tab.value=m.timeout?'preview':'body'
}
function format(){
  try{source.value=JSON.stringify(JSON.parse(source.value),null,2)}
  catch{ElMessage.warning('请检查 JSON 格式')}
}
const problem=computed(()=>{
  if(!open.value)return ''
  const m=draft.value
  if(!m.interface_id||!Number.isInteger(m.status)||!Number.isInteger(m.delay))return '请填写接口、状态码和延迟'
  if(m.timeout)return ''
  try{
    const h=JSON.parse(headers.value)
    if(!h||typeof h!=='object'||Array.isArray(h)||Object.values(h).some(x=>typeof x!=='string'))return '响应头须为字符串键值对象'
  }catch{return '响应头 JSON 格式错误'}
  try{JSON.parse(body.value)}catch{return '响应体 JSON 格式错误'}
  return ''
})
const preview=computed(()=>{
  if(problem.value)return problem.value
  const m=draft.value
  if(m.timeout)return '模拟超时 · '+m.delay+' ms'
  return 'HTTP '+m.status+' · '+m.delay+' ms\n'+JSON.stringify(maskSensitiveValue({headers:JSON.parse(headers.value),body:JSON.parse(body.value)}),null,2)
})
async function remove(m:V3Mock){
  if(!editable.value)return
  if(store.cases.some(c=>c.orchestration.nodes.some(n=>n.mock_id===m.id)))return ElMessage.warning('节点正在使用此场景，请先取消绑定')
  try{await ElMessageBox.confirm('删除场景「'+m.name+'」？','删除模拟场景')}catch{return}
  try{await store.saveMockChange(w=>{
    if(w.cases.some(c=>c.orchestration.nodes.some(n=>n.mock_id===m.id)))throw Error('场景引用已变化')
    w.mocks=w.mocks?.filter(x=>x.id!==m.id)
  })}catch{ElMessage.error('删除失败，请刷新后重试')}
}
async function save(shared:boolean){
  if(!editable.value||problem.value||!draft.value.name.trim())return
  const m={...draft.value,name:draft.value.name.trim()}
  const original=m.id
  const binding=props.node?.mock_id,nodeId=props.node?.id,cid=store.activeCaseId
  const update=!!original&&shared
  if(update&&references.value.length){
    try{await ElMessageBox.confirm('下次运行会影响以下节点：'+references.value.join('、'),'更新共享场景',{confirmButtonText:'确认更新'})}catch{return}
  }
  if(!editable.value||nodeId&&store.activeNode?.id!==nodeId)return
  if(!original||(!shared&&changed.value)){
    if(original)m.name=m.name.slice(0,54)+' · 副本'
    m.id=crypto.randomUUID();m.version=1
  }else if(update)m.version++
  m.headers=m.timeout?{}:JSON.parse(headers.value)
  m.body=m.timeout?{}:JSON.parse(body.value)
  if(JSON.stringify(m).length>30000)return ElMessage.warning('场景内容过长')
  busy.value=true
  try{
    await store.saveMockChange(w=>{
      const existing=w.mocks?.find(x=>x.id===original)
      if(original&&(!existing||existing.version!==draft.value.version))throw Error('场景已变化')
      if(update||m.id!==original)w.mocks=[...(w.mocks||[]).filter(x=>x.id!==m.id),m]
      if(nodeId){
        const n=w.cases.find(c=>c.id===cid)?.orchestration.nodes.find(x=>x.id===nodeId)
        if(!n||n.interface_id!==m.interface_id||n.mock_id!==binding)throw Error('节点配置已变化')
        n.mock_id=m.id
      }
    })
    if(props.node)edit(m);else open.value=false
    ElMessage.success(nodeId?'场景已应用到当前节点':'场景已保存')
  }catch{ElMessage.error('保存失败，请检查工作区后重试')}
  finally{busy.value=false}
}
</script>
<style scoped>
.mock-library,.mock-editor{font-size:13px;color:var(--qa-text)}
.scene,.picker,.presets,.actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.scene{padding:9px 0;border-bottom:1px solid var(--qa-border);overflow-wrap:anywhere}
.scene span:first-child,.picker .el-select{flex:1;min-width:100px}
.mock-library{margin:6px 0}.picker,.current,.presets{margin-bottom:12px}
.current{padding:12px;background:var(--el-fill-color-light);border-radius:8px;overflow-wrap:anywhere}
.simulated{background:var(--el-color-warning-light-9)}
.mock-editor :deep(.el-form-item){margin-bottom:10px}
.mock-editor :deep(.el-textarea__inner){font:12px/1.65 Consolas,monospace}
.mock-editor :deep(.el-input-number){width:100%}
.mock-editor :deep(.el-tabs__header){margin-bottom:8px}
.settings{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.mock-editor p,.current p{font-size:12px;line-height:1.6;color:var(--qa-muted);margin:6px 0}
.preview{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--el-fill-color-light);border-radius:8px;padding:10px}
.mock-editor .problem{color:var(--el-color-danger)}
.actions{position:sticky;bottom:-18px;padding:10px 0 16px;background:var(--qa-surface);justify-content:flex-end;z-index:3}
.actions .el-button,.picker .el-button,.presets .el-button{margin:0}
</style>
