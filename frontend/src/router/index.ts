import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '@/layout/MainLayout.vue'
import LoginView from '@/views/LoginView.vue'
import DashboardView from '@/views/DashboardView.vue'
import ProjectsView from '@/views/ProjectsView.vue'
import EnvironmentsView from '@/views/EnvironmentsView.vue'
import TestCasesView from '@/views/TestCasesView.vue'
import ApiCasesView from '@/views/ApiCasesView.vue'
import SuitesView from '@/views/SuitesView.vue'
import SchedulesView from '@/views/SchedulesView.vue'
import UiCasesView from '@/views/UiCasesView.vue'
import PerfView from '@/views/PerfView.vue'
import DefectsView from '@/views/DefectsView.vue'
import ReportsView from '@/views/ReportsView.vue'
import UsersView from '@/views/UsersView.vue'
import V3CasesView from '@/views/V3CasesView.vue'
import V3CaseDetailView from '@/views/V3CaseDetailView.vue'
import V3WorkbenchView from '@/views/V3WorkbenchView.vue'
import V3DailyReportView from '@/views/V3DailyReportView.vue'
import V3AiMcpView from '@/views/V3AiMcpView.vue'
import V3ToolboxView from '@/views/V3ToolboxView.vue'
import CrApiDemoView from '@/views/CrApiDemoView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'Login', component: LoginView },
    {
      path: '/',
      component: MainLayout,
      redirect: '/dashboard',
      children: [
        { path: 'dashboard', name: 'Dashboard', component: DashboardView },
        { path: 'projects', name: 'Projects', component: ProjectsView },
        { path: 'environments', name: 'Environments', component: EnvironmentsView },
        // V3.0 main surfaces
        { path: 'test-cases', name: 'TestCases', component: V3CasesView },
        { path: 'test-cases/:id', name: 'V3CaseDetail', component: V3CaseDetailView },
        { path: 'orchestration', name: 'Orchestration', component: V3WorkbenchView },
        { path: 'daily-report', name: 'DailyReport', component: V3DailyReportView },
        { path: 'ai-mcp', name: 'V3AiMcp', component: V3AiMcpView },
        { path: 'toolbox', name: 'V3Toolbox', component: V3ToolboxView },
        { path: 'crapi-demo', name: 'CrApiDemo', component: CrApiDemoView },
        // Legacy / compatibility modules (kept available, not primary navigation)
        { path: 'legacy/test-cases', name: 'LegacyTestCases', component: TestCasesView },
        { path: 'legacy/api-cases', name: 'LegacyApiCases', component: ApiCasesView },
        { path: 'api-cases', redirect: '/legacy/api-cases' },
        // Retained V2 capabilities
        { path: 'ui-cases', name: 'UiCases', component: UiCasesView },
        { path: 'perf', name: 'Perf', component: PerfView },
        { path: 'suites', name: 'Suites', component: SuitesView },
        { path: 'schedules', name: 'Schedules', component: SchedulesView },
        { path: 'defects', name: 'Defects', component: DefectsView },
        { path: 'reports', name: 'Reports', component: ReportsView },
        { path: 'users', name: 'Users', component: UsersView, meta: { requiresAdmin: true } },
      ],
    },
  ],
})

router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem('qa_token')
  const user = JSON.parse(localStorage.getItem('qa_user') || 'null')
  if (to.path !== '/login' && !token) {
    next('/login')
  } else if (to.path === '/login' && token) {
    next('/dashboard')
  } else if (to.meta?.requiresAdmin && user?.role !== 'admin') {
    next('/dashboard')
  } else {
    next()
  }
})

export default router
