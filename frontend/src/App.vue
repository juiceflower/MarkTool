<script setup>
import { RouterView } from 'vue-router'
import NavBar from './components/NavBar.vue'
import AppFeedback from './components/AppFeedback.vue'

function pageKey(route) {
  const identity = route.params.userTaskId ?? route.params.id ?? route.params.user_id ?? route.params.taskId ?? ''
  return `${String(route.name)}:${identity}:${route.params.imageId ?? ''}`
}
</script>

<template>
  <v-app>
    <NavBar />
    <v-main>
      <RouterView v-slot="{ Component, route }">
        <component :is="Component" :key="pageKey(route)" />
      </RouterView>
    </v-main>
    <AppFeedback />
  </v-app>
</template>
