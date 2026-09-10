<template>
  <div class="dish-detail">
    <template v-if="dish">
      <div class="hero-section">
        <div class="hero-emoji">🍽️</div>
        <div class="hero-info">
          <h1>{{ dish.name }}</h1>
          <div class="hero-tags">
            <el-tag :type="categoryType[dish.category]" effect="light">{{ dish.category }}</el-tag>
            <el-tag type="info" effect="plain">{{ dish.cuisine }}</el-tag>
            <el-tag v-for="tag in dish.suitable_for" :key="tag" type="success" effect="plain">
              {{ tag }}
            </el-tag>
          </div>
        </div>
        <div class="hero-actions">
          <el-button type="primary" size="large" class="action-btn" @click="addToMenu">
            加入菜单
          </el-button>
          <el-button size="large" @click="$router.back()">返回</el-button>
        </div>
      </div>

      <div class="nutrition-grid">
        <div class="nutrition-card">
          <div class="nutrition-value">{{ dish.nutrition?.calories || '-' }}</div>
          <div class="nutrition-label">热量 (kcal)</div>
        </div>
        <div class="nutrition-card">
          <div class="nutrition-value">{{ dish.nutrition?.protein || '-' }}</div>
          <div class="nutrition-label">蛋白质 (g)</div>
        </div>
        <div class="nutrition-card">
          <div class="nutrition-value">{{ dish.nutrition?.fat || '-' }}</div>
          <div class="nutrition-label">脂肪 (g)</div>
        </div>
        <div class="nutrition-card">
          <div class="nutrition-value">{{ dish.nutrition?.carbs || '-' }}</div>
          <div class="nutrition-label">碳水 (g)</div>
        </div>
        <div class="nutrition-card">
          <div class="nutrition-value">{{ dish.nutrition?.purine || '-' }}</div>
          <div class="nutrition-label">嘌呤 (mg)</div>
        </div>
      </div>

      <div class="detail-card">
        <div class="section-title">
          <span class="title-icon">🥘</span>
          <h3>食材</h3>
        </div>
        <div class="ingredients">
          <span v-for="ing in dish.ingredients" :key="ing" class="ingredient-chip">{{ ing }}</span>
        </div>
      </div>

      <div class="detail-card">
        <div class="section-title">
          <span class="title-icon">👨‍🍳</span>
          <h3>做法步骤</h3>
        </div>
        <div class="steps-content">{{ dish.steps }}</div>
      </div>

      <div v-if="dish.allergens?.length || dish.forbidden_conditions?.length" class="detail-card warning">
        <div class="section-title">
          <span class="title-icon">⚠️</span>
          <h3>注意事项</h3>
        </div>
        <div class="warning-section" v-if="dish.allergens?.length">
          <span class="warning-label">过敏原：</span>
          <el-tag v-for="allergen in dish.allergens" :key="allergen" type="danger" effect="plain" size="small" style="margin-right: 6px;">
            {{ allergen }}
          </el-tag>
        </div>
        <div class="warning-section" v-if="dish.forbidden_conditions?.length">
          <span class="warning-label">禁忌症：</span>
          <el-tag v-for="cond in dish.forbidden_conditions" :key="cond" type="warning" effect="plain" size="small" style="margin-right: 6px;">
            {{ cond }}
          </el-tag>
        </div>
      </div>
    </template>

    <el-empty v-else description="菜谱不存在" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import dishApi from '@/api/dish'
import { ElMessage } from 'element-plus'

const route = useRoute()
const dish = ref(null)

const categoryType = {
  cold: '',
  warm_meat: 'warning',
  veg: 'success',
  soup: 'info',
  staple: 'primary'
}

onMounted(async () => {
  try {
    const res = await dishApi.getDetail(route.params.recipe_id)
    dish.value = res
  } catch (err) {
    console.error('获取菜谱详情失败:', err)
  }
})

const addToMenu = () => {
  ElMessage.success(`已将 ${dish.value?.name} 加入菜单`)
}
</script>

<style scoped lang="scss">
.dish-detail {
  .hero-section {
    background: linear-gradient(135deg, var(--color-primary-50) 0%, #fff 100%);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-lg);
    padding: 32px;
    margin-bottom: 24px;
    display: flex;
    align-items: center;
    gap: 24px;
    position: relative;
    overflow: hidden;

    &::before {
      content: '';
      position: absolute;
      top: -50%;
      right: -10%;
      width: 300px;
      height: 300px;
      background: radial-gradient(circle, var(--color-primary-100) 0%, transparent 70%);
      opacity: 0.5;
    }

    .hero-emoji {
      width: 100px;
      height: 100px;
      background: #fff;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 48px;
      box-shadow: var(--shadow-card);
      flex-shrink: 0;
      z-index: 1;
    }

    .hero-info {
      flex: 1;
      z-index: 1;

      h1 {
        font-size: 28px;
        font-weight: 700;
        color: var(--color-text-primary);
        margin: 0 0 12px;
      }

      .hero-tags {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }
    }

    .hero-actions {
      display: flex;
      flex-direction: column;
      gap: 12px;
      z-index: 1;

      .action-btn {
        border-radius: var(--radius-pill) !important;
        padding: 12px 28px !important;
        font-weight: 600 !important;
      }
    }
  }

  .nutrition-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 16px;
    margin-bottom: 24px;

    .nutrition-card {
      background: #fff;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      padding: 20px 16px;
      text-align: center;
      box-shadow: var(--shadow-card);
      transition: transform 0.2s ease, box-shadow 0.2s ease;

      &:hover {
        transform: translateY(-2px);
        box-shadow: var(--shadow-card-hover);
      }

      .nutrition-value {
        font-size: 28px;
        font-weight: 700;
        color: var(--color-primary);
        line-height: 1.2;
        margin-bottom: 6px;
      }

      .nutrition-label {
        font-size: 13px;
        color: var(--color-text-secondary);
      }
    }
  }

  .detail-card {
    background: #fff;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    padding: 24px;
    margin-bottom: 20px;
    box-shadow: var(--shadow-card);

    &.warning {
      background: linear-gradient(135deg, #FFF9F0 0%, #fff 100%);
      border-color: #F5E6CE;
    }

    .section-title {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 16px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--color-border);

      .title-icon {
        font-size: 20px;
      }

      h3 {
        font-size: 17px;
        font-weight: 600;
        color: var(--color-text-primary);
        margin: 0;
      }
    }

    .ingredients {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;

      .ingredient-chip {
        background: var(--color-primary-50);
        color: var(--color-primary-700);
        padding: 6px 14px;
        border-radius: var(--radius-pill);
        font-size: 13px;
        font-weight: 500;
        border: 1px solid var(--color-primary-100);
      }
    }

    .steps-content {
      font-size: 15px;
      line-height: 2;
      color: var(--color-text-regular);
      white-space: pre-wrap;
    }

    .warning-section {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 12px;

      &:last-child {
        margin-bottom: 0;
      }

      .warning-label {
        font-size: 14px;
        font-weight: 600;
        color: var(--color-text-primary);
        margin-right: 4px;
      }
    }
  }
}
</style>
