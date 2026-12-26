<template>
  <div class="parts">
    <div v-for="(row,i) in rows" :key="i" class="line">
      <el-input v-model="row.name" placeholder="字段名，可重复" />
      <el-select v-model="row.kind" @change="row.value=''">
        <el-option label="文本" value="text" /><el-option label="文件" value="file" />
      </el-select>
      <el-input v-if="row.kind==='text'" v-model="row.value" placeholder="文本或数据行变量" />
      <el-select v-else v-model="row.value" filterable allow-create placeholder="选择版本或填写文件 ID 变量">
        <el-option v-for="a in assets" :key="a.id" :value="a.id" :label="a.name+' · '+a.size+' B · '+a.digest.slice(0,10)" />
      </el-select>
      <el-button text type="danger" @click="rows.splice(i,1)" title="只解除本行引用，保留项目文件版本">移除</el-button>
      <small v-if="row.kind==='file'" style="grid-column:1/-1;overflow-wrap:anywhere">
        {{ assets.find(a=>a.id===row.value)?.digest ? '已入库 · SHA-256 '+assets.find(a=>a.id===row.value)?.digest : '请选择版本或绑定数据变量' }}
      </small>
    </div>
    <div>
      <el-button @click="rows.push({name:'',kind:'text',value:''})">添加字段</el-button>
      <el-button type="primary" plain :loading="busy" @click="picker?.click()">上传并添加文件</el-button>
      <input ref="picker" hidden type="file" @change="upload" />
    </div>
    <small>移除行只解除引用。每次上传保留独立项目版本，单文件 ≤ 5 MiB，表单总计 ≤ 16 MiB。仅上传可分享的测试样本。</small>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { http } from '@/api/client'
import { ElMessage } from 'element-plus'
const props = defineProps<{ rows: any[], pid: number | null }>()
const assets = ref<any[]>([])
const picker = ref<HTMLInputElement>()
const busy = ref(false)
const url = '/projects/' + props.pid + '/v34/http-assets'
onMounted(async () => { assets.value = (await http.get<any,any>(url)).data })
async function upload() {
  const file = picker.value?.files?.[0]
  if (!file || !picker.value) return
  picker.value.value = ''
  if (file.size > 5242880) return ElMessage.warning('单文件上限 5 MiB')
  const data = new FormData()
  data.append('file',file)
  busy.value = true
  try {
    const {data: asset} = await http.post<any,any>(url,data)
    assets.value.push(asset)
    props.rows.push({ name:'file',kind:'file',value:asset.id })
  } finally { busy.value = false }
}
</script>

<style scoped>
.parts { display:grid; gap:12px }
.line { display:grid; grid-template-columns: 1fr 100px 2fr auto; gap:8px }
.line > * { min-width:0 }
</style>
