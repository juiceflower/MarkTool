<template>
  <v-dialog :model-value="modelValue" :persistent="busy" max-width="460"
    scrim="rgba(15, 23, 42, 0.48)" :z-index="2600"
    :aria-labelledby="titleId"
    @after-enter="focusCancel" @update:model-value="visible => { if (!visible) dismiss() }">
    <v-card rounded="lg" elevation="12" class="action-card">
      <div class="action-header">
        <v-avatar :color="tone" variant="tonal" size="42">
          <v-icon :icon="icon || (tone === 'error' ? 'mdi-alert-outline' : 'mdi-information-outline')" />
        </v-avatar>
        <h2 :id="titleId">{{ title }}</h2>
        <v-btn icon="mdi-close" aria-label="关闭确认框" variant="text" size="small" :disabled="busy" @click="dismiss" />
      </div>
      <v-card-text v-if="description || $slots.default" class="action-body">
        <p v-if="description">{{ description }}</p>
        <slot />
      </v-card-text>
      <v-card-actions class="action-footer">
        <v-btn ref="cancelButton" variant="text" :disabled="busy" @click="dismiss">{{ cancelLabel }}</v-btn>
        <v-btn :color="tone" variant="flat" :loading="busy" @click="$emit('confirm')">{{ confirmLabel }}</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup>
import { ref, useId } from 'vue'

const props = defineProps({
  modelValue: Boolean,
  busy: Boolean,
  title: { type: String, required: true },
  description: { type: String, default: '' },
  confirmLabel: { type: String, default: '确认' },
  cancelLabel: { type: String, default: '取消' },
  tone: { type: String, default: 'primary' },
  icon: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'confirm'])
const titleId = useId()
const cancelButton = ref(null)
function focusCancel() {
  if (!props.busy) cancelButton.value?.$el.focus()
}
function dismiss() {
  if (!props.busy) emit('update:modelValue', false)
}
</script>

<style scoped>
.action-header { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 12px; padding: 20px 20px 0; }
.action-header h2 { font-size: 1.125rem; font-weight: 700; line-height: 1.4; }
.action-body { padding: 14px 20px !important; color: rgba(var(--v-theme-on-surface), .84); }
.action-body p { line-height: 1.65; }
.action-footer { justify-content: flex-end; padding: 14px 20px 20px; gap: 8px; }
</style>
