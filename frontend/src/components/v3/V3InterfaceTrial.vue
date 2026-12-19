<template>
  <el-dialog class="http-trial" title="单接口调试" :model-value="true" width="min(1040px,96vw)" top="5vh"
    :close-on-click-modal="false" :show-close="!busy" :close-on-press-escape="!busy" @close="emit('close')">
    <div class="trial-title"><el-tag>{{ iface.method }}</el-tag><b>{{ iface.op_name }}</b>{{ iface.path }}</div>
    <div class="trial-grid">
      <section>
        <h3>测试数据</h3>
        <el-select v-model="envId" placeholder="选择环境" :disabled="busy">
          <el-option v-for="e in store.envs" :key="e.id" :value="e.id" :label="e.name+' · '+e.base_url"/>
        </el-select>
        <p>仅发送当前接口的真实请求。测试输入不会写回接口或用例，关闭后清空。</p>
        <div v-for="f in fields" :key="f.key">
          <label>{{ f.key }}</label>
          <div class="trial-row">
            <el-select v-model="f.kind" :disabled="busy"><el-option label="文本" value="text"/><el-option label="JSON" value="json"/></el-select>
            <el-input v-model="f.value" :disabled="busy" :placeholder="f.kind==='text'?'按原文发送，可留空':'数字、布尔、数组或对象'" :show-password="/password|token|secret/i.test(f.key)"/>
          </div>
        </div>
        <el-collapse v-model="expanded">
          <el-collapse-item title="临时请求参数" name="request">
            <template v-for="f in params" :key="f.name">
              <label>{{ f.label }}</label>
              <el-input v-model="f.text" :disabled="busy" type="textarea" :autosize="{minRows:1,maxRows:7}"/>
            </template>
          </el-collapse-item>
        </el-collapse>
      </section>
      <section aria-live="polite">
        <h3>本次结果</h3>
        <el-empty v-if="!result" :image-size="74" :description="busy?'正在发送…':'填写左侧数据后发送请求'"/>
        <template v-else>
          <el-tag :type="result.status==='passed'?'success':'danger'">{{ result.status==='passed'?'通过':'失败' }} · HTTP {{ result.response?.status_code || '无响应' }}</el-tag>
          {{ result.duration_ms }} ms · {{ result.attempt_count || 1 }} 次
          <p>{{ stamp }}</p>
          <el-alert v-if="result.error" type="error" :title="result.error" :closable="false"/>
          <el-tabs v-model="tab">
            <el-tab-pane v-for="(title,k) in labels" :key="k" :label="title" :name="k"><pre>{{ JSON.stringify(result[k]??null,null,2) }}</pre></el-tab-pane>
          </el-tabs>
        </template>
      </section>
    </div>
    <template #footer>
      <el-button :disabled="busy" @click="emit('close')">关闭</el-button>
      <el-button type="primary" :loading="busy" :disabled="!envId" @click="send">发送请求</el-button>
    </template>
  </el-dialog>
</template>
<script setup lang="ts">
import {ref} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {api} from '@/api/client'
import {useV3WorkspaceStore} from '@/stores/v3Workspace'
const props=defineProps<{id:string}>()
const emit=defineEmits(['close'])
const store=useV3WorkspaceStore()
const pid=store.projectId!
const iface:any=store.interfacesById[props.id]
const envId=ref(store.envId), result=ref<any>(), tab=ref('response'), busy=ref(false), stamp=ref('')
const labels:Record<string,string>={response:'响应',request:'请求',assertions:'断言',extracted_vars:'提取',sql_evidence:'SQL',attempts:'尝试'}
const tokens=JSON.stringify([iface.path,iface.headers,iface.query,iface.body,iface.assertions])
const keys=new Set(Array.from(tokens.matchAll(/\{\{\s*(data\.[\w-]+|nodes\.[\w-]+\.[\w-]+)\s*\}\}/g),m=>m[1]))
const fields=ref([...keys].filter(k=>!k.startsWith('nodes.'+iface.op_name+'.')).map(key=>({key,value:'',kind:'text'})))
const expanded=ref(fields.value.length?[]:['request'])
function param(name:string,label:string,raw=false){
  const v=iface[name]??(raw?'':{})
  const text=raw?String(v):JSON.stringify(v,null,2)
  return {name,label,raw,text,initial:text}
}
const params=ref([param('path','路径',true),param('query','Query · JSON'),param('headers','Headers · JSON')])
if(['json','form','raw'].includes(iface.body_type))params.value.push(param('body','请求体',iface.body_type==='raw'))
async function send(){
  if(busy.value)return
  busy.value=true
  result.value=null
  try{
    const data:any=Object.create(null),upstream:any=Object.create(null),overrides:any={}
    for(const f of fields.value){
      const [group,key,prop]=f.key.split('.')
      const value=f.kind==='json'?JSON.parse(f.value):f.value
      if(group==='data')data[key]=value
      else (upstream[key]??=Object.create(null))[prop]=value
    }
    for(const f of params.value){
      if(f.initial===f.text)continue
      const value=f.raw?f.text:JSON.parse(f.text)
      if(['query','headers'].includes(f.name)){
        if(!value||typeof value!=='object'||Array.isArray(value))throw Error(f.label+' 需要对象')
        const norm=(s:string)=>f.name==='headers'?s.toLowerCase():s
        const keys=Object.keys(value).map(norm)
        overrides['remove_'+f.name]=Object.keys(iface[f.name]||{}).filter(k=>!keys.includes(norm(k)))
      }
      overrides[f.name]=value
    }
    const environment=store.envs.find(e=>e.id===envId.value)
    if(!['GET','HEAD','OPTIONS'].includes(iface.method))
      await ElMessageBox.confirm(environment.name+' · '+iface.method+' '+(overrides.path||iface.path),'此请求可能修改测试数据',{confirmButtonText:'确认发送'})
    if(store.projectId!==pid||store.interfacesById[props.id]?.updated_at!==iface.updated_at)throw Error('接口已变化，请重新打开调试')
    stamp.value=environment.name+' · '+new Date().toLocaleString()
    const res=await api.debugV3Interface(pid,props.id,{env_id:envId.value,data,upstream,overrides})
    result.value=res.data.result
    tab.value='response'
    const next=res.data.payload?.interfaces.find((x:any)=>x.id===props.id)
    if(next&&store.projectId===pid&&!store.dirty&&store.interfacesById[props.id])
      Object.assign(store.interfacesById[props.id],{debug_status:next.debug_status,last_debug:next.last_debug,updated_at:next.updated_at})
  }catch(e:any){
    if(e!=='cancel'&&e!=='close')ElMessage.error(e.message||'发送失败，请检查测试数据')
  }finally{busy.value=false}
}
</script>
<style scoped>
.trial-title,.trial-row {display:flex;gap:10px;align-items:center;overflow-wrap:anywhere}
.trial-title {padding:12px;background:var(--el-fill-color-light);border-radius:8px}
.trial-grid {display:grid;grid-template-columns:2fr 3fr;gap:16px;height:calc(90dvh - 210px);overflow:auto}
section {min-width:0;overflow:auto;padding:0 12px}
.trial-row .el-select {width:96px;flex:none}
label {display:block;margin:12px 0 6px;overflow-wrap:anywhere}
p {color:var(--el-text-color-secondary);line-height:1.6}
.el-collapse {margin-top:16px}
pre {white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.65}
@media(max-width:800px){.trial-grid{display:block}section{overflow:visible}}
</style>
