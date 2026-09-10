export function formatDateTime(datetime) {
  if (!datetime) return ''
  const date = new Date(datetime)
  return date.toLocaleString('zh-CN', { hour12: false })
}

export function formatNumber(num, decimals = 1) {
  if (num === null || num === undefined) return '-'
  return parseFloat(num).toFixed(decimals)
}

export function formatNutrition(nutrition) {
  if (!nutrition) return {}
  return {
    calories: formatNumber(nutrition.calories),
    protein: formatNumber(nutrition.protein),
    fat: formatNumber(nutrition.fat),
    carbs: formatNumber(nutrition.carbs)
  }
}
