<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { adminApi, type ReadingPeriod, type ReadingStatistics } from '@/api/admin'

const period = ref<ReadingPeriod>('day')
const stats = ref<ReadingStatistics>()
const loading = ref(false)
const failed = ref(false)
const peakViews = computed(() => Math.max(1, ...(stats.value?.points.map(point => point.views) ?? [])))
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
      <p class="totals">阅读 <b>{{ stats.views.toLocaleString() }}</b> 次 · 收到评论 <b>{{ stats.comments.toLocaleString() }}</b> 条</p>
      <div class="columns">
        <table>
          <caption>阅读与评论趋势</caption>
          <thead><tr><th scope="col">{{ period === 'week' ? '周一' : period === 'month' ? '月份' : '日期' }}</th><th scope="col">阅读</th><th scope="col">评论</th></tr></thead>
          <tbody><tr v-for="point in stats.points" :key="point.start">
            <td>{{ period === 'month' ? point.start.slice(0, 7) : point.start }}</td>
            <td class="views"><span class="bar" aria-hidden="true" :style="{ width: (point.views / peakViews * 100) + '%' }"></span><span>{{ point.views }}</span></td>
            <td>{{ point.comments }}</td>
          </tr></tbody>
        </table>
        <div>
          <h4>本期热门文章</h4>
          <ol v-if="stats.top_articles.length">
            <li v-for="item in stats.top_articles" :key="item.id"><RouterLink :to="'/articles/' + item.id + '/edit'">{{ item.title }}</RouterLink> <span>{{ item.views }} 次阅读 · {{ item.comments }} 条评论</span></li>
          </ol>
          <p v-else>本期暂无阅读记录</p>
        </div>
      </div>
      <p class="note">按北京时间统计。阅读趋势从功能启用后开始记录，随阅读数写回更新。</p>
    </template>
  </section>
</template>

<style scoped>
.reading-panel { padding: 20px; margin-top: 20px; border: 1px solid var(--el-border-color-lighter); border-radius: var(--app-radius); background: var(--app-surface); }
header, .periods { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
header { justify-content: space-between; gap: 12px; }
h3, h4, caption { margin: 0; text-align: left; }
.periods button { border-radius: 5px; padding: 6px 10px; background: var(--el-fill-color-light); color: var(--el-text-color-regular); border: 1px solid transparent; cursor: pointer; }
.periods button[aria-pressed="true"] { border-color: var(--el-color-primary); color: var(--el-color-primary); }
.columns { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
caption, h4 { padding-bottom: 8px; font-size: 15px; font-weight: 600; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
th, td { padding: 4px 0; text-align: right; border-bottom: 1px solid var(--el-border-color-lighter); }
th:first-child, td:first-child { text-align: left; }
.views { position: relative; width: 35%; }
.views span { position: relative; }
.views .bar { position: absolute; top: 20%; bottom: 20%; left: 0; background: var(--el-color-primary-light-8); border-radius: 2px; }
ol { padding-left: 1.6em; margin: 0; }
li { padding: 5px 0; overflow-wrap: anywhere; }
li span { color: var(--el-text-color-secondary); white-space: nowrap; }
.note { color: var(--el-text-color-secondary); font-size: 13px; margin-bottom: 0; }
@media (max-width: 700px) { .columns { grid-template-columns: 1fr; } }
</style>
