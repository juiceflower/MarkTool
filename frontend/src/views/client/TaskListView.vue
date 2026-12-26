<template>
  <div class="workspace-page">
    <header class="workspace-heading">
      <div>
        <h1>我的任务</h1>
        <p>查看进行中的标注任务或回看历史提交记录</p>
      </div>
      <v-btn color="primary" variant="outlined" rounded="lg" prepend-icon="mdi-refresh" :loading="loading" @click="load">刷新</v-btn>
    </header>

    <v-skeleton-loader v-if="loading && !data" type="card" />
    <v-alert v-else-if="error" variant="tonal" type="error">{{ error }}</v-alert>
    <template v-else-if="data">
      <section aria-labelledby="active-heading" class="mb-6">
        <h2 id="active-heading" class="text-subtitle-1 font-weight-bold mb-2">进行中的任务 · {{ activeTasks.length }}</h2>
        <div v-if="activeTasks.length" class="active-grid">
          <v-card v-for="assignment in activeTasks" :key="assignment.id" flat class="workspace-panel active-task">
            <div class="active-task-info">
              <v-chip size="small" color="primary" variant="tonal">{{ sampleType(assignment) }}</v-chip>
              <h3>{{ assignment.task.name }}</h3>
              <p v-if="assignment.task.description" class="text-body-2">{{ assignment.task.description }}</p>
              <div class="d-flex flex-wrap ga-3 text-caption text-medium-emphasis mt-2">
                <span v-if="assignment.task.dataset?.name">{{ assignment.task.dataset.name }}</span>
                <span v-if="assignment.task.category?.name">{{ assignment.task.category.name }}</span>
                <span>{{ formatDate(assignment.assigned_at) }}</span>
              </div>
            </div>
            <v-btn :to="{ name: 'TaskPreview', params: { userTaskId: assignment.id } }"
              color="primary" append-icon="mdi-arrow-right">打开任务</v-btn>
          </v-card>
        </div>
        <v-card v-else flat class="workspace-panel pa-5 text-medium-emphasis">暂无进行中的任务。</v-card>
      </section>

      <section aria-labelledby="history-heading">
        <div class="workspace-heading history-heading">
          <h2 id="history-heading" class="text-subtitle-1 font-weight-bold">历史任务</h2>
          <v-text-field v-if="history.length" v-model="search" label="搜索历史任务" prepend-inner-icon="mdi-magnify"
            density="compact" variant="outlined" clearable hide-details />
        </div>
        <v-card flat class="workspace-panel">
          <v-data-table :headers="historyHeaders" :items="history" :search="search ?? ''" :items-per-page="10"
            no-data-text="暂无历史任务" no-results-text="没有匹配的任务">
            <template #item.task.name="{ item }">
              <div class="py-2">
                <strong>{{ item.task.name }}</strong>
                <p v-if="item.task.description" class="text-caption text-medium-emphasis">{{ item.task.description }}</p>
              </div>
            </template>
            <template #item.task.dataset.name="{ item }">{{ item.task.dataset?.name || '—' }}</template>
            <template #item.task.category.name="{ item }">{{ item.task.category?.name || '—' }}</template>
            <template #item.status="{ item }">
              <v-chip size="small" :color="getStatusColor(item.status)" variant="tonal">{{ getStatusShortText(item.status) }}</v-chip>
            </template>
            <template #item.assigned_at="{ item }">{{ formatDate(item.assigned_at) }}</template>
            <template #item.actions="{ item }">
              <v-btn
                :to="{ name: 'TaskPreview', params: { userTaskId: item.id } }"
                size="small"
                variant="tonal"
                color="primary"
                prepend-icon="mdi-eye-outline"
              >
                查看记录
              </v-btn>
            </template>
          </v-data-table>
        </v-card>
      </section>

      <v-expansion-panels v-if="profile" flat class="mt-5 profile-accordion">
        <v-expansion-panel class="workspace-panel">
          <v-expansion-panel-title class="font-weight-bold">标注者资料</v-expansion-panel-title>
          <v-expansion-panel-text>
            <div class="profile-stats-row text-body-2">
              <span>已完成标注 <strong>{{ profile.completed_tasks ?? 0 }}</strong></span>
              <span>超时任务 <strong>{{ profile.timeout_tasks ?? 0 }}</strong></span>
              <span>审核未通过图片 <strong>{{ profile.failed_photos ?? 0 }}</strong></span>
            </div>
            <div v-if="profile.datasets?.length" class="mt-2 text-body-2">
              负责数据集：{{ profile.datasets.map(item => item.name).join('、') }}
            </div>
            <div v-if="profile.categories?.length" class="mt-2 text-body-2">
              负责分类：{{ profile.categories.map(item => item.name).join('、') }}
            </div>
          </v-expansion-panel-text>
        </v-expansion-panel>
      </v-expansion-panels>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useMemberStore } from '@/stores/member'
import { getStatusShortText, getStatusColor, canStartLabeling } from '@/utils/taskStatus'

const member = useMemberStore()
const data = ref(null)
const profile = ref(null)
const loading = ref(true)
const error = ref('')
const search = ref('')
const activeTasks = computed(() => (data.value?.tasks ?? []).filter(item => canStartLabeling(item.status)))
const history = computed(() => (data.value?.tasks ?? []).filter(item => !canStartLabeling(item.status)))
const historyHeaders = [
  { key: 'task.name', title: '任务名称', minWidth: '220px' },
  { key: 'task.dataset.name', title: '数据集', minWidth: '150px' },
  { key: 'task.category.name', title: '分类', minWidth: '100px' },
  { key: 'assigned_at', title: '分配时间', minWidth: '150px' },
  { key: 'status', title: '状态', minWidth: '96px' },
  { key: 'actions', title: '操作', sortable: false, minWidth: '116px' },
]
const sampleType = item => item.task.sample_type === 'PAIR' ? '成对偏好' : '单图标注'
const dateFormat = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })
const formatDate = value => value ? dateFormat.format(new Date(value)) : '—'

function load() {
  loading.value = true
  error.value = ''
  member.getUserTaskSelf(result => {
    data.value = result
    loading.value = false
  }, requestError => {
    error.value = requestError?.response?.data?.detail || '无法加载任务，请刷新重试。'
    loading.value = false
  })
}
onMounted(() => {
  load()
  member.getAnnotatorProfile(result => { profile.value = result })
})
</script>

<style scoped>
.active-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 310px), 1fr)); gap: var(--workspace-gap); }
.active-task { padding: clamp(14px, 2vw, 20px); display: grid; grid-template-rows: 1fr auto; justify-items: start; gap: 14px; }
.active-task-info { min-width: 0; overflow-wrap: anywhere; }
.active-task h3 { font-size: 1.15rem; font-weight: 700; margin-block: 6px; overflow-wrap: anywhere; }
.history-heading { margin-bottom: 8px; align-items: center; }
.history-heading .v-text-field { max-width: min(100%, 250px); }
.profile-stats-row { display: flex; flex-wrap: wrap; gap: 12px 24px; color: var(--workspace-ink); }
</style>
