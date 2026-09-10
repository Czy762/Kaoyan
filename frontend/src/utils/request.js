// Compatibility entry point. All HTTP and streaming behavior is owned by api/request.
export { default, getAccessToken, postSse } from '@/api/request'

export const streamChat = (url, params, onMessage, onEnd) => {
  const controller = new AbortController()
  import('@/api/request').then(({ postSse }) => postSse(url, params, {
    signal: controller.signal,
    onEvent: (_type, payload) => onMessage?.(payload)
  })).then(() => onEnd?.()).catch((error) => {
    if (error.name !== 'AbortError') onEnd?.(error)
  })
  return { close: () => controller.abort() }
}
