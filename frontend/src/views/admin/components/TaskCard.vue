<template>
  <article class="workspace-panel task-card">
    <div class="card-top">
      <span class="sample-badge" :class="{ 'sample-badge--pair': taskData.sample_type === 'PAIR' }">
        <v-icon size="15">{{ taskData.sample_type === 'PAIR' ? 'mdi-compare-horizontal' : 'mdi-image-outline' }}</v-icon>
        {{ taskData.sample_type === 'PAIR' ? '成对偏好' : '单图标注' }}
      </span>
      <v-chip :color="getStatusColor(taskData.status)" size="small" variant="tonal" class="status-chip">
        {{ getStatusShortText(taskData.status) }}
      </v-chip>
    </div>

    <h2>{{ taskData.name }}</h2>
    <p v-if="taskData.description" class="task-description" :title="taskData.description">{{ taskData.description }}</p>

    <div v-if="taskData.dataset?.name || taskData.category?.name" class="task-context">
      <span v-if="taskData.dataset?.name" class="context-pill">
        <v-icon size="14">mdi-database-outline</v-icon>
        {{ taskData.dataset.name }}
      </span>
      <span v-if="taskData.category?.name" class="context-pill">
        <v-icon size="14">mdi-tag-outline</v-icon>
        {{ taskData.category.name }}
      </span>
    </div>

    <footer class="card-footer">
      <div class="task-counts">
        <span><v-icon size="14">mdi-layers-outline</v-icon>{{ taskData.image_count || 0 }} 样本</span>
        <span><v-icon size="14">mdi-account-outline</v-icon>{{ taskData.annotator_count || 0 }} 人</span>
        <span v-if="taskData.batch_config?.gold_per_user">
          <v-icon size="14">mdi-shield-star-outline</v-icon>黄金 {{ taskData.batch_config.gold_per_user }}
        </span>
      </div>
      <div class="card-actions">
        <v-btn color="primary" variant="tonal" size="small" rounded="lg" append-icon="mdi-arrow-right"
          @click="$emit('view-detail', taskData)">{{ primaryActionLabel }}</v-btn>
        <v-menu>
          <template #activator="{ props }">
            <v-btn v-bind="props" icon="mdi-dots-horizontal" variant="text" size="small"
              :aria-label="'操作：' + taskData.name" />
          </template>
          <v-list density="compact" rounded="lg" class="pa-1">
            <v-list-item rounded="md" prepend-icon="mdi-package-variant-closed-check" title="分包与派发"
              @click="$emit('open-tab', { task: taskData, tab: 'dispatch' })" />
            <v-list-item rounded="md" prepend-icon="mdi-progress-check" title="进度与样本"
              @click="$emit('open-tab', { task: taskData, tab: 'progress' })" />
            <v-list-item v-if="!taskData.parent_task_id" rounded="md" prepend-icon="mdi-shield-check-outline" title="质检与 AI 终审"
              @click="$emit('open-tab', { task: taskData, tab: 'quality' })" />
          </v-list>
        </v-menu>
      </div>
    </footer>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import { getStatusColor, getStatusShortText } from '@/utils/taskStatus'

const props = defineProps({ taskData: { type: Object, required: true } })
defineEmits(['view-detail', 'open-tab'])

const primaryActionLabel = computed(() => {
  const s = props.taskData.status
  if (s === 'PENDING' || s === 'READY') return '分包派发'
  if ((s === 'COMPLETED' || s === 'REVIEWED') && !props.taskData.parent_task_id) return '质检终审'
  return '查看进度'
})
</script>

<style scoped>
.task-card {
  min-width: 0;
  display: flex;
  flex-direction: column;
  padding: 18px;
  background: #ffffff;
  transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
}

.task-card:hover {
  transform: translateY(-2px);
  border-color: var(--workspace-border-strong);
  box-shadow: var(--workspace-shadow-hover) !important;
}

.card-top,
.card-footer,
.card-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sample-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--workspace-accent-soft);
  color: var(--workspace-accent);
  font-size: 0.76rem;
  font-weight: 650;
}

.sample-badge--pair {
  background: #eef6ff;
  color: #1d4ed8;
}

.status-chip {
  font-weight: 600;
}

.task-card h2 {
  color: var(--workspace-ink);
  font-size: 1.04rem;
  font-weight: 700;
  line-height: 1.4;
  margin-top: 13px;
  overflow-wrap: anywhere;
}

.task-description {
  color: var(--workspace-muted);
  margin-top: 6px;
  font-size: 0.855rem;
  line-height: 1.55;
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.task-context {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-block: 14px;
}

.context-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 7px;
  background: #f8fafc;
  border: 1px solid var(--workspace-border);
  font-size: 0.77rem;
  color: #475569;
  overflow-wrap: anywhere;
}

.card-footer {
  border-top: 1px solid var(--workspace-border);
  padding-top: 12px;
  margin-top: auto;
  flex-wrap: wrap;
}

.task-counts {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  color: var(--workspace-muted);
  font-size: 0.78rem;
  font-variant-numeric: tabular-nums;
}

.task-counts span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.card-actions {
  gap: 4px;
  margin-inline-start: auto;
}
</style>
