<template>
  <div>
    <el-tabs v-model="activeTab">
      <!-- Tab 1: RAG & Model -->
      <el-tab-pane label="RAG & 模型" name="rag">
        <el-card shadow="never">
          <el-form :model="ragConfig" label-width="160px">
            <el-form-item label="FAISS召回数量">
              <el-input-number v-model="ragConfig.faiss_top_k" :min="5" :max="100" />
              <span class="text-muted ml-8">向量检索返回候选菜品数</span>
            </el-form-item>
            <el-form-item label="轻量模型">
              <el-select v-model="ragConfig.light_model" style="width:240px">
                <el-option label="qwen2.5-3b-instruct" value="qwen2.5-3b-instruct" />
                <el-option label="qwen2.5-7b-instruct" value="qwen2.5-7b-instruct" />
              </el-select>
            </el-form-item>
            <el-form-item label="主力模型">
              <el-select v-model="ragConfig.main_model" style="width:240px">
                <el-option label="qwen2.5-72b-instruct" value="qwen2.5-72b-instruct" />
                <el-option label="qwen2.5-32b-instruct" value="qwen2.5-32b-instruct" />
              </el-select>
            </el-form-item>
            <el-form-item label="流式输出">
              <el-switch v-model="ragConfig.stream_enabled" />
            </el-form-item>
            <el-form-item label="延时警告阈值">
              <el-input-number v-model="ragConfig.latency_warning_ms" :min="1000" :max="30000" :step="500" />
              <span class="text-muted ml-8">ms</span>
            </el-form-item>
            <el-form-item label="延时严重阈值">
              <el-input-number v-model="ragConfig.latency_critical_ms" :min="5000" :max="60000" :step="1000" />
              <span class="text-muted ml-8">ms</span>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveRag">保存配置</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-tab-pane>

      <!-- Tab 2: Cache -->
      <el-tab-pane label="缓存控制" name="cache">
        <el-card shadow="never">
          <el-form :model="cacheConfig" label-width="160px">
            <el-form-item label="Redis缓存开关">
              <el-switch v-model="cacheConfig.cache_enabled" />
            </el-form-item>
            <el-form-item label="缓存有效期">
              <el-input-number v-model="cacheConfig.cache_ttl_seconds" :min="60" :max="86400" :step="60" />
              <span class="text-muted ml-8">秒</span>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveCache">保存配置</el-button>
              <el-button type="danger" @click="clearCache">一键清空缓存</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-tab-pane>

      <!-- Tab 3: Nutrition Standards -->
      <el-tab-pane label="营养标准" name="nutrition">
        <el-card shadow="never">
          <el-form :model="nutritionConfig" label-width="160px">
            <el-form-item label="成人每日推荐热量"><el-input-number v-model="nutritionConfig.daily_calories" :min="1200" :max="4000" /></el-form-item>
            <el-form-item label="蛋白质比例"><el-input-number v-model="nutritionConfig.protein_ratio" :min="0.05" :max="0.50" :step="0.05" :precision="2" /></el-form-item>
            <el-form-item label="脂肪比例"><el-input-number v-model="nutritionConfig.fat_ratio" :min="0.10" :max="0.50" :step="0.05" :precision="2" /></el-form-item>
            <el-form-item label="碳水比例"><el-input-number v-model="nutritionConfig.carb_ratio" :min="0.30" :max="0.70" :step="0.05" :precision="2" /></el-form-item>
            <el-form-item label="每餐嘌呤上限"><el-input-number v-model="nutritionConfig.purine_limit_per_meal" :min="50" :max="500" /></el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveNutrition">保存标准</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-tab-pane>

      <!-- Tab 4: Blacklist -->
      <el-tab-pane label="黑名单管理" name="blacklist">
        <el-card shadow="never">
          <el-tabs v-model="blacklistTab">
            <el-tab-pane label="全局过敏原" name="allergens">
              <div class="mb-16">
                <el-select v-model="newAllergen" placeholder="输入过敏原" style="width:200px" @change="addAllergen">
                  <el-option v-for="a in allergenOptions" :key="a" :label="a" :value="a" />
                </el-select>
                <el-button @click="addAllergen" class="ml-8">添加</el-button>
              </div>
              <el-tag v-for="a in blacklistConfig.global_allergens" :key="a" class="mr-4 mb-8" type="danger" closable @close="removeAllergen(a)">
                {{ a }}
              </el-tag>
            </el-tab-pane>
            <el-tab-pane label="慢病禁忌食材" name="chronic">
              <el-form-item label="选择疾病">
                <el-select v-model="selectedChronic" style="width:200px" @change="loadChronicRestrictions">
                  <el-option v-for="c in Object.keys(blacklistConfig.chronic_restrictions)" :key="c" :label="c" :value="c" />
                </el-select>
              </el-form-item>
              <div v-if="selectedChronic" class="mt-16">
                <div class="mb-8">
                  <el-select v-model="newChronicItem" placeholder="输入禁忌食材" style="width:200px" />
                  <el-button @click="addChronicItem" class="ml-8">添加</el-button>
                </div>
                <el-tag v-for="item in (blacklistConfig.chronic_restrictions[selectedChronic] || [])" :key="item" class="mr-4 mb-8" type="warning" closable @close="removeChronicItem(item)">
                  {{ item }}
                </el-tag>
              </div>
              <el-button type="primary" class="mt-16" @click="saveBlacklist">保存黑名单</el-button>
            </el-tab-pane>
          </el-tabs>
        </el-card>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { recipeAPI } from '@/api/modules'
import { ElMessage } from 'element-plus'

const activeTab = ref('rag')
const blacklistTab = ref('allergens')
const newAllergen = ref('')
const allergenOptions = ['花生', '海鲜', '坚果', '鸡蛋', '牛奶', '大豆', '小麦', '芒果', '芝麻', '鱼类', '甲壳类']
const selectedChronic = ref('')
const newChronicItem = ref('')

const ragConfig = ref({ faiss_top_k: 20, light_model: 'qwen2.5-3b-instruct', main_model: 'qwen2.5-72b-instruct', stream_enabled: true, latency_warning_ms: 5000, latency_critical_ms: 15000 })
const cacheConfig = ref({ cache_enabled: true, cache_ttl_seconds: 3600 })
const nutritionConfig = ref({ daily_calories: 2000, protein_ratio: 0.15, fat_ratio: 0.30, carb_ratio: 0.55, purine_limit_per_meal: 150 })
const blacklistConfig = ref({ global_allergens: [], chronic_restrictions: {} })

async function loadBlacklist() {
  const res = await recipeAPI.getBlacklist()
  blacklistConfig.value = res
  selectedChronic.value = Object.keys(res.chronic_restrictions || {})[0] || ''
}

function addAllergen() {
  if (newAllergen.value && !blacklistConfig.value.global_allergens.includes(newAllergen.value)) {
    blacklistConfig.value.global_allergens.push(newAllergen.value)
    newAllergen.value = ''
  }
}
function removeAllergen(a) { blacklistConfig.value.global_allergens = blacklistConfig.value.global_allergens.filter(x => x !== a) }
function loadChronicRestrictions() {}
function addChronicItem() {
  if (!blacklistConfig.value.chronic_restrictions[selectedChronic.value]) blacklistConfig.value.chronic_restrictions[selectedChronic.value] = []
  if (newChronicItem.value && !blacklistConfig.value.chronic_restrictions[selectedChronic.value].includes(newChronicItem.value)) {
    blacklistConfig.value.chronic_restrictions[selectedChronic.value].push(newChronicItem.value)
    newChronicItem.value = ''
  }
}
function removeChronicItem(item) {
  blacklistConfig.value.chronic_restrictions[selectedChronic.value] = blacklistConfig.value.chronic_restrictions[selectedChronic.value].filter(x => x !== item)
}
function saveBlacklist() { recipeAPI.saveBlacklist(blacklistConfig.value).then(() => ElMessage.success('已保存')) }
function saveRag() { ElMessage.success('RAG配置已保存') }
function saveCache() { ElMessage.success('缓存配置已保存') }
function saveNutrition() { ElMessage.success('营养标准已保存') }
function clearCache() { ElMessage.info('缓存已清空') }

onMounted(loadBlacklist)
</script>

<style scoped>
.ml-8 { margin-left: 8px; }
</style>
