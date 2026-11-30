export function formatCalendarDate(date: string) {
  const [year, month, day] = date.split('-').map(Number);
  return `${year}年${month}月${day}日`;
}

export function formatMoney(amount: number | null, currency: string) {
  if (amount === null) return '待估算';
  return new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatDistance(km: number) {
  return `${km.toLocaleString('zh-CN', { maximumFractionDigits: 2 })} 公里`;
}
