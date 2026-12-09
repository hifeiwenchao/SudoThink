<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { adminApi, type ReadingPeriod, type ReadingStatistics } from '@/api/admin'

const period = ref<ReadingPeriod>('day')
const stats = ref<ReadingStatistics>()
const loading = ref(false)
const failed = ref(false)
const peak = computed(() => Math.max(1, ...(stats.value?.points.map(point => Math.max(point.views, point.comments)) ?? [])))
const options = [{ value: 'day', label: '近 14 天' }, { value: 'week', label: '近 8 周' }, { value: 'month', label: '近 12 个月' }] as const
let revision = 0

async function load() {
  const current = ++revision
  loading.value = true
  failed.value = false
  try {
    const next = await adminApi.readingStatistics(period.value)
    if (current === revision) stats.value = next
  } catch {
    if (current === revision) failed.value = true
  } finally {
    if (current === revision) loading.value = false
  }
}

watch(period, load, { immediate: true })
onUnmounted(() => { revision++ })
defineExpose({ load })
</script>

<template>
  <section class="reading-panel" aria-labelledby="reading-title">
    <header>
      <h3 id="reading-title">阅读统计</h3>
      <div class="periods" role="group" aria-label="统计周期">
        <button v-for="option in options" :key="option.value" type="button" :aria-pressed="period === option.value" @click="period = option.value">{{ option.label }}</button>
      </div>
    </header>
    <div v-if="failed" role="alert">统计加载失败。<el-button text @click="load">重试</el-button></div>
    <el-skeleton v-else-if="loading" :rows="3" animated aria-label="正在加载阅读统计" />
    <template v-else-if="stats">
      <div class="columns">
        <section class="trend" aria-label="阅读与评论趋势">
          <div class="totals">
            <span><i class="key" aria-hidden="true"></i>阅读 <b>{{ stats.views.toLocaleString() }}</b></span>
            <span><i class="key comment" aria-hidden="true"></i>评论 <b>{{ stats.comments.toLocaleString() }}</b></span>
          </div>
          <div class="plot" aria-hidden="true">
            <div v-for="point in stats.points" :key="point.start" class="bars" :title="point.start + ' · 阅读 ' + point.views + ' · 评论 ' + point.comments">
              <i class="bar" :style="{ height: point.views / peak * 100 + '%' }"></i>
              <i class="bar comment" :style="{ height: point.comments / peak * 100 + '%' }"></i>
            </div>
          </div>
          <div class="axis" aria-hidden="true"><span>{{ stats.points[0]?.start }}</span><span>{{ stats.through }}</span></div>
          <details>
            <summary>查看数据明细</summary>
            <table>
              <caption class="visually-hidden">阅读与评论趋势</caption>
              <thead><tr><th scope="col">{{ period === 'week' ? '周一' : period === 'month' ? '月份' : '日期' }}</th><th scope="col">阅读</th><th scope="col">评论</th></tr></thead>
              <tbody><tr v-for="point in stats.points" :key="point.start">
                <th scope="row">{{ period === 'month' ? point.start.slice(0, 7) : point.start }}</th>
                <td>{{ point.views.toLocaleString() }}</td><td>{{ point.comments.toLocaleString() }}</td>
              </tr></tbody>
            </table>
          </details>
        </section>
        <section class="ranked" aria-labelledby="popular-title">
          <h4 id="popular-title">本期热门文章</h4>
          <ol v-if="stats.top_articles.length">
            <li v-for="item in stats.top_articles" :key="item.id">
              <RouterLink :to="'/articles/' + item.id + '/edit'">{{ item.title }}</RouterLink>
              <span>{{ item.views.toLocaleString() }} 次阅读 · {{ item.comments.toLocaleString() }} 条评论</span>
            </li>
          </ol>
          <p v-else class="empty">本期暂无阅读记录</p>
        </section>
      </div>
      <footer>按北京时间统计。阅读趋势从功能启用后开始记录，随阅读数写回更新。</footer>
    </template>
  </section>
</template>

<style scoped>
.reading-panel { margin-top: 20px; padding: clamp(16px, 2.4vw, 30px); background: var(--app-surface); border: 1px solid var(--el-border-color-light); border-radius: var(--app-radius); }
header { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-bottom: 22px; }
h3, h4 { margin: 0; color: var(--app-heading); }
h3 { font-size: 19px; }
h4 { font-size: 15px; }
.periods { display: inline-flex; padding: 3px; background: var(--app-surface-muted); border-radius: var(--app-radius-sm); }
.periods button { background: transparent; color: var(--el-text-color-regular); border: 1px solid transparent; border-radius: 6px; font: inherit; font-size: 13px; padding: 6px 9px; cursor: pointer; }
.periods button[aria-pressed="true"] { background: var(--app-surface); color: var(--el-text-color-primary); border-color: var(--el-border-color-light); font-weight: 600; }
.columns { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: clamp(18px, 3vw, 38px); }
.totals, .totals span, .axis { display: flex; align-items: baseline; gap: 8px; }
.totals { flex-wrap: wrap; gap: 8px 20px; }
.totals span { align-items: center; color: var(--el-text-color-regular); font-size: 13px; }
.totals b { color: var(--app-heading); font-size: 20px; font-variant-numeric: tabular-nums; }
.key, .bar { display: block; background: var(--el-color-primary); border-radius: 3px 3px 0 0; }
.key { width: 8px; height: 8px; border-radius: 2px; }
.comment { background: var(--el-color-warning); }
.plot { display: flex; gap: 6px; height: 116px; margin-top: 16px; padding: 0 4px; border-bottom: 1px solid var(--el-border-color); background: repeating-linear-gradient(to top, transparent 0 calc(33.33% - 1px), var(--el-border-color-lighter) calc(33.33% - 1px) 33.33%); }
.bars { flex: 1; min-width: 0; display: flex; gap: 2px; align-items: flex-end; justify-content: center; }
.bar { width: 40%; max-width: 18px; }
.axis { justify-content: space-between; margin-top: 6px; color: var(--el-text-color-regular); font-size: 12px; }
details { margin-top: 14px; }
summary { cursor: pointer; width: fit-content; padding: 6px 0; font-size: 13px; }
table { border-collapse: collapse; width: 100%; font-size: 13px; font-variant-numeric: tabular-nums; }
th, td { padding: 7px 0; text-align: right; border-bottom: 1px solid var(--el-border-color-lighter); }
th:first-child { text-align: left; }
tbody th { font-weight: 400; }
.ranked { border-inline-start: 1px solid var(--el-border-color-lighter); padding-inline-start: clamp(16px, 2vw, 26px); }
ol { padding-left: 1.6em; margin: 8px 0 0; }
li { padding: 8px 0; border-bottom: 1px solid var(--el-border-color-lighter); overflow-wrap: anywhere; }
li::marker { color: var(--el-text-color-secondary); font-variant-numeric: tabular-nums; }
li a { color: var(--el-text-color-primary); font-size: 14px; font-weight: 500; text-decoration: none; }
li a:hover { text-decoration: underline; }
li span { display: block; margin-top: 4px; color: var(--el-text-color-secondary); font-size: 12px; }
.empty, footer { color: var(--el-text-color-secondary); font-size: 13px; }
footer { margin-top: 20px; border-top: 1px solid var(--el-border-color-lighter); padding-top: 12px; line-height: 1.6; }
@media (max-width: 900px) { .columns { grid-template-columns: minmax(0, 1fr); } .ranked { border-inline-start: 0; padding-inline-start: 0; border-top: 1px solid var(--el-border-color-lighter); padding-top: 16px; } }
</style>
