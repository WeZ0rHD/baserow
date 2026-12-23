<template>
  <div class="graph-element">
    <CollectionElementHeader
      :element="element"
      @filters-changed="adhocFilters = $event"
      @sortings-changed="adhocSortings = $event"
      @search-changed="adhocSearch = $event"
    />
    <div class="graph-element__chart">
      <GraphChart :entries="entries" :chart-type="element.chart_type">
        <template #empty>
          <div v-if="contentLoading" class="loading"></div>
          <p v-else class="graph-element__empty-message">
            {{ $t('graphElement.emptyState') }}
          </p>
        </template>
      </GraphChart>
    </div>
  </div>
</template>

<script>
import { toRefs } from 'vue'
import CollectionElementHeader from '@baserow/modules/builder/components/elements/components/CollectionElementHeader'
import GraphChart from '@baserow/modules/builder/components/elements/components/GraphChart'
import { useCollectionElement } from '@baserow/modules/builder/composables/useCollectionElement'
import { aggregateGraphData } from '@baserow/modules/builder/utils/graph'

export default {
  name: 'GraphElement',
  components: { CollectionElementHeader, GraphChart },
  props: {
    /**
     * @type {Object}
     * @property {int} data_source_id - The collection data source Id.
     * @property {str} chart_type - The chart type to display (bar, line, pie).
     * @property {str} category_property - The schema property used as label.
     * @property {str} value_property - The schema property used as value.
     * @property {str} aggregation - The aggregation applied (count, sum, avg).
     */
    element: {
      type: Object,
      required: true,
    },
  },
  setup(props) {
    const refProps = toRefs(props)

    const {
      elementPage,
      elementType,
      mode,
      adhocFilters,
      adhocSortings,
      adhocSearch,
      contentFetchEnabled,
      elementContent,
      hasMorePage,
      contentLoading,
      loadMore,
      applicationContext,
      resolveFormula,
      getStyleOverride,
      elementIsInError,
      elementHasSourceOfData,
      isEditMode,
    } = useCollectionElement(refProps)

    return {
      elementPage,
      elementType,
      mode,
      elementContent,
      contentLoading,
      contentFetchEnabled,
      hasMorePage,
      loadMore,
      applicationContext,
      resolveFormula,
      getStyleOverride,
      adhocSearch,
      adhocFilters,
      adhocSortings,
      elementIsInError,
      elementHasSourceOfData,
      isEditMode,
    }
  },
  computed: {
    entries() {
      return aggregateGraphData(this.elementContent, {
        categoryProperty: this.element.category_property,
        valueProperty: this.element.value_property,
        aggregation: this.element.aggregation,
      })
    },
  },
}
</script>
