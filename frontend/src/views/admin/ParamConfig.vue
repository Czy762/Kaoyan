<template>
  <div class="param-config">
    <div class="page-header">
      <div class="page-title">系统参数配置</div>
      <div class="page-subtitle">管理全局黑名单食材与慢性疾病忌口规则</div>
    </div>

    <div v-loading="loading" class="config-container">
      <div class="page-card config-card">
        <div class="card-header">
          <div class="card-header-left">
            <div class="card-icon icon-danger">⚠</div>
            <div>
              <div class="card-title">全局黑名单食材</div>
              <div class="card-desc">所有用户均禁用的食材，不分个体过敏原</div>
            </div>
          </div>
          <el-tag size="small" effect="light" type="danger">
            已选 {{ config.global_allergens.length }} 项
          </el-tag>
        </div>
        <el-form :model="config" label-position="top" class="config-form">
          <el-form-item>
            <el-select
              v-model="config.global_allergens"
              multiple
              filterable
              allow-create
              default-first-option
              collapse-tags
              collapse-tags-tooltip
              placeholder="选择或输入黑名单食材"
              class="chip-select"
            >
              <el-option
                v-for="item in allergenOptions"
                :key="item"
                :label="item"
                :value="item"
              />
            </el-select>
          </el-form-item>
        </el-form>
      </div>

      <div class="page-card config-card">
        <div class="card-header">
          <div class="card-header-left">
            <div class="card-icon icon-warning">⚕</div>
            <div>
              <div class="card-title">慢性疾病忌口规则</div>
              <div class="card-desc">针对不同慢性疾病自动拦截相关食材</div>
            </div>
          </div>
        </div>

        <el-form label-position="top" class="config-form">
          <div class="disease-grid">
            <div class="disease-item">
              <div class="disease-header">
                <el-tag type="warning" effect="dark" size="small">高血压</el-tag>
                <span class="disease-count">{{ config.chronic_restrictions['高血压'].length }} 项</span>
              </div>
              <el-form-item>
                <el-select
                  v-model="config.chronic_restrictions['高血压']"
                  multiple
                  filterable
                  collapse-tags
                  collapse-tags-tooltip
                  placeholder="选择高血压忌口食材"
                  class="chip-select"
                >
                  <el-option v-for="item in hypertensionOptions" :key="item" :label="item" :value="item" />
                </el-select>
              </el-form-item>
            </div>

            <div class="disease-item">
              <div class="disease-header">
                <el-tag type="warning" effect="dark" size="small">糖尿病</el-tag>
                <span class="disease-count">{{ config.chronic_restrictions['糖尿病'].length }} 项</span>
              </div>
              <el-form-item>
                <el-select
                  v-model="config.chronic_restrictions['糖尿病']"
                  multiple
                  filterable
                  collapse-tags
                  collapse-tags-tooltip
                  placeholder="选择糖尿病忌口食材"
                  class="chip-select"
                >
                  <el-option v-for="item in diabetesOptions" :key="item" :label="item" :value="item" />
                </el-select>
              </el-form-item>
            </div>

            <div class="disease-item">
              <div class="disease-header">
                <el-tag type="warning" effect="dark" size="small">痛风</el-tag>
                <span class="disease-count">{{ config.chronic_restrictions['痛风'].length }} 项</span>
              </div>
              <el-form-item>
                <el-select
                  v-model="config.chronic_restrictions['痛风']"
                  multiple
                  filterable
                  collapse-tags
                  collapse-tags-tooltip
                  placeholder="选择痛风忌口食材"
                  class="chip-select"
                >
                  <el-option v-for="item in goutOptions" :key="item" :label="item" :value="item" />
                </el-select>
              </el-form-item>
            </div>

            <div class="disease-item">
              <div class="disease-header">
                <el-tag type="warning" effect="dark" size="small">高血脂</el-tag>
                <span class="disease-count">{{ config.chronic_restrictions['高血脂'].length }} 项</span>
              </div>
              <el-form-item>
                <el-select
                  v-model="config.chronic_restrictions['高血脂']"
                  multiple
                  filterable
                  collapse-tags
                  collapse-tags-tooltip
                  placeholder="选择高血脂忌口食材"
                  class="chip-select"
                >
                  <el-option v-for="item in hyperlipidemiaOptions" :key="item" :label="item" :value="item" />
                </el-select>
              </el-form-item>
            </div>
          </div>
        </el-form>
      </div>

      <div class="action-bar">
        <el-button @click="loadConfig" :disabled="saving">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          重新加载
        </el-button>
        <el-button
          type="primary"
          :loading="saving"
          :disabled="saving"
          @click="saveConfig"
        >
          <el-icon class="btn-icon"><Check /></el-icon>
          保存配置
        </el-button>
        <span v-if="saveFeedback" :class="['save-feedback', saveFeedback.type]">
          {{ saveFeedback.msg }}
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Refresh, Check } from '@element-plus/icons-vue'
import dishApi from '@/api/dish'
import { ElMessage } from 'element-plus'

const allergenOptions = ['花生', '海鲜', '坚果', '鸡蛋', '牛奶', '大豆', '小麦', '芝麻', '芒果', '菠萝']
const hypertensionOptions = ['咸菜', '腌制品', '味精', '高盐酱油', '豆瓣酱', '腊肉', '咸鱼', '火腿']
const diabetesOptions = ['蔗糖', '葡萄糖', '蜂蜜', '甜点', '白砂糖', '红糖', '果汁', '含糖饮料']
const goutOptions = ['啤酒', '动物内脏', '沙丁鱼', '浓肉汤', '火锅', '海鲜汤', '芦笋', '蘑菇汤']
const hyperlipidemiaOptions = ['肥肉', '动物油', '油炸食品', '奶油', '蛋黄', '蟹黄', '猪油', '黄油']

const config = ref({
  global_allergens: [],
  chronic_restrictions: {
    '高血压': [],
    '糖尿病': [],
    '痛风': [],
    '高血脂': []
  }
})

const loading = ref(false)
const saving = ref(false)
const saveFeedback = ref(null)

async function loadConfig() {
  loading.value = true
  saveFeedback.value = null
  try {
    const res = await dishApi.getBlacklist()
    config.value = normalizeConfig(res)
    ElMessage.success('配置已加载')
  } catch (err) {
    console.error('获取配置失败:', err)
    ElMessage.error('加载配置失败')
  } finally {
    loading.value = false
  }
}

function normalizeConfig(res) {
  if (!res) {
    return {
      global_allergens: [],
      chronic_restrictions: { '高血压': [], '糖尿病': [], '痛风': [], '高血脂': [] }
    }
  }
  return {
    global_allergens: res.global_allergens || res.allergens || [],
    chronic_restrictions: {
      '高血压': res.chronic_restrictions?.['高血压'] || res.hypertension || [],
      '糖尿病': res.chronic_restrictions?.['糖尿病'] || res.diabetes || [],
      '痛风': res.chronic_restrictions?.['痛风'] || res.gout || [],
      '高血脂': res.chronic_restrictions?.['高血脂'] || res.hyperlipidemia || []
    }
  }
}

async function saveConfig() {
  saving.value = true
  saveFeedback.value = null
  try {
    const payload = {
      global_allergens: config.value.global_allergens,
      chronic_restrictions: config.value.chronic_restrictions
    }
    await dishApi.saveBlacklist(payload)
    saveFeedback.value = { type: 'success', msg: '✓ 保存成功' }
    ElMessage.success('配置保存成功')
    setTimeout(() => { saveFeedback.value = null }, 3000)
  } catch (err) {
    console.error('保存失败:', err)
    saveFeedback.value = { type: 'error', msg: '✗ 保存失败' }
    ElMessage.error('保存失败，请重试')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadConfig()
})
</script>

<style scoped lang="scss">
.param-config {
  .page-header {
    margin-bottom: 24px;

    .page-title {
      font-size: 22px;
      font-weight: 600;
      color: var(--color-text-primary);
    }

    .page-subtitle {
      margin-top: 4px;
      font-size: 13px;
      color: var(--color-text-secondary);
    }
  }

  .config-container {
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .page-card {
    background: var(--color-card);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-card);
    padding: 20px 22px;
  }

  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 20px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--color-border);

    .card-header-left {
      display: flex;
      align-items: center;
      gap: 14px;
    }

    .card-icon {
      width: 44px;
      height: 44px;
      border-radius: var(--radius-sm);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 22px;

      &.icon-danger {
        background: rgba(229, 99, 106, 0.1);
        color: var(--color-danger);
      }

      &.icon-warning {
        background: rgba(240, 180, 41, 0.1);
        color: var(--color-warning);
      }
    }

    .card-title {
      font-size: 16px;
      font-weight: 600;
      color: var(--color-text-primary);
    }

    .card-desc {
      margin-top: 2px;
      font-size: 12px;
      color: var(--color-text-secondary);
    }
  }

  .config-form {
    .chip-select {
      width: 100%;
    }
  }

  .disease-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 20px;
  }

  .disease-item {
    background: var(--color-primary-50);
    border: 1px solid var(--color-primary-100);
    border-radius: var(--radius-sm);
    padding: 16px;

    .disease-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;

      .disease-count {
        font-size: 12px;
        color: var(--color-text-secondary);
      }
    }
  }

  .action-bar {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 20px 22px;
    background: var(--color-card);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-card);

    .btn-icon {
      margin-right: 4px;
    }

    .save-feedback {
      margin-left: 12px;
      font-size: 13px;
      font-weight: 500;

      &.success {
        color: var(--color-success);
      }

      &.error {
        color: var(--color-danger);
      }
    }
  }

  @media (max-width: 768px) {
    .disease-grid {
      grid-template-columns: 1fr;
    }
  }
}
</style>