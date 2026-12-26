<template>
    <v-card v-if="reviewResult" class="mb-6" elevation="2">
        <v-card-title class="bg-info text-white">
            <v-icon class="mr-2">mdi-chart-bar</v-icon>
            自动审核结果
            <v-spacer></v-spacer>
            <v-btn
                icon="mdi-close"
                variant="text"
                size="small"
                @click="$emit('close')"
                class="text-white"
            ></v-btn>
        </v-card-title>
        <v-card-text class="pa-6">
            <!-- 统计概览 -->
            <v-row class="mb-4">
                <v-col cols="12" md="4">
                    <v-card elevation="1" class="text-center pa-4">
                        <v-icon size="40" color="primary" class="mb-2">mdi-image-multiple</v-icon>
                        <div class="text-h5 font-weight-bold">{{ reviewResult.total_images }}</div>
                        <div class="text-subtitle-2">总图片数</div>
                    </v-card>
                </v-col>
                <v-col cols="12" md="4">
                    <v-card elevation="1" class="text-center pa-4">
                        <v-icon size="40" color="success" class="mb-2">mdi-check-circle</v-icon>
                        <div class="text-h5 font-weight-bold">{{ reviewResult.qualified_images }}</div>
                        <div class="text-subtitle-2">合格图片</div>
                    </v-card>
                </v-col>
                <v-col cols="12" md="4">
                    <v-card elevation="1" class="text-center pa-4">
                        <v-icon size="40" color="error" class="mb-2">mdi-close-circle</v-icon>
                        <div class="text-h5 font-weight-bold">{{ reviewResult.unqualified_images }}</div>
                        <div class="text-subtitle-2">不合格图片</div>
                    </v-card>
                </v-col>
            </v-row>

            <!-- 审核时间信息 -->
            <v-row class="mb-4">
                <v-col cols="12">
                    <v-card elevation="1" class="pa-4">
                        <div class="d-flex align-center justify-space-between">
                            <div class="d-flex align-center">
                                <v-icon color="info" class="mr-2">mdi-clock-outline</v-icon>
                                <span class="text-subtitle-1">审核时间：{{ formatDateTime(reviewResult.review_time) }}</span>
                            </div>
                            <v-chip 
                                :color="getQualityRateColor(qualityRate)" 
                                variant="flat"
                                class="text-white"
                            >
                                合格率：{{ qualityRate }}%
                            </v-chip>
                        </div>
                    </v-card>
                </v-col>
            </v-row>
            
            <!-- 不合格图片详情 -->
            <div v-if="reviewResult.unqualified_details && reviewResult.unqualified_details.length > 0" class="mt-6">
                <v-divider class="mb-4"></v-divider>
                <div class="d-flex align-center justify-space-between mb-3">
                    <h3 class="text-h6">不合格图片详情</h3>
                    <v-btn
                        variant="text"
                        size="small"
                        @click="showDetails = !showDetails"
                        :prepend-icon="showDetails ? 'mdi-chevron-up' : 'mdi-chevron-down'"
                    >
                        {{ showDetails ? '收起' : '展开' }}详情
                    </v-btn>
                </div>
                
                <v-expand-transition>
                    <div v-show="showDetails">
                        <v-list density="compact" class="bg-grey-lighten-5 rounded">
                            <v-list-item
                                v-for="(detail, index) in reviewResult.unqualified_details"
                                :key="index"
                                class="mb-1"
                            >
                                <template v-slot:prepend>
                                    <v-icon color="error" size="small">mdi-alert-circle</v-icon>
                                </template>
                                <v-list-item-title class="text-body-2">
                                    {{ detail.filename || detail.image_name || `图片 ${index + 1}` }}
                                </v-list-item-title>
                                <v-list-item-subtitle class="text-caption">
                                    {{ detail.reason || detail.error_message || '标注质量不符合要求' }}
                                </v-list-item-subtitle>
                            </v-list-item>
                        </v-list>
                    </div>
                </v-expand-transition>
            </div>

            <!-- 无不合格图片时的提示 -->
            <div v-else-if="reviewResult.unqualified_images === 0" class="mt-6">
                <v-alert
                    type="success"
                    variant="tonal"
                    class="text-center"
                >
                    <v-icon class="mr-2">mdi-check-circle</v-icon>
                    恭喜！所有图片都通过了自动审核
                </v-alert>
            </div>
        </v-card-text>
    </v-card>
</template>

<script>
export default {
    name: 'AutoReviewResult',
    props: {
        reviewResult: {
            type: Object,
            default: null
        }
    },
    emits: ['close'],
    data() {
        return {
            showDetails: false
        }
    },
    computed: {
        // 计算合格率
        qualityRate() {
            if (!this.reviewResult || this.reviewResult.total_images === 0) return 0
            return Math.round((this.reviewResult.qualified_images / this.reviewResult.total_images) * 100)
        }
    },
    methods: {
        // 格式化日期时间
        formatDateTime(dateString) {
            if (!dateString) return '未知时间'
            const date = new Date(dateString)
            return date.toLocaleString('zh-CN', {
                year: 'numeric',
                month: '2-digit',
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit'
            })
        },

        // 根据合格率获取颜色
        getQualityRateColor(rate) {
            if (rate >= 90) return 'success'
            if (rate >= 70) return 'warning'
            return 'error'
        }
    }
}
</script>

<style scoped>
.v-card {
    border-radius: 12px;
}

.v-card-title {
    border-radius: 12px 12px 0 0;
}

.text-h5 {
    font-weight: 600;
}

.v-list-item {
    border-radius: 8px;
    background-color: white;
    margin-bottom: 4px;
}

.v-alert {
    border-radius: 8px;
}
</style>