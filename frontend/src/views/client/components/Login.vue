<template>
  <form class="auth-form" @submit.prevent="login">
    <div class="auth-header">
      <h1>欢迎回来</h1>
      <p>登录你的 MarkTool 账号以进入工作台</p>
    </div>

    <div class="auth-fields">
      <div class="field-group">
        <label class="field-label" for="login-username">用户名</label>
        <v-text-field
          id="login-username"
          v-model="username"
          placeholder="请输入用户名"
          prepend-inner-icon="mdi-account-outline"
          autocomplete="username"
          autofocus
          variant="outlined"
          density="comfortable"
          color="primary"
          hide-details="auto"
          :disabled="busy"
        />
      </div>

      <div class="field-group">
        <label class="field-label" for="login-password">密码</label>
        <v-text-field
          id="login-password"
          v-model="password"
          placeholder="请输入密码"
          prepend-inner-icon="mdi-lock-outline"
          autocomplete="current-password"
          :type="reveal ? 'text' : 'password'"
          variant="outlined"
          density="comfortable"
          color="primary"
          hide-details="auto"
          :disabled="busy"
        >
          <template #append-inner>
            <v-btn
              :icon="reveal ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
              :aria-label="reveal ? '隐藏密码' : '显示密码'"
              variant="text"
              size="small"
              color="secondary"
              @click="reveal = !reveal"
            />
          </template>
        </v-text-field>
      </div>
    </div>

    <v-alert
      v-if="errorMessage"
      type="error"
      variant="tonal"
      density="compact"
      rounded="lg"
      closable
      @click:close="errorMessage = ''"
    >
      {{ errorMessage }}
    </v-alert>

    <v-btn
      type="submit"
      color="primary"
      size="large"
      block
      rounded="lg"
      class="auth-submit-btn"
      :loading="busy"
      :disabled="!username.trim() || !password || busy"
    >
      确认登录
    </v-btn>

    <div class="auth-switch">
      <span>还没有账号？</span>
      <router-link :to="{ name: 'sign-up' }" class="auth-link">注册账号</router-link>
    </div>
  </form>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { loginTarget } from '@/router'
import { useMemberStore } from '@/stores/member'

const router = useRouter()
const route = useRoute()
const member = useMemberStore()
const username = ref('')
const password = ref('')
const errorMessage = ref('')
const busy = ref(false)
const reveal = ref(false)

function login() {
  if (busy.value || !username.value.trim() || !password.value) return
  busy.value = true
  errorMessage.value = ''
  const destination = route.query.redirect
  member.login(username.value, password.value, () => {
    busy.value = false
    router.replace(loginTarget(destination, member.is_staff))
  }, error => {
    busy.value = false
    const status = error.response?.status
    if (status === 401 || status === 403) errorMessage.value = '用户名或密码错误，或账号已停用'
    else errorMessage.value = status >= 500 ? '服务暂时不可用，请稍后重试。' : '登录失败，请检查网络连接后重试。'
  })
}
</script>
