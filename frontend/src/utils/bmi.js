export function calculateBMI(weight, height) {
  if (!weight || !height) return null
  const heightM = height / 100
  return parseFloat((weight / (heightM * heightM)).toFixed(1))
}

export function getBMICategory(bmi) {
  if (!bmi) return ''
  if (bmi < 18.5) return '偏瘦'
  if (bmi < 24) return '正常'
  if (bmi < 28) return '偏胖'
  return '肥胖'
}
