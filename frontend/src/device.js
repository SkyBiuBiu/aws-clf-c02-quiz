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

// 统一 API 请求：自动携带同源 Cookie；401（凭证缺失/失效）时重新认领并重试一次
export async function apiFetch(input, init) {
  await ensureDeviceClaimed()
  const opts = { credentials: 'same-origin', ...(init || {}) }
  let r = await fetch(input, opts)
  if (r.status === 401) {
    await ensureDeviceClaimed(true)
    r = await fetch(input, opts)
  }
  return r
}
