<template>
  <div class="attachment-tray">
    <input ref="fileInput" class="visually-hidden" type="file" :accept="ACCEPTED_TYPES.join(',')" @change="onFileSelected" />
    <el-button v-if="kinds.includes('food')" class="attachment-button" @click="chooseFile('food')">
      <el-icon><Dish /></el-icon>
      食物图片
    </el-button>
    <el-button v-if="kinds.includes('medical_report')" class="attachment-button" @click="chooseFile('medical_report')">
      <el-icon><DocumentChecked /></el-icon>
      体检单
    </el-button>
    <el-button v-if="kinds.includes('question')" class="attachment-button" @click="chooseFile('question')">
      <el-icon><Picture /></el-icon>
      题目图片
    </el-button>

    <el-dialog v-model="previewVisible" title="确认图片上传" width="min(560px, 92vw)" @closed="clearSelection">
      <div v-if="previewUrl" class="preview-shell">
        <img :src="previewUrl" alt="待上传图片预览" />
      </div>
      <el-form label-position="top">
        <el-form-item label="图片用途">
          <el-radio-group v-model="selectedKind">
            <el-radio-button v-if="kinds.includes('food')" value="food">食物识别</el-radio-button>
            <el-radio-button v-if="kinds.includes('medical_report')" value="medical_report">体检单分析</el-radio-button>
            <el-radio-button v-if="kinds.includes('question')" value="question">题目解答</el-radio-button>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <el-progress v-if="uploading" :percentage="progress" :stroke-width="8" />
      <p class="safety-note">
        {{ selectedKind === 'medical_report' ? '提取结果需由你确认后才会形成建议。' : '识别结果仅作为候选，发送前仍可确认。' }}
      </p>
      <template #footer>
        <el-button :disabled="uploading" @click="previewVisible = false">取消</el-button>
        <el-button type="primary" :loading="uploading" @click="uploadFile">确认上传</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onBeforeUnmount, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Dish, DocumentChecked, Picture } from '@element-plus/icons-vue'
import chatApi from '@/api/chat'

const props = defineProps({
  profileId: { type: String, default: '' },
  kinds: { type: Array, default: () => ['food', 'medical_report'] }
})

const emit = defineEmits(['uploaded'])
const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const MAX_IMAGE_BYTES = Number(import.meta.env.VITE_MAX_IMAGE_MB || 8) * 1024 * 1024
const fileInput = ref(null)
const selectedFile = ref(null)
const selectedKind = ref('food')
const previewUrl = ref('')
const previewVisible = ref(false)
const uploading = ref(false)
const progress = ref(0)

function chooseFile(kind) {
  selectedKind.value = kind
  fileInput.value?.click()
}

function onFileSelected(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  if (!ACCEPTED_TYPES.includes(file.type)) {
    ElMessage.error('仅支持 JPG、PNG 或 WebP 图片')
    return
  }
  if (file.size > MAX_IMAGE_BYTES) {
    ElMessage.error(`图片不能超过 ${import.meta.env.VITE_MAX_IMAGE_MB || 8}MB`)
    return
  }
  selectedFile.value = file
  previewUrl.value = URL.createObjectURL(file)
  previewVisible.value = true
}

async function uploadFile() {
  if (!selectedFile.value) return
  uploading.value = true
  progress.value = 0
  try {
    const result = await chatApi.uploadAttachment(
      selectedFile.value,
      selectedKind.value,
      props.profileId,
      event => { progress.value = event.total ? Math.round((event.loaded / event.total) * 100) : 0 }
    )
    emit('uploaded', { kind: selectedKind.value, file: selectedFile.value, result })
    ElMessage.success('图片已上传')
    previewVisible.value = false
  } catch (error) {
    ElMessage.error(error.message || '图片上传失败')
  } finally {
    uploading.value = false
  }
}

function clearSelection() {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = ''
  selectedFile.value = null
  progress.value = 0
}

onBeforeUnmount(clearSelection)
</script>

<style scoped lang="scss">
.attachment-tray {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 8px;
}

.attachment-button {
  min-height: 44px;
  margin-left: 0 !important;
}

.preview-shell {
  width: 100%;
  aspect-ratio: 16 / 9;
  margin-bottom: 18px;
  border-radius: var(--radius-md);
  overflow: hidden;
  background: var(--color-primary-50);
  border: 1px solid var(--color-border);
}

.preview-shell img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.safety-note {
  color: var(--color-text-secondary);
  margin: 14px 0 0;
  line-height: 1.6;
}

.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
