<template>
 <section class="lookup">
  <label>工作方式
   <select :value="cfg?'lookup':'legacy'" @change="changeMode(($event.target as HTMLSelectElement).value)">
    <option value="legacy">{{form.kind==='start'?'区间采集 · 需连接结束节点':'关联排查 · 读取已有结果'}}</option>
    <option value="lookup">单次查找与提取 · 可独立运行</option>
   </select>
  </label>
  <el-button v-if="!cfg" class="starter" type="primary" plain @click="changeMode('lookup')">配置查找条件与输出</el-button>
  <p v-if="!cfg">{{form.kind==='start'?'连接首个接口，结束节点接在最后一个接口后。运行结束后停止记录。':'使用上方菜单切换到单次查找，可定义匹配条件、输出并传给下游。'}}</p>
  <template v-else>
   <h4>01　来源与条件</h4>
   <datalist id="ancestor-vars"><option v-for="key in upstream" :value="key"/></datalist>
   <p v-if="upstream.length">上游输出 · {{upstream.join('、')}}</p>
   <select :value="cfg.source" @change="preset(($event.target as HTMLSelectElement).value)">
    <option v-for="(_,id) in catalogs" :value="id">{{String(id).slice(3)}} · 授权查询</option>
    <option v-for="(title,id) in titles" :value="id">{{title}}</option>
   </select>
   <p>{{catalogs[cfg.source]?.join(' / ')||fields[cfg.source]||'使用点号访问层级，如 items.0.id，支持对象数组'}}</p>
   <input v-if="['response','output'].includes(cfg.source)" v-model="cfg.path" placeholder="上游别名.路径，如 queryOrder.data.items">
   <label><input type="checkbox" v-model="cfg.any"> 满足任意条件（默认全部）</label>
   <div class="rule" v-for="(r,i) in cfg.rules">
    <input v-model="r.field" placeholder="字段名">
    <select v-model="r.op"><option v-for="(name,key) in ops" :value="key">{{name}}</option></select>
    <select v-model="r.via"><option value="input">运行时填写</option><option value="fixed">固定测试值</option><option value="row">数据行</option><option value="node">上游输出</option></select>
    <input v-model="r.key" :list="r.via==='node'?'ancestor-vars':undefined" :placeholder="hints[r.via]">
    <input v-if="r.via==='input'" v-model="inputs[r.key]" placeholder="试查值 · 不保存">
    <label><input type="checkbox" v-model="r.optional"> 可选</label>
    <el-button link type="danger" @click="cfg.rules.splice(i,1)">移除</el-button>
   </div>
   <el-button link type="primary" @click="cfg.rules.push({field:'',op:'eq',via:'input',key:''})">＋ 条件</el-button>
   <h4>02　输出映射</h4>
   <div class="rule" v-for="(m,i) in cfg.maps">
    <input v-model="m.field" placeholder="来源字段"><input v-model="m.name" placeholder="变量名">
    <select :value="m.cast||''" @change="m.cast=($event.target as HTMLSelectElement).value"><option value="">保持类型</option><option value="number">转数字</option><option value="text">转文本</option></select>
    <el-button link type="danger" @click="cfg.maps.splice(i,1)">移除</el-button>
    <code v-if="node">{{'nodes.'+node.alias+'.'+m.name}}</code>
   </div>
   <el-button link type="primary" @click="cfg.maps.push({field:'',name:'',cast:''})">＋ 输出字段</el-button>
   <label><input type="checkbox" v-model="cfg.many"> 输出列表（默认必须唯一）</label>
   <details><summary>排序与缺值策略</summary><input v-model="cfg.sort" placeholder="排序字段"><label><input type="checkbox" v-model="cfg.desc"> 降序</label><label><input type="checkbox" v-model="cfg.skipMissing"> 跳过缺失字段</label></details>
   <label v-if="cfg.many"><input type="checkbox" v-model="cfg.unique"> 各字段独立去重</label>
   <label><input type="checkbox" v-model="cfg.empty"> 断言零条，仅输出 count</label>
   <h4>03　试查结果</h4>
   <el-button type="primary" plain @click="preview">试查条件</el-button>
   <p>上游取自当前查看的历史行。固定值会写入配置，请勿输入敏感数据。</p>
   <template v-if="result">
    <b>命中 {{result.count}} 条 · {{cfg.rules.map((r:any)=>r.field).join('、')}}</b>
    <p v-if="!cfg.many&&!cfg.empty&&result.count!==1">单值要求唯一，请补充条件或选用一条。</p>
    <div v-for="item in result.candidates" class="candidate">{{Object.values(item).join(' · ')}}
     <el-button v-if="node&&result.count>1&&item.id!=null&&!cfg.many" link type="primary" @click="choose(item.id)">{{picked===item.id?'下次单行使用':'选用此 ID'}}</el-button>
    </div>
    <pre>{{JSON.stringify(result.values,null,2)}}</pre>
    <el-button size="small" @click="copyValues">复制输出用于留证</el-button>
   </template>
  </template>
 </section>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { http } from '@/api/client'
import {useV3WorkspaceStore} from '@/stores/v3Workspace'
const props=defineProps<{form:any,node?:any,env:string}>()
const store=useV3WorkspaceStore()
const emit=defineEmits<{pick:[values?:Record<string,string>]}>()
const picked=ref<any>()
const upstream=computed(()=>{
 const flow=store.activeCase?.orchestration
 return flow?.nodes.filter(n=>flow.edges.some(e=>e.source===n.id&&e.target===props.node?.id)).flatMap(n=>(n.config?.lookup?.maps||[]).map((m:any)=>n.alias+'.'+m.name))||[]
})
const cfg=computed(()=>props.form.lookup)
const inputs=ref<Record<string,string>>({}),result=ref<any>()
const catalogs=ref<Record<string,string[]>>({})
watch(()=>props.env,async env=>{
 if(env)catalogs.value=(await http.get('/projects/'+store.projectId+'/v34/catalogs',{params:{env}})).data
},{immediate:true})
const titles={users:'用户 · 合成样例', orders:'订单 · 合成样例',resources:'资源 · 合成样例',row:'当前用例数据行',response:'上游接口响应 JSON',output:'上游输出变量'}
const fields:Record<string,string>={users:'id / nickname / tail（手机尾号） / tenant / joined / member',orders:'id / userId / amount / state / trace',resources:'id / region / state'}
const hints:Record<string,string>={fixed:'测试常量',input:'输入项名称',row:'数据列名',node:'别名.变量名'}
const ops={eq:'等于',has:'包含',prefix:'前缀',suffix:'后缀',min:'数字 ≥',max:'数字 ≤',in:'属于（逗号分隔）'}
function changeMode(mode:string){
 if(mode==='lookup')preset(props.form.kind==='query'?'orders':props.form.kind==='extract'?'row':'users')
 else delete props.form.lookup
}
function preset(source:string){
 const field=catalogs.value[source]?.[0]|| (source==='users'?'tail':source==='orders'?'userId':'region')
 props.form.lookup={source,env:props.env,rules:fields[source]||catalogs.value[source]?[{field,op:'eq',via:'input',key:field}]:[],maps:[{field:'id',name:'code',cast:''}]}
 inputs.value={}
}
function choose(id:string){
 picked.value=id
 emit('pick',{...inputs.value,__pick:String(id)})
}
let version=0
watch([cfg,inputs,()=>store.activeRunRowIndex,()=>store.selectedRowId,()=>store.envId],()=>{result.value=null;picked.value=null;emit("pick");version++},{deep:true})
async function copyValues(){
 await navigator.clipboard.writeText(JSON.stringify(result.value.values,null,2))
}
async function preview(){
 const rows=store.realLatestRun?.results?.[store.activeRunRowIndex]?.node_results||[]
 const responses=Object.fromEntries(rows.map((r:any)=>[r.alias,r.response?.json]))
 const outputs=Object.fromEntries(rows.map((r:any)=>[r.alias,r.extracted_vars]))
 picked.value=null;emit('pick')
 const seq=++version
 const r=await http.post('/projects/'+store.projectId+'/v34/lookup',{config:cfg.value,env:props.env,inputs:inputs.value,row:store.selectedRow?.values||{},responses,outputs})
 if(seq===version)result.value=r.data
}
</script>
<style scoped>
.starter{width:100%}.lookup{font-size:13px;line-height:1.55}.lookup h4{margin:18px 0 8px;color:var(--el-color-primary)}
.rule{display:grid;grid-template-columns:1fr 1fr;gap:8px;background:var(--el-fill-color-light);padding:10px;border-radius:8px;margin:6px 0}
input:not([type=checkbox]),select{width:100%;min-width:0;box-sizing:border-box;background:var(--el-bg-color);color:inherit;border:1px solid var(--el-border-color);border-radius:6px;padding:7px}
label{display:block;margin:6px 0}p,code{font-size:12px;color:var(--el-text-color-secondary);overflow-wrap:anywhere}
code{grid-column:1/-1}.candidate{border-bottom:1px solid var(--el-border-color);padding:6px 0}
</style>
