// 当前题库状态：localStorage 持久化 + URL ?bank= 同步，切库由 apiFetch 自动注入所有 API 请求
const KEY = 'aws_quiz_bank'
export const DEFAULT_BANK = 'clf-c02'
let knownIds = ['clf-c02', 'soa-c03']
let current = null
const listeners = new Set()

export function setKnownBanks(ids) {
  if (Array.isArray(ids) && ids.length) knownIds = ids.slice()
}

export function initBank() {
  const urlId = new URLSearchParams(window.location.search).get('bank')
  let id = urlId || localStorage.getItem(KEY) || DEFAULT_BANK
  if (!knownIds.includes(id)) id = DEFAULT_BANK
  current = id
  try { localStorage.setItem(KEY, id) } catch (e) { /* 隐私模式忽略 */ }
  return id
}

export function getBankId() {
  if (!current) return initBank()
  return current
}

export function setBankId(id) {
  if (!knownIds.includes(id) || id === current) return false
  current = id
  try { localStorage.setItem(KEY, id) } catch (e) { /* ignore */ }
  try {
    const u = new URL(window.location.href)
    u.searchParams.set('bank', id)
    window.history.replaceState({}, '', u.pathname + u.search + u.hash)
  } catch (e) { /* ignore */ }
  for (const fn of listeners) { try { fn(id) } catch (e) { /* ignore */ } }
  return true
}

export function onBankChange(fn) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}
