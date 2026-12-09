import { createApp, nextTick, type Component, type Plugin } from 'vue'
import { setImmediate } from 'node:timers/promises'
import { afterEach, vi } from 'vitest'

vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })

const mounted = new Set<() => void>()
afterEach(() => {
  for (const close of mounted) close()
  vi.restoreAllMocks()
  localStorage.clear()
})

export async function settle() {
  await setImmediate()
  await nextTick()
  await setImmediate()
  await nextTick()
}

export async function mountComponent(component: Component, ...plugins: Plugin[]) {
  const container = document.createElement('div')
  document.body.append(container)
  const app = createApp(component)
  for (const plugin of plugins) app.use(plugin)
  const vm = app.mount(container)
  function close() {
    if (!mounted.delete(close)) return
    app.unmount()
    container.remove()
  }
  mounted.add(close)
  await settle()
  return { container, state: (vm.$ as unknown as { setupState: Record<string, any> }).setupState, close }
}
