<template>
  <form @submit.prevent @keydown.enter.prevent>
    <FormGroup
      v-show="dataSourceDropdownAvailable"
      :label="$t('dataSourceDropdown.label')"
      small-label
      required
      class="margin-bottom-2"
    >
      <DataSourceDropdown
        v-model="values.data_source_id"
        small
        :shared-data-sources="sharedDataSources"
        :local-data-sources="localDataSources"
      >
        <template #chooseValueState>
          {{ $t('collectionElementForm.noDataSourceMessage') }}
        </template>
      </DataSourceDropdown>
    </FormGroup>
    <FormGroup
      v-show="propertySelectorAvailable"
      small-label
      required
      class="margin-bottom-2"
      :label="$t('serviceSchemaPropertySelector.label')"
    >
      <ServiceSchemaPropertySelector
        v-model="values.schema_property"
        small
        :schema="propertySelectorSchema"
      >
        <template #emptyState>
          {{ $t('repeatElementForm.propertySelectorMissingArrays') }}
        </template>
        <template #chooseValueState>
          {{ $t('collectionElementForm.noSchemaPropertyMessage') }}
        </template>
      </ServiceSchemaPropertySelector>
    </FormGroup>
    <FormGroup
      v-show="pagingOptionsAvailable"
      :label="$t('repeatElementForm.itemsPerPage')"
      small-label
      required
      class="margin-bottom-2"
      :error-message="getFirstErrorMessage('items_per_page')"
    >
      <FormInput
        v-model="v$.values.items_per_page.$model"
        :placeholder="$t('repeatElementForm.itemsPerPagePlaceholder')"
        :to-value="(value) => parseInt(value)"
        type="number"
        @blur="v$.values.items_per_page.$touch()"
      />
    </FormGroup>
    <FormGroup
      :label="$t('graphElementForm.chartType')"
      small-label
      required
      class="margin-bottom-2"
    >
      <RadioGroup
        v-model="values.chart_type"
        :options="chartTypeOptions"
        type="button"
      />
    </FormGroup>
    <FormGroup
      :label="$t('graphElementForm.aggregation')"
      small-label
      required
      class="margin-bottom-2"
    >
      <RadioGroup
        v-model="values.aggregation"
        :options="aggregationOptions"
        type="button"
      />
    </FormGroup>
    <FormGroup
      :label="$t('graphElementForm.categoryProperty')"
      small-label
      :helper-text="$t('graphElementForm.propertyHelper')"
      class="margin-bottom-2"
    >
      <FormInput
        v-model="values.category_property"
        :placeholder="$t('graphElementForm.propertyPlaceholder')"
      />
    </FormGroup>
    <FormGroup
      :label="$t('graphElementForm.valueProperty')"
      small-label
      :helper-text="$t('graphElementForm.valuePropertyHelper')"
      class="margin-bottom-2"
    >
      <FormInput
        v-model="values.value_property"
        :placeholder="$t('graphElementForm.propertyPlaceholder')"
      />
    </FormGroup>
  </form>
</template>

<script>
import { useVuelidate } from '@vuelidate/core'
import { required, integer, helpers, minValue, maxValue } from '@vuelidate/validators'
import collectionElementForm from '@baserow/modules/builder/mixins/collectionElementForm'
import ServiceSchemaPropertySelector from '@baserow/modules/core/components/services/ServiceSchemaPropertySelector.vue'
import DataSourceDropdown from '@baserow/modules/builder/components/dataSource/DataSourceDropdown.vue'

export default {
  name: 'GraphElementForm',
  components: {
    DataSourceDropdown,
    ServiceSchemaPropertySelector,
  },
  mixins: [collectionElementForm],
  emits: ['input', 'values-changed'],
  setup() {
    return { v$: useVuelidate() }
  },
  data() {
    return {
      allowedValues: [
        'data_source_id',
        'schema_property',
        'items_per_page',
        'chart_type',
        'aggregation',
        'category_property',
        'value_property',
      ],
      values: {
        data_source_id: null,
        schema_property: null,
        items_per_page: 20,
        chart_type: 'bar',
        aggregation: 'count',
        category_property: null,
        value_property: null,
      },
    }
  },
  computed: {
    chartTypeOptions() {
      return [
        { label: this.$t('graphElementForm.bar'), value: 'bar', icon: 'iconoir-bar-chart' },
        { label: this.$t('graphElementForm.line'), value: 'line', icon: 'iconoir-graph-up' },
        { label: this.$t('graphElementForm.pie'), value: 'pie', icon: 'iconoir-pie-chart' },
      ]
    },
    aggregationOptions() {
      return [
        { label: this.$t('graphElementForm.count'), value: 'count', icon: 'iconoir-hash' },
        { label: this.$t('graphElementForm.sum'), value: 'sum', icon: 'iconoir-math-plus' },
        { label: this.$t('graphElementForm.avg'), value: 'avg', icon: 'iconoir-divide' },
      ]
    },
  },
  validations() {
    const itemsPerPageRules = { integer }
    if (this.pagingOptionsAvailable) {
      itemsPerPageRules.required = helpers.withMessage(
        this.$t('error.requiredField'),
        required
      )
      itemsPerPageRules.minValue = helpers.withMessage(
        this.$t('error.minValueField', { min: 1 }),
        minValue(1)
      )
      itemsPerPageRules.maxValue = helpers.withMessage(
        this.$t('error.maxValueField', { max: this.maxItemPerPage }),
        maxValue(this.maxItemPerPage)
      )
    }
    return {
      values: {
        items_per_page: itemsPerPageRules,
      },
    }
  },
}
</script>
