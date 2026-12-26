<template>
  <div class="workspace-page">
    <header class="workspace-heading align-center">
      <div class="d-flex align-center ga-2">
        <v-btn icon="mdi-arrow-left" variant="text" aria-label="返回" @click="$router.back()" />
        <h1>图片详情 · ID: {{ imageId }}</h1>
      </div>
    </header>
    <v-card flat class="workspace-panel">
        
        <v-card-text v-if="loading">
          <v-row justify="center">
            <v-col cols="auto">
              <v-progress-circular indeterminate color="primary"></v-progress-circular>
            </v-col>
          </v-row>
        </v-card-text>
        
        <v-card-text v-else-if="imageInfo">
          <v-row>
            <!-- 图片预览 -->
            <v-col cols="12" md="6">
              <v-card variant="outlined">
                <v-card-title>图片预览</v-card-title>
                <v-card-text>
                  <v-img
                    :src="getImageUrl(imageInfo.file_url)"
                    max-height="500"
                    contain
                  ></v-img>
                </v-card-text>
              </v-card>
            </v-col>
            
            <!-- 基础信息 -->
            <v-col cols="12" md="6">
              <v-card variant="outlined">
                <v-card-title>基础信息</v-card-title>
                <v-card-text>
                  <v-list>
                    <v-list-item>
                      <v-list-item-title>图片ID</v-list-item-title>
                      <v-list-item-subtitle>{{ imageInfo.id }}</v-list-item-subtitle>
                    </v-list-item>
                    <v-list-item>
                      <v-list-item-title>文件大小</v-list-item-title>
                      <v-list-item-subtitle>{{ formatFileSize(imageInfo.size_bytes) }}</v-list-item-subtitle>
                    </v-list-item>
                    <v-list-item>
                      <v-list-item-title>图片尺寸</v-list-item-title>
                      <v-list-item-subtitle>{{ imageInfo.width }}x{{ imageInfo.height }}</v-list-item-subtitle>
                    </v-list-item>
                    <v-list-item>
                      <v-list-item-title>文件格式</v-list-item-title>
                      <v-list-item-subtitle>{{ imageInfo.image_format }}</v-list-item-subtitle>
                    </v-list-item>
                    <v-list-item>
                      <v-list-item-title>上传时间</v-list-item-title>
                      <v-list-item-subtitle>{{ formatDate(imageInfo.uploaded_at) }}</v-list-item-subtitle>
                    </v-list-item>
                    <v-list-item v-if="imageInfo.uploader">
                      <v-list-item-title>上传者</v-list-item-title>
                      <v-list-item-subtitle>{{ imageInfo.uploader.username }}</v-list-item-subtitle>
                    </v-list-item>
                    <v-list-item v-if="imageInfo.category">
                      <v-list-item-title>分类</v-list-item-title>
                      <v-list-item-subtitle>{{ imageInfo.category.name }}</v-list-item-subtitle>
                    </v-list-item>
                    <v-list-item v-if="imageInfo.source">
                      <v-list-item-title>来源</v-list-item-title>
                      <v-list-item-subtitle>
                        <a :href="imageInfo.source.url" target="_blank" class="text-decoration-none">
                          {{ imageInfo.source.name }}
                        </a>
                      </v-list-item-subtitle>
                    </v-list-item>
                  </v-list>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>
          
          <!-- 自定义元数据（metadata.csv） -->
          <v-row class="mt-4" v-if="imageInfo.metadata && Object.keys(imageInfo.metadata).length > 0">
            <v-col cols="12">
              <v-card variant="outlined">
                <v-card-title>自定义元数据</v-card-title>
                <v-card-text>
                  <v-row dense>
                    <v-col v-for="(val, key) in imageInfo.metadata" :key="key" cols="12" sm="6" md="4">
                      <div class="pa-3 rounded border">
                        <div class="text-caption text-medium-emphasis">{{ key }}</div>
                        <div class="text-body-2 font-weight-medium">{{ val }}</div>
                      </div>
                    </v-col>
                  </v-row>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>

          <!-- 数据集信息 -->
          <v-row class="mt-4" v-if="imageInfo.datasets && imageInfo.datasets.length > 0">
            <v-col cols="12">
              <v-card variant="outlined">
                <v-card-title>所属数据集</v-card-title>
                <v-card-text>
                  <v-chip-group>
                    <v-chip
                      v-for="dataset in imageInfo.datasets"
                      :key="dataset.id"
                      color="primary"
                      variant="outlined"
                    >
                      {{ dataset.name }}
                    </v-chip>
                  </v-chip-group>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>
          
          <!-- 历史扩展信息（仅在存在数据时展示） -->
          <v-row class="mt-4" v-if="crawlInfo.has_data || exifInfo.has_data">
            <v-col cols="12" md="6" v-if="crawlInfo.has_data">
              <v-card variant="outlined">
                <v-card-title class="d-flex align-center">
                  爬取信息
                  <v-spacer></v-spacer>
                  <v-btn
                    size="small"
                    @click="loadCrawlInfo"
                    :loading="crawlInfoLoading"
                    icon
                  >
                    <v-icon>mdi-refresh</v-icon>
                  </v-btn>
                </v-card-title>
                <v-card-text>
                  <div v-if="crawlInfoLoading" class="text-center">
                    <v-progress-circular indeterminate size="24"></v-progress-circular>
                  </div>
                  <div v-else-if="crawlInfo.has_data">
                    <v-list>
                      <v-list-item>
                        <v-list-item-title>原始URL</v-list-item-title>
                        <v-list-item-subtitle>
                          <a :href="crawlInfo.data.original_url" target="_blank" class="text-decoration-none">
                            {{ crawlInfo.data.original_url }}
                          </a>
                        </v-list-item-subtitle>
                      </v-list-item>
                      <v-list-item>
                        <v-list-item-title>下载URL</v-list-item-title>
                        <v-list-item-subtitle>
                          <a :href="crawlInfo.data.download_url" target="_blank" class="text-decoration-none">
                            {{ crawlInfo.data.download_url }}
                          </a>
                        </v-list-item-subtitle>
                      </v-list-item>
                      <v-list-item v-if="crawlInfo.data.title">
                        <v-list-item-title>标题</v-list-item-title>
                        <v-list-item-subtitle>{{ crawlInfo.data.title }}</v-list-item-subtitle>
                      </v-list-item>
                      <v-list-item v-if="crawlInfo.data.views">
                        <v-list-item-title>观看数</v-list-item-title>
                        <v-list-item-subtitle>{{ crawlInfo.data.views }}</v-list-item-subtitle>
                      </v-list-item>
                      <v-list-item v-if="crawlInfo.data.downloads">
                        <v-list-item-title>下载数</v-list-item-title>
                        <v-list-item-subtitle>{{ crawlInfo.data.downloads }}</v-list-item-subtitle>
                      </v-list-item>
                      <v-list-item v-if="crawlInfo.data.crawled_at">
                        <v-list-item-title>爬取时间</v-list-item-title>
                        <v-list-item-subtitle>{{ formatDate(crawlInfo.data.crawled_at) }}</v-list-item-subtitle>
                      </v-list-item>
                    </v-list>
                    
                    <!-- 标签 -->
                    <div v-if="crawlInfo.data.tags && crawlInfo.data.tags.length > 0" class="mt-3">
                      <v-chip-group>
                        <v-chip
                          v-for="(tag, index) in crawlInfo.data.tags"
                          :key="index"
                          size="small"
                          variant="outlined"
                        >
                          {{ tag }}
                        </v-chip>
                      </v-chip-group>
                    </div>
                  </div>
                  <div v-else class="text-center text-grey">
                    暂无爬取信息
                  </div>
                </v-card-text>
              </v-card>
            </v-col>
            
            <!-- 相机参数 -->
            <v-col cols="12" md="6" v-if="exifInfo.has_data">
              <v-card variant="outlined">
                <v-card-title class="d-flex align-center">
                  相机参数 (EXIF)
                  <v-spacer></v-spacer>
                  <v-btn
                    size="small"
                    @click="loadExifInfo"
                    :loading="exifInfoLoading"
                    icon
                  >
                    <v-icon>mdi-refresh</v-icon>
                  </v-btn>
                </v-card-title>
                <v-card-text>
                  <div v-if="exifInfoLoading" class="text-center">
                    <v-progress-circular indeterminate size="24"></v-progress-circular>
                  </div>
                  <div v-else-if="exifInfo.has_data">
                    <v-list>
                      <v-list-item v-if="exifInfo.data.camera">
                        <v-list-item-title>相机型号</v-list-item-title>
                        <v-list-item-subtitle>{{ exifInfo.data.camera }}</v-list-item-subtitle>
                      </v-list-item>
                      <v-list-item v-if="exifInfo.data.iso">
                        <v-list-item-title>ISO</v-list-item-title>
                        <v-list-item-subtitle>{{ exifInfo.data.iso }}</v-list-item-subtitle>
                      </v-list-item>
                      <v-list-item v-if="exifInfo.data.shutter_speed">
                        <v-list-item-title>快门速度</v-list-item-title>
                        <v-list-item-subtitle>{{ exifInfo.data.shutter_speed }}</v-list-item-subtitle>
                      </v-list-item>
                      <v-list-item v-if="exifInfo.data.lens">
                        <v-list-item-title>镜头</v-list-item-title>
                        <v-list-item-subtitle>{{ exifInfo.data.lens }}</v-list-item-subtitle>
                      </v-list-item>
                    </v-list>
                  </div>
                  <div v-else class="text-center text-grey">
                    暂无相机参数信息
                  </div>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>
          
          <!-- 预处理信息 -->
          <v-row class="mt-4" v-if="preprocessInfo.has_data">
            <v-col cols="12">
              <v-card variant="outlined">
                <v-card-title class="d-flex align-center">
                  预处理信息 (HW)
                  <v-spacer></v-spacer>
                  <v-btn
                    size="small"
                    @click="loadPreprocessInfo"
                    :loading="preprocessInfoLoading"
                    icon
                  >
                    <v-icon>mdi-refresh</v-icon>
                  </v-btn>
                </v-card-title>
                <v-card-text>
                  <div v-if="preprocessInfoLoading" class="text-center">
                    <v-progress-circular indeterminate size="24"></v-progress-circular>
                  </div>
                  <div v-else-if="preprocessInfo.has_data">
                    <v-row>
                      <v-col cols="12" md="3" v-if="preprocessInfo.data.exposure">
                        <v-card variant="outlined" class="pa-3">
                          <div class="text-subtitle-2">曝光</div>
                          <div class="text-body-1">{{ preprocessInfo.data.exposure }}</div>
                        </v-card>
                      </v-col>
                      <v-col cols="12" md="3" v-if="preprocessInfo.data.dynamic_range">
                        <v-card variant="outlined" class="pa-3">
                          <div class="text-subtitle-2">动态范围</div>
                          <div class="text-body-1">{{ preprocessInfo.data.dynamic_range }}</div>
                        </v-card>
                      </v-col>
                      <v-col cols="12" md="3" v-if="preprocessInfo.data.contrast">
                        <v-card variant="outlined" class="pa-3">
                          <div class="text-subtitle-2">明暗对比</div>
                          <div class="text-body-1">{{ preprocessInfo.data.contrast }}</div>
                        </v-card>
                      </v-col>
                      <v-col cols="12" md="3" v-if="preprocessInfo.data.semantics">
                        <v-card variant="outlined" class="pa-3">
                          <div class="text-subtitle-2">语义信息</div>
                          <div class="text-body-1">{{ preprocessInfo.data.semantics }}</div>
                        </v-card>
                      </v-col>
                    </v-row>
                  </div>
                  <div v-else class="text-center text-grey">
                    暂无预处理信息
                  </div>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>
          
          <!-- 操作按钮 -->
          <v-row class="mt-4">
            <v-col cols="12">
              <v-card variant="outlined">
                <v-card-title>操作</v-card-title>
                <v-card-text>
                  <v-btn
                    color="primary"
                    @click="downloadImage"
                    class="mr-2"
                  >
                    <v-icon left>mdi-download</v-icon>
                    下载图片
                  </v-btn>
                  <v-btn
                    color="error"
                    @click="deleteImage"
                    :loading="deleting"
                  >
                    <v-icon left>mdi-delete</v-icon>
                    删除图片
                  </v-btn>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>
        </v-card-text>
        
        <v-card-text v-else>
          <v-alert type="error">
            加载图片信息失败
          </v-alert>
        </v-card-text>
      </v-card>

    <!-- 消息提示 -->
    <v-snackbar v-model="snackbar.show" :color="snackbar.color">
      {{ snackbar.message }}
    </v-snackbar>
  </div>
</template>

<script>
import axios from 'axios'
import { confirmAction, notify } from '@/utils/appFeedback'

export default {
  name: 'ImageDetail',
  props: {
    id: {
      type: String,
      required: true
    }
  },
  
  data() {
    return {
      imageId: this.id,
      loading: true,
      deleting: false,
      
      // 图片基础信息
      imageInfo: null,
      
      // 爬取信息
      crawlInfo: { has_data: false, data: {} },
      crawlInfoLoading: false,
      
      // 相机参数
      exifInfo: { has_data: false, data: {} },
      exifInfoLoading: false,
      
      // 预处理信息
      preprocessInfo: { has_data: false, data: {} },
      preprocessInfoLoading: false,
      
      // 消息提示
      snackbar: {
        show: false,
        message: '',
        color: 'success'
      }
    }
  },
  
  mounted() {
    this.loadImageInfo()
    this.loadCrawlInfo()
    this.loadExifInfo()
    this.loadPreprocessInfo()
  },
  
  methods: {
    // 加载图片基础信息
    async loadImageInfo() {
      this.loading = true
      try {
        const response = await axios.get('/api/image/image-info-get/', {
          params: { image_id: this.imageId }
        })
        this.imageInfo = response.data
      } catch (error) {
        this.showMessage('加载图片信息失败', 'error')
      } finally {
        this.loading = false
      }
    },
    
    // 加载爬取信息
    async loadCrawlInfo() {
      this.crawlInfoLoading = true
      try {
        const response = await axios.get('/api/image/image-crawlinfo-get/', {
          params: { image_id: this.imageId }
        })
        this.crawlInfo = response.data
      } catch (error) {
        this.showMessage('加载爬取信息失败', 'error')
      } finally {
        this.crawlInfoLoading = false
      }
    },
    
    // 加载相机参数
    async loadExifInfo() {
      this.exifInfoLoading = true
      try {
        const response = await axios.get('/api/image/image-exif-get/', {
          params: { image_id: this.imageId }
        })
        this.exifInfo = response.data
      } catch (error) {
        this.showMessage('加载相机参数失败', 'error')
      } finally {
        this.exifInfoLoading = false
      }
    },
    
    // 加载预处理信息
    async loadPreprocessInfo() {
      this.preprocessInfoLoading = true
      try {
        const response = await axios.get('/api/image/image-preprocess-info-hw-get/', {
          params: { image_id: this.imageId }
        })
        this.preprocessInfo = response.data
      } catch (error) {
        this.showMessage('加载预处理信息失败', 'error')
      } finally {
        this.preprocessInfoLoading = false
      }
    },
    
    // 下载图片
    downloadImage() {
      if (this.imageInfo) {
        const link = document.createElement('a')
        link.href = this.getImageUrl(this.imageInfo.file_url)
        link.download = `image_${this.imageId}.${this.imageInfo.image_format}`
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        this.showMessage('开始下载图片', 'success')
      }
    },
    
    // 删除图片
    async deleteImage() {
      if (!await confirmAction({ title: '删除图片？', description: '删除后无法恢复。', confirmLabel: '删除图片', tone: 'error' })) return
      
      this.deleting = true
      try {
        await axios.delete('/api/image/single-image/', {
          data: { id: parseInt(this.imageId) }
        })
        
        notify('图片已删除。')
        this.$router.replace({ name: 'photoManage' })
        
      } catch (error) {
        this.showMessage(error.response?.data?.detail || '删除失败', 'error')
      } finally {
        this.deleting = false
      }
    },
    
    // 工具方法
    getImageUrl(fileUrl) {
      // 直接使用文件URL，通过vite代理配置访问图片静态资源
      return fileUrl || null
    },
    
    formatFileSize(bytes) {
      if (bytes === 0) return '0 Bytes'
      const k = 1024
      const sizes = ['Bytes', 'KB', 'MB', 'GB']
      const i = Math.floor(Math.log(bytes) / Math.log(k))
      return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
    },
    
    formatDate(dateString) {
      return new Date(dateString).toLocaleString('zh-CN')
    },
    
    showMessage(message, color = 'success') {
      this.snackbar = {
        show: true,
        message,
        color
      }
    }
  }
}
</script>

<style scoped>
.text-decoration-none {
  text-decoration: none;
}
</style>