<template>
  <component
    :is="chartComponent"
    v-if="hasData"
    :data="chartData"
    :options="chartOptions"
  />
  <div v-else class="chart-renderer__empty">
    <slot name="empty"></slot>
  </div>
</template>

<script>
import {
  Chart as ChartJS,
  ArcElement,
  BarElement,
  CategoryScale,
  LinearScale,
  LineElement,
  Legend,
  PointElement,
  Title,
  Tooltip,
} from 'chart.js'
import { Bar, Line, Pie } from 'vue-chartjs'

ChartJS.register(
  Title,
  Tooltip,
  Legend,
  BarElement,
  LineElement,
  PointElement,
  ArcElement,
  CategoryScale,
  LinearScale
)

const CHART_COLORS = [
  '#5190ef',
  '#36b981',
  '#f2a53c',
  '#e25d5d',
  '#9b6ee0',
  '#4bb8c4',
  '#d668b2',
  '#8b8b8b',
]

export default {
  name: 'ChartRenderer',
  components: { Bar, Line, Pie },
  props: {
    /**
     * The aggregated result: either a number or an array of [label, count] pairs.
     */
    result: {
      type: [Number, String, Array],
      required: false,
      default: null,
    },
    chartType: {
      type: String,
      required: false,
      default: 'bar',
    },
    title: {
      type: String,
      required: false,
      default: '',
    },
  },
  computed: {
    labelsAndValues() {
      const result = this.result
      if (Array.isArray(result)) {
        const labels = result.map(([label]) => String(label))
        const values = result.map(([, count]) => Number(count))
        return { labels, values }
      }
      if (result !== undefined && result !== null) {
        return { labels: [this.title], values: [Number(result)] }
      }
      return { labels: [], values: [] }
    },
    hasData() {
      return this.labelsAndValues.values.length > 0
    },
    chartComponent() {
      if (this.chartType === 'line') {
        return 'Line'
      }
      if (this.chartType === 'pie') {
        return 'Pie'
      }
      return 'Bar'
    },
    chartData() {
      const { labels, values } = this.labelsAndValues
      const isPie = this.chartType === 'pie'
      return {
        labels,
        datasets: [
          {
            label: this.title,
            data: values,
            backgroundColor: isPie
              ? labels.map(
                  (_, index) => CHART_COLORS[index % CHART_COLORS.length]
                )
              : CHART_COLORS[0],
            borderColor: CHART_COLORS[0],
            borderRadius: 4,
            fill: false,
            tension: 0.3,
          },
        ],
      }
    },
    chartOptions() {
      const options = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: this.chartType === 'pie' },
        },
      }
      if (this.chartType !== 'pie') {
        options.scales = {
          y: { beginAtZero: true, ticks: { precision: 0 } },
        }
      }
      return options
    },
  },
}
</script>
