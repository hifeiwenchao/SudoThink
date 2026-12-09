const HISTORY_KEY = 'sudothink.article-search.history'
const HISTORY_LIMIT = 8
export const SEARCH_LIMIT = 128

export function readSearchHistory(): string[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]')
    if (!Array.isArray(saved)) return []
    return saved.filter((term): term is string =>
      typeof term === 'string' && term.trim().length > 0 && term.length <= SEARCH_LIMIT
    ).slice(0, HISTORY_LIMIT)
  } catch { return [] }
}

export function saveSearchHistory(terms: string[]) {
  try {
    if (terms.length) localStorage.setItem(HISTORY_KEY, JSON.stringify(terms))
    else localStorage.removeItem(HISTORY_KEY)
  } catch { /* Search works when browser storage is disabled. */ }
}

export function rememberSearch(history: string[], keyword: string): string[] {
  const term = keyword.trim().slice(0, SEARCH_LIMIT)
  if (!term) return history
  return [term, ...history.filter(item => item.toLowerCase() !== term.toLowerCase())].slice(0, HISTORY_LIMIT)
}

export function highlightParts(text: string, keyword: string) {
  if (!keyword) return [{ text, match: false }]
  const literal = keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const parts = []
  let start = 0
  for (const match of text.matchAll(new RegExp(literal, 'giu'))) {
    if (start < match.index) parts.push({ text: text.slice(start, match.index), match: false })
    parts.push({ text: match[0], match: true })
    start = match.index + match[0].length
  }
  if (start < text.length) parts.push({ text: text.slice(start), match: false })
  return parts
}
