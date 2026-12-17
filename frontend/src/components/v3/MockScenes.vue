<template>
  <div class="mock-library">
    <el-button size="small" plain type="primary" :disabled="!app.canWriteAsset||!store.interfaces.length" @click="edit()">新建 Mock 场景</el-button>
    <div v-for="m in scenes" :key="m.id" class="scene">
      <span>{{store.interfacesById[m.interface_id]?.op_name}} · {{m.name}} v{{m.version}}</span>
      <el-tag type="warning" size="small">{{m.timeout?'超时':m.status}}</el-tag>
      <el-button v-if="app.canWriteAsset" link type="primary" @click="edit(m)">编辑</el-button>
      <el-button v-if="app.canWriteAsset" link type="danger" @click="remove(m)">删除</el-button>
    </div>
    <el-dialog v-model="open" title="Mock 场景 · 节点响应模拟" width="min(540px,94vw)" append-to-body>
      <el-form label-position="top">
        <el-form-item label="关联接口"><el-select v-model="draft.interface_id" :disabled="!!draft.id||!!interfaceId">
          <el-option v-for="i in store.interfaces" :key="i.id" :label="i.op_name" :value="i.id"/>
        </el-select></el-form-item>
        <el-form-item label="场景名称"><el-input v-model="draft.name" maxlength="60" placeholder="例如：已支付订单"/></el-form-item>
        <el-form-item label="状态码 · 延迟（毫秒）">
          <el-input-number v-model="draft.status" :disabled="draft.timeout" :min="200" :max="599" :precision="0"/>
          <el-input-number v-model="draft.delay" :min="0" :max="10000" :precision="0"/>
          <el-checkbox v-model="draft.timeout">模拟超时</el-checkbox>
        </el-form-item>
        <el-form-item v-show="!draft.timeout" label="响应头 JSON"><el-input type="textarea" v-model="headers"/></el-form-item>
        <el-form-item v-show="!draft.timeout" label="响应体 JSON"><el-input type="textarea" :rows="5" v-model="body"/></el-form-item>
      </el-form>
      <p>仅用于模拟数据。编辑后所有引用节点下次使用新版本，不改变历史记录。</p>
      <template #footer><el-button @click="open=false">取消</el-button><el-button type="primary" @click="save">保存场景</el-button></template>
    </el-dialog>
  </div>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {useV3WorkspaceStore,type V3Mock} from '@/stores/v3Workspace'
import {useAppStore} from '@/stores/app'
const props=defineProps<{interfaceId?:string|null}>()
const store=useV3WorkspaceStore(), app=useAppStore()
const scenes=computed(()=>(store.workspace?.mocks||[]).filter(m=>!props.interfaceId||m.interface_id===props.interfaceId))
const open=ref(false), draft=ref({} as V3Mock), headers=ref(''), body=ref('')
watch(()=>store.projectId,()=>open.value=false)
function edit(m?:V3Mock){
 draft.value=m?{...m}:{id:'',name:'',interface_id:props.interfaceId||store.interfaces[0]?.id||'',status:200,delay:0,timeout:false,headers:{},body:{code:0,data:{status:'PAID'}},version:0}
 headers.value=JSON.stringify(draft.value.headers)
 body.value=JSON.stringify(draft.value.body,null,2)
 open.value=true
}
async function remove(m:V3Mock){
 if(!store.workspace||!app.canWriteAsset)return
 if(store.cases.some(c=>c.orchestration.nodes.some(n=>n.mock_id===m.id)))return ElMessage.warning('节点正在使用此场景，请先取消绑定')
 if(await ElMessageBox.confirm('删除模拟场景？').then(()=>true,()=>false)){
  store.workspace.mocks=store.workspace.mocks?.filter(x=>x.id!==m.id)
  store.touch()
 }
}
async function save(){
 if(!app.canWriteAsset||!store.workspace)return
 const m={...draft.value}
 if(!m.name.trim()||!m.interface_id||![m.status,m.delay].every(Number.isInteger))return ElMessage.warning('请填写完整的接口、名称和数值')
 try{
  m.headers=JSON.parse(headers.value)
  m.body=JSON.parse(body.value)
  if(!m.headers||typeof m.headers!=='object'||Array.isArray(m.headers)||Object.values(m.headers).some(x=>typeof x!=='string'))throw Error()
 }catch{return ElMessage.warning('请输入合法 JSON，响应头须为字符串键值对象')}
 m.id ||= crypto.randomUUID()
 m.version++
 if(JSON.stringify(m).length>30000)return ElMessage.warning('场景内容过长')
 store.workspace.mocks=[...(store.workspace.mocks||[]).filter(x=>x.id!==m.id),m]
 store.touch()
 try{await store.saveNow();open.value=false;ElMessage.success('场景已保存，选择节点后可启用')}catch{ElMessage.error(store.saveError)}
}
</script>
<style scoped>
.scene{display:flex;flex-wrap:wrap;align-items:center;gap:5px;padding:9px 0;border-bottom:1px solid var(--qa-border);font-size:12px;overflow-wrap:anywhere}
.scene span:first-child{flex:1}
.mock-library{margin:8px 0}
</style>
