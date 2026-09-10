<template>
  <div class="voice-recorder">
    <el-button
      class="voice-button"
      :type="isRecording ? 'danger' : 'default'"
      :loading="transcribing"
      :aria-label="isRecording ? '结束录音' : '开始语音输入'"
      @click="isRecording ? stopRecording() : startRecording()"
    >
      <el-icon><VideoPause v-if="isRecording" /><Microphone v-else /></el-icon>
      {{ isRecording ? `结束录音 ${elapsedText}` : transcribing ? '正在转写' : '语音输入' }}
    </el-button>

    <el-dialog v-model="reviewVisible" title="确认语音转写" width="min(520px, 92vw)" @closed="resetTranscript">
      <p class="review-tip">请检查并修改转写内容，确认后才会填入对话输入框。</p>
      <el-input
        v-model="transcript"
        type="textarea"
        :rows="5"
        aria-label="语音转写文本"
        data-transcript-review
      />
      <template #footer>
        <el-button @click="reviewVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!transcript.trim()" @click="confirmTranscript">确认使用</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Microphone, VideoPause } from '@element-plus/icons-vue'
import chatApi from '@/api/chat'

const emit = defineEmits(['confirmed'])

const MAX_DURATION_SECONDS = Number(import.meta.env.VITE_MAX_AUDIO_SECONDS || 60)
const MAX_AUDIO_BYTES = Number(import.meta.env.VITE_MAX_AUDIO_MB || 15) * 1024 * 1024
const recorder = ref(null)
const mediaStream = ref(null)
const chunks = ref([])
const isRecording = ref(false)
const transcribing = ref(false)
const elapsed = ref(0)
const timer = ref(null)
const reviewVisible = ref(false)
const transcript = ref('')

const elapsedText = computed(() => `${String(Math.floor(elapsed.value / 60)).padStart(2, '0')}:${String(elapsed.value % 60).padStart(2, '0')}`)

function supportedMimeType() {
  const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']
  return candidates.find(type => window.MediaRecorder?.isTypeSupported?.(type)) || ''
}

function releaseStream() {
  mediaStream.value?.getTracks().forEach(track => track.stop())
  mediaStream.value = null
  if (timer.value) window.clearInterval(timer.value)
  timer.value = null
  isRecording.value = false
}

async function startRecording() {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    ElMessage.error('当前浏览器不支持语音录入')
    return
  }

  try {
    mediaStream.value = await navigator.mediaDevices.getUserMedia({ audio: true })
    const mimeType = supportedMimeType()
    recorder.value = new MediaRecorder(mediaStream.value, mimeType ? { mimeType } : undefined)
    chunks.value = []
    elapsed.value = 0
    recorder.value.ondataavailable = event => {
      if (event.data?.size) chunks.value.push(event.data)
    }
    recorder.value.onstop = handleRecordingComplete
    recorder.value.start(500)
    isRecording.value = true
    timer.value = window.setInterval(() => {
      elapsed.value += 1
      if (elapsed.value >= MAX_DURATION_SECONDS) stopRecording()
    }, 1000)
  } catch (error) {
    releaseStream()
    ElMessage.error(error.name === 'NotAllowedError' ? '麦克风权限被拒绝，请在浏览器设置中允许访问' : '无法开始录音')
  }
}

function stopRecording() {
  if (recorder.value?.state === 'recording') recorder.value.stop()
  releaseStream()
}

async function handleRecordingComplete() {
  const type = recorder.value?.mimeType || 'audio/webm'
  const blob = new Blob(chunks.value, { type })
  chunks.value = []
  recorder.value = null

  if (!blob.size) return
  if (blob.size > MAX_AUDIO_BYTES) {
    ElMessage.error(`录音文件不能超过 ${import.meta.env.VITE_MAX_AUDIO_MB || 15}MB`)
    return
  }

  transcribing.value = true
  try {
    const extension = type.includes('mp4') ? 'm4a' : 'webm'
    const file = new File([blob], `voice-${Date.now()}.${extension}`, { type })
    const result = await chatApi.transcribe(file)
    transcript.value = result.transcript || result.text || ''
    if (!transcript.value.trim()) throw new Error('未识别到有效语音')
    reviewVisible.value = true
  } catch (error) {
    ElMessage.error(error.message || '语音转写失败，请重试')
  } finally {
    transcribing.value = false
  }
}

function confirmTranscript() {
  emit('confirmed', transcript.value.trim())
  reviewVisible.value = false
}

function resetTranscript() {
  transcript.value = ''
}

onBeforeUnmount(() => {
  if (recorder.value?.state === 'recording') recorder.value.stop()
  releaseStream()
})
</script>

<style scoped lang="scss">
.voice-button {
  min-height: 44px;
}

.review-tip {
  margin: 0 0 12px;
  color: var(--color-text-secondary);
  line-height: 1.6;
}
</style>
