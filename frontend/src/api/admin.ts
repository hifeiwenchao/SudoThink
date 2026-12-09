import http from './http'
import type { Article } from './article'

export interface DashboardResp {
  total_users: number
  total_articles: number
  total_comments: number
  pending_comments: number
}

export type ReadingPeriod = 'day' | 'week' | 'month'

export interface ReadingStatistics {
  period: ReadingPeriod
  through: string
  views: number
  comments: number
  points: { start: string; views: number; comments: number }[]
  top_articles: { id: number; title: string; views: number; comments: number }[]
}

export interface AdminUser {
  id: number
  username: string
  email: string
  nickname: string
  avatar: string
  bio: string
  is_active: boolean
  is_admin: boolean
  created_at: string
}

export type AdminArticleStatus = 'all' | 'published' | 'draft' | 'scheduled' | 'trash'

export interface AdminArticleBrief {
  scheduled_publish_at: string | null
  deleted_at: string | null
  id: number
  title: string
  slug: string
  is_published: boolean
  view_count: number
  created_at: string
  author: { id: number; username: string }
}

export interface FeaturedArticlesSettings {
  featured_article_ids: number[]
  articles: Pick<AdminArticleBrief, 'id' | 'title' | 'is_published' | 'deleted_at'>[]
}

export type CommentStatus = 'all' | 'pending' | 'approved' | 'rejected'

export interface CommentFilters {
  article_id?: number
  status?: CommentStatus
}

export interface AdminComment {
  id: number
  content: string
  created_at: string
  status: Exclude<CommentStatus, 'all'>
  is_approved: boolean
  article: { id: number; title: string; is_published: boolean }
  nickname?: string
  email?: string
  ip_address?: string
  /** Full geographic location, available only to administrators. */
  location_detail?: string
  location?: string
  user_agent?: string
  author: { id: number; username: string; nickname: string } | null
}

export interface PageResp<T> {
  items: T[]
  total: number
  page: number
  size: number
}

export const adminApi = {
  readingStatistics(period: ReadingPeriod) {
    return http.get<unknown, ReadingStatistics>('/admin/dashboard/reading', { params: { period } })
  },
  dashboard() {
    return http.get<unknown, DashboardResp>('/admin/dashboard')
  },
  listUsers(page = 1, size = 10) {
    return http.get<unknown, PageResp<AdminUser>>('/admin/users', {
      params: { page, size },
    })
  },
  toggleAdmin(uid: number) {
    return http.post<unknown, { id: number; is_admin: boolean }>(`/admin/users/${uid}/toggle-admin`)
  },
  toggleActive(uid: number) {
    return http.post<unknown, { id: number; is_active: boolean }>(`/admin/users/${uid}/toggle-active`)
  },
  listArticles(page = 1, size = 10, q?: string, status: AdminArticleStatus = 'all') {
    return http.get<unknown, PageResp<AdminArticleBrief>>('/admin/articles', {
      params: { page, size, q, status },
    })
  },
  getFeaturedArticles() {
    return http.get<unknown, FeaturedArticlesSettings>('/admin/articles/featured')
  },
  saveFeaturedArticles(ids: number[]) {
    return http.put<unknown, FeaturedArticlesSettings>('/admin/articles/featured', { featured_article_ids: ids })
  },
  articleDetail(aid: number) {
    return http.get<unknown, Article>(`/admin/articles/${aid}`)
  },
  removeArticle(aid: number) {
    return http.delete<unknown, void>(`/admin/articles/${aid}`)
  },
  restoreArticle(aid: number) {
    return http.post<unknown, Article>(`/admin/articles/${aid}/restore`)
  },
  listComments(page = 1, size = 10, filters: CommentFilters = {}) {
    return http.get<unknown, PageResp<AdminComment>>('/admin/comments', {
      params: { page, size, ...filters },
    })
  },
  batchReviewComments(ids: number[], action: 'approve' | 'reject') {
    return http.post<unknown, { updated: number }>('/admin/comments/batch-review', { ids, action })
  },
}
