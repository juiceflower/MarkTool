<template>
  <div class="workspace-page task-workspace">
    <!-- 统一任务顶栏（消除原来 4 个页面来回跳转的割裂感） -->
    <header class="workspace-panel task-ws-header mb-5">
      <div class="ws-top-row">
        <div class="min-w-0">
          <div class="d-flex align-center flex-wrap ga-2 mb-1">
            <v-btn
              class="ml-n2"
              size="small"
              variant="text"
              prepend-icon="mdi-arrow-left"
              :to="{ name: 'taskManage' }"
            >
              标注任务
            </v-btn>
            <v-chip v-if="task" size="x-small" :color="getStatusColor(task.status)" variant="tonal">
              {{ getStatusText(task.status) }}
            </v-chip>
            <v-chip v-if="task?.sample_type" size="x-small" color="primary" variant="outlined">
              {{ task.sample_type === 'PAIR' ? '成对偏好' : '单图标注' }}
            </v-chip>
            <v-chip v-if="task?.round_number" size="x-small" color="indigo" variant="tonal">
              第 {{ task.round_number }} 轮复标
            </v-chip>
          </div>
          <h1 class="ws-title">{{ task?.name || '任务工作台' }}</h1>
          <p v-if="task" class="ws-meta">
            <span><v-icon size="14">mdi-database-outline</v-icon>{{ task.dataset?.name || '未绑定数据集' }}</span>
            <span><v-icon size="14">mdi-layers-outline</v-icon>{{ task.image_count || 0 }} 常规样本</span>
            <span><v-icon size="14">mdi-account-group-outline</v-icon>{{ task.annotator_count || 0 }} 位标注员</span>
            <span v-if="task.batch_config?.overlap">
              <v-icon size="14">mdi-content-copy</v-icon>重叠度 {{ task.batch_config.overlap }}
            </span>
            <span v-if="task.batch_config?.gold_per_user">
              <v-icon size="14">mdi-shield-star-outline</v-icon>暗埋黄金 {{ task.batch_config.gold_per_user }} 道/人
            </span>
          </p>
        </div>

        <div v-if="task?.parent_task_id" class="d-flex align-center">
          <v-btn
            color="primary"
            variant="tonal"
            size="small"
            prepend-icon="mdi-source-branch"
            :to="{ name: 'taskWorkspace', params: { id: task.parent_task_id }, query: { tab: 'quality' } }"
          >
            回到主任务质检
          </v-btn>
        </div>
      </div>

      <!-- 3 阶段生命周期标签栏 -->
      <div class="ws-tabs-bar">
        <v-tabs :model-value="activeTab" color="primary" density="comfortable" show-arrows @update:model-value="setTab">
          <v-tab value="dispatch" prepend-icon="mdi-package-variant-closed-check">
            1. 分包与派发
            <v-chip
              v-if="task && ['PENDING', 'READY'].includes(task.status)"
              size="x-small"
              color="warning"
              variant="flat"
              class="ml-2"
            >
              待派发
            </v-chip>
          </v-tab>
          <v-tab value="progress" prepend-icon="mdi-progress-check">
            2. 进度与样本
          </v-tab>
          <v-tab
            value="quality"
            prepend-icon="mdi-shield-check-outline"
            :disabled="Boolean(task?.parent_task_id)"
          >
            3. 质检与 AI 终审
          </v-tab>
        </v-tabs>
      </div>
    </header>

    <v-progress-linear v-if="loadingTask && !task" indeterminate color="primary" class="mb-4" />

    <!-- 动态渲染当前阶段面板 -->
    <TaskDispatchPanel
      v-if="activeTab === 'dispatch'"
      :task-id="taskId"
      @dispatched="handleDispatched"
      @switch-tab="setTab"
    />
    <TaskProgress
      v-else-if="activeTab === 'progress'"
      :embedded="true"
      @switch-tab="setTab"
    />
    <TaskQuality
      v-else-if="activeTab === 'quality'"
      :embedded="true"
    />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import axios from 'axios'
import { getStatusColor, getStatusText } from '@/utils/taskStatus'
import TaskDispatchPanel from './components/TaskDispatchPanel.vue'
import TaskProgress from './TaskProgress.vue'
import TaskQuality from './TaskQuality.vue'

const route = useRoute()
const router = useRouter()

const taskId = computed(() => route.params.id)
const task = ref(null)
const loadingTask = ref(false)
const activeTab = ref('progress')

const VALID_TABS = new Set(['dispatch', 'progress', 'quality'])

function defaultTabForStatus(status, isChildRound) {
  if (['PENDING', 'READY'].includes(status)) return 'dispatch'
  if (['COMPLETED', 'REVIEWED'].includes(status) && !isChildRound) return 'quality'
  return 'progress'
}

function setTab(tab) {
  if (!VALID_TABS.has(tab)) return
  activeTab.value = tab
  if (route.query.tab !== tab) {
    router.replace({ name: 'taskWorkspace', params: { id: taskId.value }, query: { ...route.query, tab } })
  }
}

async function loadTaskHeader() {
  if (!taskId.value) return
  loadingTask.value = true
  try {
    const { data } = await axios.get('/api/annotation/annotation-task/', { params: { task_id: taskId.value } })
    task.value = data
    const requested = route.query.tab
    if (requested && VALID_TABS.has(String(requested))) {
      activeTab.value = (String(requested) === 'quality' && data.parent_task_id) ? 'progress' : String(requested)
    } else {
      activeTab.value = defaultTabForStatus(data.status, Boolean(data.parent_task_id))
    }
  } finally {
    loadingTask.value = false
  }
}

function handleDispatched(updatedTask) {
  if (updatedTask) task.value = { ...task.value, ...updatedTask }
  setTab('progress')
}

watch(() => route.query.tab, val => {
  if (val && VALID_TABS.has(String(val))) {
    activeTab.value = String(val)
  }
})

watch(taskId, loadTaskHeader, { immediate: true })
</script>

<style scoped>
.task-ws-header {
  padding: 18px 22px 0;
  overflow: hidden;
}

.ws-top-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding-bottom: 14px;
}

.ws-title {
  font-size: 1.45rem;
  font-weight: 750;
  color: var(--workspace-ink);
  line-height: 1.3;
  letter-spacing: -0.02em;
}

.ws-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin-top: 8px;
  font-size: 0.82rem;
  color: var(--workspace-muted);
}

.ws-meta span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.ws-tabs-bar {
  margin-inline: -22px;
  padding-inline: 14px;
  border-top: 1px solid var(--workspace-border);
  background: #fafcff;
}
</style>
