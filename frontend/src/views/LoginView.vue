<template>
  <div class="login-page">
    <el-card class="login-card" shadow="always">
      <div class="login-header">
        <h2>QA-xx-Platform</h2>
        <p>全链路质量效能平台 · Phase 1 MVP</p>
      </div>

      <el-tabs v-model="mode" stretch>
        <el-tab-pane label="登录" name="login" />
        <el-tab-pane label="注册账号" name="register" />
      </el-tabs>

      <el-form :model="form" label-position="top" @submit.prevent="handleSubmit">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="请输入用户名（至少3位）" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="请输入密码（至少6位）" />
        </el-form-item>
        <el-button type="primary" native-type="submit" :loading="loading" style="width: 100%; margin-top: 8px">
          {{ mode === 'login' ? '立即登录' : '注册并进入平台' }}
        </el-button>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'

const router = useRouter()
const store = useAppStore()

const mode = ref<'login' | 'register'>('login')
const loading = ref(false)
const form = reactive({
  username: '',
  password: '',
})

async function handleSubmit() {
  if (!form.username || !form.password) {
    ElMessage.warning('请填写用户名和密码')
    return
  }
  loading.value = true
  try {
    if (mode.value === 'register') {
      await api.register({ username: form.username, password: form.password })
      ElMessage.success('注册成功，正在自动登录...')
    }
    const res = await api.login({ username: form.username, password: form.password })
    store.setAuth(res.data.access_token, res.data.user)
    await store.fetchProjects()
    router.push('/dashboard')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(circle at top, #1e293b, #0f172a 70%);
}
.login-card {
  width: 400px;
  border-radius: 14px;
}
.login-header {
  text-align: center;
  margin-bottom: 16px;
}
.login-header h2 {
  margin: 0;
  color: #0f172a;
}
.login-header p {
  margin: 6px 0 0;
  font-size: 13px;
  color: #64748b;
}
</style>
