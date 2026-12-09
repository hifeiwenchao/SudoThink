<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi, type AdminArticleBrief, type AdminArticleStatus } from '@/api/admin'

const list = ref<AdminArticleBrief[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const loadError = ref(false)
const keyword = ref('')
const query = ref('')
const status = ref<AdminArticleStatus>('all')
const actingId = ref<number | null>(null)
const featuredOpen = ref(false)
const featuredIds = ref<number[]>([])
const featuredChoices = ref<{ id: number; title: string }[]>([])
const featuredTitles = ref(new Map<number, string>())
const featuredSearching = ref(false)
const featuredSaving = ref(false)
const featuredLoaded = ref(false)
const featuredError = ref(false)
const featuredSearchError = ref(false)
const featuredSaveError = ref('')
const savedFeatured = ref('[]')
const featuredDirty = computed(() => featuredLoaded.value && JSON.stringify(featuredIds.value) !== savedFeatured.value)
let featuredSearchVersion = 0
let active = true
let requestId = 0
async function load() {
  const request = ++requestId
  loading.value = true
  loadError.value = false
  try {
    const data = await adminApi.listArticles(page.value, 10, query.value || undefined, status.value)
    if (request !== requestId) return
    if (!data.items.length && page.value > 1) {
      page.value = Math.max(1, Math.ceil(data.total / 10))
      await load()
      return
    }
    list.value = data.items
    total.value = data.total
  } catch {
    if (request === requestId) loadError.value = true
  } finally {
    if (request === requestId) loading.value = false
  }
}
function search() { query.value = keyword.value.trim(); page.value = 1; void load() }
watch(status, () => { page.value = 1; void load() })

const selectedFeatured = () => featuredIds.value.map(id => ({ id, title: featuredTitles.value.get(id) || `文章 #${id}` }))
const featuredOptions = () => [...selectedFeatured(), ...featuredChoices.value.filter(item => !featuredIds.value.includes(item.id))]
async function searchFeatured(queryText = '') {
  const version = ++featuredSearchVersion
  featuredSearching.value = true
  featuredSearchError.value = false
  try {
    const data = await adminApi.listArticles(1, 20, queryText.trim() || undefined, 'published')
    if (version !== featuredSearchVersion) return
    featuredChoices.value = data.items.map(({ id, title }) => ({ id, title }))
    for (const item of data.items) featuredTitles.value.set(item.id, item.title)
  } catch {
    if (version === featuredSearchVersion) featuredSearchError.value = true
  } finally {
    if (version === featuredSearchVersion) featuredSearching.value = false
  }
}
async function loadFeatured() {
  try {
    const data = await adminApi.getFeaturedArticles()
    if (!active) return
    for (const item of data.articles) featuredTitles.value.set(item.id, item.title)
    featuredIds.value = [...(data.featured_article_ids || [])]
    savedFeatured.value = JSON.stringify(featuredIds.value)
    featuredLoaded.value = true
    featuredError.value = false
    void searchFeatured('')
  } catch {
    if (active) featuredError.value = true
  }
}
function moveFeatured(index: number, direction: number) {
  const destination = index + direction
  if (featuredSaving.value || destination < 0 || destination >= featuredIds.value.length) return
  const ids = [...featuredIds.value]
  ;[ids[index], ids[destination]] = [ids[destination]!, ids[index]!]
  featuredIds.value = ids
}
function clearFeatured() { if (!featuredSaving.value) featuredIds.value = [] }
async function saveFeatured() {
  if (!featuredLoaded.value || featuredSaving.value) return
  featuredSaving.value = true
  featuredSaveError.value = ''
  try {
    const data = await adminApi.saveFeaturedArticles([...featuredIds.value])
    if (!active) return
    featuredIds.value = [...data.featured_article_ids]
    savedFeatured.value = JSON.stringify(featuredIds.value)
    ElMessage.success('精选文章已保存')
  } catch {
    if (active) featuredSaveError.value = '保存失败，请重试。'
  } finally { if (active) featuredSaving.value = false }
}
async function confirmFeaturedLeave() {
  if (featuredSaving.value) return false
  if (!featuredDirty.value) return true
  try {
    await ElMessageBox.confirm('精选文章配置尚未保存，离开后将丢失。确定离开吗？', '离开文章管理', {
      confirmButtonText: '离开', cancelButtonText: '继续编辑', type: 'warning',
    })
    return true
  } catch { return false }
}
function beforeUnload(event: BeforeUnloadEvent) {
  if (!featuredDirty.value && !featuredSaving.value) return
  event.preventDefault()
  event.returnValue = ''
}
onBeforeRouteLeave(confirmFeaturedLeave)
window.addEventListener('beforeunload', beforeUnload)
async function handleRemove(aid: number) {
  if (actingId.value !== null) return
  actingId.value = aid
  try {
    await ElMessageBox.confirm('将文章移至回收站？文章内容和评论将保留，可随时恢复。', '移至回收站', { type: 'warning' })
    await adminApi.removeArticle(aid)
    ElMessage.success('已移至回收站')
    await load()
  } catch { /* Cancellation and HTTP failures leave the list available. */ }
  finally { actingId.value = null }
}
async function handleRestore(aid: number) {
  if (actingId.value !== null) return
  actingId.value = aid
  try {
    await adminApi.restoreArticle(aid)
    ElMessage.success('已恢复文章，保留原发布状态')
    await load()
  } catch { /* HTTP interceptor displays the operation failure. */ }
  finally { actingId.value = null }
}
onMounted(() => { void load(); void loadFeatured() })
onBeforeUnmount(() => {
  active = false; requestId++; featuredSearchVersion++
  window.removeEventListener('beforeunload', beforeUnload)
})
</script>

<template>
  <div>
    <div class="page-heading">
      <h2>文章管理</h2>
      <div class="page-actions">
        <el-button :aria-expanded="featuredOpen" aria-controls="featured-settings" @click="featuredOpen = !featuredOpen">精选文章<span v-if="featuredDirty" class="dirty-dot" aria-label="有未保存的修改"></span></el-button>
        <el-button type="primary" @click="$router.push('/articles/new')">新建文章</el-button>
      </div>
    </div>

    <section v-show="featuredOpen" id="featured-settings" class="featured-settings" aria-labelledby="featured-heading">
      <div class="featured-heading"><div><h3 id="featured-heading">精选文章</h3><p>在首页侧栏展示最多 5 篇已发布文章，可搜索并调整展示顺序。</p></div><div><el-button :disabled="!featuredLoaded || featuredSaving" @click="clearFeatured">清空</el-button><el-button type="primary" :loading="featuredSaving" :disabled="!featuredLoaded" @click="saveFeatured">保存精选</el-button></div></div>
      <p v-if="featuredSaving || featuredDirty" class="featured-hint" role="status">{{ featuredSaving ? '正在保存精选文章…' : '有未保存的修改' }}</p>
      <el-select v-model="featuredIds" multiple filterable remote :remote-method="searchFeatured" :loading="featuredSearching" :disabled="!featuredLoaded || featuredSaving" :multiple-limit="5" placeholder="搜索已发布文章，最多选择 5 篇" aria-label="精选文章" style="width: 100%">
        <el-option v-for="item in featuredOptions()" :key="item.id" :label="item.title" :value="item.id" />
      </el-select>
      <p v-if="featuredError" class="featured-hint" role="status">精选文章加载失败，请重试。<el-button text type="primary" @click="loadFeatured">重试</el-button></p>
      <p v-if="featuredSearchError" class="featured-hint" role="status">搜索暂不可用，已选文章仍会保留。<el-button text type="primary" @click="searchFeatured('')">重试搜索</el-button></p>
      <p v-if="featuredSaveError" class="featured-error" role="alert">{{ featuredSaveError }}</p>
      <ol v-if="featuredIds.length" class="featured-order" aria-label="精选展示顺序">
        <li v-for="(item, index) in selectedFeatured()" :key="item.id"><span>{{ item.title }}</span><div><el-button text :disabled="index === 0 || featuredSaving" :aria-label="`上移精选文章 ${item.title}`" @click="moveFeatured(index, -1)">↑</el-button><el-button text :disabled="index === featuredIds.length - 1 || featuredSaving" :aria-label="`下移精选文章 ${item.title}`" @click="moveFeatured(index, 1)">↓</el-button></div></li>
      </ol>
      <p class="featured-hint">清空后需保存才会生效；草稿和回收站中的精选文章会在首页自动隐藏。</p>
    </section>
    <section class="article-list-panel" aria-label="文章列表">
      <div class="article-toolbar">
        <el-input
          v-model="keyword"
          placeholder="搜索标题"
          clearable
          class="title-search"
          aria-label="按文章标题搜索"
          @keyup.enter="search"
          @clear="search"
        >
          <template #append><el-button @click="search">搜索</el-button></template>
        </el-input>

        <el-radio-group v-model="status" aria-label="文章状态" class="status-filter">
          <el-radio-button value="all">全部文章</el-radio-button>
          <el-radio-button value="published">已发布</el-radio-button>
          <el-radio-button value="scheduled">待发布</el-radio-button>
          <el-radio-button value="draft">草稿</el-radio-button>
          <el-radio-button value="trash">回收站</el-radio-button>
        </el-radio-group>
      </div>
      <p v-if="status === 'trash'" class="trash-notice">回收站保留文章内容及评论，恢复后沿用原发布状态。</p>
      <div v-if="loadError" class="admin-feedback" role="alert"><span>文章列表加载失败，请稍后重试。</span><el-button @click="load">重新加载</el-button></div>
      <div v-else-if="loading && !list.length" class="admin-initial-loading" role="status" aria-label="文章加载中"><p>正在读取文章…</p><el-skeleton :rows="5" animated /></div>
      <el-empty v-else-if="!list.length" :description="query ? '没有找到匹配的文章，试试其他关键词' : status === 'trash' ? '回收站为空' : '这里还没有文章，开始记录一个想法吧'">
        <el-button v-if="status !== 'trash' && !query" type="primary" @click="$router.push('/articles/new')">创作第一篇文章</el-button>
      </el-empty>
      <div v-else v-loading="loading" class="article-results">
        <table aria-label="文章列表" class="results-table">
          <thead><tr><th scope="col">文章</th><th scope="col">状态</th><th scope="col">阅读</th><th scope="col">操作</th></tr></thead>
          <tbody>
            <tr v-for="row in list" :key="row.id">
              <td class="article-info">
                <strong class="article-title">{{ row.title }}</strong>
                <p class="article-meta">{{ row.author.username }} · #{{ row.id }}</p>
                <p v-if="row.scheduled_publish_at" class="article-meta">计划发布 {{ new Date(row.scheduled_publish_at).toLocaleString('zh-CN') }}</p>
              </td>
              <td class="article-status"><el-tag :type="row.deleted_at ? 'info' : row.is_published ? 'success' : row.scheduled_publish_at ? 'warning' : 'info'" size="small">
                {{ row.deleted_at ? '回收站' : row.is_published ? '已发布' : row.scheduled_publish_at ? '待发布' : '草稿' }}
              </el-tag></td>
              <td class="article-reads"><span>阅读 </span>{{ row.view_count.toLocaleString() }}</td>
              <td class="article-actions">
                <el-button v-if="status !== 'trash'" size="small" :disabled="actingId !== null" @click="$router.push(`/articles/${row.id}/edit`)">编辑</el-button>
                <el-dropdown v-if="status !== 'trash'" :disabled="actingId !== null" trigger="click" @command="handleRemove(row.id)">
                  <el-button class="more-action" size="small" :loading="actingId === row.id" :disabled="actingId !== null" :aria-label="`文章 ${row.title} 的更多操作`">更多</el-button>
                  <template #dropdown><el-dropdown-menu><el-dropdown-item command="trash">移至回收站</el-dropdown-item></el-dropdown-menu></template>
                </el-dropdown>
                <el-button v-if="status === 'trash'" size="small" type="primary" :loading="actingId === row.id" :disabled="actingId !== null" @click="handleRestore(row.id)">恢复</el-button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <footer v-if="!loadError && total > 0" class="results-footer">
        <span>共 {{ total.toLocaleString() }} 篇</span>
        <el-pagination
          v-if="total > 10"
          v-model:current-page="page"
          :page-size="10"
          :total="total"
          layout="prev, pager, next"
          :pager-count="5"
          class="pagination"
          @current-change="load"
        />
      </footer>
    </section>
  </div>
</template>

<style scoped>
.page-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 12px;
}
.page-heading h2 { margin: 0; }
.page-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.page-actions :deep(.el-button) { margin: 0; }
.dirty-dot { width: 7px; height: 7px; margin-left: 6px; border-radius: 50%; background: var(--el-color-warning); }
.article-list-panel { min-width: 0; background: var(--app-surface); border: 1px solid var(--el-border-color-lighter); border-radius: var(--app-radius); }
.article-toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 20px; padding: 16px; }
.title-search { max-width: 330px; flex: 1 1 200px; }
.status-filter { flex-wrap: wrap; gap: 4px; }
.status-filter :deep(.el-radio-button__inner) { border: 0; border-radius: 6px; background: transparent; box-shadow: none; padding: 8px 11px; }
.status-filter :deep(.is-active .el-radio-button__inner) { color: var(--el-color-primary); background: var(--el-color-primary-light-9); }
.results-table { width: 100%; border-collapse: collapse; font-size: 14px; text-align: left; }
.results-table thead { background: var(--app-surface-muted); color: var(--el-text-color-secondary); font-size: 12px; }
.results-table th, .results-table td { padding: 14px 12px; }
.results-table th { padding-block: 10px; font-weight: 600; }
.results-table td { border-top: 1px solid var(--el-border-color-lighter); }
.results-table th:first-child, .article-info { padding-inline-start: 18px; }
.results-table th:last-child, .article-actions { text-align: right; }
.article-actions { width: 142px; white-space: nowrap; }
.article-status { width: 64px; }
.article-reads { width: 70px; font-variant-numeric: tabular-nums; }
.article-reads span { display: none; }
.results-footer { border-top: 1px solid var(--el-border-color-lighter); display: flex; flex-wrap: wrap; gap: 10px; justify-content: space-between; align-items: center; padding: 12px 18px; font-size: 13px; color: var(--el-text-color-secondary); }
.trash-notice { margin: 0; padding: 0 16px 12px; font-size: 13px; color: var(--el-text-color-secondary); }
.article-title { font-size: 14px; font-weight: 600; overflow-wrap: anywhere; }
.article-meta { margin: 5px 0 0; font-size: 12px; color: var(--el-text-color-secondary); }
.more-action { margin-left: 6px; }
.featured-settings { padding: 18px 20px; margin-bottom: 18px; border: 1px solid var(--el-border-color-lighter); border-radius: 8px; background: var(--app-surface); }
.featured-heading { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; margin-bottom: 12px; }
.featured-heading h3 { margin: 0; font-size: 16px; }
.featured-heading p, .featured-hint { margin: 6px 0 0; color: var(--el-text-color-secondary); font-size: 12px; }
.featured-error { color: var(--el-color-danger); font-size: 12px; }
.featured-order { padding-left: 24px; margin: 12px 0 0; }
.featured-order li { padding-left: 4px; }
.featured-order li > span { overflow-wrap: anywhere; }
.featured-order li > div { display: inline-flex; margin-left: 8px; }
@media (max-width: 760px) {
  .page-heading, .featured-heading { flex-wrap: wrap; }
  .article-toolbar { padding: 12px; gap: 8px; }
  .title-search, .status-filter { flex-basis: 100%; max-width: none; }
  .status-filter :deep(.el-radio-button__inner) { padding: 8px; }
  .results-table, .results-table tbody { display: block; }
  .results-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .results-table tbody tr { display: grid; grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "info status" "reads actions"; gap: 8px; align-items: start; padding: 14px; border-top: 1px solid var(--el-border-color-lighter); }
  .results-table td { width: auto; padding: 0; border: 0; }
  .article-info { grid-area: info; }
  .article-status { grid-area: status; justify-self: end; }
  .article-reads { grid-area: reads; align-self: center; color: var(--el-text-color-secondary); font-size: 12px; }
  .article-reads span { display: inline; }
  .article-actions { grid-area: actions; }
  .results-footer { padding: 10px 12px; }
}
</style>
