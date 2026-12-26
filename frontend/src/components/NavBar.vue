<template>
  <v-app-bar :height="62" elevation="0" class="workspace-bar">
    <div class="bar-inner">
      <router-link class="brand" :to="home">
        <span class="brand-icon"><v-icon size="19">mdi-vector-square</v-icon></span>
        <span class="brand-text">MarkTool</span>
      </router-link>

      <nav v-if="items.length" class="desktop-links" aria-label="主导航">
        <v-btn v-for="item in items" :key="item.name" :to="target(item.name)" :prepend-icon="item.icon" variant="text"
          :class="{ 'current-link': isCurrent(item) }" :aria-current="isCurrent(item) ? 'page' : undefined">
          {{ item.label }}
        </v-btn>
      </nav>

      <div class="account">
        <v-menu v-if="member.is_auth">
          <template #activator="{ props }">
            <v-btn v-bind="props" variant="text" class="account-pill" aria-label="账号菜单">
              <span class="account-avatar">
                <v-icon size="16">{{ member.is_staff ? 'mdi-shield-account-outline' : 'mdi-account-outline' }}</v-icon>
              </span>
              <span class="account-role">{{ member.is_staff ? '管理员' : '标注者' }}</span>
              <v-icon size="16" class="ml-1 text-medium-emphasis">mdi-chevron-down</v-icon>
            </v-btn>
          </template>
          <v-list density="compact" rounded="lg" class="pa-1">
            <v-list-item rounded="md" prepend-icon="mdi-account-outline" :to="target('profile')" title="个人资料" />
            <v-list-item rounded="md" prepend-icon="mdi-logout" title="登出" :disabled="loggingOut" @click="logout" />
          </v-list>
        </v-menu>
        <v-btn v-else-if="route.name === 'login'" :to="{ name: 'sign-up' }" color="primary" variant="tonal" size="small" rounded="lg">
          注册账号
        </v-btn>
        <v-btn v-else :to="{ name: 'login' }" color="primary" variant="tonal" size="small" rounded="lg">
          登录
        </v-btn>
        <v-menu v-if="items.length">
          <template #activator="{ props }">
            <v-btn v-bind="props" class="mobile-menu" icon="mdi-menu" variant="text" aria-label="打开主导航" />
          </template>
          <v-list density="compact" rounded="lg" class="pa-1">
            <v-list-item v-for="item in items" :key="item.name" rounded="md" :to="target(item.name)"
              :title="item.label" :prepend-icon="item.icon" :active="isCurrent(item)" />
          </v-list>
        </v-menu>
      </div>
    </div>
  </v-app-bar>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMemberStore } from '@/stores/member'
import { confirmAction } from '@/utils/appFeedback'

const member = useMemberStore()
const router = useRouter()
const route = useRoute()
const loggingOut = ref(false)
const home = computed(() => ({ name: member.is_auth ? (member.is_staff ? 'taskManage' : 'task') : 'login' }))
const userItems = [{ name: 'task', label: '我的任务', icon: 'mdi-clipboard-text-outline', related: ['TaskPreview', 'LabelImage'] }]
const adminItems = [
  { name: 'taskManage', label: '标注任务', icon: 'mdi-clipboard-text-outline', related: ['createTask', 'taskWorkspace', 'taskDetail', 'taskConfig', 'taskProgress', 'taskAssignment', 'taskQuality', 'taskImageReview'] },
  { name: 'photoManage', label: '数据集', icon: 'mdi-database-outline', related: ['imageDetail', 'datasetExport'] },
  { name: 'userManage', label: '成员管理', icon: 'mdi-account-group-outline', related: ['annotator-stats'] },
]
const items = computed(() => member.is_auth ? (member.is_staff ? adminItems : userItems) : [])
function target(name) {
  return name === 'profile' ? { name, params: { user_id: member.id } } : { name }
}
function isCurrent(item) {
  return route.name === item.name || Boolean(item.related?.includes(route.name))
}
async function logout() {
  if (route.name === 'LabelImage' && !await confirmAction({
    title: '登出 MarkTool？',
    description: '如果当前有未保存的标注，请先取消并保存。',
    confirmLabel: '登出',
  })) return
  member.logout(localStorage.getItem('refresh_token'), () => router.replace({ name: 'login' }))
}
</script>

<style scoped>
.workspace-bar {
  background: rgba(255, 255, 255, 0.88) !important;
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--workspace-border);
}

.bar-inner {
  display: flex;
  align-items: center;
  margin-inline: auto;
  width: min(100%, var(--workspace-width));
  padding-inline: var(--workspace-gutter);
  gap: clamp(10px, 2vw, 28px);
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: var(--workspace-ink);
  font-size: 1.08rem;
  font-weight: 750;
  letter-spacing: -0.02em;
  text-decoration: none;
  flex: none;
}

.brand-icon {
  display: grid;
  width: 34px;
  height: 34px;
  place-items: center;
  background: linear-gradient(135deg, #2b5bd7, #1c3d94);
  color: white;
  border-radius: 10px;
  box-shadow: 0 4px 12px rgba(37, 83, 184, 0.28);
}

.desktop-links, .account {
  display: flex;
  align-items: center;
  gap: 4px;
}

.desktop-links .v-btn {
  color: var(--workspace-muted);
  border-radius: 10px;
  letter-spacing: 0;
  font-weight: 600;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.desktop-links .v-btn:hover {
  color: var(--workspace-ink);
  background: rgba(15, 23, 42, 0.04);
}

.desktop-links .current-link {
  color: var(--workspace-accent);
  background: var(--workspace-accent-soft);
}

.account {
  margin-inline-start: auto;
  flex: none;
}

.account-pill {
  height: 36px !important;
  padding-inline: 8px 10px !important;
  border-radius: 999px !important;
  border: 1px solid var(--workspace-border);
  background: #ffffff;
  color: var(--workspace-ink);
}

.account-pill:hover {
  border-color: var(--workspace-border-strong);
  background: #f8faff;
}

.account-avatar {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--workspace-accent-soft);
  color: var(--workspace-accent);
  margin-inline-end: 7px;
}

.account-role {
  font-size: 0.84rem;
  font-weight: 600;
}

.mobile-menu { display: none; }

@media (max-width: 950px) {
  .desktop-links .v-btn { padding-inline: 8px; font-size: 0.8125rem; }
  .desktop-links :deep(.v-btn__prepend) { display: none; }
}

@media (max-width: 730px) {
  .desktop-links { display: none; }
  .mobile-menu { display: inline-flex; }
}
</style>
