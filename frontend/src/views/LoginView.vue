<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { LockKeyhole, LogIn, ServerCog, UserRound } from '@lucide/vue'
import type { FormInstance, FormRules } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const formRef = ref<FormInstance>()
const form = reactive({ username: '', password: '' })
const rules: FormRules<typeof form> = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 1, max: 64, message: '用户名长度不能超过 64 个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, max: 256, message: '密码长度应为 8 至 256 个字符', trigger: 'blur' },
  ],
}

async function submit(): Promise<void> {
  if (!(await formRef.value?.validate().catch(() => false))) return
  try {
    await auth.login(form.username.trim(), form.password)
    const requested = typeof route.query.redirect === 'string' ? route.query.redirect : '/overview'
    const target = requested.startsWith('/') && !requested.startsWith('//') ? requested : '/overview'
    await router.replace(target)
  } catch {
    // Error text is rendered from the store next to the form.
  }
}
</script>

<template>
  <main class="login-page">
    <section class="login-panel" aria-labelledby="login-title">
      <header class="login-header">
        <span class="login-mark"><ServerCog :size="28" /></span>
        <div>
          <h1 id="login-title">服务器监控</h1>
          <p>管理员登录</p>
        </div>
      </header>

      <el-alert v-if="auth.error" :title="auth.error" type="error" :closable="false" show-icon />

      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="submit">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" autocomplete="username" autofocus placeholder="用户名">
            <template #prefix><UserRound :size="16" /></template>
          </el-input>
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            autocomplete="current-password"
            show-password
            placeholder="密码"
            @keyup.enter="submit"
          >
            <template #prefix><LockKeyhole :size="16" /></template>
          </el-input>
        </el-form-item>
        <el-button class="login-submit" type="primary" native-type="submit" :loading="auth.loading">
          <LogIn v-if="!auth.loading" :size="16" />
          登录
        </el-button>
      </el-form>
    </section>
  </main>
</template>
