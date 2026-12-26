<template>
  <div class="profile-shell">
    <header class="workspace-heading align-center">
      <div>
        <v-btn v-if="!isSelf" variant="text" prepend-icon="mdi-arrow-left" class="ml-n4 mb-1" @click="router.back()">
          返回用户管理
        </v-btn>
        <h1>{{ isSelf ? '个人资料' : '用户资料' }}</h1>
        <p>{{ profile.user?.username ? `@${profile.user.username}` : '加载用户信息中...' }}</p>
      </div>
      <v-btn
        v-if="isSelf"
        :color="isEditMode ? 'default' : 'primary'"
        :variant="isEditMode ? 'outlined' : 'flat'"
        :prepend-icon="isEditMode ? 'mdi-close' : 'mdi-pencil-outline'"
        @click="isEditMode ? handleCancel() : handleEdit()"
      >
        {{ isEditMode ? '取消编辑' : '编辑个人信息' }}
      </v-btn>
    </header>

    <div class="profile-grid">
      <v-card flat class="workspace-panel profile-summary-card">
        <v-avatar class="profile-avatar" size="96" color="primary" variant="tonal">
          <span v-if="avatarInitial" class="avatar-initial">{{ avatarInitial }}</span>
          <v-icon v-else size="44">mdi-account</v-icon>
        </v-avatar>
        <h2 class="profile-name">{{ profile.user?.username || '—' }}</h2>
        <p class="profile-email">{{ profile.user?.email || '未填写邮箱' }}</p>
        <div class="profile-badges">
          <v-chip size="small" :color="profile.user?.is_staff ? 'primary' : 'secondary'" variant="tonal">
            {{ profile.user?.is_staff ? '管理员' : '标注者' }}
          </v-chip>
          <v-chip size="small" :color="profile.user?.is_active === false ? 'error' : 'success'" variant="tonal">
            {{ profile.user?.is_active === false ? '已停用' : '正常' }}
          </v-chip>
        </div>
      </v-card>

      <v-card v-if="isEditMode" flat class="workspace-panel profile-detail-card">
        <v-card-title class="detail-title">
          <v-icon size="20" color="primary">mdi-account-edit-outline</v-icon>
          编辑个人信息
        </v-card-title>
        <v-card-text class="pa-5">
          <v-row>
            <v-col cols="12" sm="6">
              <v-text-field
                v-model="formData.username"
                prepend-inner-icon="mdi-account-outline"
                label="用户名"
                variant="outlined"
                density="compact"
                readonly
                hint="用户名不可修改"
                persistent-hint
              />
            </v-col>
            <v-col cols="12" sm="6">
              <v-select
                v-model="formData.gender"
                :items="genderOptions"
                item-title="text"
                item-value="value"
                label="性别"
                variant="outlined"
                density="compact"
                prepend-inner-icon="mdi-gender-male-female"
              />
            </v-col>
            <v-col cols="12" sm="6">
              <v-text-field
                v-model.number="formData.age"
                prepend-inner-icon="mdi-calendar-outline"
                label="年龄"
                type="number"
                variant="outlined"
                density="compact"
                min="1"
                max="120"
              />
            </v-col>
            <v-col cols="12" sm="6">
              <v-text-field
                v-model="formData.company"
                prepend-inner-icon="mdi-office-building-outline"
                label="所属单位"
                variant="outlined"
                density="compact"
              />
            </v-col>
            <v-col cols="12">
              <v-switch
                v-model="formData.is_art_related"
                label="从事艺术相关专业"
                color="primary"
                hide-details
              />
            </v-col>
          </v-row>
          <v-divider class="my-5" />
          <div class="d-flex justify-end ga-3">
            <v-btn variant="outlined" @click="handleCancel">取消</v-btn>
            <v-btn color="primary" variant="flat" prepend-icon="mdi-content-save-outline" @click="handleSave">
              保存更改
            </v-btn>
          </div>
        </v-card-text>
      </v-card>

      <v-card v-else flat class="workspace-panel profile-detail-card">
        <v-card-title class="detail-title">
          <v-icon size="20" color="primary">mdi-card-account-details-outline</v-icon>
          基础信息
        </v-card-title>
        <v-card-text class="pa-5">
          <dl class="info-grid">
            <div class="info-cell">
              <dt>用户名</dt>
              <dd>{{ profile.user?.username || '—' }}</dd>
            </div>
            <div class="info-cell">
              <dt>电子邮箱</dt>
              <dd>{{ profile.user?.email || '—' }}</dd>
            </div>
            <div class="info-cell">
              <dt>性别</dt>
              <dd>{{ getGenderText(profile.gender) }}</dd>
            </div>
            <div class="info-cell">
              <dt>年龄</dt>
              <dd>{{ profile.age ?? '未填写' }}</dd>
            </div>
            <div class="info-cell">
              <dt>所属单位</dt>
              <dd>{{ profile.company || '未填写' }}</dd>
            </div>
            <div class="info-cell">
              <dt>艺术相关专业</dt>
              <dd>{{ profile.is_art_related ? '是' : '否' }}</dd>
            </div>
          </dl>
        </v-card-text>
      </v-card>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useMemberStore } from '@/stores/member'
import { useAdminStore } from '@/stores/admin'

const Member = useMemberStore()
const Admin = useAdminStore()
const router = useRouter()

const props = defineProps({
  user_id: {
    type: Number,
    required: true,
  },
})

const isSelf = computed(() => props.user_id === Member.id)
const profile = ref({
  user: {
    username: '',
    email: '',
    id: '',
    is_staff: false,
    is_active: true,
  },
  gender: '',
  age: null,
  company: '',
  is_art_related: false,
})

const formData = ref({
  username: '',
  gender: '',
  age: null,
  company: '',
  is_art_related: false,
})

const genderOptions = [
  { text: '男', value: 'M' },
  { text: '女', value: 'F' },
  { text: '未知', value: 'U' },
]

const isEditMode = ref(false)
const avatarInitial = computed(() => (profile.value.user?.username || '').slice(0, 1).toUpperCase())

function initialize() {
  isEditMode.value = false
  if (isSelf.value) {
    Member.getUserInfoBySelf(
      (data) => {
        profile.value = data
      },
      (error) => {
        console.log('获取自己信息失败:', error)
      },
    )
  } else {
    Admin.getUserProfile(props.user_id, (data) => {
      profile.value = data
    })
  }
}

watch(() => props.user_id, initialize, { immediate: true })

function handleEdit() {
  if (!isSelf.value) return
  isEditMode.value = true
  formData.value = {
    username: profile.value.user?.username || '',
    gender: profile.value.gender || 'U',
    age: profile.value.age ?? null,
    company: profile.value.company || '',
    is_art_related: Boolean(profile.value.is_art_related),
  }
}

function handleCancel() {
  isEditMode.value = false
}

function getGenderText(gender) {
  const option = genderOptions.find((opt) => opt.value === gender)
  return option ? option.text : '未知'
}

function handleSave() {
  Member.updateUserInfo(
    {
      gender: formData.value.gender,
      age: formData.value.age === '' ? null : formData.value.age,
      company: formData.value.company,
      is_art_related: formData.value.is_art_related,
    },
    (response) => {
      isEditMode.value = false
      profile.value = response
    },
    (error) => {
      console.log('更新失败', error)
    },
  )
}
</script>

<style scoped>
.profile-shell {
  max-width: 1080px;
  margin-inline: auto;
}

.profile-grid {
  display: grid;
  grid-template-columns: minmax(220px, 280px) minmax(0, 1fr);
  gap: var(--workspace-gap);
  align-items: start;
}

.profile-summary-card {
  background: white;
  padding: 28px 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 8px;
}

.profile-avatar {
  border: 2px solid var(--workspace-border);
}

.avatar-initial {
  font-size: 2rem;
  font-weight: 700;
}

.profile-name {
  margin-top: 8px;
  font-size: 1.2rem;
  font-weight: 700;
  color: var(--workspace-ink);
  overflow-wrap: anywhere;
}

.profile-email {
  font-size: 0.875rem;
  color: var(--workspace-muted);
  overflow-wrap: anywhere;
}

.profile-badges {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-top: 6px;
}

.profile-detail-card {
  background: white;
}

.detail-title {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--workspace-border);
  font-size: 1.02rem;
  font-weight: 700;
  color: var(--workspace-ink);
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px 20px;
}

.info-cell {
  padding: 12px 14px;
  border-radius: 10px;
  background: #f7f9fc;
  border: 1px solid var(--workspace-border);
}

.info-cell dt {
  font-size: 0.78rem;
  color: var(--workspace-muted);
  margin-bottom: 4px;
}

.info-cell dd {
  font-size: 0.96rem;
  font-weight: 600;
  color: var(--workspace-ink);
  overflow-wrap: anywhere;
}

@media (max-width: 760px) {
  .profile-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .info-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
