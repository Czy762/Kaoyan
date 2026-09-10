import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useDietStore = defineStore('diet', () => {
  const currentPlan = ref(null)
  const profile = ref(null)
  const banquetProfiles = ref([])

  function setPlan(plan) {
    currentPlan.value = plan
  }

  function setProfile(p) {
    profile.value = p
  }

  function setBanquetProfiles(profiles) {
    banquetProfiles.value = profiles
  }

  function clearPlan() {
    currentPlan.value = null
  }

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
      return
    }
    if (operation.op === 'add' && Array.isArray(parent)) {
      key === '-' ? parent.push(operation.value) : parent.splice(Number(key), 0, operation.value)
      return
    }
    if (operation.op === 'replace' || operation.op === 'add') parent[key] = operation.value
  }

  function applyPlanPatch(patch, plan = currentPlan.value) {
    if (!plan) return null
    const operations = Array.isArray(patch) ? patch : patch?.operations || []
    operations.forEach(operation => applyOperation(plan, operation))
    return plan
  }

  return {
    currentPlan,
    profile,
    banquetProfiles,
    setPlan,
    setProfile,
    setBanquetProfiles,
    clearPlan,
    applyPlanPatch
  }
})
