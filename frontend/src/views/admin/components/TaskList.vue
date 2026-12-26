<template>
    <div class="workspace-panel catalog-table">
        <v-data-table 
            :headers="headers" 
            :items="taskData" 
            :search="search" 
            hover
            class="catalog-data"
            :items-per-page="-1"
            hide-default-footer
        >
            <!-- 状态列自定义显示 -->
            <template v-slot:item.status="{ item }">
                <v-chip
                    :color="getStatusColor(item.status)"
                    size="small"
                    variant="tonal"
                >
                    {{ getStatusShortText(item.status) }}
                </v-chip>
            </template>

            <!-- 数据集列 -->
            <template v-slot:item.dataset_name="{ item }">
                <span>{{ item.dataset?.name || '未设置' }}</span>
            </template>

            <!-- 分类列 -->
            <template v-slot:item.category_name="{ item }">
                <span>{{ item.category?.name || '未设置' }}</span>
            </template>

            <!-- 图片数量列 -->
            <template v-slot:item.image_count="{ item }">
                <div class="d-flex align-center">
                    <v-icon size="small" color="primary" class="mr-1">mdi-image-multiple</v-icon>
                    <span>{{ item.image_count || 0 }}</span>
                </div>
            </template>

            <!-- 标注者数量列 -->
            <template v-slot:item.annotator_count="{ item }">
                <div class="d-flex align-center">
                    <v-icon size="small" color="purple" class="mr-1">mdi-account-group</v-icon>
                    <span>{{ item.annotator_count || 0 }}</span>
                </div>
            </template>

            <!-- 创建时间列 -->
            <template v-slot:item.created_at="{ item }">
                <span style="font-size: 12px">{{ formatDate(item.created_at) }}</span>
            </template>

            <!-- 操作列 -->
            <template v-slot:item.actions="{ item }">
                <div class="d-flex gap-1">
                    <v-btn
                        @click="$emit('view-detail', item)"
                        color="primary"
                        variant="outlined"
                        size="small"
                        icon="mdi-eye" aria-label="查看详情"
                    ></v-btn>
                    
                    <v-btn
                        @click="$emit('edit-task', item)"
                        color="orange"
                        variant="outlined"
                        size="small"
                        icon="mdi-pencil" aria-label="任务配置"
                    ></v-btn>

                    <v-menu>
                        <template v-slot:activator="{ props }">
                            <v-btn
                                v-bind="props"
                                color="grey"
                                variant="outlined"
                                size="small"
                                icon="mdi-dots-vertical" aria-label="更多操作"
                            ></v-btn>
                        </template>
                        <v-list>
                            <v-list-item 
                                @click="$emit('assign-images', item)"
                                :disabled="false"
                            >
                                <v-list-item-title>分配图片</v-list-item-title>
                            </v-list-item>
                            <v-list-item 
                                @click="$emit('assign-annotators', item)"
                                :disabled="item.status === 'PENDING'"
                            >
                                <v-list-item-title>分配标注者</v-list-item-title>
                            </v-list-item>
                        </v-list>
                    </v-menu>
                </div>
            </template>

            <!-- 空状态 -->
            <template v-slot:no-data>
                <div class="text-center py-8">
                    <v-icon size="64" color="grey-lighten-2">mdi-clipboard-text-off</v-icon>
                    <p class="text-grey mt-4">暂无任务数据</p>
                </div>
            </template>
        </v-data-table>
    </div>
</template>

<script>
import { ref } from 'vue'
import { getStatusShortText, getStatusColor } from '@/utils/taskStatus'

export default {
    name: 'TaskList',
    props: {
        taskData: {
            type: Array,
            default: () => []
        }
    },
    emits: ['view-detail', 'edit-task', 'assign-images', 'assign-annotators'],
    data() {
        return {
            search: ref(''),
            headers: [
                {
                    title: '任务名称',
                    key: 'name',
                    sortable: true,
                    width: '200px'
                },
                {
                    title: '描述',
                    key: 'description',
                    sortable: false,
                    width: '250px'
                },
                {
                    title: '数据集',
                    key: 'dataset_name',
                    sortable: true,
                    width: '120px'
                },
                {
                    title: '分类',
                    key: 'category_name',
                    sortable: true,
                    width: '120px'
                },
                {
                    title: '图片数',
                    key: 'image_count',
                    sortable: true,
                    width: '100px'
                },
                {
                    title: '标注者',
                    key: 'annotator_count',
                    sortable: true,
                    width: '100px'
                },
                {
                    title: '状态',
                    key: 'status',
                    sortable: true,
                    width: '100px'
                },
                {
                    title: '创建时间',
                    key: 'created_at',
                    sortable: true,
                    width: '120px'
                },
                {
                    title: '操作',
                    key: 'actions',
                    sortable: false,
                    width: '150px'
                }
            ]
        }
    },
    methods: {

        
        formatDate(dateString) {
            if (!dateString) return '-'
            const date = new Date(dateString)
            return date.toLocaleDateString('zh-CN', {
                year: 'numeric',
                month: '2-digit',
                day: '2-digit'
            })
        },
        
        getStatusShortText,
        getStatusColor
    }
}
</script>

<style scoped>
.catalog-table { overflow: hidden; min-width: 0; }
.catalog-data :deep(th) { background: #f6f8fc; }
.catalog-data :deep(td) { padding-block: 8px; }
</style>
