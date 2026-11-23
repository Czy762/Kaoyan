<!-- 统一的定制空状态：金榜书卷 SVG 插画 + 引导语 + 行动按钮（默认插槽）。
替换 Element 默认 el-empty，让各页"没数据"时也有完整产品感。 -->
<template>
  <div class="empty-state" :class="{ compact }">
    <div class="es-illust" aria-hidden="true">
      <svg viewBox="0 0 120 100" fill="none" xmlns="http://www.w3.org/2000/svg">
        <!-- 展开的书卷 -->
        <path d="M22 34c8-6 18-6 26 0v44c-8-6-18-6-26 0V34Z" fill="#FBF3EE" stroke="var(--color-primary)" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M98 34c-8-6-18-6-26 0v44c8-6 18-6 26 0V34Z" fill="#FCF2EF" stroke="var(--color-primary)" stroke-width="1.5" stroke-linejoin="round"/>
        <!-- 中缝 -->
        <line x1="48" y1="30" x2="48" y2="82" stroke="var(--color-primary-200)" stroke-width="1.5"/>
        <line x1="72" y1="30" x2="72" y2="82" stroke="var(--color-primary-200)" stroke-width="1.5"/>
        <!-- 左页文字行 -->
        <line x1="28" y1="44" x2="42" y2="44" stroke="var(--color-primary-200)" stroke-width="2" stroke-linecap="round"/>
        <line x1="28" y1="52" x2="42" y2="52" stroke="var(--color-border)" stroke-width="2" stroke-linecap="round"/>
        <line x1="28" y1="60" x2="40" y2="60" stroke="var(--color-border)" stroke-width="2" stroke-linecap="round"/>
        <!-- 右页文字行 -->
        <line x1="78" y1="44" x2="92" y2="44" stroke="var(--color-primary-200)" stroke-width="2" stroke-linecap="round"/>
        <line x1="78" y1="52" x2="92" y2="52" stroke="var(--color-border)" stroke-width="2" stroke-linecap="round"/>
        <line x1="78" y1="60" x2="90" y2="60" stroke="var(--color-border)" stroke-width="2" stroke-linecap="round"/>
        <!-- 印章：按科目换色换字 -->
        <g>
          <rect x="76" y="16" width="24" height="24" rx="3" :fill="theme.color"/>
          <text x="88" y="33" text-anchor="middle" fill="#fff" font-size="14" font-family="Songti SC, SimSun, serif">{{ theme.glyph }}</text>
        </g>
        <!-- 科目小装饰 -->
        <text v-if="theme.deco" x="20" y="22" :fill="theme.color" font-size="13" font-family="Georgia, 'Times New Roman', serif" opacity="0.85">{{ theme.deco }}</text>
        <!-- 飘带 -->
        <path d="M14 78c6 4 12 4 18 0" stroke="var(--color-accent)" stroke-width="1.5" stroke-linecap="round" opacity="0.7"/>
      </svg>
    </div>
    <p class="es-title">{{ title }}</p>
    <p v-if="sub" class="es-sub">{{ sub }}</p>
    <div v-if="$slots.default" class="es-actions">
      <slot />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  title: { type: String, default: '暂无内容' },
  sub: { type: String, default: '' },
  compact: { type: Boolean, default: false },
  // 科目主题：politics / english / math / major，默认书卷红
  subject: { type: String, default: '' }
})

const THEMES = {
  politics: { color: 'var(--red)', glyph: '政', deco: '★' },
  english:  { color: 'var(--blue)', glyph: '英', deco: 'ABC' },
  math:     { color: 'var(--green)', glyph: '数', deco: 'π' },
  major:    { color: 'var(--gold)', glyph: '专', deco: '</>' }
}

const theme = computed(() => THEMES[props.subject] || { color: 'var(--color-primary)', glyph: '空', deco: '' })
</script>

<style scoped lang="scss">
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 28px 16px;
  gap: 4px;
}
.es-illust {
  width: 104px;
  height: 88px;
  margin-bottom: 10px;
  animation: es-in 0.4s var(--ease-standard, ease) both;
}
.es-illust svg { width: 100%; height: 100%; }
.es-title { margin: 0; font-size: 15px; font-weight: 600; color: var(--color-text-primary, var(--color-text-primary)); }
.es-sub { margin: 4px 0 0; font-size: 13px; line-height: 1.6; color: var(--color-text-secondary, var(--color-text-secondary)); max-width: 30ch; }
.es-actions { margin-top: 14px; display: flex; gap: 10px; flex-wrap: wrap; justify-content: center; }
.empty-state.compact {
  padding: 14px 8px;
  gap: 2px;
}
.empty-state.compact .es-illust { width: 72px; height: 60px; margin-bottom: 6px; }
.empty-state.compact .es-title { font-size: 13px; }
.empty-state.compact .es-sub { font-size: 12px; }
.empty-state.compact .es-actions { margin-top: 10px; }
@keyframes es-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
</style>
