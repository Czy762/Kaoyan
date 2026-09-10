<template>
  <el-dialog
    v-model="visible"
    title="需求冲突提示"
    width="500px"
    :close-on-click-modal="false"
  >
    <el-alert
      v-for="(conflict, index) in conflicts"
      :key="index"
      :title="conflict"
      type="warning"
      :closable="false"
      show-icon
      style="margin-bottom: 8px;"
    />
    <template #footer>
      <el-button @click="visible = false">确定</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  conflicts: {
    type: Array,
    default: []
  }
})

const emit = defineEmits(['update:modelValue'])

const visible = ref(props.modelValue)

watch(() => props.modelValue, (val) => {
  visible.value = val
})
</script>
