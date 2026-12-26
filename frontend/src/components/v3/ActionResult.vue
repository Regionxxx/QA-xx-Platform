<template>
 <el-empty v-if="!result?.steps" description="运行后逐步查看结果" />
 <template v-else>
  <strong>{{result.error || (result.status==='passed'?'全部通过':'执行中')}} · {{result.duration_ms||0}} ms</strong>
  <el-button v-if="result.trace" link type="primary" @click="download">下载 Trace · 本地回放</el-button>
  <p v-for="(msg,i) in result.diagnostics" :key="i">{{msg}}</p>
  <article v-for="r in result.steps" :key="r.index" :class="r.status" @click="$emit('pick',r.index-1)">
   <b>{{r.index}} · {{r.name||r.action}}</b>　{{labels[r.status]}} {{r.ms}} ms
   <div>{{r.reason}}</div>
   <div v-if="r.expected">预期 {{r.expected}}</div>
   <div v-if="r.actual">实际 {{r.actual}}</div>
   <small v-if="r.shotError">{{r.shotError}}</small>
   <el-image v-if="shots[r.shot]" :src="shots[r.shot]" :preview-src-list="[shots[r.shot]]" preview-teleported/>
  </article>
 </template>
</template>
<script setup lang="ts">
import {reactive,watch,onBeforeUnmount} from 'vue'
import {http} from '@/api/client'
const props=defineProps<{result:any;pid:number}>()
defineEmits(['pick'])
const labels:Record<string,string>={running:'执行中',passed:'通过',failed:'失败',skipped:'跳过'}
const shots=reactive<Record<string,string>>({})
const pending=new Set<string>()
async function download(){
 const blob=await http.get<any,Blob>('/projects/'+props.pid+'/actions/traces/'+props.result.trace,{responseType:'blob'})
 const link=document.createElement('a')
 link.href=URL.createObjectURL(blob)
 link.download='trace.zip'
 link.click()
 setTimeout(()=>URL.revokeObjectURL(link.href),10000)
}
let alive=true
watch(()=>props.result,async data=>{
 for(const r of data?.steps||[]){
  if(!r.shot||pending.has(r.shot))continue
  pending.add(r.shot)
  try{
   const blob=await http.get<any,Blob>('/projects/'+props.pid+'/actions/shots/'+r.shot,{responseType:'blob'})
   if(alive)shots[r.shot]=URL.createObjectURL(blob)
  }catch{pending.delete(r.shot)}
 }
},{immediate:true})
onBeforeUnmount(()=>{alive=false;Object.values(shots).forEach(url=>URL.revokeObjectURL(url))})
</script>
<style scoped>
article{margin:10px 0;padding:12px;background:var(--el-fill-color-light);border-left:3px solid #aaa;border-radius:6px;overflow-wrap:anywhere;cursor:pointer;font-size:13px;line-height:1.8}
.passed{border-color:#16a875}.failed{border-color:#ef5757}.running{border-color:#6575fa}.el-image{display:block;margin-top:8px;border-radius:5px}
</style>
