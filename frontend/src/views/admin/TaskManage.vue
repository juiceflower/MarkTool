<template>
    <div class="workspace-page">
        <header class="workspace-heading task-heading">
            <div>
                <h1>标注任务</h1>
                <p>管理单图评分、成对偏好比较及多人质检复标任务</p>
            </div>
            <v-btn prepend-icon="mdi-plus" color="primary" rounded="lg" class="primary-cta" @click="goToCreateTask">创建任务</v-btn>
        </header>

        <section class="task-catalog" aria-label="任务列表">
            <div class="workspace-panel catalog-toolbar">
                <span class="result-count">{{ loading ? '正在加载任务' : totalTasks + ' 个任务' }}</span>
                <div class="catalog-controls">
                    <v-text-field v-model="searchParams.name" class="task-search"
                        aria-label="搜索任务名称" placeholder="搜索任务名称" density="compact" variant="outlined"
                        prepend-inner-icon="mdi-magnify" hide-details clearable
                        @update:model-value="scheduleSearch" @click:clear="clearSearch" @keyup.enter="searchTasks" />
                    <v-btn prepend-icon="mdi-tune-variant" :color="activeFilterCount ? 'primary' : undefined"
                        :variant="activeFilterCount ? 'tonal' : 'outlined'" rounded="lg" @click="showFilterDialog = true">
                        筛选{{ activeFilterCount ? ` (${activeFilterCount})` : '' }}
                    </v-btn>
                    <div class="view-switch" role="group" aria-label="显示方式">
                        <v-btn icon="mdi-view-grid-outline" size="small" variant="text" aria-label="卡片视图"
                            :aria-pressed="isShowTypeCard" @click="isShowTypeCard = true" />
                        <v-btn icon="mdi-format-list-bulleted" size="small" variant="text" aria-label="列表视图"
                            :aria-pressed="!isShowTypeCard" @click="isShowTypeCard = false" />
                    </div>
                </div>
            </div>
            <v-progress-linear v-if="loading" indeterminate color="primary" />
            <div v-else-if="!tasks.length" class="workspace-panel workspace-empty">暂无匹配的任务</div>
            <div v-else-if="isShowTypeCard" class="task-grid">
                <TaskCard v-for="task in tasks" :key="task.id" :task-data="task"
                    @view-detail="viewTaskDetail" @edit-task="editTask"
                    @assign-images="assignImages" @assign-annotators="assignAnnotators" />
            </div>
            <TaskList v-else :task-data="tasks" @view-detail="viewTaskDetail" @edit-task="editTask"
                @assign-images="assignImages" @assign-annotators="assignAnnotators" />
            <v-pagination v-if="totalPages > 1" v-model="currentPage" :length="totalPages"
                :total-visible="5" @update:model-value="loadTasks" />
        </section>

        <v-dialog v-model="showFilterDialog" max-width="460">
            <v-card class="workspace-panel">
                <v-card-title class="filter-title">
                    筛选任务
                    <v-btn icon="mdi-close" variant="text" size="small" aria-label="关闭筛选"
                        @click="showFilterDialog = false" />
                </v-card-title>
                <v-card-text class="filter-fields">
                    <v-select v-model="searchParams.dataset_id" :items="datasets" item-title="name" item-value="id"
                        label="数据集" clearable variant="outlined" hide-details />
                    <v-select v-model="searchParams.category_id" :items="categories" item-title="name" item-value="id"
                        label="分类" clearable variant="outlined" hide-details />
                    <v-select v-model="searchParams.status" :items="statusOptions" item-title="text" item-value="value"
                        label="状态" clearable variant="outlined" hide-details />
                </v-card-text>
                <v-card-actions class="px-6 pb-4">
                    <v-btn @click="resetFilters">重置</v-btn>
                    <v-spacer />
                    <v-btn color="primary" variant="flat" @click="applyFilters">应用</v-btn>
                </v-card-actions>
            </v-card>
        </v-dialog>

        <v-snackbar v-model="errorSnackbar" color="error" :timeout="5000">
            {{ errorMessage }}
            <template #actions>
                <v-btn variant="text" @click="errorSnackbar = false">关闭</v-btn>
            </template>
        </v-snackbar>
    </div>
</template>

<script>
import TaskCard from './components/TaskCard.vue'
import TaskList from './components/TaskList.vue'
import { useAdminStore } from '@/stores/admin.js'

export default {
    name: 'TaskManage',
    components: {
        TaskCard,
        TaskList,
    },
    data() {
        return {
            loading: false,
            isShowTypeCard: true,
            showFilterDialog: false,
            errorSnackbar: false,
            errorMessage: '',
            
            // 图片展示相关
            showImageDialog: false,
            loadingImages: false,
            currentTaskImages: [],
            currentTaskInfo: null,
            
            // 任务数据
            tasks: [],
            totalTasks: 0,
            totalPages: 0,
            currentPage: 1,
            pageSize: 12,
            
            // 搜索参数
            searchTimer: null,
            searchParams: {
                name: '',
                dataset_id: null,
                category_id: null,
                status: null
            },
            
            // 过滤选项
            datasets: [],
            categories: [],
            statusOptions: [
                { text: '未分配', value: 'PENDING' },
                { text: '已准备', value: 'READY' },
                { text: '进行中', value: 'ONGOING' },
                { text: '已完成', value: 'COMPLETED' },
                { text: '已审核', value: 'REVIEWED' }
            ]
        }
    },
    computed: {
        activeFilterCount() {
            return [this.searchParams.dataset_id, this.searchParams.category_id, this.searchParams.status].filter(Boolean).length
        },
    },
    mounted() {
        this.loadInitialData()
    },
    beforeRouteEnter(to, from, next) {
        next(vm => {
            // 如果是从任务分配页面返回，刷新任务列表
            if (from && from.name === 'taskAssignment') {
                vm.loadTasks()
            }
        })
    },
    watch: {
        '$route'(to, from) {
            // 当从任务分配页面返回时，刷新任务列表
            if (from && from.name === 'taskAssignment' && to.name === 'taskManage') {
                this.loadTasks()
            }
        }
    },
    beforeUnmount() {
        window.clearTimeout(this.searchTimer)
    },
    methods: {
        // 加载初始数据
        async loadInitialData() {
            await Promise.all([
                this.loadDatasets(),
                this.loadCategories(),
                this.loadTasks()
            ])
        },

        // 加载任务列表
        loadTasks() {
            this.loading = true
            const adminStore = useAdminStore()
            
            const params = {
                page_size: this.pageSize,
                page: this.currentPage,
                ...this.searchParams
            }
            
            // 移除空值
            Object.keys(params).forEach(key => {
                if (params[key] === null || params[key] === '') {
                    delete params[key]
                }
            })

            adminStore.getAnnotationTaskList(
                params,
                (data) => {
                    this.tasks = data.results || []
                    this.totalTasks = data.count || 0
                    this.totalPages = Math.ceil(this.totalTasks / this.pageSize)
                    this.loading = false
                },
                (error) => {
                    console.error('加载任务列表失败:', error)
                    this.showError('加载任务列表失败，请重试')
                    this.loading = false
                }
            )
        },

        // 加载数据集
        loadDatasets() {
            const adminStore = useAdminStore()
            adminStore.getDatasets(
                (data) => {
                    this.datasets = data.results || data
                },
                (error) => {
                    console.error('加载数据集失败:', error)
                }
            )
        },

        // 加载分类
        loadCategories() {
            const adminStore = useAdminStore()
            adminStore.getCategories(
                (data) => {
                    this.categories = data.results || data
                },
                (error) => {
                    console.error('加载分类失败:', error)
                }
            )
        },

        // 前往创建任务页面
        goToCreateTask() {
            this.$router.push({ name: 'createTask' })
        },

        // 查看任务详情
        viewTaskDetail(task) {
            // 将任务数据存储到store中
            const adminStore = useAdminStore()
            adminStore.setCurrentTaskData(task)
            
            this.$router.push({
                name: 'taskProgress',
                params: { 
                    id: task.id
                }
            })
        },

        // 编辑任务
        editTask(task) {
            // 将任务数据存储到store中
            const adminStore = useAdminStore()
            adminStore.setCurrentTaskData(task)
            
            // 导航到任务配置页面，只传递任务ID
            this.$router.push({
                name: 'taskConfig',
                params: { 
                    id: task.id
                }
            })
        },

        // 分配图片
        assignImages(task) {
            // 将任务数据存储到store中
            const adminStore = useAdminStore()
            adminStore.setCurrentTaskData(task)
            
            // 导航到任务分配页面，只传递任务ID
            this.$router.push({
                name: 'taskAssignment',
                params: { 
                    id: task.id
                }
            })
        },

        // 分配标注者
        assignAnnotators(task) {
            // 将任务数据存储到store中
            const adminStore = useAdminStore()
            adminStore.setCurrentTaskData(task)
            
            // 导航到任务分配页面，指定默认显示标注者分配页面
            this.$router.push({
                name: 'taskAssignment',
                params: { 
                    id: task.id
                },
                query: {
                    tab: 'annotators'
                }
            })
        },

        // 查看任务图片
        viewTaskImages(task) {
            this.currentTaskInfo = task
            this.showImageDialog = true
            this.loadTaskImages(task.id)
        },

        // 加载任务图片
        loadTaskImages(taskId) {
            this.loadingImages = true
            this.currentTaskImages = []
            const adminStore = useAdminStore()
            
            adminStore.getTaskImages(
                taskId,
                (data) => {
                    this.currentTaskImages = data.results || []
                    this.loadingImages = false
                },
                (error) => {
                    console.error('加载任务图片失败:', error)
                    this.showError('加载任务图片失败，请重试')
                    this.loadingImages = false
                }
            )
        },

        scheduleSearch() {
            window.clearTimeout(this.searchTimer)
            this.searchTimer = window.setTimeout(() => {
                this.searchTasks()
            }, 250)
        },

        searchTasks() {
            window.clearTimeout(this.searchTimer)
            this.currentPage = 1
            this.loadTasks()
        },

        clearSearch() {
            this.searchParams.name = ''
            this.searchTasks()
        },

        // 应用过滤条件
        applyFilters() {
            this.currentPage = 1
            this.loadTasks()
            this.showFilterDialog = false
        },

        // 重置过滤条件
        resetFilters() {
            this.searchParams = {
                name: '',
                dataset_id: null,
                category_id: null,
                status: null
            }
            this.currentPage = 1
            this.loadTasks()
            this.showFilterDialog = false
        },

        // 显示错误信息
        showError(message) {
            this.errorMessage = message
            this.errorSnackbar = true
        },

        // 显示成功信息
        showSuccess(message) {
            // 可以添加成功提示的snackbar
            console.log('Success:', message)
        }
    }
}
</script>

<style scoped>
.task-heading { align-items: center; }
.primary-cta { box-shadow: 0 6px 16px -6px rgba(37, 83, 184, 0.45); }
.task-catalog { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--workspace-gap); }
.catalog-toolbar, .catalog-controls, .view-switch { display: flex; align-items: center; gap: 8px; }
.catalog-toolbar { background: white; justify-content: space-between; flex-wrap: wrap; padding: 12px; }
.catalog-controls { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; flex: 0 1 454px; min-width: 0; }
.result-count { color: var(--workspace-muted); font-weight: 600; padding-inline: 5px; }
.task-search { min-width: 0; }
.view-switch { gap: 2px; padding: 2px; border-radius: 8px; background: #f2f5fa; }
.view-switch [aria-pressed="true"] { background: white; color: var(--workspace-accent); box-shadow: 0 1px 4px #24375624; }
.task-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 282px), 1fr)); gap: var(--workspace-gap); }
.catalog-toolbar :deep(.v-btn--variant-outlined) { border-color: var(--workspace-border); }
.filter-title { display: flex; align-items: center; justify-content: space-between; }
.filter-fields { display: grid; gap: 14px; }
@media (max-width: 540px) {
  .catalog-controls { flex-basis: 100%; grid-template-columns: auto 1fr; }
  .task-search { grid-column: 1 / -1; }
  .view-switch { margin-inline-start: auto; }
}
</style>
