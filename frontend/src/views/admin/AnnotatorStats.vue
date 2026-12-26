<template>
    <div class="workspace-page annotator-stats-container">
        <header class="workspace-heading">
            <div>
                <h1>标注者统计</h1>
                <p>查看标注者完成量、任务占用状态及负责的数据集范围</p>
            </div>
        </header>

        <!-- 搜索和筛选区域 -->
        <v-card class="workspace-panel mb-5" flat>
            <v-card-text>
                <v-row align="center">
                    <v-col cols="12" md="4">
                        <v-text-field
                            v-model="searchUsername"
                            label="搜索用户名"
                            prepend-inner-icon="mdi-magnify"
                            variant="outlined"
                            density="compact"
                            clearable
                            @input="handleSearch"
                        ></v-text-field>
                    </v-col>
                    <v-col cols="12" sm="6" md="3">
                        <v-select
                            v-model="filterDataset"
                            :items="availableDatasets"
                            item-title="name"
                            item-value="id"
                            label="筛选数据集"
                            variant="outlined"
                            density="compact"
                            clearable
                            @update:model-value="handleSearch"
                        ></v-select>
                    </v-col>
                    <v-col cols="12" sm="6" md="3">
                        <v-select
                            v-model="filterTaskStatus"
                            :items="taskStatusOptions"
                            label="任务状态"
                            variant="outlined"
                            density="compact"
                            clearable
                            @update:model-value="handleSearch"
                        ></v-select>
                    </v-col>
                    <v-col cols="12" md="2">
                        <v-btn
                            color="primary"
                            variant="elevated"
                            @click="refreshData"
                            :loading="loading"
                            block
                        >
                            <v-icon class="mr-2">mdi-refresh</v-icon>
                            刷新
                        </v-btn>
                    </v-col>
                </v-row>
            </v-card-text>
        </v-card>

        <!-- 统计概览卡片 -->
        <v-row class="mb-6">
            <v-col cols="6" md="3">
                <v-card class="workspace-panel stats-overview-card" flat>
                    <v-card-text class="stats-overview-body">
                        <span class="kpi-icon kpi-icon--primary"><v-icon size="20">mdi-account-group-outline</v-icon></span>
                        <div>
                            <div class="stats-number">{{ totalAnnotators }}</div>
                            <div class="stats-label">总标注者数</div>
                        </div>
                    </v-card-text>
                </v-card>
            </v-col>
            <v-col cols="6" md="3">
                <v-card class="workspace-panel stats-overview-card" flat>
                    <v-card-text class="stats-overview-body">
                        <span class="kpi-icon kpi-icon--success"><v-icon size="20">mdi-check-circle-outline</v-icon></span>
                        <div>
                            <div class="stats-number">{{ activeAnnotators }}</div>
                            <div class="stats-label">活跃标注者</div>
                        </div>
                    </v-card-text>
                </v-card>
            </v-col>
            <v-col cols="6" md="3">
                <v-card class="workspace-panel stats-overview-card" flat>
                    <v-card-text class="stats-overview-body">
                        <span class="kpi-icon kpi-icon--info"><v-icon size="20">mdi-image-multiple-outline</v-icon></span>
                        <div>
                            <div class="stats-number">{{ totalCompletedTasks }}</div>
                            <div class="stats-label">总完成样本</div>
                        </div>
                    </v-card-text>
                </v-card>
            </v-col>
            <v-col cols="6" md="3">
                <v-card class="workspace-panel stats-overview-card" flat>
                    <v-card-text class="stats-overview-body">
                        <span class="kpi-icon kpi-icon--warning"><v-icon size="20">mdi-clock-alert-outline</v-icon></span>
                        <div>
                            <div class="stats-number">{{ totalTimeoutTasks }}</div>
                            <div class="stats-label">总超时任务</div>
                        </div>
                    </v-card-text>
                </v-card>
            </v-col>
        </v-row>

        <!-- 标注者统计表格 -->
        <v-card flat class="workspace-panel">
            <v-card-title class="table-title">
                <v-icon class="mr-2" color="primary">mdi-table</v-icon>
                标注者详细统计
            </v-card-title>
            
            <v-data-table
                :headers="headers"
                :items="annotatorStats"
                :loading="loading"
                :items-per-page="itemsPerPage"
                :page="currentPage"
                @update:page="currentPage = $event"
                @update:items-per-page="itemsPerPage = $event"
                class="annotator-stats-table"
                no-data-text="暂无标注者统计数据"
                loading-text="正在加载数据..."
            >
                <!-- 用户信息 -->
                <template v-slot:item.user="{ item }">
                    <div class="user-info">
                        <v-avatar size="32" color="primary" class="mr-3">
                            <v-icon color="white" size="18">mdi-account</v-icon>
                        </v-avatar>
                        <div>
                            <div class="username">{{ item.username }}</div>
                            <div class="user-id">ID: {{ item.id }}</div>
                        </div>
                    </div>
                </template>

                <!-- 任务状态 -->
                <template v-slot:item.has_task="{ item }">
                    <v-chip
                        :color="item.has_task ? 'success' : 'secondary'"
                        variant="tonal"
                        size="small"
                    >
                        <v-icon class="mr-1" size="14">
                            {{ item.has_task ? 'mdi-check-circle-outline' : 'mdi-minus-circle-outline' }}
                        </v-icon>
                        {{ item.has_task ? '有任务' : '无任务' }}
                    </v-chip>
                </template>

                <!-- 已完成任务数 -->
                <template v-slot:item.completed_tasks="{ item }">
                    <div class="stats-cell">
                        <v-icon class="mr-1" size="16" color="success">mdi-check</v-icon>
                        <span class="stats-number">{{ item.completed_tasks }}</span>
                    </div>
                </template>

                <!-- 超时任务数 -->
                <template v-slot:item.timeout_tasks="{ item }">
                    <div class="stats-cell">
                        <v-icon class="mr-1" size="16" color="warning">mdi-clock-alert</v-icon>
                        <span class="stats-number">{{ item.timeout_tasks }}</span>
                    </div>
                </template>

                <!-- 无效图片数 -->
                <template v-slot:item.failed_photos="{ item }">
                    <div class="stats-cell">
                        <v-icon class="mr-1" size="16" color="error">mdi-close</v-icon>
                        <span class="stats-number">{{ item.failed_photos }}</span>
                    </div>
                </template>

                <!-- 效率指标 -->
                <template v-slot:item.efficiency="{ item }">
                    <div class="efficiency-cell">
                        <v-progress-circular
                            :model-value="calculateEfficiency(item)"
                            :color="getEfficiencyColor(calculateEfficiency(item))"
                            size="32"
                            width="3"
                        >
                            <span class="efficiency-text">{{ calculateEfficiency(item) }}%</span>
                        </v-progress-circular>
                    </div>
                </template>

                <!-- 分配的数据集 -->
                <template v-slot:item.datasets="{ item }">
                    <div class="datasets-cell">
                        <v-chip
                            v-for="dataset in item.datasets"
                            :key="dataset.id"
                            size="small"
                            color="primary"
                            variant="outlined"
                            class="mr-1 mb-1"
                        >
                            {{ dataset.name }}
                        </v-chip>
                        <span v-if="!item.datasets?.length" class="text-grey">暂无</span>
                    </div>
                </template>

                <!-- 分配的分类 -->
                <template v-slot:item.categories="{ item }">
                    <div class="categories-cell">
                        <v-chip
                            v-for="category in item.categories"
                            :key="category.id"
                            size="small"
                            color="success"
                            variant="outlined"
                            class="mr-1 mb-1"
                        >
                            {{ category.name }}
                        </v-chip>
                        <span v-if="!item.categories?.length" class="text-grey">暂无</span>
                    </div>
                </template>

                <!-- 操作 -->
                <template v-slot:item.actions="{ item }">
                    <div class="action-buttons">
                        <v-menu>
                            <template v-slot:activator="{ props }">
                                <v-btn
                                    icon="mdi-dots-vertical"
                                    size="small"
                                    variant="tonal"
                                    color="primary"
                                    v-bind="props"
                                    title="操作"
                                ></v-btn>
                            </template>
                            <v-list>
                                <v-list-item @click="manageDatasets(item)">
                                    <template v-slot:prepend>
                                        <v-icon>mdi-database</v-icon>
                                    </template>
                                    <v-list-item-title>管理数据集</v-list-item-title>
                                </v-list-item>
                                <v-list-item @click="manageCategories(item)">
                                    <template v-slot:prepend>
                                        <v-icon>mdi-tag</v-icon>
                                    </template>
                                    <v-list-item-title>管理分类</v-list-item-title>
                                </v-list-item>
                            </v-list>
                        </v-menu>
                    </div>
                </template>
            </v-data-table>
        </v-card>
        
        <!-- 管理数据集/分类对话框 -->
        <v-dialog v-model="manageDialog" max-width="600px">
            <v-card>
                <v-card-title>
                    <span class="text-h5">
                        {{ manageType === 'datasets' ? '管理数据集' : '管理分类' }} - {{ currentAnnotator?.username }}
                    </span>
                </v-card-title>
                
                <v-card-text>
                    <v-container>
                        <v-row>
                            <v-col cols="12">
                                <h4 class="mb-3">
                                    当前已分配的{{ manageType === 'datasets' ? '数据集' : '分类' }}：
                                </h4>
                                <div class="current-items mb-4">
                                    <v-chip
                                        v-for="item in getCurrentItems()"
                                        :key="item.id"
                                        :color="manageType === 'datasets' ? 'primary' : 'success'"
                                        variant="outlined"
                                        closable
                                        class="mr-2 mb-2"
                                        @click:close="removeItem(item)"
                                    >
                                        {{ item.name }}
                                    </v-chip>
                                    <span v-if="!getCurrentItems()?.length" class="text-grey">
                                        暂无分配的{{ manageType === 'datasets' ? '数据集' : '分类' }}
                                    </span>
                                </div>
                                
                                <h4 class="mb-3">
                                    添加{{ manageType === 'datasets' ? '数据集' : '分类' }}：
                                </h4>
                                <v-select
                                    v-model="selectedItems"
                                    :items="getAvailableItems()"
                                    item-title="name"
                                    item-value="id"
                                    :label="`选择要添加的${manageType === 'datasets' ? '数据集' : '分类'}`"
                                    multiple
                                    chips
                                    clearable
                                    :color="manageType === 'datasets' ? 'primary' : 'success'"
                                ></v-select>
                            </v-col>
                        </v-row>
                    </v-container>
                </v-card-text>
                
                <v-card-actions>
                    <v-spacer></v-spacer>
                    <v-btn color="grey" variant="text" @click="closeManageDialog">
                        取消
                    </v-btn>
                    <v-btn 
                        color="success" 
                        variant="elevated" 
                        @click="finishManagement"
                    >
                        {{ selectedItems?.length ? '添加并完成' : '完成' }}
                    </v-btn>
                </v-card-actions>
            </v-card>
        </v-dialog>
        
        <!-- 消息提示 -->
        <v-snackbar v-model="snackbar.show" :color="snackbar.color">
            {{ snackbar.message }}
        </v-snackbar>
    </div>
</template>

<script>
import { useAdminStore } from '@/stores/admin'
import axios from 'axios'

export default {
    name: 'AnnotatorStats',
    setup() {
        const Admin = useAdminStore()
        return { Admin }
    },
    data() {
        return {
            loading: false,
            searchUsername: '',
            filterDataset: null,
            filterTaskStatus: null,
            currentPage: 1,
            itemsPerPage: 10,
            
            // 表格头部
            headers: [
                { key: 'user', title: '标注者', sortable: false },
                { key: 'has_task', title: '任务状态', sortable: true },
                { key: 'completed_tasks', title: '已完成样本', sortable: true, minWidth: '110px' },
                { key: 'timeout_tasks', title: '超时任务', sortable: true, minWidth: '100px' },
                { key: 'failed_photos', title: '无效图片', sortable: true, minWidth: '100px' },
                { key: 'efficiency', title: '效率', sortable: false, minWidth: '90px' },
                { key: 'datasets', title: '数据集', sortable: false, minWidth: '160px' },
                { key: 'categories', title: '分类', sortable: false, minWidth: '120px' },
                { key: 'actions', title: '操作', sortable: false, minWidth: '80px' },
            ],
            
            // 数据
            annotatorStats: [],
            originalAnnotatorStats: [], // 保存原始数据用于筛选
            availableDatasets: [],
            
            // 筛选选项
            taskStatusOptions: [
                { title: '有任务', value: true },
                { title: '无任务', value: false },
            ],
            
            // 管理对话框状态
            manageDialog: false,
            manageType: '', // 'datasets' 或 'categories'
            currentAnnotator: null,
            selectedItems: [], // 选中的数据集或分类
            availableCategories: [], // 可用的分类列表
            
            // 消息提示
            snackbar: {
                show: false,
                message: '',
                color: 'success'
            }
        }
    },
    computed: {
        totalAnnotators() {
            return this.annotatorStats.length
        },
        activeAnnotators() {
            return this.annotatorStats.filter(item => item.has_task).length
        },
        totalCompletedTasks() {
            return this.annotatorStats.reduce((sum, item) => sum + item.completed_tasks, 0)
        },
        totalTimeoutTasks() {
            return this.annotatorStats.reduce((sum, item) => sum + item.timeout_tasks, 0)
        },
    },
    mounted() {
        this.loadData()
    },
    methods: {
        /**
         * 加载标注者统计数据
         * 获取所有非管理员用户的详细信息，包括任务统计、数据集和分类信息
         */
        async loadData() {
            this.loading = true
            try {
                this.Admin.getAnnotatorProfilesBatch(
                    this.searchUsername || '',
                    (batchData) => {
                        const rows = batchData?.results || []
                        const statsData = rows.map((profileData) => ({
                            id: profileData.id ?? profileData.user,
                            username: profileData.username,
                            email: profileData.email || '',
                            has_task: Boolean(profileData.has_task),
                            completed_tasks: profileData.submitted_samples ?? profileData.completed_tasks ?? 0,
                            completed_user_tasks: profileData.completed_user_tasks ?? 0,
                            timeout_tasks: profileData.timeout_tasks || 0,
                            failed_photos: profileData.failed_photos || 0,
                            datasets: profileData.datasets || [],
                            categories: profileData.categories || [],
                            status: profileData.status,
                        }))
                        this.originalAnnotatorStats = [...statsData]

                        this.Admin.getDatasets(
                            (datasetsData) => {
                                this.availableDatasets = datasetsData
                                this.applyFilters()
                                this.loading = false
                            },
                            (error) => {
                                console.error('获取数据集失败:', error)
                                this.availableDatasets = []
                                this.applyFilters()
                                this.loading = false
                            }
                        )
                    },
                    (error) => {
                        console.error('批量获取标注者统计失败:', error)
                        this.loading = false
                    }
                )
            } catch (error) {
                console.error('加载数据失败:', error)
                this.loading = false
            }
        },
        
        /**
         * 应用筛选条件
         * 根据数据集和任务状态筛选标注者列表
         */
        applyFilters() {
            let filteredStats = [...this.originalAnnotatorStats]
            
            // 按数据集筛选
            if (this.filterDataset) {
                filteredStats = filteredStats.filter(item => 
                    item.datasets.some(dataset => dataset.id === this.filterDataset)
                )
            }
            
            // 按任务状态筛选
            if (this.filterTaskStatus !== null) {
                filteredStats = filteredStats.filter(item => 
                    item.has_task === this.filterTaskStatus
                )
            }
            this.annotatorStats = filteredStats
        },
        
        /**
         * 处理搜索操作
         * 如果有用户名搜索则重新加载数据，否则只应用筛选条件
         */
        handleSearch() {
            this.currentPage = 1
            // 如果是用户名搜索，重新加载数据
            if (this.searchUsername) {
                this.loadData()
            } else {
                // 如果只是筛选条件变化，直接应用筛选
                this.applyFilters()
            }
        },
        
        /**
         * 刷新数据
         * 重新加载所有标注者统计数据
         */
        refreshData() {
            this.loadData()
        },
        
        /**
         * 计算标注者的工作效率
         * @param {Object} item - 标注者数据对象
         * @returns {Number} 效率百分比（0-100）
         */
        calculateEfficiency(item) {
            const total = item.completed_tasks + item.timeout_tasks + item.failed_photos
            if (total === 0) return 0
            return Math.round((item.completed_tasks / total) * 100)
        },
        
        /**
         * 根据效率值获取对应的颜色
         * @param {Number} efficiency - 效率百分比
         * @returns {String} 颜色名称（success/warning/error）
         */
        getEfficiencyColor(efficiency) {
            if (efficiency >= 80) return 'success'
            if (efficiency >= 60) return 'warning'
            return 'error'
        },
        
        /**
         * 管理标注者的数据集
         * @param {Object} item - 标注者数据对象
         */
        manageDatasets(item) {
            this.currentAnnotator = item
            this.manageType = 'datasets'
            this.selectedItems = []
            this.manageDialog = true
        },
        
        /**
         * 管理标注者的分类
         * @param {Object} item - 标注者数据对象
         */
        manageCategories(item) {
            this.currentAnnotator = item
            this.manageType = 'categories'
            this.selectedItems = []
            // 需要获取可用的分类列表
            this.loadAvailableCategories()
            this.manageDialog = true
        },
        
        /**
         * 加载可用的分类列表
         * 暂时使用空数组，后续可以添加获取分类的API
         */
        loadAvailableCategories() {
            // 这里需要实现获取分类列表的逻辑
            this.Admin.getCategories(
                (categoriesData) => {
                    this.availableCategories = categoriesData
                },
                (error) => {
                    console.error('获取分类失败:', error)
                    this.availableCategories = []
                }
            )
        },
        
        /**
         * 获取当前标注者已分配的项目（数据集或分类）
         * @returns {Array} 当前标注者的数据集或分类列表
         */
        getCurrentItems() {
            if (!this.currentAnnotator) return []
            return this.manageType === 'datasets' 
                ? this.currentAnnotator.datasets || []
                : this.currentAnnotator.categories || []
        },
        
        /**
         * 获取可用于分配的项目（数据集或分类）
         * 排除当前标注者已分配的项目
         * @returns {Array} 可分配的数据集或分类列表
         */
        getAvailableItems() {
            const currentItems = this.getCurrentItems()
            const currentIds = currentItems.map(item => item.id)
            
            if (this.manageType === 'datasets') {
                return this.availableDatasets.filter(dataset => !currentIds.includes(dataset.id))
            } else {
                return this.availableCategories.filter(category => !currentIds.includes(category.id))
            }
        },
        
        /**
         * 移除标注者的数据集或分类
         * @param {Object} item - 要移除的数据集或分类对象
         */
        removeItem(item) {
            const user_id = this.currentAnnotator.id
            const dataset_id = this.manageType === 'datasets' ? item.id : null
            const category_id = this.manageType === 'categories' ? item.id : null
            
            this.Admin.removeAnnotatorDatasetOrCategory(
                user_id,
                dataset_id,
                category_id,
                (response) => {
                    this.showMessage(response.detail || '移除成功', 'success')
                    // 更新当前标注者的数据
                    this.updateAnnotatorData(user_id)
                },
                (error) => {
                    this.showMessage('移除失败：' + (error.response?.data?.detail || error.message), 'error')
                }
            )
        },
        
        /**
         * 为标注者添加选中的数据集或分类
         * 批量处理多个项目的添加操作
         */
        addSelectedItems() {
            if (!this.selectedItems?.length) return
            
            const user_id = this.currentAnnotator.id
            const promises = this.selectedItems.map(itemId => {
                return new Promise((resolve, reject) => {
                    const dataset_id = this.manageType === 'datasets' ? itemId : null
                    const category_id = this.manageType === 'categories' ? itemId : null
                    
                    this.Admin.addAnnotatorDatasetOrCategory(
                        user_id,
                        dataset_id,
                        category_id,
                        (response) => {
                            resolve(response)
                        },
                        (error) => {
                            reject(error)
                        }
                    )
                })
            })
            
            Promise.all(promises)
                .then((responses) => {
                    this.showMessage('添加成功', 'success')
                    // 更新当前标注者的数据
                    this.updateAnnotatorData(user_id)
                })
                .catch((error) => {
                    console.log('添加失败错误:', error)
                    let errorMessage = '添加失败'
                    if (error && typeof error === 'object') {
                        if (error.response?.data?.detail) {
                            errorMessage += '：' + error.response.data.detail
                        } else if (error.message) {
                            errorMessage += '：' + error.message
                        } else if (typeof error === 'string') {
                            errorMessage += '：' + error
                        }
                    }
                    this.showMessage(errorMessage, 'error')
                })
        },
        
        /**
         * 更新标注者数据
         * 重新获取指定标注者的详细信息并更新本地数据
         * @param {Number} user_id - 标注者用户ID
         */
        updateAnnotatorData(user_id) {
            // 重新获取该标注者的详细信息
            this.Admin.getAnnotatorProfile(
                user_id,
                (profileData) => {
                    // 更新原始数据和显示数据中的该标注者信息
                    const updateData = (dataArray) => {
                        const index = dataArray.findIndex(item => item.id === user_id)
                        if (index !== -1) {
                            dataArray[index] = {
                                ...dataArray[index],
                                ...profileData
                            }
                        }
                    }
                    
                    updateData(this.originalAnnotatorStats)
                    updateData(this.annotatorStats)
                    
                    // 更新当前标注者信息
                    this.currentAnnotator = {
                        ...this.currentAnnotator,
                        ...profileData
                    }
                },
                (error) => {
                    console.error('更新标注者数据失败:', error)
                    let errorMessage = '更新数据失败'
                    try {
                        if (error && typeof error === 'object') {
                            if (error.response?.data?.detail) {
                                errorMessage += '：' + error.response.data.detail
                            } else if (error.message) {
                                errorMessage += '：' + error.message
                            }
                        } else if (typeof error === 'string') {
                            errorMessage += '：' + error
                        }
                    } catch (e) {
                        console.log('处理错误信息时出错:', e)
                        errorMessage += '：未知错误'
                    }
                    this.showMessage(errorMessage, 'error')
                }
            )
        },
        
        /**
         * 完成管理操作
         * 如果有选中项则先添加，然后关闭对话框
         */
        finishManagement() {
            if (this.selectedItems?.length) {
                // 如果有选中项，先执行添加操作
                this.addSelectedItemsAndClose()
            } else {
                // 如果没有选中项，直接关闭对话框
                this.closeManageDialog()
            }
        },

        /**
         * 添加选中项并关闭对话框
         */
        addSelectedItemsAndClose() {
            if (!this.selectedItems?.length) {
                this.closeManageDialog()
                return
            }
            
            const user_id = this.currentAnnotator.id
            const promises = this.selectedItems.map(itemId => {
                return new Promise((resolve, reject) => {
                    const dataset_id = this.manageType === 'datasets' ? itemId : null
                    const category_id = this.manageType === 'categories' ? itemId : null
                    
                    this.Admin.addAnnotatorDatasetOrCategory(
                        user_id,
                        dataset_id,
                        category_id,
                        (response) => {
                            console.log('添加成功响应:', response)
                            resolve(response)
                        },
                        (error) => {
                            console.log('添加失败错误:', error)
                            reject(error)
                        }
                    )
                })
            })
            
            Promise.all(promises)
                .then((responses) => {
                    console.log('所有添加操作完成:', responses)
                    this.showMessage('添加成功', 'success')
                    // 更新当前标注者的数据
                    this.updateAnnotatorData(user_id)
                    // 关闭对话框
                    this.closeManageDialog()
                })
                .catch((error) => {
                    console.log('添加操作失败:', error)
                    this.showMessage('添加失败：' + (error?.detail || error?.message || '未知错误'), 'error')
                    // 即使失败也不关闭对话框，让用户可以重试
                })
        },

        /**
         * 关闭管理对话框
         * 重置所有管理相关的状态变量
         */
        closeManageDialog() {
            this.manageDialog = false
            this.currentAnnotator = null
            this.selectedItems = []
            this.manageType = ''
        },
        
        /**
         * 显示消息提示
         * @param {String} message - 消息内容
         * @param {String} color - 消息颜色，默认为success
         */
        showMessage(message, color = 'success') {
            this.snackbar = {
                show: true,
                message,
                color
            }
        },
    },
}
</script>

<style scoped>
.stats-overview-card {
    height: 100%;
    transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}

.stats-overview-card:hover {
    transform: translateY(-1px);
    border-color: var(--workspace-border-strong);
    box-shadow: var(--workspace-shadow-hover) !important;
}

.stats-overview-body {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 18px !important;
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

.stats-overview-body .stats-number {
    font-variant-numeric: tabular-nums;
    line-height: 1.15;
    font-size: clamp(1.35rem, 2.2vw, 1.75rem);
    font-weight: 750;
    color: var(--workspace-ink);
    margin-bottom: 2px;
}

.stats-overview-body .stats-label {
    font-size: 0.82rem;
    color: var(--workspace-muted);
}

.table-title {
    font-size: 1.04rem;
    font-weight: 700;
    padding: 16px 20px;
    border-bottom: 1px solid var(--workspace-border);
    color: var(--workspace-ink);
}

.user-info {
    display: flex;
    align-items: center;
}

.username {
    font-weight: 650;
    font-size: 0.9rem;
    color: var(--workspace-ink);
}

.user-id {
    font-size: 0.76rem;
    color: var(--workspace-muted);
}

.stats-cell {
    display: flex;
    align-items: center;
}

.stats-cell .stats-number {
    font-size: 0.95rem;
    font-weight: 650;
    margin-bottom: 0;
    font-variant-numeric: tabular-nums;
}

.efficiency-cell {
    display: flex;
    justify-content: center;
}

.efficiency-text {
    font-size: 0.7rem;
    font-weight: 650;
}

.datasets-cell, .categories-cell {
    max-width: 220px;
}

.action-buttons {
    display: flex;
    gap: 0.5rem;
}

.annotator-stats-table {
    background: white;
}
</style>