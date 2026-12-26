import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { useMemberStore } from './stores/member'

// Vuetify
import '@mdi/font/css/materialdesignicons.css'
import 'vuetify/styles'
import './assets/main.css'
import { createVuetify } from 'vuetify'
import { zhHans } from 'vuetify/locale'


import axios from 'axios'
// 开发环境配置 - 使用相对路径，利用vite代理
if (import.meta.env.DEV) {
  axios.defaults.baseURL = '/' // 开发环境使用代理
}
// 生产环境配置
if (import.meta.env.PROD) {
  axios.defaults.baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/'
}

const pinia = createPinia()
let pendingRefresh

function expireSession(refreshToken) {
  if (localStorage.getItem('refresh_token') !== refreshToken) return

  useMemberStore(pinia).clearAuthState()
  const currentRoute = router.currentRoute.value
  if (currentRoute.name && !['login', 'sign-up'].includes(currentRoute.name)) {
    void router.replace({ name: 'login', query: { redirect: currentRoute.fullPath } })
  }
}

async function refreshAccessToken(refreshToken) {
  try {
    const { data } = await axios.post('/api/user/token-refresh/', {
      refresh_token: refreshToken,
    }, {
      headers: { Authorization: null },
      skipAuthRefresh: true,
    })

    if (localStorage.getItem('refresh_token') !== refreshToken) return null

    localStorage.setItem('access_token', data.access_token)
    axios.defaults.headers.common.Authorization = 'Bearer ' + data.access_token
    return data.access_token
  } catch (error) {
    if (error.response?.status === 401) expireSession(refreshToken)
    throw error
  }
}

axios.interceptors.request.use((config) => {
  if (!config.skipAuthRefresh) {
    config.sessionRefreshToken = localStorage.getItem('refresh_token')
  }
  return config
})

axios.interceptors.response.use(
  (response) => response,
  async (error) => {
    const request = error.config
    if (error.response?.status !== 401 || !request || request.skipAuthRefresh) throw error

    const refreshToken = request.sessionRefreshToken
    if (localStorage.getItem('refresh_token') !== refreshToken) throw error

    if (!refreshToken || request.authRetried) {
      expireSession(refreshToken)
      throw error
    }

    request.authRetried = true
    let accessToken = localStorage.getItem('access_token')
    if (!accessToken || request.headers.get('Authorization') === 'Bearer ' + accessToken) {
      if (pendingRefresh?.token !== refreshToken) {
        const refresh = { token: refreshToken, promise: refreshAccessToken(refreshToken) }
        pendingRefresh = refresh
        try {
          accessToken = await refresh.promise
        } finally {
          if (pendingRefresh === refresh) pendingRefresh = undefined
        }
      } else {
        accessToken = await pendingRefresh.promise
      }
    }

    if (!accessToken || localStorage.getItem('refresh_token') !== refreshToken) throw error

    request.headers.set('Authorization', 'Bearer ' + accessToken)
    return axios(request)
  },
)

const app = createApp(App)

app.use(pinia)
app.use(router)
app.use(
  createVuetify({
    locale: { locale: 'zhHans', fallback: 'en', messages: { zhHans } },
    theme: {
      themes: {
        light: {
          colors: {
            primary: '#2553b8',
            secondary: '#475569',
            background: '#f4f6fb',
            surface: '#ffffff',
            success: '#15803d',
            warning: '#d97706',
            error: '#dc2626',
            info: '#0284c7',
          },
        },
      },
    },
  }),
)

app.mount('#app')
