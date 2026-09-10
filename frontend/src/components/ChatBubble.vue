<template>
  <div :class="['chat-bubble', type]">
    <div class="avatar">
      <span v-if="type === 'user'">👤</span>
      <span v-else>🤖</span>
    </div>
    <div class="content">
      <slot></slot>
    </div>
  </div>
</template>

<script setup>
defineProps({
  type: {
    type: String,
    default: 'user'
  }
})
</script>

<style scoped lang="scss">
.chat-bubble {
  display: flex;
  align-items: flex-start;
  margin-bottom: 20px;
  gap: 12px;
}

.chat-bubble.user {
  flex-direction: row-reverse;

  .content {
    background: linear-gradient(135deg, var(--color-primary) 0%, var(--color-accent) 100%);
    color: #fff;
    border-bottom-right-radius: 6px;
    box-shadow: 0 4px 16px rgba(31, 169, 113, 0.25);
  }

  .avatar {
    background: var(--color-primary);
    color: #fff;
  }
}

.chat-bubble.assistant {
  .content {
    background: #fff;
    color: var(--color-text-primary);
    border: 1px solid var(--color-border);
    border-bottom-left-radius: 6px;
    box-shadow: var(--shadow-sm);
  }

  .avatar {
    background: var(--color-primary-50);
    color: var(--color-primary);
  }
}

.avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0;
  transition: transform 0.2s ease;
}

.content {
  max-width: 70%;
  padding: 14px 18px;
  border-radius: var(--radius-lg);
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
  white-space: pre-wrap;
}
</style>