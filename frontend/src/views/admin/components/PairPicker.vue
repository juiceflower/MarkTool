<template>
    <div class="mb-5">
        <v-alert v-if="error" type="error" class="mb-3">{{ error }}</v-alert>
        <div class="d-flex align-center ga-2 mb-2">
            <span>从当前数据集依次选两张图片</span>
            <v-spacer />
            <v-btn variant="text" :disabled="page <= 1 || loading" @click="load(page - 1)">上一页</v-btn>
            <span>第 {{ page }} 页</span>
            <v-btn variant="text" :disabled="!hasNext || loading" @click="load(page + 1)">下一页</v-btn>
        </div>
        <v-row>
            <v-col v-for="image in images" :key="image.id" cols="6" sm="4" md="3">
                <v-card :variant="first?.id === image.id ? 'tonal' : 'outlined'">
                    <v-img :src="image.file_url" height="95" contain />
                    <v-btn block variant="text" :aria-pressed="first?.id === image.id"
                        :disabled="model.length >= count" @click="select(image)">
                        #{{ image.id }} {{ image.original_name || '图片' }}
                    </v-btn>
                </v-card>
            </v-col>
        </v-row>
        <div v-if="first" class="mt-3">已选择 #{{ first.id }}，请选择配对图片</div>
        <div class="mt-3">已配置 {{ model.length }} / {{ count }} 对</div>
        <v-chip v-for="pair in model" :key="pair.join(':')" class="ma-1" closable
            @click:close="model = model.filter(item => item !== pair)">
            #{{ pair[0] }} / #{{ pair[1] }}
        </v-chip>
    </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import axios from 'axios'

const props = defineProps({
    datasetId: { type: Number, required: true },
    count: { type: Number, required: true },
})
const model = defineModel({ type: Array, required: true })
const page = ref(1)
const images = ref([])
const hasNext = ref(false)
const loading = ref(false)
const first = ref(null)
const error = ref('')

async function load(targetPage) {
    loading.value = true
    error.value = ''
    try {
        const { data } = await axios.get('/api/image/image-list-get/', {
            params: { dataset_id: props.datasetId, page: targetPage, page_size: 12 },
        })
        images.value = data.results
        page.value = targetPage
        hasNext.value = Boolean(data.next)
    } catch {
        error.value = '加载数据集图片失败'
    } finally {
        loading.value = false
    }
}

function select(image) {
    error.value = ''
    if (!first.value || first.value.id === image.id) {
        first.value = first.value ? null : image
        return
    }
    const pair = [first.value.id, image.id].sort((a, b) => a - b)
    if (model.value.some(item => item[0] === pair[0] && item[1] === pair[1])) {
        error.value = '这个图片对已经添加'
        return
    }
    model.value = [...model.value, pair]
    first.value = null
}

watch(() => props.datasetId, () => load(1), { immediate: true })
</script>
