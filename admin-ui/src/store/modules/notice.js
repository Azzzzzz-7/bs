import { getNoticeSummary } from '@/api/teaching/student'

const useNoticeStore = defineStore(
  'notice',
  {
    state: () => ({
      studentUnreadCount: 0,
      recentUnread: [],
      recentNotices: [],
      loading: false,
      loaded: false,
    }),
    actions: {
      async refreshStudentNoticeSummary() {
        if (this.loading) {
          return {
            unread_count: this.studentUnreadCount,
            recent_unread: this.recentUnread,
            recent: this.recentNotices,
          }
        }

        this.loading = true
        try {
          const res = await getNoticeSummary()
          const payload = res.data || {}
          this.studentUnreadCount = Number(payload.unread_count || 0)
          this.recentUnread = payload.recent_unread || []
          this.recentNotices = payload.recent || []
          this.loaded = true
          return payload
        } finally {
          this.loading = false
        }
      },
      clearStudentNoticeSummary() {
        this.studentUnreadCount = 0
        this.recentUnread = []
        this.recentNotices = []
        this.loaded = false
      },
    },
  }
)

export default useNoticeStore
