<template>
  <div class="public-dashboard">
    <div v-if="dashboard" class="public-dashboard__content">
      <div v-if="dashboard.logo" class="public-dashboard__logo">
        <img :src="dashboard.logo.url" :alt="dashboard.logo.name" />
      </div>
      <h1 class="public-dashboard__title">{{ dashboard.name }}</h1>
      <p v-if="dashboard.description" class="public-dashboard__description">
        {{ dashboard.description }}
      </p>
      <div class="public-dashboard__widgets">
        <div
          v-for="widget in dashboard.widgets"
          :key="widget.id"
          class="public-dashboard__widget"
        >
          <div class="public-dashboard__widget-title">{{ widget.title }}</div>
          <div
            v-if="widget.description"
            class="public-dashboard__widget-description"
          >
            {{ widget.description }}
          </div>
          <div
            v-if="widget.type === 'summary'"
            class="public-dashboard__widget-summary"
          >
            {{ getResult(widget) }}
          </div>
          <div
            v-else-if="widget.type === 'chart'"
            class="public-dashboard__widget-chart"
          >
            <ChartRenderer
              :result="getResult(widget)"
              :chart-type="widget.chart_type || 'bar'"
              :title="widget.title"
            />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useAsyncData } from '#app'
import { useRoute } from 'vue-router'

import DashboardPublicService from '@baserow/modules/dashboard/services/dashboardPublic'
import ChartRenderer from '@baserow/modules/dashboard/components/widget/ChartRenderer'

const route = useRoute()
const { $client } = useNuxtApp()

const { data: dashboard } = await useAsyncData(
  `dashboard-public-${route.params.slug}-${JSON.stringify(route.query)}`,
  async () => {
    try {
      const { data } = await DashboardPublicService($client).get(
        route.params.slug,
        route.query
      )
      return data
    } catch (e) {
      throw createError({ statusCode: 404, message: 'Dashboard not found.' })
    }
  }
)

function getResult(widget) {
  if (widget.data && widget.data.result !== undefined) {
    return widget.data.result
  }
  return null
}
</script>
