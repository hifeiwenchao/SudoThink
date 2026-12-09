import assert from 'node:assert/strict'
import { test, vi } from 'vitest'
import { createRouter, createMemoryHistory } from 'vue-router'
import { createPinia } from 'pinia'
import HomeView from '@/views/HomeView.vue'
import { articleApi } from '@/api/article'
import { taxonomyApi } from '@/api/taxonomy'
import { aboutApi } from '@/api/about'
import { mountComponent, settle } from './mount'

async function mountHome(path = '/') {
  const list = vi.spyOn(articleApi, 'list').mockResolvedValue({ items: [], total: 0, page: 1, size: 10 })
  vi.spyOn(taxonomyApi, 'categories').mockResolvedValue([])
  vi.spyOn(taxonomyApi, 'tags').mockResolvedValue([])
  vi.spyOn(aboutApi, 'sidebar').mockResolvedValue({ current_projects: [], featured_articles: [] })
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/', name: 'home', component: HomeView },
    { path: '/articles/:id', component: { render: () => null } },
  ] })
  await router.push(path)
  await router.isReady()
  const view = await mountComponent(HomeView, router, createPinia())
  return { ...view, router, lastRequest: () => list.mock.lastCall?.[0] }
}

test('unavailable contact settings do not interrupt the article archive', async () => {
  vi.spyOn(aboutApi, 'contacts').mockRejectedValue(new Error('offline'))
  const { container, state } = await mountHome()
  assert.equal(state.hasLoaded, true)
  assert.equal(state.loadError, false)
  assert.equal(container.querySelector('a[href="https://github.com/example"]'), null)
  assert.match(container.textContent || '', /最近的文字/)
})

test('homepage URL restores and normalizes filters, search resets page, and browser back restores them', async () => {
  vi.spyOn(aboutApi, 'contacts').mockResolvedValue({ github_url: 'https://github.com/example', email: '', x_url: '', facebook_url: '', instagram_url: '' })
  const { router, container, lastRequest } = await mountHome('/?q=%20vue%20&category=2&tag=3&page=4&unknown=bad')
  assert.equal(container.querySelector('a[href="https://github.com/example"]')?.getAttribute('aria-label'), 'GitHub')
  assert.equal(router.currentRoute.value.query.q, 'vue')
  assert.equal(router.currentRoute.value.query.unknown, undefined)
  assert.deepEqual(lastRequest(), { page: 4, size: 10, q: 'vue', category_id: 2, tag_id: 3 })
  const input = container.querySelector<HTMLInputElement>('input[type=search]')!
  input.value = 'sanic'
  input.dispatchEvent(new Event('input', { bubbles: true }))
  container.querySelector('form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await settle()
  assert.equal(lastRequest()?.page, 1)
  assert.equal(lastRequest()?.q, 'sanic')
  router.back()
  await settle()
  assert.equal(input.value, 'vue')
  assert.equal(lastRequest()?.page, 4)
  await router.push('/?page=2&tag=3&category=2&q=ordered')
  await settle()
  assert.equal(lastRequest()?.q, 'ordered')
  await router.push('/articles/1?from=%2F%3Fq%3Dordered')
  await settle()
  assert.equal(router.currentRoute.value.path, '/articles/1')
})
