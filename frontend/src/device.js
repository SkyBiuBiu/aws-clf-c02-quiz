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
