<template>
  <div>
    <FormGroup
      small-label
      :label="$t('chartWidget.chartType')"
      required
      class="margin-bottom-2 margin-top-1"
    >
      <Dropdown v-model="chartType">
        <DropdownItem
          :name="$t('chartWidget.bar')"
          value="bar"
        ></DropdownItem>
        <DropdownItem
          :name="$t('chartWidget.line')"
          value="line"
        ></DropdownItem>
        <DropdownItem
          :name="$t('chartWidget.pie')"
          value="pie"
        ></DropdownItem>
      </Dropdown>
    </FormGroup>
    <AggregateRowsDataSourceForm
      v-if="dataSource"
      ref="dataSourceForm"
      :dashboard="dashboard"
      :widget="widget"
      :data-source="dataSource"
      :default-values="dataSource"
      :store-prefix="storePrefix"
      @values-changed="onDataSourceValuesChanged"
    />
  </div>
</template>

<script>
import AggregateRowsDataSourceForm from '@baserow/modules/dashboard/components/data_source/AggregateRowsDataSourceForm'
import error from '@baserow/modules/core/mixins/error'
import { notifyIf } from '@baserow/modules/core/utils/error'

export default {
  name: 'ChartWidgetSettings',
  components: { AggregateRowsDataSourceForm },
  mixins: [error],
  props: {
    dashboard: {
      type: Object,
      required: true,
    },
    widget: {
      type: Object,
      required: true,
    },
    storePrefix: {
      type: String,
      required: false,
      default: '',
    },
  },
  data() {
    return {
      loading: false,
    }
  },
  computed: {
    dataSource() {
      return this.$store.getters[
        `${this.storePrefix}dashboardApplication/getDataSourceById`
      ](this.widget.data_source_id)
    },
    chartType: {
      get() {
        return this.widget.chart_type || 'bar'
      },
      set(value) {
        this.updateChartType(value)
      },
    },
  },
  methods: {
    async updateChartType(value) {
      try {
        await this.$store.dispatch(
          `${this.storePrefix}dashboardApplication/updateWidget`,
          {
            widgetId: this.widget.id,
            values: { chart_type: value },
            originalValues: { chart_type: this.widget.chart_type },
          }
        )
      } catch (error) {
        notifyIf(error, 'dashboard')
      }
    },
    async onDataSourceValuesChanged(changedDataSourceValues) {
      if (this.$refs.dataSourceForm.isFormValid()) {
        try {
          await this.$store.dispatch(
            `${this.storePrefix}dashboardApplication/updateDataSource`,
            {
              dataSourceId: this.dataSource.id,
              values: changedDataSourceValues,
            }
          )
        } catch (error) {
          this.$refs.dataSourceForm.reset()
          this.$refs.dataSourceForm.touch()
          notifyIf(error, 'dashboard')
        }
      }
    },
  },
}
</script>
