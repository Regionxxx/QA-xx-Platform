<template>
<aside class="ui-panel">
 <el-button link style="float:right" @click="$emit('close')">关闭</el-button>
 <b>UI · {{cfg.name}}</b>
 <p>nodes.{{node.alias}} · 桌面</p>
 <el-tabs v-model="tab">
 <el-tab-pane name="params" label="参数">
 <fieldset :disabled="!edit">
 <label>引用版本<select :value="cfg.revision" @change="changeVersion">
  <option v-for="a in items.filter(a=>a.asset===version?.asset)" :key="a.id" :value="a.id">#{{a.id}} · {{a.name}} · {{a.steps.length}} 步</option>
 </select></label>
 <label>Web 站点<select v-model="cfg.site" @change="store.touch()"><option value="@env">使用环境变量 web_site</option><option v-for="(url,k) in sites" :key="k" :value="k">{{k}} · {{url}}</option></select></label>
 <label v-for="(_,k) in cfg.bindings" :key="k">{{k}}
  <input v-model="cfg.bindings[k]" list="ui-values" @input="store.touch()">
 </label>
 <datalist id="ui-values"><option v-for="v in choices" :key="v" :value="v"/></datalist>
 <small v-pre>可填写常量、{{data.列名}}、{{env.变量}} 或 {{nodes.上游别名.字段}}</small>
 <p v-for="s in version?.steps.filter((s:any)=>s.enabled&&s.action==='extract_text')" :key="s.value">输出 · nodes.{{node.alias}}.{{s.value}}</p>
 </fieldset>
 </el-tab-pane>
 <el-tab-pane label="步骤">
 <p v-for="(s,i) in version?.steps" :key="i">{{Number(i)+1}} · {{s.action}} {{s.enabled?'':'已禁用'}}<br>{{s.selector}} {{s.value}}</p>
 <router-link to="/ui-cases">维护动作与发布新版本 ↗</router-link>
 </el-tab-pane>
 <el-tab-pane name="result" label="本次结果">
 <p>第 {{store.activeRunRowIndex+1}} 行 · {{detail?.reason||detail?.status||'未执行'}} · #{{detail?.ui?.revision}}</p>
 <ActionResult :result="detail?.ui" :pid="store.projectId!"/>
 </el-tab-pane></el-tabs>
</aside>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {useV3WorkspaceStore,type V3Node} from '@/stores/v3Workspace'
import {nodeResultFromRun} from '@/utils/v3'
import ActionResult from './ActionResult.vue'
const props=defineProps<{node:V3Node;items:any[];edit:boolean;sites:Record<string,string>}>()
defineEmits(['close'])
const store=useV3WorkspaceStore()
const cfg=computed(()=>props.node.config!)
const version=computed(()=>props.items.find(a=>a.id===cfg.value.revision))
const detail=computed(()=>nodeResultFromRun(store.realLatestRun,store.activeRunRowIndex,props.node.id))
const tab=ref('params')
watch(detail,r=>{if(r?.status==='failed')tab.value='result'},{immediate:true})
const choices=computed(()=>{
 const flow=store.activeCase?.orchestration
 const ids=new Set([props.node.id])
 for(const _ of flow?.nodes||[])for(const edge of flow?.edges||[])if(ids.has(edge.target))ids.add(edge.source)
 const out:string[]=[]
 for(const n of flow?.nodes||[]){
 if(!ids.has(n.id)||n.id===props.node.id||n.disabled)continue
 const fields=n.nodeType?props.items.find(a=>a.id===n.config?.revision)?.steps.filter((s:any)=>s.action==='extract_text').map((s:any)=>s.value):store.interfaces.find(a=>a.id===n.interface_id)?.extractors?.map((e:any)=>e.name)
 for(const k of fields||[])out.push('{{nodes.'+n.alias+'.'+k+'}}')
 }
 return out
})
function changeVersion(e:Event){
 const a=props.items.find(x=>x.id===Number((e.target as HTMLSelectElement).value))
 if(!a||!props.edit)return
 const bindings={...a.inputs}
 for(const k of Object.keys(bindings))bindings[k]=cfg.value.bindings[k]??bindings[k]
 Object.assign(cfg.value,{revision:a.id,name:a.name,count:a.steps.length,bindings})
 store.touch()
}
</script>
<style scoped>
.ui-panel{width:min(385px,95vw);flex:none;background:var(--el-bg-color);padding:18px;border-left:1px solid var(--el-border-color);overflow:auto;overflow-wrap:anywhere;z-index:8}
fieldset{border:0;padding:0;min-width:0}p,label{font-size:13px;display:block;margin:14px 0}small{line-height:1.8;color:var(--qa-muted)}
select,input{width:100%;padding:10px;margin-top:6px;background:inherit;color:inherit;border-radius:7px;border:1px solid var(--el-border-color)}
@media(max-width:1200px){.ui-panel{position:absolute;right:0;top:110px;bottom:0}}
</style>
