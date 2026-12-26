<template>
<section class="studio">
 <header><div><h2>UI 业务动作</h2><small>保存草稿 → 试跑验证 → 发布到自动化编排</small></div>
 <a v-if="sites.demo" href="/api/v1/practice" target="_blank">打开演示站 ↗</a>
 <el-button v-if="write" type="primary" @click="edit()">＋ 新建动作</el-button></header>
 <div class="samples" v-if="sites.demo && write">
  <button v-for="(t,i) in samples" :key="t.name" @click="edit(t)"><b>{{['01　纯 UI','02　API → UI','03　UI → API'][i]}}</b><strong>{{t.name}}</strong>{{t.steps.length}} 步　·　从模板开始 →</button>
 </div>
 <header><el-input v-model="query" clearable placeholder="搜索动作或业务模块" style="max-width:280px"/><el-switch v-model="history" active-text="显示历史版本"/></header>
 <el-table :data="filtered" empty-text="尚无动作，选择上方模板或新建动作">
  <el-table-column prop="name" label="业务动作" min-width="160"/>
  <el-table-column prop="module" label="模块"/>
  <el-table-column label="版本"><template #default="{row}">#{{row.id}} · {{row.published?'已发布':'草稿'}}</template></el-table-column>
  <el-table-column label="试跑"><template #default="{row}">{{row.trial.status==='passed'?'通过':row.trial.status?'失败':'未运行'}}</template></el-table-column>
  <el-table-column width="120"><template #default="{row}"><el-button link type="primary" @click="edit(row)">查看与编辑</el-button></template></el-table-column>
 </el-table>
 <el-drawer v-model="open" size="min(1320px,94vw)" :before-close="close" :title="form.name||'新建业务动作'" append-to-body destroy-on-close>
 <div class="work">
  <div class="steps" ref="list">
   <div class="caption">动作配置 · 站点 / 运行方式 / 单步超时</div>
   <fieldset :disabled="busy||!write">
   <div class="line"><input v-model="form.name" placeholder="动作名称"><input v-model="form.module" placeholder="业务模块"></div>
   <div class="line"><select v-model="form.site"><option v-for="(url,k) in sites" :key="k" :value="k">{{k}} · {{url}}</option></select>
    <select v-model="debug"><option :value="false">无头运行</option><option :value="true">执行机可视调试</option></select>
   <input type="number" v-model.number="form.timeout" min="500" max="20000" title="单步超时 ms" style="max-width:95px">ms</div>
   <p>输入参数 · 仅使用非敏感样例 <button @click="args.push(['',''])">＋ 添加</button>
   <button v-if="form.site==='demo'&&form.inputs?.orderId!==undefined" @click="order">生成试跑订单</button></p>
   <div class="line" v-for="(arg,j) in args" :key="j"><input v-model="arg[0]" placeholder="英文参数名"><input v-model="arg[1]" placeholder="试跑值"><button @click="args.splice(j,1)">删除</button></div>
   <p>动作步骤 · <small v-pre>输入 {{inputs.name}}　提取值 {{steps.name}}</small></p>
   <div v-for="(s,i) in form.steps" :key="i" class="step" :class="{off:!s.enabled}" @dragover.prevent @drop.prevent="move(drag,i)">
    <div class="line"><b draggable="true" @dragstart="drag=i" @dragend="drag=-1">⠿ {{i+1}}</b>
     <select v-model="s.action" @change="form.steps[i]=step(s.action)"><option v-for="(name,k) in actions" :key="k" :value="k">{{name}} · {{k}}</option></select>
     <label><input type="checkbox" v-model="s.enabled">启用</label>
     <button @click="move(i,i-1)">↑</button><button @click="move(i,i+1)">↓</button>
     <button @click="insert(i+1,step('click'))">插入</button><button @click="insert(i+1,{...s})">复制</button><button @click="remove(i)">删除</button>
    </div>
    <div class="line" v-if="needsTarget(s.action)">
     <select v-model="s.by" style="max-width:130px"><option v-for="k in ['css','xpath','role','text','label','placeholder','test_id']" :key="k">{{k}}</option></select>
     <input v-model="s.selector" :placeholder="s.by==='role'?'button|提交':'目标元素'">
    </div>
    <div class="line" v-if="['goto','click'].includes(s.action)"><input v-model="s.response" placeholder="可选 · 同步等待响应路径 /api/… 返回 200"></div>
    <div class="line" v-if="hints[s.action]"><input v-model="s.value" :placeholder="hints[s.action]">
     <label v-if="s.action==='assert_text'"><input type="checkbox" v-model="s.contains">包含</label>
     <label v-if="s.action==='screenshot'"><input type="checkbox" v-model="s.full">整页</label>
    </div>
   </div>
   <button @click="insert(form.steps.length,step('click'))">＋ 添加步骤</button>
   <button v-if="undo.length" @click="form.steps=undo.pop()">撤销步骤调整</button>
   </fieldset>
  </div>
  <aside><h3>试跑结果 {{dirty?'· 旧版本':''}}</h3><ActionResult :pid="pid" :result="result" @pick="pick"/></aside>
 </div>
 <template #footer><div class="line"><label><input type="checkbox" v-model="all">本次逐步截图</label><label v-if="form.site==='demo'"><input type="checkbox" v-model="trace">演示 Trace（仅合成数据）</label>
 <span style="flex:1">{{form.id?'版本 #'+form.id:'新动作'}} {{dirty?'· 有未保存修改':''}}</span>
 <template v-if="write"><el-button :disabled="busy" @click="save(false)">保存草稿</el-button>
 <el-button type="primary" :loading="busy" @click="save(true)">保存并试跑</el-button>
 <el-button type="success" :disabled="busy||dirty||form.published||result?.status!=='passed'" @click="publish">{{form.published?'已发布':'发布版本'}}</el-button></template>
 </div></template>
 </el-drawer>
</section>
</template>
<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {http} from '@/api/client'
import ActionResult from './ActionResult.vue'
const props=defineProps<{pid:number;write:boolean}>()
const base='/projects/'+props.pid+'/actions'
const items=ref<any[]>([]),sites=ref<Record<string,string>>({}),query=ref(''),history=ref(false)
const filtered=computed(()=>items.value.filter((r,i,rows)=>(history.value||rows.findIndex(v=>v.asset===r.asset)===i)&&(r.name+r.module).includes(query.value)))
const actions={goto:'打开页面',click:'点击元素',fill:'输入文本',select:'下拉选择',hover:'悬停',press:'按键',wait_for:'等待可见',wait_ms:'固定等待',wait_url:'等待路由',assert_hidden:'断言隐藏',assert_text:'断言文本',assert_amount:'断言数值',assert_title:'断言标题',assert_url:'断言网址',extract_text:'提取文本',screenshot:'截图'}
const hints:Record<string,string>={goto:'页面路径 /…',fill:'输入内容',select:'选项值',press:'按键',wait_ms:'毫秒',wait_url:'URL 包含',assert_text:'期望文本，默认精确',assert_amount:'期望数值',assert_title:'标题包含',assert_url:'网址包含',extract_text:'输出变量名',screenshot:'截图名称'}
const needsTarget=(a:string)=>!['goto','wait_ms','wait_url','assert_url','assert_title','screenshot'].includes(a)
const step=(action:string,selector='',value='',by='css')=>({action,selector,value,by,enabled:true,full:false,contains:false})
const visit=(path:string)=>step('goto','','/api/v1/practice?tab='+path)
const samples=[
 {name:'创建并查询服务工单',module:'服务台',inputs:{subject:'办公设备申请'},steps:[visit('ticket'),step('fill','#subject','{{inputs.subject}}'),step('click','button|提交工单','','role'),step('extract_text','#receipt','ticketNo'),step('fill','#number','{{steps.ticketNo}}'),step('click','button|查询工单','','role'),step('assert_text','#result','{{steps.ticketNo}} · {{inputs.subject}} · 普通')]},
 {name:'核对会员订单',module:'会员中心',inputs:{orderId:'',price:'99'},steps:[visit('order&id={{inputs.orderId}}'),step('assert_text','#orderId','{{inputs.orderId}}'),step('assert_text','#status','已支付'),step('assert_amount','#amount','{{inputs.price}}')]},
 {name:'提取资产编号',module:'资产管理',inputs:{},steps:[visit('asset'),step('assert_text','#department','研发部'),step('extract_text','#code','assetCode')]}
]
const open=ref(false),form=ref<any>({}),args=ref<string[][]>([]),result=ref<any>(),busy=ref(false),debug=ref(false),all=ref(false),trace=ref(false),undo=ref<any[]>([]),list=ref<HTMLElement>()
let drag=-1
const snapshot=()=>JSON.stringify([form.value,args.value])
const saved=ref(''),dirty=computed(()=>saved.value!==snapshot())
function edit(row:any={}){
 form.value=JSON.parse(JSON.stringify({name:'',module:'',site:Object.keys(sites.value)[0],timeout:5000,steps:[step('goto','','/')],...row}))
 args.value=Object.entries(row.inputs||{})
 result.value=row.trial
 undo.value=[]
 trace.value=all.value=debug.value=false
 saved.value=snapshot()
 open.value=true
}
async function order(){
 const arg=args.value.find(x=>x[0]==='orderId')
 if(arg)arg[1]=(await http.post<any,any>('/practice/orders',{plan:Object.fromEntries(args.value).price==='899'?'year':'month'})).orderId
}
function backup(){undo.value.push(JSON.parse(JSON.stringify(form.value.steps)))}
function move(i:number,j:number){if(i<0||j<0||j>=form.value.steps.length||i===j||busy.value||!props.write)return;backup();const a=form.value.steps;a.splice(j,0,a.splice(i,1)[0])}
function insert(i:number,s:any){backup();form.value.steps.splice(i,0,s)}
function remove(i:number){backup();form.value.steps.splice(i,1)}
function pick(i:number){list.value?.querySelectorAll('.step')[i]?.scrollIntoView({block:'center'})}
async function close(done:()=>void){if(busy.value)return;if(dirty.value)await ElMessageBox.confirm('放弃未保存的修改？');done()}
async function load(){const {data}=await http.get<any,any>(base);items.value=data.items;sites.value=data.sites}
onMounted(load)
async function save(trial:boolean){
 const inputs=Object.fromEntries(args.value)
 if(!form.value.name.trim()||Object.keys(inputs).length!==args.value.length||'' in inputs)return ElMessage.warning('请检查名称及参数名')
 busy.value=true
 const key=crypto.randomUUID()
 let timer:number|undefined
 if(trial){
  result.value=null
  timer=window.setInterval(async()=>{const r=await http.get<any,any>(base+'/progress/'+key);if(busy.value&&r.data)result.value=r.data},600)
 }
 try{
  const r=await http.post<any,any>(base,{...form.value,inputs},{params:{trial,key,trace:trace.value,all_shots:all.value,debug:debug.value}})
  edit(r.data)
  await load()
 }finally{clearInterval(timer);busy.value=false}
}
async function publish(){const r=await http.post<any,any>(base+'/'+form.value.id+'/publish');edit(r.data);await load();ElMessage.success('已发布，可从编排工作台拖入')}
</script>
<style scoped>
.caption{margin-bottom:12px;font-size:13px;font-weight:600;color:var(--el-text-color-regular)}.studio{padding:22px;border-radius:16px;background:var(--el-bg-color)}
header,.line{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin-bottom:12px}header{justify-content:space-between}header div{flex:1}h2{margin:0 0 6px}small{color:var(--el-text-color-secondary)}
.samples{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:14px;margin:24px 0}
.samples button{display:grid;gap:12px;text-align:left;background:linear-gradient(120deg,var(--el-bg-color),var(--el-color-primary-light-9));padding:20px;border:1px solid var(--el-border-color);border-radius:13px;color:var(--el-text-color-regular)}
.samples strong{font-size:17px;color:var(--el-text-color-primary)}button:not(.el-button),b,a{color:var(--el-color-primary);cursor:pointer}button:not(.el-button){border:none;background:none;font:inherit}.samples button:hover,.step:hover{border-color:var(--el-color-primary)}
.work{display:grid;grid-template-columns:1.6fr 1fr;gap:16px;height:100%;min-height:0}
.steps,aside{min-height:0;overflow:auto;padding:14px;border-radius:12px;background:var(--el-fill-color-lighter);overscroll-behavior:contain}
fieldset{padding:0;border:none;min-width:0}.step{margin-bottom:10px;border:1px solid var(--el-border-color);background:var(--el-bg-color);border-radius:10px;padding:12px 12px 0}.off{opacity:.65}
.line{font-size:13px}.line input:not([type=checkbox]),select{flex:1;min-width:105px;background:var(--el-bg-color);color:inherit;padding:9px;border:1px solid var(--el-border-color);border-radius:6px}select{max-width:100%}
@media(max-width:850px){.work{grid-template-columns:1fr;grid-template-rows:3fr 2fr}}
</style>
