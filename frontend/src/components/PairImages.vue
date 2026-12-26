<template>
    <div class="pair-images">
        <div
            v-for="(side, index) in sides"
            :key="side.side"
            class="pair-side text-center"
            :class="{ 'pair-side--clickable': clickable }"
            @click="clickable && $emit('select', side, index)"
        >
            <v-img :src="side.file_url" :height="height" :alt="index === 0 ? '左图' : '右图'" contain eager>
                <template #placeholder>
                    <div class="pair-placeholder">
                        <v-progress-circular indeterminate size="22" width="2" color="primary" />
                    </div>
                </template>
                <template #error>
                    <div class="pair-placeholder text-caption">图片加载失败</div>
                </template>
            </v-img>
            <div class="text-caption mt-1">{{ index === 0 ? '左图' : '右图' }} · #{{ side.id }}</div>
        </div>
    </div>
</template>

<script setup>
defineProps({
    sides: { type: Array, required: true },
    height: { type: [String, Number], default: 260 },
    clickable: { type: Boolean, default: false },
})
defineEmits(['select'])
</script>

<style scoped>
.pair-images { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: clamp(6px, 1.2vw, 14px); }
.pair-side { min-width: 0; overflow-wrap: anywhere; }
.pair-side--clickable { cursor: zoom-in; }
.pair-side :deep(.v-img) { border-radius: 7px; }
.pair-placeholder {
    display: grid;
    place-items: center;
    width: 100%;
    height: 100%;
    background: rgba(148, 163, 184, 0.14);
    border-radius: 7px;
}
</style>
