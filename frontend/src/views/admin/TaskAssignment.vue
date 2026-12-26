<template>
    <div class="workspace-page assignment-page">
            <div class="assignment-container">
            <!-- 页面标题 -->
            <header class="workspace-heading align-center">
                <v-btn
                    icon="mdi-arrow-left"
                    variant="text"
                    @click="goBack"
                    aria-label="返回标注任务"
                ></v-btn>
                <h1>任务分配</h1>
                <v-spacer></v-spacer>
                <v-chip
                    :color="getStatusColor(taskInfo.status)"
                    size="large"
                    variant="flat"
                >
                    {{ getStatusText(taskInfo.status) }}
                </v-chip>
            </header>

            <!-- 任务基本信息 -->
            <v-card class="mb-5 workspace-panel" flat>
                <v-card-title class="assignment-title">
                    <v-icon class="mr-2">mdi-information</v-icon>
                    任务信息
                </v-card-title>
                <v-card-text class="pa-6">
                    <v-row>
                        <v-col cols="12" md="4">
                            <div class="info-item">
                                <strong>任务名称：</strong>
                                <span>{{ taskInfo.name }}</span>
                            </div>
                        </v-col>
                        <v-col cols="12" md="4">
                            <div class="info-item">
                                <strong>数据集：</strong>
                                <span>{{ taskInfo.dataset?.name || '未设置' }}</span>
                            </div>
                        </v-col>
                        <v-col cols="12" md="4">
                            <div class="info-item">
                                <strong>标注分类：</strong>
                                <span>{{ taskInfo.category?.name || '未设置' }}</span>
                            </div>
                        </v-col>
                    </v-row>
                </v-card-text>
            </v-card>

            <!-- 分配选项卡 -->
            <v-tabs v-model="activeTab" class="workspace-panel assignment-tabs mb-5" color="primary" show-arrows>
                <v-tab value="images">
                    <v-icon class="mr-2">mdi-image-multiple</v-icon>
                    {{ isPairTask ? '图片对分配' : '图片分配' }}
                </v-tab>
                <v-tab value="annotators">
                    <v-icon class="mr-2">mdi-account-group</v-icon>
                    标注者分配
                </v-tab>
            </v-tabs>

            <!-- 图片分配页面 -->
            <v-window v-model="activeTab">
                <v-window-item value="images">
                    <v-card flat class="workspace-panel">
                        <v-card-title class="section-header">
                            <v-icon color="primary" class="mr-2">mdi-image-multiple-outline</v-icon>
                            {{ isPairTask ? '图片对分配管理' : '图片分配管理' }}
                        </v-card-title>
                        <v-card-text class="pa-5">
                            <!-- 分配统计 -->
                            <v-row class="mb-5">
                                <v-col cols="12" sm="4">
                                    <div class="stat-box">
                                        <v-icon size="24" color="success">mdi-check-circle-outline</v-icon>
                                        <div class="stat-val">{{ assignedImages.length }}</div>
                                        <div class="stat-label">{{ isPairTask ? '已分配图片对' : '已分配图片' }}</div>
                                    </div>
                                </v-col>
                                <v-col cols="12" sm="4">
                                    <div class="stat-box">
                                        <v-icon size="24" color="primary">mdi-target</v-icon>
                                        <div class="stat-val">{{ taskInfo.image_count || 0 }}</div>
                                        <div class="stat-label">目标数量</div>
                                    </div>
                                </v-col>
                                <v-col cols="12" sm="4">
                                    <div class="stat-box">
                                        <v-icon size="24" color="info">mdi-percent-outline</v-icon>
                                        <div class="stat-val">{{ imageAssignmentProgress }}%</div>
                                        <div class="stat-label">分配进度</div>
                                    </div>
                                </v-col>
                            </v-row>

                            <PairPicker
                                v-if="isPairTask && taskInfo.status === 'PENDING' && taskInfo.dataset?.id"
                                v-model="draftPairs"
                                :dataset-id="taskInfo.dataset.id"
                                :count="taskInfo.image_count"
                            />
                            <!-- 图片分配操作 -->
                            <div class="d-flex flex-wrap ga-3 justify-space-between align-center mb-4">
                                <div class="d-flex flex-wrap align-center ga-3">
                                    <v-btn
                                        @click="autoAssignImages"
                                        color="primary"
                                        variant="flat"
                                        :loading="assigningImages"
                                        :disabled="taskInfo.status !== 'PENDING' ||
                                            (isPairTask && draftPairs.length !== taskInfo.image_count)"
                                    >
                                        <v-icon class="mr-2">mdi-auto-fix</v-icon>
                                        {{ isPairTask ? '确认图片对' : '自动分配' }}
                                    </v-btn>
                                </div>
                                
                                <v-text-field
                                    v-model="imageSearch"
                                    :label="isPairTask ? '搜索图片对' : '搜索图片'"
                                    variant="outlined"
                                    density="compact"
                                    prepend-inner-icon="mdi-magnify"
                                    clearable
                                    hide-details
                                    style="max-width: 300px;"
                                ></v-text-field>
                            </div>

                            <!-- 样本列表（单图 / 成对自适应列） -->
                            <v-data-table
                                :headers="activeSampleHeaders"
                                :items="filteredImages"
                                :loading="loadingImages"
                                item-value="id"
                                class="elevation-0"
                                :items-per-page="10"
                            >
                                <!-- 空状态提示 -->
                                <template v-slot:no-data>
                                    <div class="text-center pa-8">
                                        <v-icon size="56" color="grey-lighten-1" class="mb-3">
                                            {{ taskInfo.status === 'PENDING' ? 'mdi-clock-outline' : 'mdi-image-off' }}
                                        </v-icon>
                                        <div class="text-subtitle-1 font-weight-bold mb-1">
                                            {{ taskInfo.status === 'PENDING' ? (isPairTask ? '任务尚未配置图片对' : '任务尚未分配图片') : '暂无样本数据' }}
                                        </div>
                                        <div class="text-body-2 text-medium-emphasis">
                                            {{ taskInfo.status === 'PENDING' ? (isPairTask ? '在上方选择图片对后点击「确认图片对」' : '点击「自动分配」按钮开始分配图片') : '请检查任务配置或重新加载' }}
                                        </div>
                                    </div>
                                </template>

                                <!-- 成对预览列 -->
                                <template v-slot:item.pair_preview="{ item }">
                                    <div class="py-2" style="width: 170px;">
                                        <PairImages v-if="item.sides" :sides="item.sides" :height="58" />
                                    </div>
                                </template>

                                <template v-slot:item.pair_id="{ item }">
                                    <strong>#{{ item.id }}</strong>
                                </template>

                                <template v-slot:item.left_side="{ item }">
                                    <div v-if="item.sides?.[0]" class="py-1">
                                        <div class="font-weight-medium">#{{ item.sides[0].id }} · {{ item.sides[0].original_name || '未命名' }}</div>
                                        <div class="text-caption text-medium-emphasis">
                                            {{ getResolutionDisplay(item.sides[0].width, item.sides[0].height) }}
                                            <span v-if="item.sides[0].image_format"> · {{ item.sides[0].image_format }}</span>
                                            <span v-if="item.sides[0].size_bytes"> · {{ formatFileSize(item.sides[0].size_bytes) }}</span>
                                        </div>
                                    </div>
                                    <span v-else>—</span>
                                </template>

                                <template v-slot:item.right_side="{ item }">
                                    <div v-if="item.sides?.[1]" class="py-1">
                                        <div class="font-weight-medium">#{{ item.sides[1].id }} · {{ item.sides[1].original_name || '未命名' }}</div>
                                        <div class="text-caption text-medium-emphasis">
                                            {{ getResolutionDisplay(item.sides[1].width, item.sides[1].height) }}
                                            <span v-if="item.sides[1].image_format"> · {{ item.sides[1].image_format }}</span>
                                            <span v-if="item.sides[1].size_bytes"> · {{ formatFileSize(item.sides[1].size_bytes) }}</span>
                                        </div>
                                    </div>
                                    <span v-else>—</span>
                                </template>

                                <template v-slot:item.pair_status="{ item }">
                                    <v-chip size="small" :color="item.rejected ? 'warning' : 'success'" variant="tonal">
                                        {{ item.rejected ? '已排除' : '有效样本' }}
                                    </v-chip>
                                </template>

                                <!-- 单图列 -->
                                <template v-slot:item.thumbnail="{ item }">
                                    <v-avatar size="56" rounded="lg" class="my-2">
                                        <v-img
                                            :src="item.thumbnail || '/placeholder-image.jpg'"
                                            :alt="item.filename"
                                            cover
                                        ></v-img>
                                    </v-avatar>
                                </template>
                                
                                <template v-slot:item.filename="{ item }">
                                    <div class="text-truncate" style="max-width: 180px;" :title="item.original_name">
                                        {{ item.filename }}
                                    </div>
                                </template>
                                
                                <template v-slot:item.image_format="{ item }">
                                    <v-chip size="small" variant="outlined">
                                        {{ item.image_format || 'N/A' }}
                                    </v-chip>
                                </template>
                                
                                <template v-slot:item.resolution="{ item }">
                                    {{ getResolutionDisplay(item.width, item.height) }}
                                </template>
                                
                                <template v-slot:item.category="{ item }">
                                    <div class="text-truncate" style="max-width: 100px;" :title="getCategoryDisplay(item.category)">
                                        {{ getCategoryDisplay(item.category) }}
                                    </div>
                                </template>
                                
                                <template v-slot:item.datasets="{ item }">
                                    <div class="text-truncate" style="max-width: 130px;" :title="getDatasetsDisplay(item.datasets)">
                                        {{ getDatasetsDisplay(item.datasets) }}
                                    </div>
                                </template>
                                
                                <template v-slot:item.uploader="{ item }">
                                    {{ getUploaderDisplay(item.uploader) }}
                                </template>
                            </v-data-table>
                        </v-card-text>
                    </v-card>
                </v-window-item>

                <!-- 标注者分配页面 -->
                <v-window-item value="annotators">
                    <v-card flat class="workspace-panel">
                        <v-card-title class="section-header">
                            <v-icon color="primary" class="mr-2">mdi-account-group-outline</v-icon>
                            标注者分配管理
                        </v-card-title>
                        <v-card-text class="pa-5">
                            <!-- 分配统计 -->
                            <v-row class="mb-5">
                                <v-col cols="12" sm="4">
                                    <div class="stat-box">
                                        <v-icon size="24" color="success">mdi-check-circle-outline</v-icon>
                                        <div class="stat-val">{{ assignedAnnotators.length }}</div>
                                        <div class="stat-label">已分配标注者</div>
                                    </div>
                                </v-col>
                                <v-col cols="12" sm="4">
                                    <div class="stat-box">
                                        <v-icon size="24" color="primary">mdi-target</v-icon>
                                        <div class="stat-val">{{ taskInfo.annotator_count || 0 }}</div>
                                        <div class="stat-label">目标数量</div>
                                    </div>
                                </v-col>
                                <v-col cols="12" sm="4">
                                    <div class="stat-box">
                                        <v-icon size="24" color="info">mdi-percent-outline</v-icon>
                                        <div class="stat-val">{{ annotatorAssignmentProgress }}%</div>
                                        <div class="stat-label">分配进度</div>
                                    </div>
                                </v-col>
                            </v-row>

                            <!-- 标注者分配操作 -->
                            <div class="d-flex flex-wrap ga-3 justify-space-between align-center mb-4">
                                <div class="d-flex flex-wrap align-center ga-3">
                                    <v-btn
                                        @click="autoAssignAnnotators"
                                        color="primary"
                                        variant="flat"
                                        :loading="assigningAnnotators"
                                        :disabled="taskInfo.status !== 'READY'"
                                    >
                                        <v-icon class="mr-2">mdi-auto-fix</v-icon>
                                        {{ ['ONGOING', 'COMPLETED', 'REVIEWED'].includes(taskInfo.status) ? '已分配完成' : '自动分配' }}
                                    </v-btn>
                                </div>
                                
                                <v-text-field
                                    v-model="annotatorSearch"
                                    label="搜索标注者"
                                    variant="outlined"
                                    density="compact"
                                    prepend-inner-icon="mdi-magnify"
                                    clearable
                                    hide-details
                                    style="max-width: 300px;"
                                ></v-text-field>
                            </div>

                            <!-- 标注者列表 -->
                            <v-data-table
                                :headers="annotatorHeaders"
                                :items="filteredAnnotators"
                                :loading="loadingAnnotators"
                                item-value="id"
                                class="elevation-0"
                                :items-per-page="10"
                            >
                                <template v-slot:item.has_task="{ item }">
                                    <v-chip
                                        :color="item.has_task ? 'warning' : 'success'"
                                        size="small"
                                        variant="flat"
                                    >
                                        {{ item.has_task ? '有任务' : '空闲' }}
                                    </v-chip>
                                </template>
                                
                                <template v-slot:item.datasets="{ item }">
                                    <div v-if="item.datasets && item.datasets.length > 0">
                                        <v-chip
                                            v-for="dataset in item.datasets"
                                            :key="dataset.id"
                                            size="x-small"
                                            class="ma-1"
                                            color="primary"
                                            variant="outlined"
                                        >
                                            {{ dataset.name }}
                                        </v-chip>
                                    </div>
                                    <span v-else class="text-grey">无</span>
                                </template>
                                
                                <template v-slot:item.categories="{ item }">
                                    <div v-if="item.categories && item.categories.length > 0">
                                        <v-chip
                                            v-for="category in item.categories"
                                            :key="category.id"
                                            size="x-small"
                                            class="ma-1"
                                            color="secondary"
                                            variant="outlined"
                                        >
                                            {{ category.name }}
                                        </v-chip>
                                    </div>
                                    <span v-else class="text-grey">无</span>
                                </template>
                                
                                <template v-slot:item.assigned="{ item }">
                                    <v-chip
                                        :color="item.assigned ? 'success' : 'grey'"
                                        size="small"
                                        variant="flat"
                                    >
                                        {{ item.assigned ? '已分配' : '未分配' }}
                                    </v-chip>
                                </template>
                            </v-data-table>
                        </v-card-text>
                    </v-card>
                </v-window-item>
            </v-window>

            <!-- 操作按钮 -->
            <div v-if="['ONGOING', 'COMPLETED', 'REVIEWED'].includes(taskInfo.status)" class="d-flex justify-end mt-5">
                <v-btn
                    :to="{ name: 'taskProgress', params: { id: taskInfo.id } }"
                    color="primary"
                    variant="flat"
                    append-icon="mdi-arrow-right"
                >
                    查看任务进度
                </v-btn>
            </div>
        </div>

        <!-- 成功提示 -->
        <v-snackbar
            v-model="successSnackbar"
            color="success"
            timeout="3000"
            top
        >
            {{ successMessage }}
            <template v-slot:actions>
                <v-btn
                    color="white"
                    variant="text"
                    @click="successSnackbar = false"
                >
                    关闭
                </v-btn>
            </template>
        </v-snackbar>

        <!-- 错误提示 -->
        <v-snackbar
            v-model="errorSnackbar"
            color="error"
            timeout="5000"
            top
        >
            {{ errorMessage }}
            <template v-slot:actions>
                <v-btn
                    color="white"
                    variant="text"
                    @click="errorSnackbar = false"
                >
                    关闭
                </v-btn>
            </template>
        </v-snackbar>

        <!-- 警告提示 -->
        <v-snackbar
            v-model="warningSnackbar"
            color="warning"
            timeout="4000"
            top
        >
            {{ warningMessage }}
            <template v-slot:actions>
                <v-btn
                    color="white"
                    variant="text"
                    @click="warningSnackbar = false"
                >
                    关闭
                </v-btn>
            </template>
        </v-snackbar>
    </div>
</template>

<script>
import PairPicker from './components/PairPicker.vue'
import PairImages from '@/components/PairImages.vue'
import axios from 'axios'
import { useAdminStore } from '@/stores/admin.js'
import { getStatusText, getStatusColor } from '@/utils/taskStatus'

export default {
    name: 'TaskAssignment',
    components: { PairPicker, PairImages },
    data() {
        return {
            activeTab: 'images',
            
            // 加载状态
            loadingImages: false,
            loadingAnnotators: false,
            assigningImages: false,
            assigningAnnotators: false,
            
            // 提示信息
            successSnackbar: false,
            successMessage: '',
            errorSnackbar: false,
            errorMessage: '',
            warningSnackbar: false,
            warningMessage: '',
            
            // 搜索
            imageSearch: '',
            annotatorSearch: '',
            
            // 任务信息
            taskInfo: {},
            
            // 图片数据
            assignedImages: [],
            draftPairs: [],
            
            // 标注者数据
            assignedAnnotators: [],
            
            // UserTask数据
            userTasks: [],
            
            // 表格头部
            imageHeaders: [
                { title: '缩略图', key: 'thumbnail', sortable: false, minWidth: '88px' },
                { title: '文件名', key: 'filename', minWidth: '180px' },
                { title: '格式', key: 'image_format', minWidth: '80px' },
                { title: '大小', key: 'size_display', minWidth: '96px' },
                { title: '分辨率', key: 'resolution', minWidth: '112px' },
                { title: '分类', key: 'category', minWidth: '100px' },
                { title: '数据集', key: 'datasets', minWidth: '140px' },
                { title: '上传者', key: 'uploader', minWidth: '96px' },
                { title: '上传时间', key: 'uploaded_display', minWidth: '148px' },
            ],
            pairHeaders: [
                { title: '图片对预览', key: 'pair_preview', sortable: false, minWidth: '190px' },
                { title: '对 ID', key: 'pair_id', minWidth: '80px' },
                { title: '左图信息', key: 'left_side', sortable: false, minWidth: '220px' },
                { title: '右图信息', key: 'right_side', sortable: false, minWidth: '220px' },
                { title: '状态', key: 'pair_status', sortable: false, minWidth: '100px' },
            ],
            annotatorHeaders: [
                { title: '用户名', key: 'username', minWidth: '150px' },
                { title: '当前任务', key: 'has_task', sortable: false, minWidth: '100px' },
                { title: '已完成', key: 'completed_tasks', sortable: false, minWidth: '90px' },
                { title: '超时任务', key: 'timeout_tasks', sortable: false, minWidth: '96px' },
                { title: '无效图片', key: 'failed_photos', sortable: false, minWidth: '96px' },
                { title: '负责数据集', key: 'datasets', sortable: false, minWidth: '150px' },
                { title: '负责分类', key: 'categories', sortable: false, minWidth: '120px' },
                { title: '状态', key: 'assigned', sortable: false, minWidth: '96px' },
            ]
        }
    },
    computed: {
        isPairTask() {
            return this.taskInfo.sample_type === 'PAIR'
        },
        activeSampleHeaders() {
            return this.isPairTask ? this.pairHeaders : this.imageHeaders
        },
        // 图片分配进度
        imageAssignmentProgress() {
            const target = this.taskInfo.image_count || 0
            if (target === 0) return 0
            return Math.round((this.assignedImages.length / target) * 100)
        },
        
        // 标注者分配进度
        annotatorAssignmentProgress() {
            const target = this.taskInfo.annotator_count || 0
            if (target === 0) return 0
            return Math.round((this.assignedAnnotators.length / target) * 100)
        },
        
        // 过滤后的图片
        filteredImages() {
            const allImages = [...this.assignedImages]
            if (!this.imageSearch) return allImages
            
            return allImages.filter(image => 
                image.filename.toLowerCase().includes(this.imageSearch.toLowerCase())
            )
        },
        
        // 过滤后的标注者
        filteredAnnotators() {
            if (!this.annotatorSearch) return this.assignedAnnotators
            
            return this.assignedAnnotators.filter(annotator => 
                annotator.username.toLowerCase().includes(this.annotatorSearch.toLowerCase()) ||
                (annotator.name && annotator.name.toLowerCase().includes(this.annotatorSearch.toLowerCase())) ||
                (annotator.email && annotator.email.toLowerCase().includes(this.annotatorSearch.toLowerCase()))
            )
        },

    },
    mounted() {
        // 根据路由参数设置默认标签页
        if (this.$route.query.tab === 'annotators') {
            this.activeTab = 'annotators'
        }
        
        this.loadTaskInfo()
    },
    methods: {
        async loadTaskInfo() {
            const adminStore = useAdminStore()
            const cached = adminStore.getCurrentTaskData()
            adminStore.clearCurrentTaskData()
            try {
                const taskId = this.$route.params.id
                this.taskInfo = String(cached?.id) === String(taskId)
                    ? cached
                    : (await axios.get('/api/annotation/annotation-task/', { params: { task_id: taskId } })).data
                if (this.taskInfo.status !== 'PENDING') this.loadImages()
                this.loadAnnotators()
            } catch {
                this.showError('加载任务失败')
            }
        },

        // 加载图片
        loadImages() {
            // 检查 taskInfo 是否存在
            if (!this.taskInfo || !this.taskInfo.id) {
                console.error('任务信息不存在或缺少ID')
                this.showError('任务信息不完整，无法加载图片')
                return
            }
            
            // 如果任务状态是PENDING，不需要加载图片
            if (this.taskInfo.status === 'PENDING') {
                this.assignedImages = []
                this.loadingImages = false
                return
            }
            
            this.loadingImages = true
            const adminStore = useAdminStore()
            
            adminStore.getTaskImages(
                this.taskInfo.id,
                (data) => {              
                    // 处理API返回的数据结构 {count: number, results: array}
                    const images = data.results || []
                    
                    // 为每个图片添加完整的URL和显示所需的属性
                    const processedImages = images.map(img => ({
                        ...img,
                        // 构建完整的图片URL，使用vite代理
                        thumbnail: img.file_url ? img.file_url : null,
                        // 添加文件名显示
                        filename: img.original_name || `image_${img.id}`,
                        // 添加文件大小的可读格式
                        size_display: this.formatFileSize(img.size_bytes),
                        // 添加上传时间的格式化
                        uploaded_display: this.formatDate(img.uploaded_at),
                        // 暂时标记为已分配（因为这些是任务的图片）
                        assigned: true
                    }))
                    
                    // 所有获取到的图片都是已分配给当前任务的
                    this.assignedImages = processedImages
                    this.loadingImages = false
                },
                (error) => {
                    console.error('加载图片失败:', error)
                    this.showError('加载图片失败，请重试')
                    this.loadingImages = false
                }
            )
        },
        
        // 加载标注者
        loadAnnotators() {
            if (!['ONGOING', 'COMPLETED', 'REVIEWED'].includes(this.taskInfo.status)) return
            this.loadingAnnotators = true
            useAdminStore().getTaskProgress(
                this.taskInfo.id,
                (data) => {
                    this.assignedAnnotators = data.results.map(item => ({
                        ...item.user, assigned: true,
                    }))
                    this.loadingAnnotators = false
                },
                () => {
                    this.loadingAnnotators = false
                    this.showError('加载标注者失败')
                },
            )
        },

        // 自动分配图片
        autoAssignImages() {
            this.assigningImages = true
            const adminStore = useAdminStore()
            
            adminStore.assignTaskImages(
                this.taskInfo.id,
                (data) => {
                    // 检查是否真正分配了图片
                    if (data.detail && data.detail.includes('没有可分配的图片')) {
                        // 没有可分配的图片，不改变任务状态
                        this.showWarning('没有可分配的图片（可能都已被其它任务或已标注占用）')
                    } else {
                        // 成功分配了图片
                        this.showSuccess(`图片自动分配成功${data.total_in_task ? `，共分配 ${data.total_in_task} 张图片` : ''}`)
                        // 如果后端返回了更新后的任务信息，使用后端的状态
                        if (data.task_status) {
                            this.taskInfo.status = data.task_status
                        } else if (this.taskInfo.status === 'PENDING') {
                            // 如果后端没有返回状态，手动更新为READY
                            this.taskInfo.status = 'READY'
                        }
                    }
                    this.loadImages()
                    this.assigningImages = false
                },
                (error) => {
                    console.error('自动分配图片失败:', error)
                    const detail = error.response?.data
                    this.showError(detail?.detail || (Array.isArray(detail) ? detail.join('，') : '分配样本失败'))
                    this.assigningImages = false
                },
                this.taskInfo.sample_type === 'PAIR' ? this.draftPairs : undefined,
            )
        },
        
        // 自动分配标注者
        autoAssignAnnotators() {
            this.assigningAnnotators = true
            const adminStore = useAdminStore()
            
            adminStore.assignTaskAnnotators(
                this.taskInfo.id,
                (data) => {                   
                    // 更新任务状态为ONGOING（根据后端逻辑，分配完成后任务状态变为ONGOING）
                    this.taskInfo.status = 'ONGOING'
                    
                    // 存储标注者信息
                    this.userTasks = data.annotators || []
                    
                    // 显示成功信息，包含分配数量
                    this.showSuccess(`标注者自动分配成功，共分配 ${this.userTasks.length} 个标注者`)
                    
                    // 重新加载标注者列表
                    this.loadAnnotators()
                    
                    this.assigningAnnotators = false
                },
                (error) => {
                    console.error('自动分配标注者失败:', error)
                    this.showError('自动分配标注者失败，请重试')
                    this.assigningAnnotators = false
                }
            )
        },    
        // 返回上一页
        goBack() {
            this.$router.push({ name: 'taskManage' })
        },
        

        
        // 显示成功信息
        showSuccess(message) {
            this.successMessage = message
            this.successSnackbar = true
        },
        
        // 显示错误信息
        showError(message) {
            this.errorMessage = message
            this.errorSnackbar = true
        },
        
        // 显示警告信息
        showWarning(message) {
            this.warningMessage = message
            this.warningSnackbar = true
        },
        
        // 格式化文件大小
        formatFileSize(bytes) {
            if (!bytes || bytes === 0) return '0 B'
            
            const k = 1024
            const sizes = ['B', 'KB', 'MB', 'GB']
            const i = Math.floor(Math.log(bytes) / Math.log(k))
            
            return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
        },
        
        // 格式化日期
        formatDate(dateString) {
            if (!dateString) return '未知'
            
            const date = new Date(dateString)
            if (isNaN(date.getTime())) return '无效日期'
            
            return date.toLocaleString('zh-CN', {
                year: 'numeric',
                month: '2-digit',
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit'
            })
        },
        
        // 获取图片分辨率显示
        getResolutionDisplay(width, height) {
            if (!width || !height) return '未知'
            return `${width} × ${height}`
        },
        
        // 获取分类显示
        getCategoryDisplay(category) {
            if (!category) return '未分类'
            return category.name || '未知分类'
        },
        
        // 获取数据集显示
        getDatasetsDisplay(datasets) {
            if (!datasets || datasets.length === 0) return '无数据集'
            return datasets.map(ds => ds.name).join(', ')
        },
        
        // 获取上传者显示
        getUploaderDisplay(uploader) {
            if (!uploader) return '未知'
            return uploader.username || '未知用户'
        },
        
        getStatusText,
        getStatusColor
    }
}
</script>

<style scoped>
.assignment-title { color: var(--workspace-ink); font-size: 1rem; font-weight: 700; border-bottom: 1px solid var(--workspace-border); padding: 14px 20px; }
.assignment-tabs { background: white; }
.section-header {
    display: flex;
    align-items: center;
    padding: 14px 20px;
    border-bottom: 1px solid var(--workspace-border);
    font-size: 1rem;
    font-weight: 700;
    color: var(--workspace-ink);
}

.stat-box {
    padding: 14px 16px;
    border-radius: 12px;
    background: #f7f9fc;
    border: 1px solid var(--workspace-border);
    text-align: center;
    display: grid;
    justify-items: center;
    gap: 4px;
}

.stat-val {
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--workspace-ink);
    font-variant-numeric: tabular-nums;
}

.stat-label {
    font-size: 0.8rem;
    color: var(--workspace-muted);
}

.info-item {
    margin-bottom: 12px;
    line-height: 1.5;
}

.info-item strong {
    color: var(--workspace-muted);
    font-weight: 600;
    margin-right: 8px;
}
</style>