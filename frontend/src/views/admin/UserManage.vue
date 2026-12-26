<template>
  <div class="workspace-page members-page">
    <header class="workspace-heading align-center">
      <div>
        <h1>成员管理</h1>
        <p>统一管理管理员与标注者账号、工作负载统计及负责的数据集权限</p>
      </div>
      <v-btn prepend-icon="mdi-refresh" color="primary" variant="outlined" rounded="lg" :loading="loading" @click="loadAll">
        刷新
      </v-btn>
    </header>

    <!-- 4 张概览 KPI 卡片 -->
    <v-row class="mb-5">
      <v-col cols="6" md="3">
        <v-card flat class="workspace-panel kpi-card">
          <div class="kpi-body">
            <span class="kpi-icon kpi-icon--primary"><v-icon size="20">mdi-account-group-outline</v-icon></span>
            <div>
              <div class="kpi-val">{{ filteredMembers.length }}</div>
              <div class="kpi-label">总成员数</div>
            </div>
          </div>
        </v-card>
      </v-col>
      <v-col cols="6" md="3">
        <v-card flat class="workspace-panel kpi-card">
          <div class="kpi-body">
            <span class="kpi-icon kpi-icon--success"><v-icon size="20">mdi-clipboard-play-outline</v-icon></span>
            <div>
              <div class="kpi-val">{{ activeAnnotatorCount }}</div>
              <div class="kpi-label">在标成员</div>
            </div>
          </div>
        </v-card>
      </v-col>
      <v-col cols="6" md="3">
        <v-card flat class="workspace-panel kpi-card">
          <div class="kpi-body">
            <span class="kpi-icon kpi-icon--info"><v-icon size="20">mdi-check-decagram-outline</v-icon></span>
            <div>
              <div class="kpi-val">{{ totalCompletedSamples }}</div>
              <div class="kpi-label">累计完成样本</div>
            </div>
          </div>
        </v-card>
      </v-col>
      <v-col cols="6" md="3">
        <v-card flat class="workspace-panel kpi-card">
          <div class="kpi-body">
            <span class="kpi-icon kpi-icon--warning"><v-icon size="20">mdi-shield-account-outline</v-icon></span>
            <div>
              <div class="kpi-val">{{ staffCount }}</div>
              <div class="kpi-label">管理员人数</div>
            </div>
          </div>
        </v-card>
      </v-col>
    </v-row>

    <!-- 筛选栏 -->
    <div class="workspace-panel filter-bar mb-5">
      <v-text-field
        v-model="search"
        placeholder="搜索用户名或邮箱"
        prepend-inner-icon="mdi-magnify"
        variant="outlined"
        density="compact"
        clearable
        hide-details
        class="filter-search"
      />
      <v-select
        v-model="roleFilter"
        :items="roleOptions"
        label="身份"
        variant="outlined"
        density="compact"
        hide-details
        class="filter-select"
      />
      <v-select
        v-model="taskStatusFilter"
        :items="taskStatusOptions"
        label="任务负载"
        variant="outlined"
        density="compact"
        clearable
        hide-details
        class="filter-select"
      />
      <v-select
        v-model="datasetFilter"
        :items="datasets"
        item-title="name"
        item-value="id"
        label="负责数据集"
        variant="outlined"
        density="compact"
        clearable
        hide-details
        class="filter-select"
      />
    </div>

    <!-- 成员总表 -->
    <v-card flat class="workspace-panel members-table-card">
      <v-data-table
        :headers="headers"
        :items="filteredMembers"
        :loading="loading"
        :items-per-page="12"
        hover
        item-value="id"
        no-data-text="暂无匹配的成员"
        loading-text="正在加载成员数据..."
      >
        <template #item.username="{ item }">
          <div class="user-cell py-2">
            <v-avatar size="36" :color="item.is_staff ? 'warning' : 'primary'" variant="tonal">
              <span class="avatar-letter">{{ (item.username || '?').slice(0, 1).toUpperCase() }}</span>
            </v-avatar>
            <div class="min-w-0">
              <div class="font-weight-bold text-body-2">{{ item.username }}</div>
              <div class="text-caption text-medium-emphasis">{{ item.email || `ID #${item.id}` }}</div>
            </div>
          </div>
        </template>

        <template #item.is_staff="{ item }">
          <v-chip
            :color="item.is_staff ? 'warning' : 'primary'"
            variant="tonal"
            size="small"
            class="clickable-chip"
            @click="handleRoleChange(item)"
          >
            <v-icon size="14" class="mr-1">
              {{ item.is_staff ? 'mdi-shield-crown-outline' : 'mdi-account-outline' }}
            </v-icon>
            {{ item.is_staff ? '管理员' : '标注者' }}
          </v-chip>
        </template>

        <template #item.status="{ item }">
          <v-chip
            :color="item.status ? 'success' : 'error'"
            variant="tonal"
            size="small"
            class="clickable-chip"
            @click="handleStatusChange(item)"
          >
            <v-icon size="14" class="mr-1">
              {{ item.status ? 'mdi-check-circle-outline' : 'mdi-close-circle-outline' }}
            </v-icon>
            {{ item.status ? '活跃' : '禁用' }}
          </v-chip>
        </template>

        <template #item.has_task="{ item }">
          <span v-if="item.is_staff" class="text-caption text-medium-emphasis">—</span>
          <v-chip v-else :color="item.has_task ? 'info' : 'secondary'" variant="tonal" size="small">
            {{ item.has_task ? '进行中' : '空闲' }}
          </v-chip>
        </template>

        <template #item.completed_samples="{ item }">
          <span v-if="item.is_staff" class="text-caption text-medium-emphasis">—</span>
          <div v-else class="d-flex align-center ga-2">
            <strong class="tabular-num">{{ item.submitted_samples }}</strong>
            <span v-if="item.timeout_tasks" class="text-caption text-warning">超时 {{ item.timeout_tasks }}</span>
          </div>
        </template>

        <template #item.datasets="{ item }">
          <span v-if="item.is_staff" class="text-caption text-medium-emphasis">全部权限</span>
          <div v-else class="d-flex flex-wrap align-center ga-1 py-1">
            <v-chip
              v-for="ds in item.datasets"
              :key="ds.id"
              size="x-small"
              color="primary"
              variant="outlined"
            >
              {{ ds.name }}
            </v-chip>
            <span v-if="!item.datasets?.length" class="text-caption text-medium-emphasis">未分配</span>
          </div>
        </template>

        <template #item.actions="{ item }">
          <div class="d-flex align-center ga-1">
            <v-btn
              v-if="!item.is_staff"
              icon="mdi-database-edit-outline"
              size="small"
              variant="tonal"
              color="primary"
              aria-label="分配负责数据集"
              title="分配负责数据集"
              @click="openDatasetModal(item)"
            />
            <v-btn
              icon="mdi-account-details-outline"
              size="small"
              variant="text"
              color="secondary"
              aria-label="查看用户资料"
              title="查看用户资料"
              @click="router.push({ name: 'profile', params: { user_id: item.id } })"
            />
          </div>
        </template>
      </v-data-table>
    </v-card>

    <!-- 分配数据集弹窗 -->
    <v-dialog v-model="datasetDialog" max-width="480">
      <v-card v-if="editingMember" rounded="lg">
        <v-card-title class="dialog-title">
          配置负责数据集 · {{ editingMember.username }}
        </v-card-title>
        <v-card-text class="pt-4">
          <p class="text-body-2 text-medium-emphasis mb-3">
            勾选该标注者可以承接任务的数据集：
          </p>
          <div class="d-grid ga-1">
            <v-checkbox
              v-for="ds in datasets"
              :key="ds.id"
              v-model="selectedDatasetIds"
              :label="ds.name"
              :value="ds.id"
              color="primary"
              density="compact"
              hide-details
            />
          </div>
        </v-card-text>
        <v-card-actions class="px-5 pb-4">
          <v-spacer />
          <v-btn variant="text" :disabled="savingDatasets" @click="datasetDialog = false">取消</v-btn>
          <v-btn color="primary" variant="flat" :loading="savingDatasets" @click="saveMemberDatasets">
            保存权限
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import { useAdminStore } from '@/stores/admin'
import { confirmAction, notify } from '@/utils/appFeedback'

const router = useRouter()
const adminStore = useAdminStore()

const loading = ref(false)
const members = ref([])
const datasets = ref([])

const search = ref('')
const roleFilter = ref('all')
const taskStatusFilter = ref(null)
const datasetFilter = ref(null)

const roleOptions = [
  { title: '全部身份', value: 'all' },
  { title: '仅标注者', value: 'annotator' },
  { title: '仅管理员', value: 'staff' },
]

const taskStatusOptions = [
  { title: '有进行中任务', value: true },
  { title: '当前空闲', value: false },
]

const headers = [
  { key: 'username', title: '成员', minWidth: '210px' },
  { key: 'is_staff', title: '身份', minWidth: '108px' },
  { key: 'status', title: '账号状态', minWidth: '104px' },
  { key: 'has_task', title: '任务负载', minWidth: '104px' },
  { key: 'completed_samples', title: '已完成样本', minWidth: '116px' },
  { key: 'datasets', title: '负责数据集', sortable: false, minWidth: '180px' },
  { key: 'actions', title: '操作', sortable: false, minWidth: '104px' },
]

const filteredMembers = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  return members.value.filter((item) => {
    if (q && !item.username.toLowerCase().includes(q) && !(item.email || '').toLowerCase().includes(q)) {
      return false
    }
    if (roleFilter.value === 'annotator' && item.is_staff) return false
    if (roleFilter.value === 'staff' && !item.is_staff) return false
    if (taskStatusFilter.value !== null && (item.is_staff || item.has_task !== taskStatusFilter.value)) {
      return false
    }
    if (datasetFilter.value && !(item.datasets || []).some(ds => ds.id === datasetFilter.value)) {
      return false
    }
    return true
  })
})

const activeAnnotatorCount = computed(() => filteredMembers.value.filter(m => !m.is_staff && m.has_task).length)
const totalCompletedSamples = computed(() => filteredMembers.value.reduce((acc, m) => acc + (m.submitted_samples || 0), 0))
const staffCount = computed(() => filteredMembers.value.filter(m => m.is_staff).length)

// Dataset assignment modal
const datasetDialog = ref(false)
const editingMember = ref(null)
const selectedDatasetIds = ref([])
const savingDatasets = ref(false)

async function loadAll() {
  loading.value = true
  try {
    const [membersRes, datasetsRes] = await Promise.all([
      axios.get('/api/annotation/annotator-profile/', { params: { batch: 1, include_staff: 1 } }),
      axios.get('/api/image/image-dataset/'),
    ])
    members.value = membersRes.data?.results || []
    datasets.value = Array.isArray(datasetsRes.data) ? datasetsRes.data : (datasetsRes.data?.results || [])
  } catch {
    notify('加载成员数据失败，请稍后重试', 'error')
  } finally {
    loading.value = false
  }
}

function handleStatusChange(item) {
  adminStore.statusChange(item.id, (data) => {
    item.status = data.is_active
    notify(`已${data.is_active ? '启用' : '禁用'}账号 ${item.username}`)
  })
}

async function handleRoleChange(item) {
  const nextRole = item.is_staff ? '标注者' : '管理员'
  const ok = await confirmAction({
    title: '调整成员身份？',
    description: `将 ${item.username} 的身份切换为「${nextRole}」。`,
    confirmLabel: '确认调整',
  })
  if (!ok) return
  adminStore.changeUserRole(
    item.id,
    (data) => {
      item.is_staff = data.is_staff
      notify('成员身份已更新')
    },
    () => notify('身份变更失败，请重试', 'error'),
  )
}

function openDatasetModal(member) {
  editingMember.value = member
  selectedDatasetIds.value = (member.datasets || []).map(ds => ds.id)
  datasetDialog.value = true
}

async function saveMemberDatasets() {
  if (!editingMember.value) return
  savingDatasets.value = true
  try {
    const prevIds = new Set((editingMember.value.datasets || []).map(ds => ds.id))
    const nextIds = new Set(selectedDatasetIds.value)
    const toAdd = [...nextIds].filter(id => !prevIds.has(id))
    const toRemove = [...prevIds].filter(id => !nextIds.has(id))

    await Promise.all([
      ...toAdd.map(dataset_id => axios.post('/api/annotation/annotator-profile/', {
        user_id: editingMember.value.id, dataset_id,
      })),
      ...toRemove.map(dataset_id => axios.delete('/api/annotation/annotator-profile/', {
        data: { user_id: editingMember.value.id, dataset_id },
      })),
    ])
    datasetDialog.value = false
    notify('负责数据集已更新')
    await loadAll()
  } catch {
    notify('更新数据集权限失败', 'error')
  } finally {
    savingDatasets.value = false
  }
}

onMounted(loadAll)
</script>

<style scoped>
.kpi-card {
  height: 100%;
  transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}

.kpi-card:hover {
  transform: translateY(-1px);
  border-color: var(--workspace-border-strong);
  box-shadow: var(--workspace-shadow-hover) !important;
}

.kpi-body {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 18px;
}

.kpi-icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
}

.kpi-icon--primary { background: #eef3ff; color: #2553b8; }
.kpi-icon--success { background: #ecfdf3; color: #15803d; }
.kpi-icon--info { background: #eff6ff; color: #0284c7; }
.kpi-icon--warning { background: #fffbeb; color: #d97706; }

.kpi-val {
  font-size: clamp(1.35rem, 2.2vw, 1.75rem);
  font-weight: 750;
  line-height: 1.15;
  color: var(--workspace-ink);
  font-variant-numeric: tabular-nums;
}

.kpi-label {
  font-size: 0.82rem;
  color: var(--workspace-muted);
  margin-top: 2px;
}

.filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
}

.filter-search {
  flex: 1 1 240px;
}

.filter-select {
  flex: 0 1 180px;
  min-width: 140px;
}

.members-table-card {
  overflow: hidden;
}

.user-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.avatar-letter {
  font-size: 0.88rem;
  font-weight: 700;
}

.clickable-chip {
  cursor: pointer;
  font-weight: 600;
}

.tabular-num {
  font-variant-numeric: tabular-nums;
}

.dialog-title {
  font-size: 1.05rem;
  font-weight: 700;
  padding: 16px 20px;
  border-bottom: 1px solid var(--workspace-border);
}
</style>
