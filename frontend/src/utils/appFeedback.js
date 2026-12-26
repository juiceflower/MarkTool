import { ref, shallowRef } from 'vue'

export const pendingConfirmation = shallowRef(null)
export const appNotice = shallowRef(null)
export const noticeVisible = ref(false)

export function confirmAction(options) {
  if (pendingConfirmation.value) return Promise.resolve(false)
  return new Promise(resolve => { pendingConfirmation.value = { ...options, resolve } })
}

export function settleConfirmation(confirmed) {
  const confirmation = pendingConfirmation.value
  pendingConfirmation.value = null
  confirmation?.resolve(confirmed)
}

export function notify(message, tone = 'success') {
  appNotice.value = { message, tone }
  noticeVisible.value = true
}
