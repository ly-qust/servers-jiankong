import { createRouter, createWebHistory } from 'vue-router'
import { pinia } from '@/stores'
import { useAuthStore } from '@/stores/auth'

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { requiresAuth: false, title: '登录' },
    },
    {
      path: '/',
      component: () => import('@/components/AppShell.vue'),
      meta: { requiresAuth: true, title: '服务器监控' },
      children: [
        { path: '', redirect: '/overview' },
        {
          path: 'overview',
          name: 'overview',
          component: () => import('@/views/OverviewView.vue'),
          meta: { requiresAuth: true, title: '总览' },
        },
        {
          path: 'realtime',
          name: 'realtime',
          component: () => import('@/views/RealtimeView.vue'),
          meta: { requiresAuth: true, title: '实时监控' },
        },
        {
          path: 'disks',
          name: 'disks',
          component: () => import('@/views/DisksView.vue'),
          meta: { requiresAuth: true, title: '磁盘' },
        },
        {
          path: 'network',
          name: 'network',
          component: () => import('@/views/NetworkView.vue'),
          meta: { requiresAuth: true, title: '网络' },
        },
        {
          path: 'processes',
          name: 'processes',
          component: () => import('@/views/ProcessesView.vue'),
          meta: { requiresAuth: true, title: '进程' },
        },
        {
          path: 'alerts',
          name: 'alerts',
          component: () => import('@/views/AlertsView.vue'),
          meta: { requiresAuth: true, title: '告警' },
        },
        {
          path: 'settings',
          name: 'settings',
          component: () => import('@/views/SettingsView.vue'),
          meta: { requiresAuth: true, title: '系统设置' },
        },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/overview' },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore(pinia)
  await auth.initialize()
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.name === 'login' && auth.isAuthenticated) return { name: 'overview' }
  return true
})

router.afterEach((to) => {
  document.title = `${to.meta.title} | 服务器监控`
})
