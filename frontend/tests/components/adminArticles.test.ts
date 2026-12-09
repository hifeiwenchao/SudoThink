import assert from 'node:assert/strict'
import { test, vi } from 'vitest'
import { nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { onBeforeRouteLeave } from 'vue-router'
import http from '@/api/http'
import AdminArticles from '@/views/AdminArticles.vue'
import { mountComponent, settle } from './mount'

vi.mock('vue-router', async importOriginal => ({
  ...(await importOriginal<typeof import('vue-router')>()),
  onBeforeRouteLeave: vi.fn(),
}))

// Element Plus resolves confirm() with this action at runtime.
const confirmed = 'confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>
const row = { id: 1, title: '文章', slug: 'a', deleted_at: null, is_published: true, view_count: 0, created_at: '', author: { id: 1, username: 'a' } }
async function mount(get: (params: any) => Promise<any> = async () => ({ items: [row], total: 1 })) {
  const requests: any[] = [], posts: string[] = [], saves: any[] = []
  vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue(confirmed)
  vi.spyOn(ElMessage, 'success').mockImplementation(() => ({ close() {} }))
  vi.spyOn(http, 'get').mockImplementation(async (url, { params } = {}) => {
    if (url === '/admin/articles/featured') return { featured_article_ids: [2, 1], articles: [{ ...row, id: 2, title: '文章二' }, row] }
    requests.push(params)
    return get(params)
  })
  vi.spyOn(http, 'post').mockImplementation(async url => { posts.push(url) })
  const save = vi.spyOn(http, 'put').mockImplementation(async (_, data) => {
    saves.push(data)
    return { ...(data as { featured_article_ids: number[] }), articles: [] }
  })
  const view = await mountComponent(AdminArticles)
  return { ...view, requests, posts, saves, save }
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
    const guard = vi.mocked(onBeforeRouteLeave).mock.lastCall![0] as () => Promise<boolean>
    const leave = () => guard()
    const unload = () => { const event = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(event); return event.defaultPrevented }
    assert.equal(await leave(), true)
    assert.equal(unload(), false)
    view.state.moveFeatured(1, -1); await nextTick()
    assert.match(view.container.textContent!, /有未保存的修改/)
    vi.mocked(ElMessageBox.confirm).mockRejectedValue(new Error('cancel'))
    assert.equal(await leave(), false)
    assert.equal(unload(), true)
    view.save.mockRejectedValueOnce(new Error('network'))
    await view.state.saveFeatured()
    assert.equal(unload(), true, 'failed saves retain dirty protection')
    await view.state.saveFeatured(); await nextTick()
    assert.equal(await leave(), true)
    assert.equal(unload(), false)
    view.state.clearFeatured(); await nextTick()
    assert.equal(unload(), true)
    vi.mocked(ElMessageBox.confirm).mockResolvedValue(confirmed)
    assert.equal(await leave(), true)
    let finish!: (value: any) => void
    view.save.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    const pending = view.state.saveFeatured()
    assert.equal(await leave(), false)
    assert.equal(unload(), true)
    finish({ featured_article_ids: [], articles: [] }); await pending
    assert.equal(unload(), false)
  } finally { view.close() }
  const event = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(event)
  assert.equal(event.defaultPrevented, false)
})

test('unmounting during a failed featured save leaves disposed state untouched', async () => {
  const view = await mount()
  let reject!: (error: Error) => void
  view.save.mockImplementationOnce(() => new Promise((_resolve, fail) => { reject = fail }))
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
