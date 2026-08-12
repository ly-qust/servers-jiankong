import { createApp } from 'vue'
import {
  ElAlert,
  ElButton,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElPagination,
  ElRadioButton,
  ElRadioGroup,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTooltip,
} from 'element-plus'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import App from './App.vue'
import { router } from './router'
import { pinia } from './stores'
import { useAuthStore } from './stores/auth'
import { useMetricsStore } from './stores/metrics'
import './styles/base.css'

const app = createApp(App)
app.use(pinia)
app.use(router)
const elementComponents = [
  ElAlert,
  ElButton,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElPagination,
  ElRadioButton,
  ElRadioGroup,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTooltip,
]
for (const component of elementComponents) app.component(component.name!, component)

window.addEventListener('monitor:auth-expired', () => {
  const auth = useAuthStore(pinia)
  const metrics = useMetricsStore(pinia)
  auth.clearSession()
  metrics.disconnect()
  if (router.currentRoute.value.name !== 'login') {
    void router.replace({ name: 'login', query: { redirect: router.currentRoute.value.fullPath } })
  }
})

app.mount('#app')
