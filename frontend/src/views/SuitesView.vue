<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">测试套件（回归集）</h2>
        <p class="page-subtitle">V2 回归集（兼容保留）：按顺序串联多个接口用例，触发 Pytest 引擎执行完整业务场景并生成报告</p>
      </div>
      <el-button v-if="store.canWriteAsset" type="primary" :disabled="!store.currentProjectId" @click="openDialog()">新建套件</el-button>
    </div>

    <section class="v3-reserve-card v3-suite-note" aria-label="测试套件（回归集）与自动化编排的关系">
      <div class="v3-reserve-head">
        <div class="v3-reserve-heading">
          <span class="v3-reserve-pill">关系说明</span>
          <h3 class="v3-reserve-title">测试套件（回归集）与自动化编排的关系</h3>
          <span class="v3-reserve-sub">互补不冲突 · 当前保留 V2 套件兼容</span>
        </div>
        <span class="v3-reserve-state">V3.1 回归集规划中</span>
      </div>
      <div class="v3-suite-compare">
        <div class="v3-suite-compare-item">
          <div class="v3-suite-compare-title"><span class="v3-suite-dot indigo"></span>自动化编排（V3 工作台）</div>
          <p>单个 V3 用例内部的接口 DAG：节点顺序 / 分支、变量传递（<code>nodes.*</code>）、数据驱动与动态提取、断言、运行证据与失败研判。</p>
          <span class="v3-suite-compare-tag">用例级 · 一次编排</span>
        </div>
        <div class="v3-suite-compare-item">
          <div class="v3-suite-compare-title"><span class="v3-suite-dot teal"></span>测试套件（回归集）</div>
          <p>跨用例的回归集合与批量执行：把多个用例组织起来按顺序运行、汇总报告；当前是 V2 接口用例套件（Pytest 引擎），CRUD 与一键运行继续保留。</p>
          <span class="v3-suite-compare-tag">跨用例 · 回归集合</span>
        </div>
      </div>
      <ul class="v3-reserve-list">
        <li><b>关系</b>：编排产出可执行用例，套件负责跨用例组织与回归执行；二者处于不同层级，互补不冲突。</li>
        <li><b>现状（V2 兼容）</b>：现有套件 CRUD、一键运行与报告全部保留，不迁移、不删除。</li>
        <li><b>V3.1 计划</b>：支持引用 V3 用例生成回归集并批量运行 / 汇总，逐步替代旧 Pytest 套件入口；本轮尚未接入，不提供假的 V3 套件入口。</li>
      </ul>
      <div class="v3-reserve-foot">
        <span>相关公共组件与预留适配器（CI / 定时巡检 / 通知）见公共组件页；批量执行与回归集迁移属后续迭代。</span>
        <span class="v3-reserve-links">
          <router-link class="v3-reserve-link" to="/orchestration">去 V3 自动化工作台 →</router-link>
          <router-link class="v3-reserve-link" to="/toolbox#adapters">查看公共组件与预留适配器 →</router-link>
        </span>
      </div>
    </section>

    <el-empty v-if="!store.currentProjectId" description="请先选择项目" />

    <el-card v-else shadow="never">
      <el-table :data="suites" stripe>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="name" label="套件名称" min-width="180" />
        <el-table-column prop="description" label="描述" min-width="200" />
        <el-table-column label="包含用例数" width="120">
          <template #default="{ row }">{{ row.case_ids.length }} 条</template>
        </el-table-column>
        <el-table-column v-if="store.canWriteAsset" label="操作" width="230">
          <template #default="{ row }">
            <el-button link type="success" @click="openRunDialog(row)">一键运行</el-button>
            <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑测试套件' : '新建测试套件'" width="560px">
      <el-form :model="form" label-position="top">
        <el-form-item label="套件名称">
          <el-input v-model="form.name" placeholder="例如：订单全链路冒烟回归" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" />
        </el-form-item>
        <el-form-item label="选择执行用例（按选择顺序执行）">
          <el-select v-model="form.case_ids" multiple filterable style="width: 100%" placeholder="选择接口用例">
            <el-option v-for="c in cases" :key="c.id" :label="`[${c.method}] ${c.name}`" :value="c.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="runDialogVisible" title="运行测试套件" width="420px">
      <el-form label-position="top">
        <el-form-item label="选择目标环境">
          <el-select v-model="selectedEnvId" style="width: 100%" placeholder="请选择执行环境">
            <el-option v-for="e in environments" :key="e.id" :label="`${e.name} (${e.base_url})`" :value="e.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="runDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="running" @click="handleRunSuite">立即执行</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const router = useRouter()
const store = useAppStore()
const suites = ref<any[]>([])
const cases = ref<any[]>([])
const environments = ref<any[]>([])

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({ name: '', description: '', case_ids: [] as number[] })

const runDialogVisible = ref(false)
const running = ref(false)
const runSuiteId = ref<number | null>(null)
const selectedEnvId = ref<number | null>(null)

async function loadData() {
  if (!store.currentProjectId) return
  const [sRes, cRes, eRes] = await Promise.all([
    api.listSuites(store.currentProjectId),
    api.listCases(store.currentProjectId),
    api.listEnvironments(store.currentProjectId),
  ])
  suites.value = sRes.data || []
  cases.value = cRes.data || []
  environments.value = eRes.data || []
  const envStillValid = environments.value.some((e) => e.id === selectedEnvId.value)
  selectedEnvId.value = envStillValid ? selectedEnvId.value : environments.value[0]?.id ?? null
}

watch(() => store.currentProjectId, loadData, { immediate: true })

function openDialog(row?: any) {
  editingId.value = row ? row.id : null
  form.name = row ? row.name : ''
  form.description = row ? row.description : ''
  form.case_ids = row ? [...row.case_ids] : []
  dialogVisible.value = true
}

async function handleSave() {
  if (!form.name.trim()) {
    ElMessage.warning('请输入套件名称')
    return
  }
  if (editingId.value) {
    await api.updateSuite(editingId.value, { ...form })
    ElMessage.success('套件已更新')
  } else if (store.currentProjectId) {
    await api.createSuite(store.currentProjectId, { ...form })
    ElMessage.success('套件已创建')
  }
  dialogVisible.value = false
  await loadData()
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该测试套件吗？', '确认删除', { type: 'warning' })
  await api.deleteSuite(id)
  ElMessage.success('已删除')
  await loadData()
}

function openRunDialog(row: any) {
  runSuiteId.value = row.id
  runDialogVisible.value = true
}

async function handleRunSuite() {
  if (!store.currentProjectId || !runSuiteId.value || !selectedEnvId.value) {
    ElMessage.warning('请先选择目标环境')
    return
  }
  running.value = true
  try {
    const res = await api.runExecution({
      project_id: store.currentProjectId,
      env_id: selectedEnvId.value,
      suite_id: runSuiteId.value,
    })
    ElMessage.success(`执行完成：通过 ${res.data.passed}/${res.data.total}`)
    runDialogVisible.value = false
    router.push('/reports')
  } finally {
    running.value = false
  }
}
</script>

<style scoped>
.v3-suite-compare { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 9px; }
.v3-suite-compare-item { padding: 9px 11px; border: 1px solid var(--qa-border); border-radius: 10px; background: var(--qa-surface-subtle); }
.v3-suite-compare-title { display: flex; align-items: center; gap: 6px; margin-bottom: 3px; font-size: 12px; font-weight: 700; color: var(--qa-text); }
.v3-suite-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
.v3-suite-dot.indigo { background: #6366f1; box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.14); }
.v3-suite-dot.teal { background: #0d9488; box-shadow: 0 0 0 3px rgba(13, 148, 136, 0.14); }
.v3-suite-compare-item p { margin: 0 0 5px; font-size: 11.5px; line-height: 1.68; color: var(--qa-muted); }
.v3-suite-compare-tag { display: inline-flex; align-items: center; padding: 1px 7px; border-radius: 999px; font-size: 10px; font-weight: 600; color: var(--qa-muted); background: var(--qa-surface); border: 1px solid var(--qa-border); }
.v3-reserve-links { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.v3-reserve-foot > .v3-reserve-links { flex: 0 1 auto; }
@media (max-width: 700px) {
  .v3-suite-compare { grid-template-columns: 1fr; }
}
</style>
