<template>
  <div class="navbar">
    <hamburger id="hamburger-container" :is-active="appStore.sidebar.opened" class="hamburger-container" @toggleClick="toggleSideBar" />
    <breadcrumb id="breadcrumb-container" class="breadcrumb-container" v-if="!settingsStore.topNav" />
    <top-nav id="topmenu-container" class="topmenu-container" v-if="settingsStore.topNav" />

    <div class="right-menu">
      <template v-if="appStore.device !== 'mobile'">
        <header-search id="header-search" class="right-menu-item" />
      </template>

      <el-popover
        v-if="showStudentNotice"
        v-model:visible="noticePopoverVisible"
        trigger="click"
        placement="bottom-end"
        :width="360"
        popper-class="student-notice-popper"
      >
        <template #reference>
          <div class="right-menu-item hover-effect notice-trigger" @click="refreshStudentNoticeSummary()">
            <el-badge :value="unreadBadgeValue" :hidden="!noticeStore.studentUnreadCount" :max="99">
              <el-icon :size="18"><Bell /></el-icon>
            </el-badge>
          </div>
        </template>

        <div class="student-notice-panel">
          <div class="student-notice-panel__header">
            <div>
              <div class="student-notice-panel__title">通知提醒</div>
              <div class="student-notice-panel__desc">未读 {{ noticeStore.studentUnreadCount || 0 }} 条</div>
            </div>
            <el-button link type="primary" @click="refreshStudentNoticeSummary()">刷新</el-button>
          </div>

          <div v-if="noticeStore.recentUnread.length" class="student-notice-panel__list">
            <button
              v-for="item in noticeStore.recentUnread"
              :key="item.id"
              type="button"
              class="student-notice-panel__item"
              @click="openStudentNoticeCenter(item)"
            >
              <div class="student-notice-panel__item-title">
                <el-badge is-dot class="student-notice-panel__dot" />
                <span>{{ item.title }}</span>
              </div>
              <div class="student-notice-panel__item-time">{{ item.publish_time || '刚刚发布' }}</div>
            </button>
          </div>

          <div v-else class="student-notice-panel__empty">当前没有未读通知</div>

          <div class="student-notice-panel__footer">
            <el-button type="primary" text @click="openStudentNoticeCenter()">进入通知中心</el-button>
          </div>
        </div>
      </el-popover>

      <div class="avatar-container">
        <el-dropdown @command="handleCommand" class="right-menu-item hover-effect" trigger="click">
          <div class="avatar-wrapper">
            <img :src="userStore.avatar" class="user-avatar" />
            <el-icon><caret-bottom /></el-icon>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <router-link to="/user/profile">
                <el-dropdown-item>个人中心</el-dropdown-item>
              </router-link>
              <el-dropdown-item command="setLayout" v-if="settingsStore.showSettings">
                <span>布局设置</span>
              </el-dropdown-item>
              <el-dropdown-item divided command="logout">
                <span>退出登录</span>
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>
  </div>
</template>

<script setup>
import { h } from 'vue'
import { ElMessageBox, ElNotification } from 'element-plus'
import Breadcrumb from '@/components/Breadcrumb'
import TopNav from '@/components/TopNav'
import Hamburger from '@/components/Hamburger'
import HeaderSearch from '@/components/HeaderSearch'
import useAppStore from '@/store/modules/app'
import useUserStore from '@/store/modules/user'
import useSettingsStore from '@/store/modules/settings'
import useNoticeStore from '@/store/modules/notice'

const router = useRouter()
const appStore = useAppStore()
const userStore = useUserStore()
const settingsStore = useSettingsStore()
const noticeStore = useNoticeStore()

const noticePopoverVisible = ref(false)
let noticeTimer = null

const showStudentNotice = computed(() => {
  return userStore.userType === '02' && userStore.permissions.includes('teaching:student:notice:list')
})

const unreadBadgeValue = computed(() => {
  const unreadCount = Number(noticeStore.studentUnreadCount || 0)
  if (!unreadCount) {
    return ''
  }
  return unreadCount > 99 ? '99+' : unreadCount
})

function toggleSideBar() {
  appStore.toggleSideBar()
}

function handleCommand(command) {
  switch (command) {
    case 'setLayout':
      setLayout()
      break
    case 'logout':
      logout()
      break
    default:
      break
  }
}

function getPopupStorageKey() {
  return `student_notice_popup_${userStore.id || 'anonymous'}`
}

function buildPopupSignature(payload) {
  return String(payload.recent?.[0]?.id || '')
}

function maybeShowNoticePopup(payload) {
  const unreadCount = Number(payload.unread_count || 0)
  const storageKey = getPopupStorageKey()

  if (!unreadCount) {
    sessionStorage.removeItem(storageKey)
    return
  }

  const signature = buildPopupSignature(payload)
  if (sessionStorage.getItem(storageKey) === signature) {
    return
  }

  const topItems = (payload.recent_unread || []).slice(0, 3)
  ElNotification({
    title: `你有 ${unreadCount} 条未读通知`,
    type: 'info',
    duration: 8000,
    message: h('div', { class: 'student-notice-toast' }, [
      ...topItems.map(item => h('div', { class: 'student-notice-toast__item' }, `• ${item.title}`)),
      h('div', { class: 'student-notice-toast__hint' }, '点击顶部铃铛或进入通知中心查看详情'),
    ]),
  })

  sessionStorage.setItem(storageKey, signature)
}

async function refreshStudentNoticeSummary(options = {}) {
  if (!showStudentNotice.value) {
    return
  }

  try {
    const payload = await noticeStore.refreshStudentNoticeSummary()
    if (options.notify) {
      maybeShowNoticePopup(payload)
    }
  } catch (error) {
    // Keep the navbar quiet on transient request failures.
  }
}

function stopStudentNoticePolling() {
  if (noticeTimer) {
    clearInterval(noticeTimer)
    noticeTimer = null
  }
}

function startStudentNoticePolling() {
  stopStudentNoticePolling()
  refreshStudentNoticeSummary({ notify: true })
  noticeTimer = setInterval(() => {
    refreshStudentNoticeSummary({ notify: true })
  }, 60000)
}

function openStudentNoticeCenter(notice) {
  noticePopoverVisible.value = false
  const query = notice ? { noticeId: String(notice.id) } : {}
  router.push({ path: '/student-center/notice', query })
}

function logout() {
  ElMessageBox.confirm('确定注销并退出系统吗？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    stopStudentNoticePolling()
    noticeStore.clearStudentNoticeSummary()
    userStore.logOut().then(() => {
      router.push({ path: '/login' })
    })
  }).catch(() => {})
}

watch(showStudentNotice, (value) => {
  if (value) {
    startStudentNoticePolling()
    return
  }

  stopStudentNoticePolling()
  noticePopoverVisible.value = false
  noticeStore.clearStudentNoticeSummary()
}, { immediate: true })

onUnmounted(() => {
  stopStudentNoticePolling()
})

const emits = defineEmits(['setLayout'])

function setLayout() {
  emits('setLayout')
}
</script>

<style lang='scss' scoped>
.navbar {
  height: 50px;
  overflow: hidden;
  position: relative;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);

  .hamburger-container {
    line-height: 46px;
    height: 100%;
    float: left;
    cursor: pointer;
    transition: background 0.3s;
    -webkit-tap-highlight-color: transparent;

    &:hover {
      background: rgba(0, 0, 0, 0.025);
    }
  }

  .breadcrumb-container {
    float: left;
  }

  .topmenu-container {
    position: absolute;
    left: 50px;
  }

  .right-menu {
    float: right;
    height: 100%;
    line-height: 50px;
    display: flex;

    &:focus {
      outline: none;
    }

    .right-menu-item {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 0 10px;
      height: 100%;
      font-size: 18px;
      color: #5a5e66;
      vertical-align: text-bottom;

      &.hover-effect {
        cursor: pointer;
        transition: background 0.3s;

        &:hover {
          background: rgba(0, 0, 0, 0.025);
        }
      }
    }

    .avatar-container {
      margin-right: 40px;

      .avatar-wrapper {
        margin-top: 5px;
        position: relative;

        .user-avatar {
          cursor: pointer;
          width: 40px;
          height: 40px;
          border-radius: 10px;
        }

        i {
          cursor: pointer;
          position: absolute;
          right: -20px;
          top: 25px;
          font-size: 12px;
        }
      }
    }
  }
}

.notice-trigger {
  min-width: 44px;
}

:deep(.student-notice-popper) {
  padding: 0;
}

:deep(.student-notice-panel) {
  padding: 14px 14px 10px;
}

:deep(.student-notice-panel__header) {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 10px;
}

:deep(.student-notice-panel__title) {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

:deep(.student-notice-panel__desc) {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
}

:deep(.student-notice-panel__list) {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

:deep(.student-notice-panel__item) {
  width: 100%;
  border: 1px solid #ebeef5;
  border-radius: 10px;
  padding: 10px 12px;
  background: #fff;
  text-align: left;
  cursor: pointer;
  transition: border-color .2s ease, transform .2s ease;
}

:deep(.student-notice-panel__item:hover) {
  border-color: #c6e2ff;
  transform: translateY(-1px);
}

:deep(.student-notice-panel__item-title) {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #303133;
  font-size: 14px;
  line-height: 1.5;
}

:deep(.student-notice-panel__dot) {
  margin-right: 2px;
}

:deep(.student-notice-panel__item-time) {
  margin-top: 6px;
  font-size: 12px;
  color: #909399;
}

:deep(.student-notice-panel__empty) {
  padding: 24px 0;
  text-align: center;
  color: #909399;
  font-size: 13px;
}

:deep(.student-notice-panel__footer) {
  display: flex;
  justify-content: flex-end;
  margin-top: 10px;
}

:deep(.student-notice-toast__item) {
  line-height: 1.7;
  color: #606266;
}

:deep(.student-notice-toast__hint) {
  margin-top: 8px;
  color: #409eff;
  font-size: 12px;
}
</style>
