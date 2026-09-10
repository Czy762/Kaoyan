import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import periodPlansApi from '@/api/periodPlans'

function decodePointerSegment(value) {
  return value.replace(/~1/g, '/').replace(/~0/g, '~')
}

function applyOperation(target, operation) {
  const parts = operation.path.split('/').slice(1).map(decodePointerSegment)
  const key = parts.pop()
  const parent = parts.reduce((node, part) => node?.[part], target)
  if (parent == null || key == null) return
  if (operation.op === 'remove') {
    Array.isArray(parent) ? parent.splice(Number(key), 1) : delete parent[key]
  } else if (operation.op === 'add' && Array.isArray(parent)) {
    key === '-' ? parent.push(operation.value) : parent.splice(Number(key), 0, operation.value)
  } else if (operation.op === 'add' || operation.op === 'replace') {
    parent[key] = operation.value
  }
}

export const usePeriodPlanStore = defineStore('periodPlan', () => {
  const plan = ref(null)
  const nutrition = ref(null)
  const loading = ref(false)
  const error = ref('')
  const horizon = ref(7)

  const days = computed(() => plan.value?.days || [])
  const version = computed(() => plan.value?.version ?? 0)

  function reconcile(result) {
    if (result?.plan) plan.value = result.plan
    else if (result?.days) plan.value = result
    else if (result?.patch || result?.operations) {
      const operations = result.patch || result.operations
      operations.forEach(operation => applyOperation(plan.value, operation))
      if (result.version !== undefined) plan.value.version = result.version
    }
    return plan.value
  }

  async function createPlan(profileId) {
    loading.value = true
    error.value = ''
    try {
      const result = await periodPlansApi.create({ profile_id: profileId, days: horizon.value })
      plan.value = result.plan || result
      return plan.value
    } catch (exception) {
      error.value = exception.message || '周期计划生成失败'
      throw exception
    } finally {
      loading.value = false
    }
  }

  async function loadPlan(planId) {
    loading.value = true
    try {
      plan.value = await periodPlansApi.get(planId)
      nutrition.value = await periodPlansApi.nutrition(planId).catch(() => null)
      return plan.value
    } finally {
      loading.value = false
    }
  }

  async function lockMeals(locks) {
    const result = await periodPlansApi.updateLocks(plan.value.id, {
      expected_version: version.value,
      locks
    })
    return reconcile(result)
  }

  async function replan(request) {
    loading.value = true
    try {
      const result = await periodPlansApi.replan(plan.value.id, {
        expected_version: version.value,
        ...request
      })
      return reconcile(result)
    } finally {
      loading.value = false
    }
  }

  async function checkin(data) {
    const result = await periodPlansApi.checkin(plan.value.id, {
      expected_version: version.value,
      ...data
    })
    return reconcile(result)
  }

  return { plan, nutrition, loading, error, horizon, days, version, createPlan, loadPlan, lockMeals, replan, checkin, reconcile }
})
