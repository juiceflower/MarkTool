<template>
    <v-card
        style="width: 222px; height: 222px; background-color: #f4f4f4"
        @mouseenter="hovered(true)"
        @mouseleave="hovered(false)"
    >
        <v-card-item class="others" v-if="isHover">
            <template v-slot>
                <v-icon @click="modifyDialog = true" v-if="isHover">mdi-pencil-ruler</v-icon>
            </template>
            <template v-slot:append>
                <v-icon @click="deleteDialog = true" v-if="isHover">mdi-trash-can-outline</v-icon>
            </template>
        </v-card-item>
        <v-dialog v-model="modifyDialog" persistent width="auto">
            <v-card>
                <v-icon @click="modifyDialog = false" style="position: absolute; right: 0%"
                    >mdi-close</v-icon
                >
                <span style="padding: 3% 0 0 50px; font-size: large; font-weight: 800">修改</span>
                <v-sheet width="500" class="mx-auto" style="padding: 20px 50px 50px 50px">
                    <v-form ref="form">
                        <v-text-field
                            v-model="title"
                            label="标题"
                            :placeholder="cardData.title"
                            :rules="titleRules"
                        ></v-text-field>

                        <v-text-field
                            v-model="introduction"
                            label="介绍"
                            :placeholder="cardData.description"
                        ></v-text-field>

                        <v-btn @click="modify" block class="mt-2">提交</v-btn>
                    </v-form>
                </v-sheet>
            </v-card>
        </v-dialog>
        <v-dialog v-model="deleteDialog" persistent width="auto">
            <v-card style="width: 400px">
                <v-icon @click="deleteDialog = false" style="position: absolute; right: 0%"
                    >mdi-close</v-icon
                >
                <v-card-text style="padding-top: 10%">
                    你确定要{{ this.delOrRecover }}这个项目吗?</v-card-text
                ><v-card-actions>
                    <div style="position: absolute; right: 0%">
                        <v-btn @click="DelOrRecover" style="color: cadetblue">确定</v-btn>
                        <v-btn @click="deleteDialog = false">取消</v-btn>
                    </div>
                </v-card-actions>
            </v-card>
        </v-dialog>

        <v-card-item style="position: absolute; top: 10%">
            <v-card-title
                ><span>{{ cardData.title }}</span></v-card-title
            >
            <div style="font-size: 12px">
                <p>
                    <span style="color: darkcyan">截止时间&nbsp;:</span>
                    {{
                        cardData.deadline
                            .replace(RegExp('\\.[0-9]+'), '')
                            .replace('T', ' ')
                            .replace('-', '-', 1)
                            .replace('-', '-', 1)
                    }}
                </p>
            </div>
            <v-card-text style="padding: 0%">{{ cardData.description }}</v-card-text>
        </v-card-item>
        <v-card-actions style="position: absolute; right: 0%; bottom: 0%">
            <v-btn @click="toDesignPage">查看详情</v-btn>
        </v-card-actions>
    </v-card>
</template>
<script>
import { useRouter } from 'vue-router';
export default {
    props: {
        cardData: {},
    },
    data() {
        return {
            router : useRouter(),

            isHover: false,
            modifyDialog: false,
            deleteDialog: false,
            delOrRecover: '删除',
            title: this.cardData.title,
            titleRules: [
                (value) => {
                    let label = /^\s*$/
                    let reg = new RegExp(label)
                    if (value?.length > 0 && !reg.test(value)) return true
                    return 'Title cannot be empty'
                },
            ],
            introduction: this.cardData.description,
        }
    },
    methods: {
        hovered(status) {
            this.isHover = status
        },
        Collect() {
            this.$emit('handleCollectCard', this.cardData.project_id)
            this.isCollect = !this.isCollect
        },
        DelOrRecover() {
            this.$emit('handleDeleteCard', this.cardData.project_id, this.delOrRecover)
        },
        recover() {
            this.deleteDialog = true
            this.delOrRecover = '恢复'
        },
        trueDel() {
            this.deleteDialog = true
            this.delOrRecover = '彻底删除'
        },
        async modify() {
            const { valid } = await this.$refs.form.validate()
            if (valid) {
                this.$emit(
                    'handleModifyCard',
                    this.cardData.project_id,
                    this.title,
                    this.introduction,
                )
            }
        },
        toDesignPage() {
            this.router.push({
                name: 'taskDetail'
            })
        },
    },
}
</script>
<style>
.others {
    position: absolute;
    top: 0;
    left: 0;
    width: 100%;
    padding: 0;
}

span {
    cursor: default;
}
</style>
