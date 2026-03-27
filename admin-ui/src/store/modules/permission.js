import auth from '@/plugins/auth'
import router, { constantRoutes, dynamicRoutes } from '@/router'
import { getRouters } from '@/api/menu'
import Layout from '@/layout/index'
import ParentView from '@/components/ParentView'
import InnerLink from '@/layout/components/InnerLink'

const modules = import.meta.glob('./../../views/**/*.vue')
const ADMIN_ONLY_TEACHING_CENTER_PATHS = new Set(['/teacher', '/student-center'])
const TEACHER_MENU_ICON_MAP = {
  task: 'list',
  attendance: 'date',
  homework: 'edit',
  score: 'chart',
  material: 'documentation',
  adjustment: 'switch',
  plan: 'clipboard',
  evaluation: 'rate',
  notice: 'message'
}

const usePermissionStore = defineStore(
  'permission',
  {
    state: () => ({
      routes: [],
      addRoutes: [],
      defaultRoutes: [],
      topbarRouters: [],
      sidebarRouters: []
    }),
    actions: {
      setRoutes(routes) {
        this.addRoutes = routes
        this.routes = constantRoutes.concat(routes)
      },
      setDefaultRoutes(routes) {
        this.defaultRoutes = constantRoutes.concat(routes)
      },
      setTopbarRoutes(routes) {
        this.topbarRouters = routes
      },
      setSidebarRouters(routes) {
        this.sidebarRouters = routes
      },
      generateRoutes(roles) {
        return new Promise(resolve => {
          getRouters().then(res => {
            const rawMenuData = JSON.parse(JSON.stringify(res.data))
            const menuData = stripAdminTeachingCenterRoutes(
              stripEmbeddedDashboardRoutes(rawMenuData),
              roles
            )
            normalizeTeacherMenuIcons(menuData)
            const sdata = JSON.parse(JSON.stringify(menuData))
            const rdata = JSON.parse(JSON.stringify(menuData))
            const defaultData = JSON.parse(JSON.stringify(menuData))
            const sidebarRoutes = filterAsyncRouter(sdata)
            const rewriteRoutes = filterAsyncRouter(rdata, false, true)
            const defaultRoutes = filterAsyncRouter(defaultData)
            const asyncRoutes = filterDynamicRoutes(dynamicRoutes)
            asyncRoutes.forEach(route => { router.addRoute(route) })
            this.setRoutes(rewriteRoutes)
            this.setSidebarRouters(constantRoutes.concat(sidebarRoutes))
            this.setDefaultRoutes(sidebarRoutes)
            this.setTopbarRoutes(defaultRoutes)
            resolve(rewriteRoutes)
          })
        })
      }
    }
  })

function shouldHideTeachingCentersForAdmin(roles = []) {
  return roles.includes('admin') ||
    roles.includes('superAdmin') ||
    auth.hasPermi('teaching:admin:dashboard') ||
    auth.hasPermi('teaching:admin:teacher:list') ||
    auth.hasPermi('teaching:admin:student:list') ||
    auth.hasPermi('teaching:admin:course:list') ||
    auth.hasPermi('teaching:admin:task:list') ||
    auth.hasPermi('teaching:admin:notice:list')
}

function normalizeTeacherMenuIcons(routes = []) {
  routes.forEach(route => {
    const normalizedPath = route.path?.startsWith('/') ? route.path : `/${route.path || ''}`
    const isTeacherCenter = normalizedPath === '/teacher'

    if (isTeacherCenter && Array.isArray(route.children)) {
      route.children.forEach(child => {
        const icon = TEACHER_MENU_ICON_MAP[child.path]
        if (icon) {
          child.meta = child.meta || {}
          child.meta.icon = icon
        }
      })
    }

    if (Array.isArray(route.children) && route.children.length) {
      normalizeTeacherMenuIcons(route.children)
    }
  })
}

function stripAdminTeachingCenterRoutes(routes, roles = [], parentRoute = null) {
  if (!shouldHideTeachingCentersForAdmin(roles)) {
    return routes
  }

  return routes.reduce((result, route) => {
    const normalizedPath = route.path?.startsWith('/') ? route.path : `/${route.path || ''}`
    const isTopLevelTeachingCenter =
      ADMIN_ONLY_TEACHING_CENTER_PATHS.has(normalizedPath) &&
      route.component === 'Layout' &&
      parentRoute === null

    if (isTopLevelTeachingCenter) {
      return result
    }

    if (route.children && route.children.length) {
      route.children = stripAdminTeachingCenterRoutes(route.children, roles, route)
      if (!route.children.length) {
        delete route.children
      }
    }

    result.push(route)
    return result
  }, [])
}

function stripEmbeddedDashboardRoutes(routes, parentRoute = null) {
  return routes.reduce((result, route) => {
    const embeddedDashboardComponents = new Set([
      'teaching/admin/dashboard/index',
      'teaching/teacher/dashboard/index',
      'teaching/student/dashboard/index'
    ])
    const isEmbeddedDashboard = route.path === 'dashboard' && embeddedDashboardComponents.has(route.component)

    if (isEmbeddedDashboard) {
      return result
    }

    if (route.children && route.children.length) {
      route.children = stripEmbeddedDashboardRoutes(route.children, route)
      if (!route.children.length) {
        delete route.children
      }
    }

    result.push(route)
    return result
  }, [])
}

function filterAsyncRouter(asyncRouterMap, lastRouter = false, type = false) {
  return asyncRouterMap.filter(route => {
    if (type && route.children) {
      route.children = filterChildren(route.children)
    }
    if (route.component) {
      if (route.component === 'Layout') {
        route.component = Layout
      } else if (route.component === 'ParentView') {
        route.component = ParentView
      } else if (route.component === 'InnerLink') {
        route.component = InnerLink
      } else {
        route.component = loadView(route.component)
      }
    }
    if (route.children != null && route.children && route.children.length) {
      route.children = filterAsyncRouter(route.children, route, type)
    } else {
      delete route['children']
      delete route['redirect']
    }
    return true
  })
}

function filterChildren(childrenMap, lastRouter = false) {
  var children = []
  childrenMap.forEach((el, index) => {
    if (el.children && el.children.length) {
      if (el.component === 'ParentView' && !lastRouter) {
        el.children.forEach(c => {
          c.path = el.path + '/' + c.path
          if (c.children && c.children.length) {
            children = children.concat(filterChildren(c.children, c))
            return
          }
          children.push(c)
        })
        return
      }
    }
    if (lastRouter) {
      el.path = lastRouter.path + '/' + el.path
      if (el.children && el.children.length) {
        children = children.concat(filterChildren(el.children, el))
        return
      }
    }
    children = children.concat(el)
  })
  return children
}

export function filterDynamicRoutes(routes) {
  const res = []
  routes.forEach(route => {
    if (route.permissions) {
      if (auth.hasPermiOr(route.permissions)) {
        res.push(route)
      }
    } else if (route.roles) {
      if (auth.hasRoleOr(route.roles)) {
        res.push(route)
      }
    }
  })
  return res
}

export const loadView = (view) => {
  const viewAliasMap = {
    'teaching/teacher/material/folderIndex': 'teaching/teacher/material/index'
  }
  const normalizedView = viewAliasMap[view] || view
  let res
  for (const path in modules) {
    const dir = path.split('views/')[1].split('.vue')[0]
    if (dir === normalizedView) {
      res = () => modules[path]()
    }
  }
  return res
}

export default usePermissionStore
