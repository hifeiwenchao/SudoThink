import assert from 'node:assert/strict'
import { readFileSync, mkdtempSync, writeFileSync, rmSync } from 'node:fs'
import { test, after } from 'node:test'
import { setImmediate as flush } from 'node:timers/promises'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { JSDOM } from 'jsdom'
import { parse, compileScript, compileTemplate } from '@vue/compiler-sfc'
import ts from 'typescript'
const dom = new JSDOM('<html><body></body></html>', { url: 'https://admin.example.com/', pretendToBeVisual: true })
Object.assign(globalThis, { window: dom.window, document: dom.window.document, Document: dom.window.Document, MouseEvent: dom.window.MouseEvent, Element: dom.window.Element, HTMLElement: dom.window.HTMLElement, SVGElement: dom.window.SVGElement, Node: dom.window.Node, MutationObserver: dom.window.MutationObserver, getComputedStyle: dom.window.getComputedStyle, requestAnimationFrame: dom.window.requestAnimationFrame, cancelAnimationFrame: dom.window.cancelAnimationFrame, ResizeObserver: class { observe() {} unobserve() {} disconnect() {} } })
const { createApp, nextTick } = await import('vue')
const { default: ElementPlus } = await import('element-plus')
const folder = mkdtempSync(fileURLToPath(new URL('../../node_modules/.admin-articles-', import.meta.url)))
after(() => { rmSync(folder, { recursive: true, force: true }); dom.window.close() })
const transpile = (source: string) => ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const bridge = 'const http = { get: (...args) => globalThis.__articleHttp.get(...args), post: (...args) => globalThis.__articleHttp.post(...args), delete: (...args) => globalThis.__articleHttp.delete(...args), put: (...args) => globalThis.__articleHttp.put(...args) }'
writeFileSync(`${folder}/admin.mjs`, transpile(readFileSync(new URL('../api/admin.ts', import.meta.url), 'utf8').replace("import http from './http'", bridge)))
const { descriptor } = parse(readFileSync(new URL('../views/AdminArticles.vue', import.meta.url), 'utf8'))
const script = compileScript(descriptor, { id: 'admin-articles-test' })
writeFileSync(`${folder}/component.mjs`, transpile(script.content.replace("import { ElMessage, ElMessageBox } from 'element-plus'", 'const ElMessage = { success() {} }; const ElMessageBox = { confirm: (...args) => globalThis.__articleConfirm(...args) }').replace("import { onBeforeRouteLeave } from 'vue-router'", 'const onBeforeRouteLeave = guard => { globalThis.__articleLeave = guard }').replace(/(['"])@\/api\/admin\1/g, JSON.stringify(pathToFileURL(`${folder}/admin.mjs`).href))))
const template = compileTemplate({ source: descriptor.template!.content, filename: 'AdminArticles.vue', id: 'admin-articles-test', compilerOptions: { bindingMetadata: script.bindings, expressionPlugins: ['typescript'] } })
writeFileSync(`${folder}/template.mjs`, transpile(template.code))
const Component = (await import(pathToFileURL(`${folder}/component.mjs`).href)).default
Component.render = (await import(pathToFileURL(`${folder}/template.mjs`).href)).render
const row = { id: 1, title: '文章', slug: 'a', deleted_at: null, is_published: true, view_count: 0, created_at: '', author: { id: 1, username: 'a' } }
async function settle() { await flush(); await nextTick(); await flush(); await nextTick() }
async function mount(get: (params: any) => Promise<any> = async () => ({ items: [row], total: 1 })) {
  const requests: any[] = [], posts: string[] = [], saves: any[] = []
  Object.assign(globalThis, { __articleConfirm: async () => {}, __articleHttp: { get: async (url: string, { params }: any = {}) => { if (url === '/admin/articles/featured') return { featured_article_ids: [2, 1], articles: [{ ...row, id: 2, title: '文章二' }, row] }; requests.push(params); return get(params) }, post: async (url: string) => { posts.push(url) }, delete: async () => {}, put: async (_: string, data: any) => { saves.push(data); return { ...data, articles: [] } } } })
  const container = document.createElement('div'); document.body.append(container)
  const app = createApp(Component); app.use(ElementPlus)
  const vm = app.mount(container) as any; await settle()
  return { container, state: vm.$.setupState, requests, posts, saves, close() { app.unmount(); container.remove() } }
}
test('search and recycle filter reset pagination and offer recoverable deletion', async () => {
  const view = await mount(); try {
    view.state.page = 4; view.state.keyword = 'vue'; await view.state.search(); await settle()
    assert.equal(view.requests.at(-1).page, 1)
    view.state.status = 'trash'; await settle()
    assert.equal(view.requests.at(-1).status, 'trash')
    assert.match(view.container.textContent!, /恢复/)
    assert.doesNotMatch(view.container.textContent!, /永久删除|不可恢复/)
    await view.state.handleRestore(1); assert.deepEqual(view.posts, ['/admin/articles/1/restore'])
  } finally { view.close() }
})

test('featured changes protect route leave and refresh until successfully saved', async () => {
  const view = await mount()
  try {
    const leave = () => (globalThis as any).__articleLeave()
    const unload = () => { const event = new dom.window.Event('beforeunload', { cancelable: true }); window.dispatchEvent(event); return event.defaultPrevented }
    assert.equal(await leave(), true)
    assert.equal(unload(), false)
    view.state.moveFeatured(1, -1); await nextTick()
    assert.match(view.container.textContent!, /有未保存的修改/)
    Object.assign(globalThis, { __articleConfirm: async () => { throw new Error('cancel') } })
    assert.equal(await leave(), false)
    assert.equal(unload(), true)
    const put = (globalThis as any).__articleHttp.put
    ;(globalThis as any).__articleHttp.put = async () => { throw new Error('network') }
    await view.state.saveFeatured()
    assert.equal(unload(), true, 'failed saves retain dirty protection')
    ;(globalThis as any).__articleHttp.put = put
    await view.state.saveFeatured(); await nextTick()
    assert.equal(await leave(), true)
    assert.equal(unload(), false)
    view.state.clearFeatured(); await nextTick()
    assert.equal(unload(), true)
    Object.assign(globalThis, { __articleConfirm: async () => {} })
    assert.equal(await leave(), true)
    let finish!: (value: any) => void
    ;(globalThis as any).__articleHttp.put = () => new Promise(resolve => { finish = resolve })
    const pending = view.state.saveFeatured()
    assert.equal(await leave(), false)
    assert.equal(unload(), true)
    finish({ featured_article_ids: [], articles: [] }); await pending
    assert.equal(unload(), false)
  } finally { view.close() }
  const event = new dom.window.Event('beforeunload', { cancelable: true }); window.dispatchEvent(event)
  assert.equal(event.defaultPrevented, false)
})

test('unmounting during a failed featured save leaves disposed state untouched', async () => {
  const view = await mount()
  let reject!: (error: Error) => void
  ;(globalThis as any).__articleHttp.put = () => new Promise((_resolve, fail) => { reject = fail })
  view.state.clearFeatured()
  const pending = view.state.saveFeatured()
  view.close()
  reject(new Error('network')); await pending
  assert.equal(view.state.featuredSaving, true)
  assert.equal(view.state.featuredSaveError, '')
})
test('errors display retry and an empty removed last page moves backward', async () => {
  let fail = true
  const view = await mount(async (params) => { if (fail) throw new Error('network'); return { items: params.page > 1 ? [] : [row], total: 1 } })
  try {
    assert.match(view.container.textContent!, /重新加载/)
    fail = false; view.state.page = 2; await view.state.load(); await settle()
    assert.equal(view.state.page, 1); assert.equal(view.state.list.length, 1)
  } finally { view.close() }
})
test('a slow old response cannot overwrite a newer article search', async () => {
  let finish!: (data: any) => void
  const view = await mount(async (params) => params.q === 'old' ? new Promise(resolve => { finish = resolve }) : { items: [{ ...row, title: params.q || 'initial' }], total: 1 })
  try {
    view.state.keyword = 'old'; view.state.search(); await settle()
    view.state.keyword = 'new'; view.state.search(); await settle()
    finish({ items: [{ ...row, title: 'old' }], total: 1 }); await settle()
    assert.match(view.container.textContent!, /new/)
    assert.doesNotMatch(view.container.textContent!, /old/)
  } finally { view.close() }
})

test('featured article settings support clear and explicit save from article management', async () => {
  const view = await mount(async () => ({ items: [row], total: 1 }))
  try {
    const toggle = view.container.querySelector<HTMLButtonElement>('[aria-controls="featured-settings"]')!
    const panel = view.container.querySelector<HTMLElement>('#featured-settings')!
    assert.equal(toggle.getAttribute('aria-expanded'), 'false')
    assert.equal(panel.style.display, 'none')
    toggle.click(); await nextTick()
    assert.equal(toggle.getAttribute('aria-expanded'), 'true')
    assert.notEqual(panel.style.display, 'none')
    assert.equal(typeof view.state.clearFeatured, 'function')
    assert.equal(typeof view.state.saveFeatured, 'function')
    assert.deepEqual(view.state.featuredIds, [2, 1])
    view.state.moveFeatured(1, -1)
    await view.state.saveFeatured()
    assert.deepEqual(view.saves[0], { featured_article_ids: [1, 2] })
    view.state.clearFeatured()
    assert.deepEqual(view.state.featuredIds, [])
    await view.state.saveFeatured()
    assert.deepEqual(view.saves[1], { featured_article_ids: [] })
  } finally { view.close() }
})
