import { getBankId } from './bank.js'

// 匿名设备 ID：localStorage 持久化，用于区分答题记录归属
export function getDeviceId() {
  let id = localStorage.getItem('aws_quiz_device_id')
  if (!id) {
    id = (crypto.randomUUID && crypto.randomUUID()) ||
      ('dev-' + Date.now() + '-' + Math.random().toString(36).slice(2))
    localStorage.setItem('aws_quiz_device_id', id)
  }
  return id
}

let claimPromise = null

// 向服务端认领设备凭证：用当前 device_id 换 HttpOnly 签名 Cookie（兼容老用户，数据不丢）
export function ensureDeviceClaimed(force = false) {
  if (claimPromise && !force) return claimPromise
  claimPromise = (async () => {
    const did = getDeviceId()
    try {
      const r = await fetch('/api/device/claim', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_id: did }),
      })
      if (r.ok) {
        const d = await r.json()
        if (d && d.device_id && d.device_id !== did) {
          localStorage.setItem('aws_quiz_device_id', d.device_id)
        }
      }
    } catch (_) {
      // 网络异常时忽略，后续请求会按 401 自动重试认领
    }
    return getDeviceId()
  })()
  return claimPromise
}

// 用最新的 device_id 重写请求中的 device_id（URL 查询参数与 JSON 请求体），
// 兼容认领时服务端规范化/轮换 ID 导致页面持有的旧快照触发 403 的情况
function rebuildWithCurrentDevice(input, init, did) {
  let changed = false
  let url = input
  let body = init && init.body
  if (typeof input === 'string' && input.includes('device_id=')) {
    const m = input.match(/([?&]device_id=)([^&]*)/)
    if (m && decodeURIComponent(m[2] || '') !== did) {
      url = input.replace(m[0], m[1] + encodeURIComponent(did))
      changed = true
    }
  }
  if (typeof body === 'string') {
    try {
      const d = JSON.parse(body)
      if (d && typeof d === 'object' && typeof d.device_id === 'string' && d.device_id !== did) {
        body = JSON.stringify({ ...d, device_id: did })
        changed = true
      }
    } catch (_) { /* 非 JSON 请求体保持原样 */ }
  }
  if (!changed) return null
  return { input: url, init: { ...init, body } }
}

// 自动把当前题库注入 query 与 JSON body，让所有路由共享同一 bank 上下文
function injectBank(input, init) {
  const bid = getBankId()
  let url = input
  if (typeof input === 'string') {
    const q = input.indexOf('?')
    const base = q < 0 ? input : input.slice(0, q)
    const params = new URLSearchParams(q < 0 ? '' : input.slice(q + 1))
    if (bid) params.set('bank', bid)
    const qs = params.toString()
    url = qs ? base + '?' + qs : base
  }
  let opts = { credentials: 'same-origin', ...(init || {}) }
  if (typeof opts.body === 'string') {
    try {
      const d = JSON.parse(opts.body)
      if (d && typeof d === 'object' && !Array.isArray(d)) {
        opts = { ...opts, body: JSON.stringify({ ...d, bank: bid }) }
      }
    } catch (_) { /* 非 JSON 请求体保持原样 */ }
  }
  return { input: url, opts }
}

// 公开接口（题库清单 / 元信息等，无需设备凭证）：只注入当前题库，不等待设备认领，
// 避免首屏渲染被 /api/device/claim 的往返串行阻塞
export async function publicFetch(input, init) {
  const { input: url, opts } = injectBank(input, init)
  return fetch(url, opts)
}

// 统一 API 请求：自动携带同源 Cookie 与当前题库 bank；
// 401（凭证缺失/失效）重新认领并重试一次；403 且本地设备 ID 已更新则按新 ID 重试一次
export async function apiFetch(input, init) {
  await ensureDeviceClaimed()
  const { input: url, opts } = injectBank(input, init)
  let r = await fetch(url, opts)
  if (r.status === 401) {
    await ensureDeviceClaimed(true)
    const next = rebuildWithCurrentDevice(url, opts, getDeviceId())
    r = await fetch(next ? next.input : url, next ? next.init : opts)
  } else if (r.status === 403) {
    const next = rebuildWithCurrentDevice(url, opts, getDeviceId())
    if (next) r = await fetch(next.input, next.init)
  }
  return r
}
