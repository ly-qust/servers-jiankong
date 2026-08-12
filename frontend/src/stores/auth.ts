import { defineStore } from 'pinia'
import { ApiError, api, setCsrfToken } from '@/services/api'
import type { LoginResponse, User } from '@/types/api'

interface AuthState {
  user: User | null
  expiresAt: string | null
  initialized: boolean
  loading: boolean
  error: string | null
}

let initialization: Promise<void> | null = null

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    user: null,
    expiresAt: null,
    initialized: false,
    loading: false,
    error: null,
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.user?.is_active),
  },
  actions: {
    async initialize(): Promise<void> {
      if (this.initialized) return
      if (initialization) return initialization
      initialization = (async () => {
        try {
          const user = await api.get<User>('/auth/me')
          this.user = user
          this.expiresAt = user.session_expires_at || null
        } catch (error) {
          this.user = null
          if (!(error instanceof ApiError && error.status === 401)) {
            this.error = error instanceof Error ? error.message : '无法验证登录状态'
          }
        } finally {
          this.initialized = true
          initialization = null
        }
      })()
      return initialization
    },
    async login(username: string, password: string): Promise<void> {
      this.loading = true
      this.error = null
      try {
        const result = await api.post<LoginResponse>('/auth/login', { username, password })
        this.user = result.user
        this.expiresAt = result.expires_at
        this.initialized = true
        setCsrfToken(result.csrf_token)
      } catch (error) {
        this.error = error instanceof Error ? error.message : '登录失败'
        throw error
      } finally {
        this.loading = false
      }
    },
    async logout(): Promise<void> {
      try {
        await api.post<{ message: string }>('/auth/logout')
      } finally {
        this.clearSession()
      }
    },
    clearSession(): void {
      this.user = null
      this.expiresAt = null
      this.initialized = true
      setCsrfToken(null)
    },
  },
})
