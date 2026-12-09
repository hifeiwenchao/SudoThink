<script setup lang="ts">
import { computed } from 'vue'
import { highlightParts } from '@/utils/articleSearch'

const props = defineProps<{ text: string; keyword: string }>()
const parts = computed(() => highlightParts(props.text, props.keyword))
</script>

<template>
  <template v-for="(part, index) in parts" :key="index"><mark v-if="part.match">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template>
</template>

<style scoped>
mark { background: var(--blog-accent-soft); color: var(--blog-accent); }
</style>
