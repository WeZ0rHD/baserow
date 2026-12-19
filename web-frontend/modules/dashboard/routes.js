import path from 'path'

export const routes = [
  {
    name: 'dashboard-application',
    path: '/dashboard/:dashboardId',
    file: path.resolve(__dirname, 'pages/dashboard.vue'),
    // props(route) {
    //   const p = { ...route.params }
    //   p.dashboardId = parseInt(p.dashboardId)
    //   return p
    // },
  },
  {
    name: 'dashboard-public',
    path: '/public/dashboard/:slug',
    file: path.resolve(__dirname, 'pages/publicDashboard.vue'),
  },
]
