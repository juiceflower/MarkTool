<template>
    <div class="workspace-page profile-page">
        <MyProfile :user_id="user_id" />
    </div>
</template>
<script setup>
import MyProfile from './components/MyProfile.vue'

defineProps({
    user_id: {
        type: Number,
        required: true,
    },
})
</script>
