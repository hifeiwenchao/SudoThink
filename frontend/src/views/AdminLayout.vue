<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowDown, Back, ChatLineRound, CircleCheck, DataAnalysis, Document, Folder, Headset, Present, PriceTag, Setting, UserFilled } from '@element-plus/icons-vue'
import { PUBLIC_SITE_URL } from '@/site'

const groups = [
  { label: '工作台', links: [
    { to: '/admin', label: '概览', icon: DataAnalysis },
    { to: '/admin/todos', label: '待办事项', icon: CircleCheck },
  ] },
  { label: '内容管理', links: [
    { to: '/admin/articles', label: '文章管理', icon: Document },
    { to: '/admin/comments', label: '评论管理', icon: ChatLineRound },
    { to: '/admin/categories', label: '分类管理', icon: Folder },
    { to: '/admin/tags', label: '标签管理', icon: PriceTag },
  ] },
  { label: '站点设置', links: [
    { to: '/admin/about', label: '关于我', icon: UserFilled },
    { to: '/admin/donations', label: '打赏设置', icon: Present },
    { to: '/admin/music', label: '音乐设置', icon: Headset },
    { to: '/admin/operations', label: '运维管理', icon: Setting },
  ] },
]
const route = useRoute()
const current = computed(() => groups.flatMap(group => group.links).find(link => link.to === route.path)?.label || '管理后台')
const expanded = ref(false)
const toggle = ref<HTMLButtonElement>()
function closeMenu() {
  if (!expanded.value) return
  expanded.value = false
  toggle.value?.focus({ preventScroll: true })
}
watch(() => route.path, closeMenu)
</script>

<template>
  <div class="admin-layout">
    <aside class="sidebar" @keydown.esc="closeMenu">
      <button ref="toggle" type="button" class="mobile-toggle" :aria-expanded="expanded" aria-controls="admin-navigation" @click="expanded = !expanded">
        <span>后台导航</span><strong>{{ current }}</strong><el-icon aria-hidden="true"><ArrowDown /></el-icon>
      </button>
      <nav id="admin-navigation" aria-label="后台导航" :class="{ expanded }">
        <div v-for="group in groups" :key="group.label" class="menu-group">
          <p>{{ group.label }}</p>
          <RouterLink v-for="link in group.links" :key="link.to" :to="link.to" class="menu-link" exact-active-class="selected" @click="link.to === route.path && closeMenu()">
            <el-icon aria-hidden="true"><component :is="link.icon" /></el-icon>{{ link.label }}
          </RouterLink>
        </div>
        <a :href="PUBLIC_SITE_URL" class="return-link"><el-icon aria-hidden="true"><Back /></el-icon>返回前台</a>
      </nav>
    </aside>
    <div class="main"><RouterView /></div>
  </div>
</template>

<style scoped>
.admin-layout { display: grid; grid-template-columns: 195px minmax(0, 1fr); align-items: start; gap: clamp(20px, 2.6vw, 40px); max-width: 1520px; margin: 0 auto; }
.sidebar { position: sticky; top: 16px; max-height: calc(100dvh - 32px); overflow: auto; scrollbar-width: thin; background: var(--app-surface); border: 1px solid var(--el-border-color-light); border-radius: var(--app-radius); padding: 10px; }
.menu-group + .menu-group { margin-top: 16px; }
.menu-group p { margin: 8px 12px 5px; font-size: 12px; font-weight: 600; color: var(--el-text-color-secondary); }
.menu-link, .return-link { display: flex; align-items: center; gap: 11px; min-height: 40px; padding: 6px 12px; font-size: 14px; color: var(--el-text-color-regular); border-radius: 6px; }
.menu-link .el-icon, .return-link .el-icon { font-size: 17px; }
.menu-link:hover, .return-link:hover { background: var(--el-fill-color-light); color: var(--el-text-color-primary); }
.menu-link.selected { background: var(--el-color-primary-light-9); color: var(--el-text-color-primary); font-weight: 650; box-shadow: inset 3px 0 var(--el-color-primary); }
.menu-link.selected .el-icon { color: var(--el-color-primary); }
.return-link { margin-top: 12px; border-top: 1px solid var(--el-border-color-lighter); border-radius: 0; }
.main { min-width: 0; }
.mobile-toggle { display: none; }
@media (max-width: 760px) {
  .admin-layout { display: block; }
  .sidebar { position: static; max-height: none; overflow: visible; padding: 0; margin-bottom: 18px; }
  .mobile-toggle { display: flex; align-items: center; width: 100%; min-height: 46px; gap: 10px; padding: 8px 14px; border: 0; border-radius: inherit; background: transparent; color: var(--el-text-color-primary); cursor: pointer; }
  .mobile-toggle span { font-size: 13px; color: var(--el-text-color-secondary); }
  .mobile-toggle strong { margin-left: auto; font-weight: 600; }
  .mobile-toggle[aria-expanded=true] .el-icon { transform: rotate(180deg); }
  nav { display: none; }
  nav.expanded { display: block; padding: 8px; border-top: 1px solid var(--el-border-color-light); }
  .menu-group { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); }
  .menu-group p { grid-column: 1 / -1; }
  .menu-group + .menu-group { margin-top: 8px; }
  .menu-link { min-height: 44px; }
}
</style>
