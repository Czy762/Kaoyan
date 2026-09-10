<template>
  <div class="dish-card" tabindex="0" role="button" @click="$emit('view', dish.recipe_id)" @keydown.enter="$emit('view', dish.recipe_id)">
    <div class="dish-number">{{ index }}</div>
    <div class="card-top">
      <div class="dish-thumb">
        <el-icon class="thumb-icon"><Food /></el-icon>
      </div>
      <div class="dish-name">{{ dish.name }}</div>
    </div>
    <div class="dish-body">
      <div class="dish-meta">
        <span class="meta-item" v-if="dish.price">
          <component :is="MoneyIcon" />
          <span class="meta-value">¥{{ dish.price }}</span>
        </span>
        <span class="meta-item" v-if="dish.nutrition?.calories">
          <component :is="FireIcon" />
          <span class="meta-value">{{ dish.nutrition.calories }} kcal</span>
        </span>
      </div>
      <div class="dish-tags" v-if="dish.ingredients?.length">
        <span class="tag" v-for="(ing, i) in dish.ingredients.slice(0, 4)" :key="i">{{ ing }}</span>
        <span class="tag tag-more" v-if="dish.ingredients.length > 4">+{{ dish.ingredients.length - 4 }}</span>
      </div>
    </div>
    <div class="dish-actions">
      <button class="btn-pill btn-remove" v-if="showRemove" aria-label="移除菜品" @click.stop="$emit('remove', dish)">
        <component :is="CloseIcon" />
      </button>
      <button class="btn-pill btn-add" aria-label="添加菜品" @click.stop="$emit('add', dish)">
        <component :is="PlusIcon" />
      </button>
    </div>
  </div>
</template>

<script setup>
import { markRaw } from 'vue'
import { Plus, Close, Orange, Coin, Food } from '@element-plus/icons-vue'

const PlusIcon = markRaw(Plus)
const CloseIcon = markRaw(Close)
const FireIcon = markRaw(Orange)
const MoneyIcon = markRaw(Coin)

defineProps({
  dish: {
    type: Object,
    required: true
  },
  index: {
    type: Number,
    default: 1
  },
  showRemove: {
    type: Boolean,
    default: false
  }
})

defineEmits(['view', 'add', 'remove'])

</script>

<style scoped lang="scss">
.dish-card {
  position: relative;
  background: #fff;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
  cursor: pointer;
  height: 100%;
  box-sizing: border-box;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 28px rgba(31, 58, 43, 0.1);
  }
}

.dish-number {
  position: absolute;
  top: 14px;
  left: 14px;
  width: 28px;
  height: 28px;
  background: var(--color-primary);
  color: #fff;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  z-index: 1;
}

.card-top {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.dish-thumb {
  width: 64px;
  height: 64px;
  border-radius: var(--radius-md);
  background: var(--color-primary-50);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.thumb-icon {
  font-size: 30px;
  color: var(--color-primary);
}

.dish-name {
  flex: 1;
  min-width: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--color-text-primary);
  line-height: 1.4;
  margin-top: 6px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.dish-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
  min-width: 0;
}

.dish-meta {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.meta-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--color-text-secondary);
  white-space: nowrap;

  svg {
    width: 14px;
    height: 14px;
    flex-shrink: 0;
  }

  &.price {
    color: var(--color-primary);
    font-weight: 600;
  }
}

.meta-value {
  font-variant-numeric: tabular-nums;
}

.dish-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 6px;
  align-content: flex-start;
}

.tag {
  display: inline-block;
  padding: 2px 8px;
  background: var(--color-primary-50);
  color: var(--color-primary);
  font-size: 12px;
  border-radius: var(--radius-sm);
  line-height: 1.5;
  white-space: nowrap;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;

  &.tag-more {
    background: var(--color-primary-100);
    color: var(--color-text-secondary);
  }
}

.dish-actions {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: auto;
  padding-top: 4px;
  gap: 8px;
  border-top: 1px dashed var(--color-border);
}

.btn-pill {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
  flex-shrink: 0;

  svg {
    width: 14px;
    height: 14px;
  }
}

.btn-add {
  background: var(--color-primary);
  color: #fff;

  &:hover {
    background: var(--color-primary-hover);
    transform: scale(1.08);
  }
}

.btn-remove {
  background: #fff;
  color: var(--color-text-muted);
  border: 1px solid var(--color-border);

  &:hover {
    color: #ef4444;
    border-color: #fecaca;
    background: #fef2f2;
  }
}
</style>
