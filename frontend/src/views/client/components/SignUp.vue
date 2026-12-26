<template>
  <form class="auth-form" @submit.prevent="signUp">
    <div class="auth-header">
      <h1>注册账号</h1>
      <p>创建标注者账号，开始参与图像美学标注任务</p>
    </div>

    <div class="auth-fields">
      <div class="field-group">
        <label class="field-label" for="signup-username">用户名</label>
        <v-text-field
          id="signup-username"
          v-model="username"
          placeholder="请输入用户名（最多 20 位）"
          prepend-inner-icon="mdi-account-outline"
          autocomplete="username"
          variant="outlined"
          density="comfortable"
          color="primary"
          :rules="[value => value.length <= 20 || '用户名最多 20 个字符']"
          hide-details="auto"
        />
      </div>

      <div class="field-group">
        <label class="field-label" for="signup-email">邮箱</label>
        <v-text-field
          id="signup-email"
          v-model="email"
          placeholder="name@example.com"
          prepend-inner-icon="mdi-email-outline"
          type="email"
          autocomplete="email"
          variant="outlined"
          density="comfortable"
          color="primary"
          hide-details="auto"
        />
      </div>

      <div class="field-group">
        <label class="field-label" for="signup-password">密码</label>
        <v-text-field
          id="signup-password"
          v-model="password"
          placeholder="请输入密码"
          prepend-inner-icon="mdi-lock-outline"
          :type="revealPassword ? 'text' : 'password'"
          autocomplete="new-password"
          variant="outlined"
          density="comfortable"
          color="primary"
          hint="6–30 位，包含字母、数字和特殊符号"
          persistent-hint
        >
          <template #append-inner>
            <v-btn
              :icon="revealPassword ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
              :aria-label="revealPassword ? '隐藏密码' : '显示密码'"
              variant="text"
              size="small"
              color="secondary"
              @click="revealPassword = !revealPassword"
            />
          </template>
        </v-text-field>
      </div>

      <div class="field-group">
        <label class="field-label" for="signup-confirm">确认密码</label>
        <v-text-field
          id="signup-confirm"
          v-model="confirmation"
          placeholder="请再次输入密码"
          prepend-inner-icon="mdi-lock-check-outline"
          :type="revealConfirm ? 'text' : 'password'"
          autocomplete="new-password"
          variant="outlined"
          density="comfortable"
          color="primary"
          hide-details="auto"
        >
          <template #append-inner>
            <v-btn
              :icon="revealConfirm ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
              :aria-label="revealConfirm ? '隐藏确认密码' : '显示确认密码'"
              variant="text"
              size="small"
              color="secondary"
              @click="revealConfirm = !revealConfirm"
            />
          </template>
        </v-text-field>
      </div>
    </div>

    <v-alert
      v-if="error"
      type="error"
      density="compact"
      variant="tonal"
      rounded="lg"
      closable
      @click:close="error = ''"
    >
      {{ error }}
    </v-alert>

    <v-btn
      type="submit"
      color="primary"
      size="large"
      block
      rounded="lg"
      class="auth-submit-btn"
      :loading="busy"
      :disabled="busy || !username.trim() || !email || !password || !confirmation"
    >
      创建账号
    </v-btn>

    <div class="auth-switch">
      <span>已有账号？</span>
      <router-link :to="{ name: 'login' }" class="auth-link">返回登录</router-link>
    </div>
  </form>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useMemberStore } from '@/stores/member'
import { notify } from '@/utils/appFeedback'

const router = useRouter()
const member = useMemberStore()
const username = ref('')
const email = ref('')
const password = ref('')
const confirmation = ref('')
const error = ref('')
const busy = ref(false)
const revealPassword = ref(false)
const revealConfirm = ref(false)

async function signUp() {
  if (busy.value) return
  if (!username.value.trim() || username.value.trim().length > 20) { error.value = '请输入有效的用户名，不超过 20 个字符。'; return }
  if (!/^(?=.*[0-9])(?=.*[a-zA-Z])(?=.*[^a-zA-Z0-9]).{6,30}$/.test(password.value)) {
    error.value = '密码需要 6–30 位，包含字母、数字和特殊符号。'
    return
  }
  if (password.value !== confirmation.value) { error.value = '两次输入的密码不一致。'; return }
  busy.value = true
  error.value = ''
  try {
    await member.signUp(username.value.trim(), email.value.trim(), password.value)
    notify('账号已创建，请登录。')
    await router.replace({ name: 'login' })
  } catch (requestError) {
    error.value = requestError.response?.data?.detail || '注册失败，请稍后重试。'
  } finally {
    busy.value = false
  }
}
</script>
