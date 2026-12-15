<template>
  <div>
    <div class="page-header">
      <div>
        <h2 class="page-title">项目管理</h2>
        <p class="page-subtitle">按业务线隔离环境配置、接口用例、测试套件与报告</p>
      </div>
      <el-button v-if="store.canManageOps" type="primary" @click="openDialog()">新建项目</el-button>
    </div>

    <el-card shadow="never">
      <el-table :data="store.projects" stripe>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="name" label="项目名称" min-width="180" />
        <el-table-column prop="description" label="描述" min-width="240" />
        <el-table-column prop="created_at" label="创建时间" width="220" />
        <el-table-column label="操作" width="220">
          <template #default="{ row }">
            <el-button link type="primary" @click="store.setCurrentProject(row.id)">设为当前</el-button>
            <el-button v-if="store.canManageOps" link type="primary" @click="openDialog(row)">编辑</el-button>
            <el-button v-if="store.isAdmin" link type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑项目' : '新建项目'" width="460px">
      <el-form :model="form" label-position="top">
        <el-form-item label="项目名称">
          <el-input v-model="form.name" placeholder="例如：云管核心业务线" />
        </el-form-item>
        <el-form-item label="项目描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="简述测试范围与目标" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const store = useAppStore()
const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({ name: '', description: '' })

function openDialog(row?: any) {
  editingId.value = row ? row.id : null
  form.name = row ? row.name : ''
  form.description = row ? row.description : ''
  dialogVisible.value = true
}

async function handleSave() {
  if (!form.name.trim()) {
    ElMessage.warning('请输入项目名称')
    return
  }
  if (editingId.value) {
    await api.updateProject(editingId.value, { ...form })
    ElMessage.success('项目已更新')
  } else {
    await api.createProject({ ...form })
    ElMessage.success('项目已创建')
  }
  dialogVisible.value = false
  await store.fetchProjects()
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该项目及其关联数据吗？', '确认删除', { type: 'warning' })
  await api.deleteProject(id)
  ElMessage.success('已删除')
  await store.fetchProjects()
}
</script>
