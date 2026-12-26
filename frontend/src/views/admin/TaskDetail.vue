<template>
    <v-main class="fill-height">
        <v-container fluid class="pa-6">
        <div class="d-flex">
            <h1>当前任务</h1>

            <v-chip
                :text="'进行中'"
                size="x-large"
                style="position: absolute; right: 60px"
            ></v-chip>
        </div>
        <v-divider class="border-opacity-100"></v-divider>
        <v-list>
            <v-list-item
                ><v-list-item-title>任务名称</v-list-item-title>
                <v-list-item-subtitle>美食图像标注</v-list-item-subtitle></v-list-item
            >
            <v-list-item
                ><v-list-item-title>总图片数目</v-list-item-title>
                <v-list-item-subtitle>100</v-list-item-subtitle>
                <v-list-item-title>已完成</v-list-item-title>
                <v-list-item-subtitle>65</v-list-item-subtitle></v-list-item
            >
            <v-list-item
                ><v-list-item-title>截止日期</v-list-item-title>
                <v-list-item-subtitle>2025-08-15</v-list-item-subtitle></v-list-item
            >
            <v-list-item
                ><v-list-item-title>当前进度</v-list-item-title>

                <v-progress-linear
                    color="light-blue"
                    height="10"
                    model-value="10"
                    striped
                ></v-progress-linear>
            </v-list-item>
        </v-list>
        </v-container>
    </v-main>
</template>
<script>
export default {
    props: {
        cardData: {},
    },
    data() {
        return {}
    },
}
</script>
