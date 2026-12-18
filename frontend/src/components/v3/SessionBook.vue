<template>
<section class="book" @paste="paste">
 <div class="line"><b>测试执行与证据</b>
 <el-button v-if="app.canWriteAsset" type="primary" @click="start()">开始测试</el-button>
 <el-button v-for="r in drafts" :key="r.id" @click="edit(r)">继续草稿 · {{r.id.slice(0,6)}}</el-button>
 <el-button @click="history=!history">执行历史 · {{completed.length}}</el-button>
 <span>{{message}}</span></div>
 <div v-if="history">
  <p v-if="!completed.length">暂无已提交的手工测试记录</p>
  <el-button v-for="r in completed" :key="r.id" @click="edit(r)">{{r.actor}} · {{new Date(r.stamp).toLocaleString()}} · {{r.id.slice(0,6)}}</el-button>
 </div>
 <div v-if="session" class="record">
  <div class="line"><b>{{locked?'已提交':'执行草稿'}} · {{session.id.slice(0,8)}}</b>{{doc.title}} · {{doc.started}}
   <el-button v-if="locked&&app.canWriteAsset" @click="start(session.id)">新建复测</el-button>
   <el-button @click="close">收起</el-button>
  </div>
  <p>用例版本 {{doc.caseVersion||'未记录'}} · 最近自动化运行 {{doc.run?'#'+doc.run:'无'}}</p>
  <div v-if="locked" class="line">
   <el-button @click="bundle(false)">导出脱敏证据包</el-button>
   <el-button v-if="app.isAdmin||session.actor===app.user?.username" @click="bundle(true)">包含原附件</el-button>
  </div>
  <details v-if="previous" open>
   <summary>复测对比 · {{previous.content.version||'原版本'}} → {{doc.version||'新版本'}} · {{previous.content.files.length}} → {{doc.files.length}} 份附件</summary>
   <div class="grid step" v-for="(s,i) in doc.steps">
    <div>步骤 {{Number(i)+1}} · {{s.action}}</div>
    <div>原记录 · {{previous.content.steps[i]?.row||'未指定数据行'}} · {{state(previous.content.steps[i])}} · {{previous.content.steps[i]?.actual}}</div>
    <div>本次 · {{s.row||'未指定数据行'}} · {{state(s)}} · {{s.actual||'待填写'}} <b v-if="s.row!==previous.content.steps[i]?.row||(s.actual&&(s.actual!==previous.content.steps[i]?.actual||s.state!==previous.content.steps[i]?.state))">有变化</b></div>
   </div>
   <p>原附件 · {{previous.content.files.map((f:any)=>f.name).join('、')||'无'}}</p>
  </details>
  <fieldset :disabled="locked||submitting">
   <legend>预置条件与测试数据</legend>
   <div class="grid"><label>环境<input v-model="doc.env"></label><label>构建版本<input v-model="doc.version"></label>
   <label>数据来源<select v-model="doc.method"><option v-for="m in ['复用已有数据','查询获取','接口创建','手工准备']" :key="m">{{m}}</option></select></label></div>
   <label>预置条件<textarea v-model="doc.pre"/></label>
   <label>获取或创建过程、脱敏标识、准备结果与清理方式<textarea v-model="doc.setup"/></label>
   <TestDesk v-if="!locked&&session.revision" :key="session.id" :session="session.id" :env="doc.env"/>
   <div v-for="(s,i) in doc.steps" :key="i" class="step">
    <div class="line"><b>步骤 {{Number(i)+1}}</b><input v-model="s.row" placeholder="数据行 / 节点 / 重试次数">
     <select v-model="s.state"><option value="">未执行</option><option value="passed">符合预期</option><option value="failed">失败</option><option value="blocked">阻塞</option></select></div>
    <div class="grid"><label>测试操作<textarea v-model="s.action"/></label><label>预期结果<textarea v-model="s.expected"/></label><label>实际结果 / 阻塞原因<textarea v-model="s.actual"/></label></div>
   </div>
   <button v-if="!locked" type="button" @click="doc.steps.push(step())">＋ 添加步骤</button>
   <label v-if="doc.steps.some((s:any)=>['failed','blocked'].includes(s.state))">异常归因（用于日报，不自动提单）
   <select v-model="doc.cause"><option v-for="k in ['待研判','产品失败','环境故障','数据问题']">{{k}}</option></select></label>
   <label>结论说明 / 日志片段<textarea v-model="doc.note"/></label>
  </fieldset>
  <div v-if="!locked" class="line" @dragover.prevent @drop.prevent="upload($event.dataTransfer?.files)">
   <b>可选证据</b><select v-model="target"><option value="">整批 / 数据准备</option><option v-for="(_,i) in doc.steps" :value="'步骤 '+(Number(i)+1)">步骤 {{Number(i)+1}}</option></select>
   <input :disabled="pending>0||submitting" type="file" multiple @change="upload(($event.target as HTMLInputElement).files)">
   可粘贴或拖入已脱敏图片、日志、PDF，单个 ≤ 5 MiB
  </div>
  <div v-for="f in doc.files" class="line"><el-button link type="primary" @click="download(f)">{{f.target||'整批'}} · {{f.name}}</el-button>
  <small :title="f.digest">SHA256 {{f.digest.slice(0,12)}}</small></div>
  <div v-if="locked&&app.canWriteAsset" class="line">
   <ManualBug v-for="(s,i) in doc.steps" :key="i" :seed="{...s,session:session.id,index:Number(i)+1,env:doc.env,version:doc.version,cid:item.id,setup:doc.setup,files:doc.files}" @created="$emit('refresh')"/>
  </div>
  <div v-if="!locked" class="line">
    自动保存 <select v-model="period"><option v-for="t in [15,30,60,120]" :value="t">{{t}} 秒</option></select>
    <span>{{pending?'附件上传中':message}}</span>
    <el-button v-if="uploadError" type="warning" @click="uploadError=false">上传失败，确认略过</el-button>
    <el-button v-if="conflict" @click="fork">另存副本</el-button>
    <el-button @click="save(false)">保存草稿</el-button><el-button type="primary" :disabled="!!pending||uploadError||submitting||conflict" @click="submit">提交测试结果</el-button>
  </div>
 </div>
</section>
</template>
<script setup lang="ts">
import {ref,computed,watch,onUnmounted,onMounted} from 'vue'
import {onBeforeRouteLeave} from 'vue-router'
import {ElMessage,ElMessageBox} from 'element-plus'
import {http} from '@/api/client'
import {useAppStore} from '@/stores/app'
import TestDesk from './TestDesk.vue'
import ManualBug from './ManualBug.vue'
const props=defineProps<{item:any}>(),emit=defineEmits(['refresh'])
const app=useAppStore(),base='/projects/'+app.currentProjectId+'/v34',path=base+'/sessions/'+encodeURIComponent(props.item.id)
const rows=ref<any[]>([]),session=ref<any>(),history=ref(false),message=ref(''),period=ref(30),target=ref('')
const drafts=computed(()=>rows.value.filter(r=>!r.submitted)),completed=computed(()=>rows.value.filter(r=>r.submitted))
const locked=computed(()=>session.value?.submitted),doc=computed(()=>session.value?.content)
const pending=ref(0),uploadError=ref(false),conflict=ref(false),submitting=ref(false)
let timer=0,last=0,saved='',busy=false
async function load(){
 try{rows.value=(await http.get(path)).data}catch{message.value='执行记录不可用，请检查项目权限';return}
 const id=new URLSearchParams(location.search).get('session')
 if(id&&!session.value){const r=rows.value.find(r=>r.id===id);if(r)edit(r)}
}
const step=()=>({action:'',expected:'',actual:'',state:'',row:''})
function dirty(){return session.value&&!locked.value&&JSON.stringify(doc.value)!==saved}
function close(){
 if(busy||pending.value||dirty()||uploadError.value){ElMessage.warning('请先保存草稿或处理附件');return false}
 session.value=null;message.value='';target.value='';return true
}
const previous=computed(()=>completed.value.find(r=>r.id===doc.value?.parent))
function state(s:any){return ({passed:'通过',failed:'失败',blocked:'阻塞'} as Record<string,string>)[s?.state]||'未执行'}
async function bundle(originals:boolean){
 if(originals){try{await ElMessageBox.confirm('原件可能含有敏感信息，确认已核对接收范围？','导出原始附件')}catch{return}}
 const key=session.value.id
 const blob=await http.get(base+'/bundle/'+key,{params:{originals},responseType:'blob'})
 const a=document.createElement('a');a.href=URL.createObjectURL(blob as any);a.download=props.item.id+'-'+key.slice(0,8)+(originals?'-original':'-summary')+'.zip';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
function start(parent=''){
 const old=parent?doc.value:null
 if(!close())return
 const c=props.item
 session.value={id:crypto.randomUUID(),revision:0,content:{title:c.title,version:'',caseVersion:c.updated_at,parent,started:new Date().toLocaleString(),env:old?.env||'',cause:'待研判',pre:old?.pre||c.precondition,setup:'',method:'手工准备',steps:old?old.steps.map((s:any)=>({...s,state:'',actual:''})):[{...step(),action:c.steps,expected:c.expected}],files:[],note:'',run:c.last_run_id}}
 void save(false)
}
function edit(r:any){if(!close())return;session.value=JSON.parse(JSON.stringify(r));saved=JSON.stringify(doc.value);history.value=false}
function fork(){session.value.id=crypto.randomUUID();session.value.revision=0;saved='';conflict.value=false;void save(false)}
async function save(final:boolean){
 if(busy||!session.value||locked.value||conflict.value||(!final&&!dirty()))return
 busy=true
 const data=JSON.stringify(doc.value)
 message.value='保存中'
 try{
  const res=await http.put(path+'/'+session.value.id,{revision:session.value.revision,submit:final,content:JSON.parse(data)})
  session.value.revision=res.data.revision;saved=data;last=Date.now()
  session.value.submitted=final
  message.value=dirty()?'有待同步更改':(final?'已提交 ':'已保存 ')+new Date().toLocaleTimeString()
  if(final)emit('refresh')
  await load()
 }catch(e:any){conflict.value=e.response?.status===409;message.value=conflict.value?'版本冲突':'同步未完成，请重试'}
 finally{busy=false}
}
async function submit(){
 if(busy)return
 try{await ElMessageBox.confirm('将根据各步结论更新用例状态并保留本次证据，提交后不可修改。','确认提交')}catch{return}
 if(pending.value||uploadError.value||busy)return
 submitting.value=true
 try{await save(true)}finally{submitting.value=false}
}
watch(doc,()=>{clearTimeout(timer);if(dirty()){message.value='待保存';timer=window.setTimeout(()=>save(false),2000)}},{deep:true})
const loop=setInterval(()=>{if(Date.now()-last>=period.value*1000)void save(false)},1000)
async function upload(files?:FileList|null){
 if(!files?.length||locked.value||submitting.value)return
 const label=target.value
 pending.value++
 try{for(const f of Array.from(files)){
  const body=new FormData();body.append('file',f)
  const res=await http.post(base+'/files',body);doc.value.files.push({...res.data,target:label})
 }}catch{uploadError.value=true;ElMessage.error('请重新选择失败的文件或确认略过')}finally{pending.value--}
}
function paste(e:ClipboardEvent){if(session.value&&e.clipboardData?.files.length)void upload(e.clipboardData.files)}
async function download(f:any){
 const res=await http.get(base+'/files/'+f.id,{responseType:'blob'})
 const a=document.createElement('a');a.download=f.name;a.href=URL.createObjectURL(res as any);a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
function keys(e:KeyboardEvent){if(session.value&&(e.metaKey||e.ctrlKey)&&e.key==='s'){e.preventDefault();void save(false)}}
function unload(e:BeforeUnloadEvent){if(dirty()||pending.value){e.preventDefault();e.returnValue=''}}
onBeforeRouteLeave(async()=>{await save(false);return close()})
onMounted(()=>{void load();window.addEventListener('keydown',keys);window.addEventListener('beforeunload',unload)})
onUnmounted(()=>{if(dirty()&&!busy)void save(false);clearTimeout(timer);clearInterval(loop);window.removeEventListener('keydown',keys);window.removeEventListener('beforeunload',unload)})
</script>
<style scoped>
.book{background:var(--el-bg-color);padding:16px 22px;border:1px solid var(--el-border-color-light);border-radius:16px;margin-bottom:14px;font-size:14px}
.line{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:8px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}
fieldset,.step{border:1px solid var(--el-border-color);padding:16px;border-radius:10px;margin:16px 0}.step{background:var(--el-fill-color-lighter)}
label{display:grid;gap:6px;margin:10px 0}input,textarea,select,button:not(.el-button){color:inherit;border:1px solid var(--el-border-color);background:var(--el-bg-color);border-radius:6px;padding:8px;font:inherit}
textarea{min-height:75px;resize:vertical}
</style>