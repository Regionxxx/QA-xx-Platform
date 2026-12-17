<template>
  <div class="login-shell">
    <div class="hero-panel">
      <div class="hero-glow" />
      <div class="hero-inner">
        <div class="hero-badge">V3.1 · Automation Workbench</div>
        <h1 class="hero-title">QA-xx-Platform</h1>
        <p class="hero-desc">
          V3.1 将接口资产、可视化因果编排、数据驱动、失败证据与测试日报收拢到一个自动化编排工作台；同时保留 UI 自动化、性能压测、定时巡检、缺陷闭环与 CI 门禁能力。
        </p>

        <div class="feature-grid">
          <div class="feature-item">
            <div class="feature-title">可视化因果编排</div>
            <div class="feature-sub">接口库 · 串联/并联/汇合 · 预期失败 · 前置延时与断言轮询重试</div>
          </div>
          <div class="feature-item">
            <div class="feature-title">数据驱动与动态提数</div>
            <div class="feature-sub">静态快照 · 运行时动态提取 · 单元格动态函数 · 逐行证据</div>
          </div>
          <div class="feature-item">
            <div class="feature-title">失败定位与证据闭环</div>
            <div class="feature-sub">节点级请求/响应/断言/SQL 证据 · 待研判与缺陷联动</div>
          </div>
          <div class="feature-item">
            <div class="feature-title">测试日报 &amp; 定时/CI 联动预留</div>
            <div class="feature-sub">完成/剩余/人员产出 · 历史快照 · 附录 I 预留接口</div>
          </div>
        </div>
      </div>
    </div>

    <div class="auth-panel">
      <el-card class="login-card" shadow="never">
        <div class="login-header">
          <div class="card-logo">Q</div>
          <h2>欢迎使用 QA-xx-Platform</h2>
          <p>登录或注册账号，立即进入质量效能工作台</p>
        </div>

        <el-tabs v-model="mode" stretch>
          <el-tab-pane label="账号登录" name="login" />
          <el-tab-pane label="注册新账号" name="register" />
        </el-tabs>

        <el-form :model="form" label-position="top" @submit.prevent="handleSubmit" style="margin-top: 8px">
          <el-form-item label="用户名">
            <el-input v-model="form.username" size="large" placeholder="请输入用户名（至少 3 位）" />
          </el-form-item>
          <el-form-item label="密码">
            <el-input
              v-model="form.password"
              size="large"
              type="password"
              show-password
              placeholder="请输入密码（至少 6 位）"
            />
          </el-form-item>
          <el-form-item v-if="mode === 'register'" label="申请角色（高权限由管理员分配）">
            <el-select v-model="form.role" size="large" style="width: 100%">
              <el-option label="测试工程师 (tester)" value="tester" />
              <el-option label="研发 / 产品只读 (viewer)" value="viewer" />
            </el-select>
          </el-form-item>
          <el-button
            type="primary"
            size="large"
            native-type="submit"
            :loading="loading"
            style="width: 100%; margin-top: 8px"
          >
            {{ mode === 'login' ? '立即登录' : '注册并进入工作台' }}
          </el-button>
        </el-form>
        <div class="demo-hint">
          <div>
            <div class="demo-title">V3 演示账号</div>
            <div class="demo-sub">管理员 qa_lead / password123（已预置 V3 会员订阅链路、动态提取与日报数据）</div>
          </div>
          <el-button size="small" type="primary" plain @click="fillDemo">填入演示账号</el-button>
        </div>
      </el-card>
    </div>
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
  role: 'tester',
})

function fillDemo() {
  mode.value = 'login'
  form.username = 'qa_lead'
  form.password = 'password123'
}

async function handleSubmit() {
  if (!form.username || !form.password) {
    ElMessage.warning('请填写用户名和密码')
    return
  }
  loading.value = true
  try {
    if (mode.value === 'register') {
      await api.register({ username: form.username, password: form.password, role: form.role })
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
.login-shell {
  min-height: 100vh;
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  background: var(--qa-bg);
}

.hero-panel {
  position: relative;
  overflow: hidden;
  background: linear-gradient(145deg, #090d1a 0%, #111936 55%, #0f172a 100%);
  color: #f8fafc;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 56px;
}

.hero-glow {
  position: absolute;
  width: 520px;
  height: 520px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(99, 102, 241, 0.35), transparent 70%);
  top: -120px;
  left: -100px;
  pointer-events: none;
}

.hero-inner {
  position: relative;
  max-width: 540px;
  z-index: 1;
}

.hero-badge {
  display: inline-block;
  font-size: 12px;
  font-weight: 600;
  color: #a5b4fc;
  background: rgba(99, 102, 241, 0.16);
  border: 1px solid rgba(129, 140, 248, 0.32);
  padding: 5px 12px;
  border-radius: 999px;
  margin-bottom: 18px;
}

.hero-title {
  margin: 0;
  font-size: 40px;
  font-weight: 800;
  letter-spacing: -0.03em;
  background: linear-gradient(90deg, #ffffff, #a5b4fc);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.hero-desc {
  margin: 16px 0 32px;
  font-size: 15px;
  line-height: 1.7;
  color: #94a3b8;
}

.feature-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.feature-item {
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(30, 41, 59, 0.55);
  border: 1px solid rgba(148, 163, 184, 0.14);
}

.feature-title {
  font-size: 13.5px;
  font-weight: 600;
  color: #f1f5f9;
}

.feature-sub {
  font-size: 12px;
  color: #94a3b8;
  margin-top: 4px;
}

.auth-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 36px;
}

.login-card {
  width: 100%;
  max-width: 410px;
  padding: 10px 8px;
  box-shadow: var(--qa-shadow-md) !important;
}

.login-header {
  text-align: center;
  margin-bottom: 18px;
}

.card-logo {
  width: 42px;
  height: 42px;
  margin: 0 auto 12px;
  border-radius: 12px;
  background: linear-gradient(135deg, #4f46e5, #06b6d4);
  color: #fff;
  font-weight: 800;
  font-size: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.login-header h2 {
  margin: 0;
  font-size: 20px;
  color: var(--qa-text);
}

.login-header p {
  margin: 6px 0 0;
  font-size: 13px;
  color: var(--qa-muted);
}

@media (max-width: 960px) {
  .login-shell {
    grid-template-columns: 1fr;
  }
  .hero-panel {
    display: none;
  }
}

.demo-hint {
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 10px;
  background: #f5f7ff;
  border: 1px solid #e0e7ff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
html.dark .demo-hint {
  background: rgba(79, 70, 229, 0.14);
  border-color: rgba(129, 140, 248, 0.35);
}
.demo-title {
  font-size: 12.5px;
  font-weight: 700;
  color: #3730a3;
}
html.dark .demo-title {
  color: #c7d2fe;
}
.demo-sub {
  font-size: 11.5px;
  color: #64748b;
  margin-top: 2px;
  line-height: 1.45;
}
html.dark .demo-sub {
  color: #cbd5e1;
}
</style>
