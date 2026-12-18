<template>
 <el-button type="primary" @click="open">{{seed?'步骤 '+seed.index+' 提单':'＋ 新建缺陷'}}</el-button>
 <el-dialog v-model="visible" title="手工创建缺陷" width="min(760px,95vw)" append-to-body>
  <el-form label-position="top" :disabled="busy">
   <el-form-item label="缺陷标题"><el-input v-model="f.title" maxlength="160"/></el-form-item>
   <div class="fields">
    <el-form-item label="业务模块"><el-select v-model="f.module" placeholder="待分配" clearable @change="f.owner=v.getModuleById(f.module)?.devOwner||''"><el-option v-for="m in v.modules" :key="m.id" :value="m.id" :label="v.getModulePath(m.id)"/></el-select></el-form-item>
    <el-form-item label="责任开发"><el-input v-model="f.owner" placeholder="待分配"/></el-form-item>
    <el-form-item label="严重程度"><el-select v-model="f.level"><el-option v-for="k in ['致命','严重','一般','提示']" :value="k"/></el-select></el-form-item>
    <el-form-item label="优先级"><el-select v-model="f.priority"><el-option v-for="k in ['P0','P1','P2','P3']" :value="k"/></el-select></el-form-item>
    <el-form-item v-for="(name,k) in labels" :key="k" :label="name"><el-input v-model="f[k]" :type="['setup','action','expected','actual'].includes(k)?'textarea':'text'"/></el-form-item>
   </div>
   <label>附加脱敏证据 <input type="file" @change="attach"/></label>
   <p v-for="a in f.attachments">{{a.name}}</p>
   <p v-if="seed">已关联 {{seed.cid}} · 第 {{seed.index}} 步 · {{seed.files.length}} 份批次附件</p>
   <p v-else>可独立提单，无需运行记录。请在实际结果中附上脱敏日志或证据说明。</p>
   <p v-for="b in similar">疑似重复 · {{b.bugCode}} {{b.title}}</p>
   <div v-if="seed" style="display:flex;gap:12px">
    <el-select clearable filterable v-model="existing" placeholder="按编号或标题查找已有缺陷">
     <el-option v-for="b in v.defects" :key="b.id" :label="b.bugCode+' · '+b.title" :value="b.id"/>
    </el-select>
    <el-button type="primary" plain :disabled="!existing" @click="link">关联已有缺陷</el-button>
   </div>
  </el-form>
  <template #footer><el-button @click="visible=false">保留本页草稿</el-button><el-button type="primary" :disabled="!!existing" :loading="busy" @click="submit">提交缺陷</el-button></template>
 </el-dialog>
</template>
<script setup lang="ts">
import {computed,ref} from 'vue'
import {ElMessage} from 'element-plus'
import {http} from '@/api/client'
import {useAppStore} from '@/stores/app'
import {useV2WorkspaceStore} from '@/stores/v2Workspace'
const props=defineProps<{seed?:any}>(),emit=defineEmits(['created'])
const app=useAppStore(),v=useV2WorkspaceStore(),visible=ref(false),busy=ref(false)
const labels={env:'环境',version:'版本',frequency:'复现概率',setup:'预置条件',action:'复现步骤',expected:'预期结果',actual:'实际结果'}
const f=ref<any>({})
const existing=ref('')
const similar=computed(()=>{
 const q=String(f.value.title||'').toLowerCase().trim()
 if(!q)return []
 const grams=Array.from(q).map((_,i)=>q.slice(i,i+2)).filter(s=>s.length===2)
 return v.defects.filter((b:any)=>{
  const title=b.title.toLowerCase()
  return title.includes(q)||grams.length&&grams.filter(g=>title.includes(g)).length/grams.length>=0.5
 }).slice(0,4)
})
async function link(){
 const s=props.seed,pid=app.currentProjectId
 if(!pid||!s||busy.value)return
 busy.value=true
 try{
  await v.syncFromBackend(pid,true)
  const bug=v.defects.find((b:any)=>b.id===existing.value)
  if(!bug||app.currentProjectId!==pid)return
  const impacts=bug.impacts||[]
  if(impacts.some((i:any)=>i.session===s.session&&i.index===s.index)||(bug.evidence.manual?.session===s.session&&bug.evidence.manual?.index===s.index))return ElMessage.info('该步骤已经关联')
  const actor=app.user?.username||'',time=new Date().toISOString()
  bug.impacts=[...impacts,{cid:s.cid,index:s.index,row:s.row,session:s.session,version:s.version,actor,time}]
  bug.timeline.push({actor,time,action:'新增影响范围 '+s.cid+' · 步骤 '+s.index})
  await v.persist(pid,true)
  visible.value=false;emit('created',bug);ElMessage.success('已关联 '+bug.bugCode)
 }finally{busy.value=false}
}
async function open(){
 await v.syncFromBackend(app.currentProjectId,true)
 if(!f.value.id)f.value={id:'bug-'+crypto.randomUUID(),title:'',level:'一般',owner:'',priority:'P2',module:'',attachments:[],...props.seed}
 existing.value='';visible.value=true
}
async function attach(event:Event){
 const file=(event.target as HTMLInputElement).files?.[0]
 if(!file)return
 busy.value=true
 try{
  const body=new FormData();body.append('file',file)
  const res=await http.post('/projects/'+app.currentProjectId+'/v34/files',body)
  f.value.attachments.push(res.data)
 }finally{busy.value=false}
}
async function submit(){
 const x=f.value,pid=app.currentProjectId
 if(busy.value||!pid)return
 if(![x.title,x.action,x.expected,x.actual].every(k=>k?.trim()))return ElMessage.warning('请填写标题、复现步骤、预期及实际结果')
 busy.value=true
 try{
  await v.syncFromBackend(pid,true)
  if(pid!==app.currentProjectId)return
  const now=new Date().toISOString(),actor=app.user?.username||'',mod=x.module||''
  const bug=v.defects.find((b:any)=>b.id===x.id)||{id:x.id,bugCode:'BUG-M-'+x.id.slice(4,12),moduleId:mod,caseId:null,apiId:null,title:x.title,severity:x.level,status:'pending_dev',assigneeDev:x.owner||'待分配',assigneeContact:'',reporter:actor,triggerMode:'手工创建',notifySynced:false,notifyChannel:'未发送',reproduceSteps:x.action,expectedBehavior:x.expected,actualBehavior:x.actual,devComment:'',createdAt:now,updatedAt:now,timeline:[{time:now,actor,action:'手工创建缺陷'}],evidence:{manual:{...x,files:undefined},capturedAt:now,v3CaseId:x.cid,envName:x.env,assertionDiff:x.actual,modulePath:mod?v.getModulePath(mod):'待分配',sqlEvidence:[]}}
  if(!v.defects.includes(bug))v.defects.unshift(bug)
  await v.persist(pid,true)
  emit('created',bug);visible.value=false;f.value={};ElMessage.success('缺陷已提交 '+bug.bugCode)
 }finally{busy.value=false}
}
</script>
<style scoped>.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:0 16px}</style>