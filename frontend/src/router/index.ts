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
        { path: 'test-cases', name: 'TestCases', component: TestCasesView },
        { path: 'api-cases', name: 'ApiCases', component: ApiCasesView },
        { path: 'suites', name: 'Suites', component: SuitesView },
        { path: 'schedules', name: 'Schedules', component: SchedulesView },
        { path: 'ui-cases', name: 'UiCases', component: UiCasesView },
        { path: 'perf', name: 'Perf', component: PerfView },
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
