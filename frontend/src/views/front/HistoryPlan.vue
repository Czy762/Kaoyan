<template>
  <div class="history-plan">
    <div class="page-header">
      <div class="header-text">
        <h2>历史膳食方案</h2>
        <p>查看和管理您的膳食规划历史记录</p>
      </div>
      <div class="header-stats">
        <div class="stat-item">
          <span class="stat-value">{{ total }}</span>
          <span class="stat-label">总方案</span>
        </div>
      </div>
    </div>

    <div class="plan-cards">
      <div
        v-for="plan in plans"
        :key="plan.id"
        class="plan-card"
        @click="viewDetail(plan)"
      >
        <div class="plan-header">
          <el-tag :type="plan.kind === 'single' ? 'success' : 'warning'" effect="light" round>
            {{ plan.kind === 'single' ? '单人餐' : '多人宴席' }}
          </el-tag>
          <span class="plan-date">{{ formatDateTime(plan.created_at) }}</span>
        </div>

        <div class="plan-body">
          <div class="plan-stat">
            <span class="stat-num">{{ plan.dishes?.length || 0 }}</span>
            <span class="stat-desc">菜品数</span>
          </div>
          <div class="plan-stat">
            <span class="stat-num">{{ plan.total_nutrition?.calories || '-' }}</span>
            <span class="stat-desc">总热量 kcal</span>
          </div>
          <div class="plan-stat">
            <span class="stat-num">{{ plan.total_nutrition?.protein || '-' }}</span>
            <span class="stat-desc">蛋白质 g</span>
          </div>
        </div>

        <div class="plan-footer">
          <span class="plan-notes" v-if="plan.notes">{{ plan.notes }}</span>
          <div class="plan-actions">
            <el-button text type="primary" @click.stop="viewDetail(plan)">查看详情</el-button>
          </div>
        </div>
      </div>

      <el-empty v-if="!plans.length" description="暂无历史方案" />
    </div>

    <div class="pagination-wrapper">
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="total"
        layout="total, prev, pager, next"
        background
        @change="fetchPlans"
      />
    </div>

    <el-dialog v-model="showDetail" title="方案详情" width="800px">
      <el-card v-if="selectedPlan" shadow="never" class="detail-dialog-card">
        <template #header>
          <div class="dialog-header">
            <span>{{ selectedPlan.kind === 'single' ? '单人餐' : '多人宴席' }} · {{ selectedPlan.total_nutrition?.calories || 0 }} kcal</span>
          </div>
        </template>
        <el-table :data="selectedPlan.dishes" border>
          <el-table-column prop="name" label="菜品名称" />
          <el-table-column prop="category" label="分类" />
          <el-table-column label="食材">
            <template #default="{ row }">
              {{ row.ingredients?.join('、') }}
            </template>
          </el-table-column>
          <el-table-column label="热量(kcal)">
            <template #default="{ row }">
              {{ row.nutrition?.calories }}
            </template>
          </el-table-column>
        </el-table>

        <NutritionChart :data="selectedPlan.total_nutrition" style="margin-top: 20px;" />
      </el-card>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import dietApi from '@/api/diet'
import NutritionChart from '@/components/NutritionChart.vue'
import { formatDateTime } from '@/utils/format'

const plans = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)
const showDetail = ref(false)
const selectedPlan = ref(null)

onMounted(() => {
  fetchPlans()
})

const fetchPlans = async () => {
  try {
    const res = await dietApi.getHistory({ page: currentPage.value, page_size: pageSize.value })
    plans.value = res.items
    total.value = res.total
  } catch (err) {
    console.error('获取历史方案失败:', err)
  }
}

const viewDetail = (plan) => {
  selectedPlan.value = plan
  showDetail.value = true
}
</script>

<style scoped lang="scss">
.history-plan {
  .page-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 24px;

    .header-text {
      h2 {
        font-size: 24px;
        font-weight: 600;
        color: var(--color-text-primary);
        margin: 0 0 4px;
      }

      p {
        font-size: 14px;
        color: var(--color-text-secondary);
        margin: 0;
      }
    }

    .header-stats {
      display: flex;
      gap: 24px;

      .stat-item {
        text-align: center;

        .stat-value {
          display: block;
          font-size: 28px;
          font-weight: 700;
          color: var(--color-primary);
        }

        .stat-label {
          font-size: 13px;
          color: var(--color-text-secondary);
        }
      }
    }
  }

  .plan-cards {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 20px;
    margin-bottom: 24px;
  }

  .plan-card {
    background: #fff;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    padding: 22px;
    box-shadow: var(--shadow-card);
    cursor: pointer;
    transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
    display: flex;
    flex-direction: column;

    &:hover {
      transform: translateY(-4px);
      box-shadow: var(--shadow-card-hover);
      border-color: var(--color-primary-200);
    }

    .plan-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
      padding-bottom: 14px;
      border-bottom: 1px solid var(--color-border);

      .plan-date {
        font-size: 12px;
        color: var(--color-text-muted);
      }
    }

    .plan-body {
      display: flex;
      gap: 12px;
      margin-bottom: 16px;

      .plan-stat {
        flex: 1;
        text-align: center;
        background: var(--color-primary-50);
        border-radius: var(--radius-sm);
        padding: 12px 8px;

        .stat-num {
          display: block;
          font-size: 20px;
          font-weight: 700;
          color: var(--color-primary);
          line-height: 1.2;
        }

        .stat-desc {
          font-size: 12px;
          color: var(--color-text-secondary);
          margin-top: 2px;
        }
      }
    }

    .plan-footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-top: auto;

      .plan-notes {
        font-size: 13px;
        color: var(--color-text-secondary);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        flex: 1;
        margin-right: 12px;
      }

      .plan-actions {
        display: flex;
        gap: 4px;
        flex-shrink: 0;
      }
    }
  }

  .pagination-wrapper {
    display: flex;
    justify-content: center;
    margin-top: 24px;
  }

  .dialog-header {
    font-size: 16px;
    font-weight: 600;
    color: var(--color-text-primary);
  }

  .detail-dialog-card {
    border: none;
    box-shadow: none;
  }
}
</style>
