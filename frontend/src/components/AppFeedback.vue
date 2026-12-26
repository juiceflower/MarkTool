<template>
  <ActionDialog
    v-if="pendingConfirmation"
    :model-value="true"
    :title="pendingConfirmation.title"
    :description="pendingConfirmation.description"
    :confirm-label="pendingConfirmation.confirmLabel"
    :cancel-label="pendingConfirmation.cancelLabel"
    :tone="pendingConfirmation.tone"
    @update:model-value="settleConfirmation(false)"
    @confirm="settleConfirmation(true)"
  />
  <v-snackbar v-if="appNotice" v-model="noticeVisible" :color="appNotice.tone"
    location="bottom end" :timeout="2400">
    {{ appNotice.message }}
    <template #actions>
      <v-btn icon="mdi-close" size="small" variant="text" aria-label="关闭提示" @click="noticeVisible = false" />
    </template>
  </v-snackbar>
</template>

<script setup>
import ActionDialog from './ActionDialog.vue'
import { appNotice, noticeVisible, pendingConfirmation, settleConfirmation } from '@/utils/appFeedback'
</script>
